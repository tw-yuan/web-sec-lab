"""教師：授課課程、修課名單、成績登錄。只能操作自己授課的課程。"""

from flask import abort, g, render_template, request

from labcommon import db

from core import app, current_semester, parse_score, require, semesters


def my_course(course_id: int | None) -> dict:
    c = db.one(
        "SELECT c.*, d.name AS dept_name, s.name AS sem_name,"
        " (s.grade_start IS NOT NULL AND now() BETWEEN s.grade_start AND s.grade_end) AS grade_open"
        " FROM courses c JOIN departments d USING (dept_code) JOIN semesters s USING (sem_code)"
        " WHERE c.course_id=%s AND c.teacher_id=%s", (course_id, g.user.uid))
    if not c:
        abort(404)
    return c


@app.route("/NCLU/TCH/Courses.aspx")
@require("TCH")
def tch_courses():
    sem_code = request.args.get("sem") or current_semester()["sem_code"]
    rows = db.query(
        "SELECT c.*, d.name AS dept_name,"
        " (SELECT count(*) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS enrolled,"
        " (SELECT bool_and(e.submitted) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS submitted"
        " FROM courses c JOIN departments d USING (dept_code) WHERE c.teacher_id=%s AND c.sem_code=%s ORDER BY c.course_code",
        (g.user.uid, sem_code))
    return render_template("tch_courses.html", rows=rows, sems=semesters(), sem_code=sem_code)


@app.route("/NCLU/TCH/Roster.aspx")
@require("TCH")
def tch_roster():
    c = my_course(request.args.get("id", type=int))
    rows = db.query(
        "SELECT s.student_no, s.name, s.class_name, s.email, d.name AS dept_name FROM enrollments e"
        " JOIN students s USING (student_no) JOIN departments d ON d.dept_code=s.dept_code"
        " WHERE e.course_id=%s AND e.status='選上' ORDER BY s.student_no", (c["course_id"],))
    return render_template("tch_roster.html", c=c, rows=rows)


@app.route("/NCLU/TCH/GradeEntry.aspx", methods=["GET", "POST"])
@require("TCH")
def tch_grade_entry():
    c = my_course(request.values.get("id", type=int))
    def load():
        return db.query(
            "SELECT e.enroll_id, e.midterm, e.final, e.score, e.submitted, s.student_no, s.name, s.class_name"
            " FROM enrollments e JOIN students s USING (student_no) WHERE e.course_id=%s AND e.status='選上'"
            " ORDER BY s.student_no", (c["course_id"],))
    rows = load()
    locked = bool(rows) and all(r["submitted"] for r in rows)
    editable = c["grade_open"] and not locked and bool(rows)
    message, ok, errors = None, True, set()
    if request.method == "POST" and editable:
        action = request.form.get("action")
        updates = []
        for r in rows:
            eid = r["enroll_id"]
            try:
                mid = parse_score(request.form.get(f"mid_{eid}"))
                fin = parse_score(request.form.get(f"fin_{eid}"))
                score = parse_score(request.form.get(f"score_{eid}"))
            except ValueError:
                errors.add(eid)
                continue
            if score is None and mid is not None and fin is not None:
                score = round(mid * 0.4 + fin * 0.6)
            updates.append((mid, fin, score, eid))
        if errors:
            ok, message = False, "成績須為 0 到 100 的數字"
        elif action == "submit" and any(u[2] is None for u in updates):
            ok, message = False, "尚有學生未填學期成績，無法送出"
        else:
            submit = action == "submit"
            with db.tx() as cur:
                for mid, fin, score, eid in updates:
                    cur.execute(
                        "UPDATE enrollments SET midterm=%s, final=%s, score=%s, submitted=%s, updated_at=now(), updated_by=%s"
                        " WHERE enroll_id=%s AND course_id=%s AND NOT submitted",
                        (mid, fin, score, submit, g.user.uid, eid, c["course_id"]))
            message = "成績已送出，如需修改請辦理成績更正" if submit else "成績已暫存"
            rows = load()
            locked = all(r["submitted"] for r in rows)
            editable = c["grade_open"] and not locked
    return render_template("tch_grade_entry.html", c=c, rows=rows, locked=locked, editable=editable,
                           message=message, ok=ok, errors=errors, form=request.form if errors else None)
