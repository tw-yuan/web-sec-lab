"""註冊組：學生查詢、學籍與成績、成績維護、成績更正紀錄。"""

from flask import abort, g, redirect, render_template, request

from labcommon import db

from core import app, parse_score, require, semesters

REASONS = ["教師成績登錄錯誤", "期末報告成績漏計", "補考成績登錄", "成績計算比例誤植", "學生申請成績複查", "其他"]


@app.route("/NCLU/REG/StudentQuery.aspx")
@require("REG")
def reg_query():
    sno = (request.args.get("sno") or "").strip().upper()[:12]
    name = (request.args.get("name") or "").strip()[:20]
    dept = request.args.get("dept", "")
    depts = db.query("SELECT dept_code, name FROM departments ORDER BY dept_code")
    rows = []
    searched = any(request.args.get(k) for k in ("sno", "name", "dept"))
    if searched:
        rows = db.query(
            "SELECT s.student_no, s.name, s.class_name, s.status, d.name AS dept_name FROM students s"
            " JOIN departments d USING (dept_code)"
            " WHERE (%(sno)s = '' OR s.student_no LIKE %(sno_like)s) AND (%(name)s = '' OR s.name LIKE %(name_like)s)"
            " AND (%(dept)s = '' OR s.dept_code=%(dept)s) ORDER BY s.student_no LIMIT 200",
            {"sno": sno, "sno_like": f"{sno}%", "name": name, "name_like": f"%{name}%", "dept": dept})
    return render_template("reg_query.html", rows=rows, sno=sno, name=name, dept=dept, depts=depts, searched=searched)


def transcript(student_no: str, sem_code: str = "") -> list[dict]:
    return db.query(
        "SELECT e.enroll_id, c.sem_code, c.course_code, c.name, c.credits, c.req_type, e.midterm, e.final, e.score,"
        " e.submitted, e.updated_by, e.updated_at FROM enrollments e JOIN courses c USING (course_id)"
        " WHERE e.student_no=%s AND e.status='選上' AND (%s = '' OR c.sem_code=%s) ORDER BY c.sem_code, c.course_code",
        (student_no, sem_code, sem_code))


@app.route("/NCLU/REG/StudentDetail.aspx")
@require("REG")
def reg_student():
    s = db.one(
        "SELECT s.*, d.name AS dept_name FROM students s JOIN departments d USING (dept_code) WHERE s.student_no=%s",
        ((request.args.get("sno") or "").upper(),))
    if not s:
        abort(404)
    return render_template("reg_student.html", s=s, rows=transcript(s["student_no"]))


@app.route("/NCLU/REG/GradeMaintain.aspx")
@require("REG")
def reg_maintain():
    sno = (request.args.get("sno") or "").strip().upper()[:12]
    sem_code = request.args.get("sem", "")
    s = db.one("SELECT student_no, name, class_name FROM students WHERE student_no=%s", (sno,)) if sno else None
    rows = transcript(sno, sem_code) if s else []
    return render_template("reg_maintain.html", s=s, sno=sno, sem_code=sem_code, sems=semesters(), rows=rows,
                           not_found=bool(sno) and not s)


@app.route("/NCLU/REG/GradeEdit.aspx", methods=["GET", "POST"])
@require("REG")
def reg_edit():
    eid = request.values.get("eid", type=int)
    def load():
        return db.one(
            "SELECT e.*, c.sem_code, c.course_code, c.name AS course_name, c.credits, s.name AS student_name, s.class_name"
            " FROM enrollments e JOIN courses c USING (course_id) JOIN students s USING (student_no)"
            " WHERE e.enroll_id=%s AND e.status='選上'", (eid,))
    e = load()
    if not e:
        abort(404)
    message, ok = None, True
    if request.method == "POST":
        reason = request.form.get("reason", "")
        note = (request.form.get("note") or "").strip()[:200]
        try:
            new_score = parse_score(request.form.get("new_score"))
        except ValueError:
            new_score = None
        if new_score is None:
            ok, message = False, "請輸入 0 到 100 的成績"
        elif reason not in REASONS:
            ok, message = False, "請選擇更正理由"
        elif reason == "其他" and not note:
            ok, message = False, "更正理由為「其他」時請填寫說明"
        else:
            with db.tx() as cur:
                cur.execute("SELECT score FROM enrollments WHERE enroll_id=%s FOR UPDATE", (eid,))
                old = cur.fetchone()["score"]
                cur.execute(
                    "UPDATE enrollments SET score=%s, updated_at=now(), updated_by=%s WHERE enroll_id=%s",
                    (new_score, g.user.uid, eid))
                cur.execute(
                    "INSERT INTO grade_corrections (enroll_id, old_score, new_score, reason, operator, note)"
                    " VALUES (%s,%s,%s,%s,%s,%s) RETURNING corr_id",
                    (eid, old, new_score, reason, g.user.uid, note))
            return redirect(f"/NCLU/REG/Corrections.aspx?sno={e['student_no']}")
    return render_template("reg_edit.html", e=e, reasons=REASONS, message=message, ok=ok)


@app.route("/NCLU/REG/Corrections.aspx")
@require("REG")
def reg_corrections():
    sno = (request.args.get("sno") or "").strip().upper()[:12]
    operator = (request.args.get("operator") or "").strip().lower()[:20]
    rows = db.query(
        "SELECT g.*, e.student_no, s.name AS student_name, c.sem_code, c.course_code, c.name AS course_name"
        " FROM grade_corrections g JOIN enrollments e USING (enroll_id) JOIN students s USING (student_no)"
        " JOIN courses c ON c.course_id=e.course_id"
        " WHERE (%(sno)s = '' OR e.student_no=%(sno)s) AND (%(op)s = '' OR g.operator=%(op)s)"
        " ORDER BY g.created_at DESC LIMIT 300", {"sno": sno, "op": operator})
    return render_template("reg_corrections.html", rows=rows, sno=sno, operator=operator)
