"""學生：學籍資料、課表、歷年成績、加退選。所有查詢都以登入者本人的學號為準。"""

from decimal import Decimal

from flask import g, render_template, request

from labcommon import db

from core import PERIODS, app, current_semester, param, parse_schedule, require


def my_student() -> dict:
    return db.one(
        "SELECT s.*, d.name AS dept_name, d.college FROM students s JOIN departments d USING (dept_code) WHERE s.user_id=%s",
        (g.user.uid,))


@app.route("/NCLU/STU/StudentInfo.aspx")
@require("STU")
def stu_info():
    return render_template("stu_info.html", s=my_student())


@app.route("/NCLU/STU/Timetable.aspx")
@require("STU")
def stu_timetable():
    s = my_student()
    sems = db.query(
        "SELECT DISTINCT m.sem_code, m.name FROM enrollments e JOIN courses c USING (course_id)"
        " JOIN semesters m ON m.sem_code=c.sem_code WHERE e.student_no=%s AND e.status='選上' ORDER BY m.sem_code DESC",
        (s["student_no"],))
    sem_code = request.args.get("sem") or current_semester()["sem_code"]
    courses = db.query(
        "SELECT c.*, t.name AS teacher_name FROM enrollments e JOIN courses c USING (course_id)"
        " LEFT JOIN teachers t ON t.user_id=c.teacher_id"
        " WHERE e.student_no=%s AND c.sem_code=%s AND e.status='選上' ORDER BY c.course_code",
        (s["student_no"], sem_code))
    grid = {}
    for c in courses:
        for day, period in parse_schedule(c["schedule"]):
            grid.setdefault((day, period), []).append(c)
    total = sum(c["credits"] for c in courses)
    return render_template("stu_timetable.html", s=s, sems=sems, sem_code=sem_code, courses=courses,
                           grid=grid, total=total, periods=PERIODS)


@app.route("/NCLU/STU/Grades.aspx")
@require("STU")
def stu_grades():
    s = my_student()
    pass_score = Decimal(param("acade.grade.pass_score", "60"))
    rows = db.query(
        "SELECT c.sem_code, m.name AS sem_name, c.course_code, c.name, c.credits, c.req_type, e.score, e.submitted"
        " FROM enrollments e JOIN courses c USING (course_id) JOIN semesters m ON m.sem_code=c.sem_code"
        " WHERE e.student_no=%s AND e.status='選上' ORDER BY c.sem_code, c.course_code",
        (s["student_no"],))
    terms, total_cr, total_w, total_earned = [], 0, Decimal(0), 0
    for r in rows:
        if not terms or terms[-1]["sem_code"] != r["sem_code"]:
            terms.append({"sem_code": r["sem_code"], "name": r["sem_name"], "rows": []})
        final = r["score"] is not None and r["submitted"]
        r["final"] = final
        r["passed"] = final and r["score"] >= pass_score
        terms[-1]["rows"].append(r)
    for t in terms:
        graded = [r for r in t["rows"] if r["final"]]
        cr = sum(r["credits"] for r in graded)
        w = sum(r["score"] * r["credits"] for r in graded)
        earned = sum(r["credits"] for r in graded if r["passed"])
        t.update(credits=sum(r["credits"] for r in t["rows"]), earned=earned,
                 avg=round(w / cr, 2) if cr else None, graded=bool(graded))
        total_cr += cr
        total_w += w
        total_earned += earned
    overall = round(total_w / total_cr, 2) if total_cr else None
    return render_template("stu_grades.html", s=s, terms=terms, overall=overall, total_earned=total_earned,
                           pass_score=pass_score)


def enroll_semester() -> dict | None:
    return db.one(
        "SELECT * FROM semesters WHERE enroll_start IS NOT NULL AND now() BETWEEN enroll_start AND enroll_end"
        " ORDER BY sem_code LIMIT 1")


def _selected(student_no: str, sem_code: str) -> list[dict]:
    return db.query(
        "SELECT e.enroll_id, c.*, t.name AS teacher_name FROM enrollments e JOIN courses c USING (course_id)"
        " LEFT JOIN teachers t ON t.user_id=c.teacher_id"
        " WHERE e.student_no=%s AND c.sem_code=%s AND e.status='選上' ORDER BY c.course_code",
        (student_no, sem_code))


