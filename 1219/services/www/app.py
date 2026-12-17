"""國立青嵐大學官網。只用 www_ro 唯讀帳號查 units、news、docs、directory_v。"""

from datetime import datetime

import markdown
from flask import Response, abort, render_template, request, url_for
from markdown.treeprocessors import Treeprocessor
from markupsafe import Markup

from labcommon import config, db
from labcommon.web import create_app, now

app = create_app(__name__)

SAFE_LINK_PREFIXES = ("http://", "https://", "mailto:", "/", "#")
NEWS_PER_PAGE = 10


class _SafeLinks(Treeprocessor):
    """拿掉 javascript: 之類的非預期連結協定。"""

    def run(self, root):
        for el in root.iter("a"):
            href = (el.get("href") or "").strip()
            if not href.lower().startswith(SAFE_LINK_PREFIXES):
                el.attrib.pop("href", None)


def render_md(text: str) -> Markup:
    md = markdown.Markdown(extensions=["tables", "fenced_code"])
    # 不允許原始 HTML：區塊與行內 HTML 都當純文字跳脫輸出
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    md.treeprocessors.register(_SafeLinks(md), "safe_links", 0)
    return Markup(md.convert(text))


@app.context_processor
def _globals():
    return {
        "sso_url": f"{config.SSO_PUBLIC_URL}/Portal/Login.aspx",
        "acade_url": f"{config.ACADE_PUBLIC_URL}/NCLU/Login.aspx",
        "this_year": now().year,
    }


def _unit(code: str) -> dict | None:
    return db.one("SELECT * FROM units WHERE unit_code = %s", (code,))


def _unit_tree() -> dict[str, list[dict]]:
    """{'admin': [top, ...], 'academic': [...]}，每個節點帶 children。"""
    rows = db.query("SELECT unit_code, parent_code, name, name_en, kind FROM units ORDER BY sort, unit_code")
    by_code = {r["unit_code"]: {**r, "children": []} for r in rows}
    tree = {"admin": [], "academic": []}
    for r in by_code.values():
        parent = by_code.get(r["parent_code"])
        if parent:
            parent["children"].append(r)
        else:
            tree[r["kind"]].append(r)
    return tree


@app.get("/")
def index():
    news = db.query(
        "SELECT n.news_id, n.category, n.title, n.published_at, n.pinned, u.name AS unit_name"
        " FROM news n LEFT JOIN units u USING (unit_code)"
        " ORDER BY n.pinned DESC, n.published_at DESC LIMIT 8"
    )
    return render_template("index.html", news=news)


@app.get("/about")
def about():
    colleges = db.query(
        "SELECT c.unit_code, c.name, array_agg(d.name ORDER BY d.sort) AS depts"
        " FROM units c JOIN units d ON d.parent_code = c.unit_code"
        " WHERE c.kind = 'academic' AND c.parent_code IS NULL GROUP BY c.unit_code, c.name, c.sort ORDER BY c.sort"
    )
    return render_template("about.html", colleges=colleges)


@app.get("/news/")
def news_list():
    categories = [r["category"] for r in db.query("SELECT DISTINCT category FROM news ORDER BY category")]
    cat = request.args.get("cat", "")
    if cat and cat not in categories:
        cat = ""
    page = min(max(request.args.get("page", 1, type=int) or 1, 1), 100000)
    where, params = ("WHERE n.category = %s", [cat]) if cat else ("", [])
    total = db.one(f"SELECT count(*) AS c FROM news n {where}", params)["c"]
    rows = db.query(
        "SELECT n.news_id, n.category, n.title, n.published_at, n.pinned, u.name AS unit_name"
        f" FROM news n LEFT JOIN units u USING (unit_code) {where}"
        " ORDER BY n.pinned DESC, n.published_at DESC LIMIT %s OFFSET %s",
        [*params, NEWS_PER_PAGE, (page - 1) * NEWS_PER_PAGE],
    )
    pages = max(-(-total // NEWS_PER_PAGE), 1)
    if page > pages:
        abort(404)
    return render_template("news_list.html", news=rows, categories=categories, cat=cat, page=page, pages=pages)


@app.get("/news/<int:news_id>")
def news_detail(news_id: int):
    item = db.one(
        "SELECT n.*, u.name AS unit_name, u.phone AS unit_phone FROM news n LEFT JOIN units u USING (unit_code)"
        " WHERE n.news_id = %s",
        (news_id,),
    )
    if not item:
        abort(404)
    return render_template("news_detail.html", item=item)


@app.get("/units/")
def units():
    return render_template("units.html", tree=_unit_tree())


@app.get("/units/<unit_code>")
def unit_detail(unit_code: str):
    unit = _unit(unit_code)
    if not unit:
        abort(404)
    parent = _unit(unit["parent_code"]) if unit["parent_code"] else None
    children = db.query("SELECT unit_code, name FROM units WHERE parent_code = %s ORDER BY sort, unit_code", (unit_code,))
    people = db.query(
        "SELECT display_name, name_en, title, ext, email, duties FROM directory_v WHERE unit_code = %s"
        " ORDER BY ext NULLS LAST, user_id",
        (unit_code,),
    )
    documents = db.query(
        "SELECT d.slug, d.title, d.updated_at FROM docs d"
        " WHERE d.public AND (d.unit_code = %s OR d.unit_code IN (SELECT unit_code FROM units WHERE parent_code = %s))"
        " ORDER BY d.updated_at DESC",
        (unit_code, unit_code),
    )
    news = db.query(
        "SELECT news_id, title, published_at FROM news"
        " WHERE unit_code = %s OR unit_code IN (SELECT unit_code FROM units WHERE parent_code = %s)"
        " ORDER BY published_at DESC LIMIT 5",
        (unit_code, unit_code),
    )
    return render_template(
        "unit.html", unit=unit, parent=parent, children=children, people=people, documents=documents, news=news
    )


@app.get("/docs/<slug>")
def doc(slug: str):
    item = db.one(
        "SELECT d.*, u.name AS unit_name FROM docs d LEFT JOIN units u USING (unit_code)"
        " WHERE d.slug = %s AND d.public",
        (slug,),
    )
    if not item:
        abort(404)
    return render_template("doc.html", item=item, body=render_md(item["body_md"]))


@app.get("/robots.txt")
def robots():
    body = f"User-agent: *\nAllow: /\n\nSitemap: {config.WWW_PUBLIC_URL}/sitemap.xml\n"
    return Response(body, mimetype="text/plain")


@app.get("/sitemap.xml")
def sitemap():
    base = config.WWW_PUBLIC_URL
    urls = [url_for("index"), url_for("about"), url_for("news_list"), url_for("units")]
    urls += [url_for("unit_detail", unit_code=r["unit_code"]) for r in db.query("SELECT unit_code FROM units ORDER BY sort")]
    urls += [url_for("news_detail", news_id=r["news_id"]) for r in db.query("SELECT news_id FROM news ORDER BY news_id")]
    urls += [url_for("doc", slug=r["slug"]) for r in db.query("SELECT slug FROM docs WHERE public ORDER BY doc_id")]
    xml = render_template("sitemap.xml", base=base, urls=urls, today=datetime.now(config.TZ).date().isoformat())
    return Response(xml, mimetype="application/xml")


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(_e):
    return render_template("404.html", server_error=True), 500
