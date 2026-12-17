"""所有登入者可用：首頁、公告、全校課程查詢、課程大綱、個人資料、大綱下載。"""

from flask import abort, g, make_response, render_template, request

from labcommon import db
from labcommon.config import LAB_DOMAIN
from labcommon.soapclient import SoapFault

from core import app, current_semester, semesters, sso


def visible_audiences() -> list[str]:
    aud = ["ALL"]
    if g.user.has("STU"):
        aud.append("STUDENT")
    if g.user.has("TCH"):
        aud.append("TEACHER")
    if g.user.is_staff:
        aud.append("STAFF")
    return aud


@app.route("/NCLU/Home.aspx")
def home():
    sem = current_semester()
    anns = db.query(
        "SELECT ann_id, title, audience, posted_at, pinned FROM announcements WHERE audience = ANY(%s)"
        " ORDER BY pinned DESC, posted_at DESC LIMIT 8", (visible_audiences(),))
    summary = []
    uid = g.user.uid
    if g.user.has("STU"):
        row = db.one(
            "SELECT count(*) AS n, coalesce(sum(c.credits),0) AS cr FROM enrollments e JOIN courses c USING (course_id)"
            " JOIN students s ON s.student_no=e.student_no WHERE s.user_id=%s AND c.sem_code=%s AND e.status='選上'",
            (uid, sem["sem_code"]))
        summary.append(("本學期修課", f"{row['n']} 科／{row['cr']} 學分"))
        nxt = db.one(
            "SELECT s.sem_code, s.name FROM semesters s WHERE now() BETWEEN s.enroll_start AND s.enroll_end ORDER BY sem_code LIMIT 1")
        if nxt:
            row = db.one(
                "SELECT coalesce(sum(c.credits),0) AS cr FROM enrollments e JOIN courses c USING (course_id)"
                " JOIN students s ON s.student_no=e.student_no WHERE s.user_id=%s AND c.sem_code=%s AND e.status='選上'",
                (uid, nxt["sem_code"]))
            summary.append((f"{nxt['name']}已選", f"{row['cr']} 學分"))
    if g.user.has("TCH"):
        row = db.one(
            "SELECT count(*) AS n, count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM enrollments e WHERE e.course_id=c.course_id"
            " AND e.status='選上' AND e.submitted)) AS pending FROM courses c WHERE c.teacher_id=%s AND c.sem_code=%s",
            (uid, sem["sem_code"]))
        summary.append(("本學期授課", f"{row['n']} 門"))
        summary.append(("成績未送出", f"{row['pending']} 門"))
    if g.user.has("REG"):
        row = db.one("SELECT count(*) AS n FROM grade_corrections WHERE created_at > now() - interval '30 days'")
        summary.append(("近 30 日成績更正", f"{row['n']} 筆"))
    if g.user.has("SYS"):
        row = db.one(
            "SELECT count(*) FILTER (WHERE success) AS ok, count(*) FILTER (WHERE NOT success) AS bad"
            " FROM login_log WHERE ts > now() - interval '1 day'")
        summary.append(("24 小時內登入", f"成功 {row['ok']}／失敗 {row['bad']}"))
    return render_template("home.html", sem=sem, anns=anns, summary=summary)


@app.route("/NCLU/PUB/Announcements.aspx")
def announcements():
    aud = visible_audiences()
    ann_id = request.args.get("id", type=int)
    if ann_id:
        ann = db.one("SELECT * FROM announcements WHERE ann_id=%s AND audience = ANY(%s)", (ann_id, aud))
        if not ann:
            abort(404)
        return render_template("pub_announcement.html", ann=ann)
    rows = db.query(
        "SELECT ann_id, title, audience, posted_by, posted_at, pinned FROM announcements WHERE audience = ANY(%s)"
        " ORDER BY pinned DESC, posted_at DESC", (aud,))
    return render_template("pub_announcements.html", rows=rows)