def add_course(s: dict, sem: dict, course_id: int) -> tuple[bool, str]:
    max_credits = int(param("acade.enroll.max_credits", "25"))
    with db.tx() as cur:
        cur.execute("SELECT * FROM courses WHERE course_id=%s AND sem_code=%s FOR UPDATE", (course_id, sem["sem_code"]))
        c = cur.fetchone()
        if not c:
            return False, "查無此課程"
        cur.execute(
            "SELECT e.enroll_id, e.status, c.course_code, c.name, c.schedule, c.credits FROM enrollments e"
            " JOIN courses c USING (course_id) WHERE e.student_no=%s AND c.sem_code=%s",
            (s["student_no"], sem["sem_code"]))
        mine = cur.fetchall()
        active = [m for m in mine if m["status"] == "選上"]
        if any(m["course_code"] == c["course_code"] for m in active):
            return False, f"{c['course_code']} {c['name']} 已在選課清單中"
        cur.execute("SELECT count(*) AS n FROM enrollments WHERE course_id=%s AND status='選上'", (course_id,))
        if cur.fetchone()["n"] >= c["capacity"]:
            return False, f"{c['course_code']} {c['name']} 人數已額滿"
        slots = parse_schedule(c["schedule"])
        for m in active:
            if slots & parse_schedule(m["schedule"]):
                return False, f"與 {m['course_code']} {m['name']} 衝堂"
        credits = sum(m["credits"] for m in active)
        if credits + c["credits"] > max_credits:
            return False, f"超過學分上限 {max_credits} 學分"
        previous = next((m for m in mine if m["course_code"] == c["course_code"]), None)
        if previous:
            cur.execute("UPDATE enrollments SET status='選上', selected_at=now() WHERE enroll_id=%s", (previous["enroll_id"],))
        else:
            cur.execute("INSERT INTO enrollments (course_id, student_no) VALUES (%s,%s)", (course_id, s["student_no"]))
    return True, f"{c['course_code']} {c['name']} 加選成功"


def drop_course(s: dict, sem: dict, enroll_id: int) -> tuple[bool, str]:
    row = db.one(
        "UPDATE enrollments e SET status='退選' FROM courses c WHERE e.course_id=c.course_id AND e.enroll_id=%s"
        " AND e.student_no=%s AND c.sem_code=%s AND e.status='選上' RETURNING c.course_code, c.name",
        (enroll_id, s["student_no"], sem["sem_code"]))
    if not row:
        return False, "查無此選課紀錄"
    return True, f"{row['course_code']} {row['name']} 退選成功"


@app.route("/NCLU/STU/Enroll.aspx", methods=["GET", "POST"])
@require("STU")
def stu_enroll():
    s = my_student()
    sem = enroll_semester()
    if not sem:
        return render_template("stu_enroll.html", s=s, sem=None)
    message, ok = None, True
    if request.method == "POST":
        action = request.form.get("action")
        target = request.form.get("id", type=int)
        if action == "add" and target:
            ok, message = add_course(s, sem, target)
        elif action == "drop" and target:
            ok, message = drop_course(s, sem, target)
    dept = request.values.get("dept", s["dept_code"])
    keyword = (request.values.get("q") or "").strip()[:50]
    depts = db.query("SELECT dept_code, name FROM departments ORDER BY dept_code")
    results = db.query(
        "SELECT c.*, t.name AS teacher_name,"
        " (SELECT count(*) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS enrolled,"
        " EXISTS (SELECT 1 FROM enrollments e WHERE e.course_id=c.course_id AND e.student_no=%(sno)s AND e.status='選上') AS mine"
        " FROM courses c LEFT JOIN teachers t ON t.user_id=c.teacher_id"
        " WHERE c.sem_code=%(sem)s AND (%(dept)s = '' OR c.dept_code=%(dept)s)"
        " AND (%(q)s = '' OR c.name ILIKE %(like)s OR c.course_code ILIKE %(like)s OR t.name ILIKE %(like)s)"
        " ORDER BY c.course_code LIMIT 200",
        {"sno": s["student_no"], "sem": sem["sem_code"], "dept": dept, "q": keyword, "like": f"%{keyword}%"})
    selected = _selected(s["student_no"], sem["sem_code"])
    total = sum(c["credits"] for c in selected)
    return render_template(
        "stu_enroll.html", s=s, sem=sem, depts=depts, dept=dept, q=keyword, results=results, selected=selected,
        total=total, message=message, ok=ok,
        max_credits=int(param("acade.enroll.max_credits", "25")), min_credits=int(param("acade.enroll.min_credits", "9")))
