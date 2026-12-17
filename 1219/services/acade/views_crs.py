"""課務組：開課管理、選課與成績登錄期間設定。"""

from datetime import datetime

import psycopg
from flask import abort, redirect, render_template, request

from labcommon import db
from labcommon.config import TZ

from core import app, current_semester, require, schedule_valid, semesters

REQ_TYPES = ["必修", "選修", "通識"]


@app.route("/NCLU/CRS/Courses.aspx")
@require("CRS")
def crs_courses():
    sem_code = request.args.get("sem") or current_semester()["sem_code"]
    dept = request.args.get("dept", "")
    rows = db.query(
        "SELECT c.*, d.name AS dept_name, t.name AS teacher_name,"
        " (SELECT count(*) FROM enrollments e WHERE e.course_id=c.course_id AND e.status='選上') AS enrolled"
        " FROM courses c JOIN departments d USING (dept_code) LEFT JOIN teachers t ON t.user_id=c.teacher_id"
        " WHERE c.sem_code=%s AND (%s = '' OR c.dept_code=%s) ORDER BY c.dept_code, c.course_code",
        (sem_code, dept, dept))
    depts = db.query("SELECT dept_code, name FROM departments ORDER BY dept_code")
    return render_template("crs_courses.html", rows=rows, sems=semesters(), sem_code=sem_code, depts=depts, dept=dept)


def _form_course(form) -> tuple[dict, list[str]]:
    errors = []
    c = {k: (form.get(k) or "").strip() for k in
         ("course_code", "name", "name_en", "dept_code", "credits", "req_type", "teacher_id", "capacity", "schedule", "room", "description")}
    if not c["course_code"] or len(c["course_code"]) > 12:
        errors.append("課號格式錯誤")
    if not c["name"] or len(c["name"]) > 60:
        errors.append("請輸入課程名稱")
    if not db.one("SELECT 1 FROM departments WHERE dept_code=%s", (c["dept_code"],)):
        errors.append("開課系所錯誤")
    if c["req_type"] not in REQ_TYPES:
        errors.append("必選修別錯誤")
    if not c["credits"].isdigit() or not 0 <= int(c["credits"]) <= 6:
        errors.append("學分數須為 0–6")
    if not c["capacity"].isdigit() or not 1 <= int(c["capacity"]) <= 300:
        errors.append("人數上限須為 1–300")
    if not schedule_valid(c["schedule"]):
        errors.append("上課時間格式錯誤（例：二2,3,4）")
    if c["teacher_id"] and not db.one("SELECT 1 FROM teachers WHERE user_id=%s", (c["teacher_id"],)):
        errors.append("授課教師錯誤")
    c["teacher_id"] = c["teacher_id"] or None
    c["name_en"] = c["name_en"] or None
    return c, errors


@app.route("/NCLU/CRS/CourseEdit.aspx", methods=["GET", "POST"])
@require("CRS")
def crs_edit():
    course_id = request.values.get("id", type=int)
    if course_id:
        course = db.one("SELECT * FROM courses WHERE course_id=%s", (course_id,))
        if not course:
            abort(404)
        sem_code = course["sem_code"]
    else:
        sem_code = request.values.get("sem") or current_semester()["sem_code"]
        if not db.one("SELECT 1 FROM semesters WHERE sem_code=%s", (sem_code,)):
            abort(404)
        course = {"sem_code": sem_code, "credits": 3, "capacity": 50, "req_type": "選修"}
    errors = []
    if request.method == "POST":
        data, errors = _form_course(request.form)
        if not errors:
            data["sem_code"] = sem_code
            try:
                if course_id:
                    db.execute(
                        "UPDATE courses SET course_code=%(course_code)s, name=%(name)s, name_en=%(name_en)s, dept_code=%(dept_code)s,"
                        " credits=%(credits)s, req_type=%(req_type)s, teacher_id=%(teacher_id)s, capacity=%(capacity)s,"
                        " schedule=%(schedule)s, room=%(room)s, description=%(description)s WHERE course_id=%(course_id)s",
                        {**data, "course_id": course_id})
                else:
                    row = db.one(
                        "INSERT INTO courses (sem_code, course_code, name, name_en, dept_code, credits, req_type, teacher_id,"
                        " capacity, schedule, room, description) VALUES (%(sem_code)s,%(course_code)s,%(name)s,%(name_en)s,"
                        " %(dept_code)s,%(credits)s,%(req_type)s,%(teacher_id)s,%(capacity)s,%(schedule)s,%(room)s,%(description)s)"
                        " RETURNING course_id", data)
                    course_id = row["course_id"]
                return redirect(f"/NCLU/CRS/Courses.aspx?sem={sem_code}&dept={data['dept_code']}")
            except psycopg.errors.UniqueViolation:
                errors.append("同一學期已有相同課號")
        course = {**course, **request.form.to_dict()}
    depts = db.query("SELECT dept_code, name FROM departments ORDER BY dept_code")
    teachers = db.query("SELECT t.user_id, t.name, d.name AS dept_name FROM teachers t LEFT JOIN departments d USING (dept_code) ORDER BY t.dept_code, t.name")
    return render_template("crs_edit.html", course=course, course_id=course_id, depts=depts, teachers=teachers,
                           req_types=REQ_TYPES, errors=errors)


def _parse_dt(raw: str):
    raw = (raw or "").strip()
    if not raw:
        return None
    return datetime.fromisoformat(raw).replace(tzinfo=TZ)


@app.route("/NCLU/CRS/Periods.aspx", methods=["GET", "POST"])
@require("CRS")
def crs_periods():
    message, ok = None, True
    if request.method == "POST":
        sem_code = request.form.get("sem_code", "")
        try:
            values = [_parse_dt(request.form.get(k)) for k in ("enroll_start", "enroll_end", "grade_start", "grade_end")]
        except ValueError:
            values = None
        if values is None:
            ok, message = False, "日期格式錯誤"
        elif (values[0] is None) != (values[1] is None) or (values[2] is None) != (values[3] is None):
            ok, message = False, "開始與結束時間須同時設定"
        elif (values[0] and values[0] >= values[1]) or (values[2] and values[2] >= values[3]):
            ok, message = False, "結束時間須晚於開始時間"
        else:
            n = db.execute(
                "UPDATE semesters SET enroll_start=%s, enroll_end=%s, grade_start=%s, grade_end=%s WHERE sem_code=%s",
                (*values, sem_code))
            ok, message = (True, "期間已更新") if n else (False, "查無此學期")
    return render_template("crs_periods.html", sems=semesters(), message=message, ok=ok)