@app.route("/NCLU/PUB/CourseQuery.aspx")
def course_query():
    sems = semesters()
    sem_code = request.args.get("sem") or current_semester()["sem_code"]
    dept = request.args.get("dept", "")
    keyword = (request.args.get("q") or "").strip()[:50]
    depts = db.query("SELECT dept_code, name FROM departments ORDER BY dept_code")
    rows = db.query(
        "SELECT c.*, d.name AS dept_name, t.name AS teacher_name,"
        " (SELECT count(*) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS enrolled"
        " FROM courses c JOIN departments d USING (dept_code) LEFT JOIN teachers t ON t.user_id=c.teacher_id"
        " WHERE c.sem_code=%(sem)s AND (%(dept)s = '' OR c.dept_code=%(dept)s)"
        " AND (%(q)s = '' OR c.name ILIKE %(like)s OR c.course_code ILIKE %(like)s OR t.name ILIKE %(like)s)"
        " ORDER BY c.dept_code, c.course_code LIMIT 300",
        {"sem": sem_code, "dept": dept, "q": keyword, "like": f"%{keyword}%"})
    return render_template("pub_course_query.html", sems=sems, sem_code=sem_code, depts=depts, dept=dept, q=keyword, rows=rows)


@app.route("/NCLU/PUB/Course.aspx")
def course_detail():
    course_id = request.args.get("id", type=int)
    c = db.one(
        "SELECT c.*, d.name AS dept_name, t.name AS teacher_name, t.email AS teacher_email, s.name AS sem_name,"
        " (SELECT count(*) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS enrolled"
        " FROM courses c JOIN departments d USING (dept_code) JOIN semesters s USING (sem_code)"
        " LEFT JOIN teachers t ON t.user_id=c.teacher_id WHERE c.course_id=%s", (course_id,))
    if not c:
        abort(404)
    return render_template("pub_course.html", c=c)


@app.route("/NCLU/PUB/Profile.aspx")
def profile():
    uid = g.user.uid
    student = db.one("SELECT s.*, d.name AS dept_name FROM students s JOIN departments d USING (dept_code) WHERE user_id=%s", (uid,))
    teacher = db.one("SELECT t.*, d.name AS dept_name FROM teachers t LEFT JOIN departments d USING (dept_code) WHERE user_id=%s", (uid,))
    sso_profile = None
    if not student and not teacher:
        try:
            sso_profile = sso().get_user_profile(uid)
        except (SoapFault, OSError):
            sso_profile = None
    return render_template("pub_profile.html", student=student, teacher=teacher, sso_profile=sso_profile)


def _pdf_escape(text: str) -> str:
    text = text.encode("ascii", "replace").decode().replace("?", " ")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def simple_pdf(lines: list[str]) -> bytes:
    stream = "BT /F1 12 Tf 16 TL 56 780 Td " + " ".join(f"({_pdf_escape(l)}) Tj T*" for l in lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


@app.route("/NCLU/utility/DownloadFile.aspx")
def download_file():
    course_id = request.args.get("id", type=int)
    c = db.one(
        "SELECT c.course_code, c.name_en, c.credits, c.schedule, c.sem_code, c.syllabus_file, c.teacher_id"
        " FROM courses c WHERE c.course_id=%s AND c.syllabus_file IS NOT NULL", (course_id,))
    if not c:
        abort(404)
    lines = [
        "National Chinglan University - Course Syllabus",
        "",
        f"Semester: {c['sem_code']}",
        f"Course: {c['course_code']} {c['name_en'] or ''}",
        f"Credits: {c['credits']}",
        f"Instructor: {c['teacher_id'] or 'TBA'}@{LAB_DOMAIN}",
        "",
        "Week 1-6   Fundamentals",
        "Week 7-8   Lab and midterm review",
        "Week 9     Midterm exam (40%)",
        "Week 10-17 Advanced topics and project",
        "Week 18    Final exam / project demo (60%)",
    ]
    resp = make_response(simple_pdf(lines))
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'attachment; filename="{c["syllabus_file"]}"'
    return resp
