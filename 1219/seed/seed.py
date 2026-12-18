"""初始化 Lab：產生密鑰、建立資料庫與角色、灌入國立青嵐大學的模擬資料。

可重複執行：資料只在資料庫為空時產生；每次執行都會同步密碼、介接密鑰與旗標。
"""

import os
import random
import secrets
import string
import sys
import uuid
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from psycopg import sql
from faker import Faker
from pypinyin import Style, lazy_pinyin
from werkzeug.security import generate_password_hash

import data

TZ = ZoneInfo("Asia/Taipei")
NOW = datetime.now(TZ)
HERE = Path(__file__).parent
SECRETS_DIR = Path(os.environ.get("LAB_SECRETS_DIR", "/run/lab-secrets"))
CAMPUS_CIDR = os.environ.get("CAMPUS_CIDR", "172.30.80.0/24")
GA_CIDR = os.environ.get("GA_CIDR", "172.30.82.0/24")
SPACE_SECRETS_DIR = Path(os.environ.get("SPACE_SECRETS_DIR", "/run/space-secrets"))
DOMAIN = os.environ.get("LAB_DOMAIN", "nclu.yuan-tw.net").strip().lower()
LAB_FLAGS = os.environ.get("LAB_FLAGS", "true").lower() == "true"
HASH_METHOD = "scrypt:16384:8:1"

# 旗標與發給學員的密碼：.env 有設定就用，否則第一次 seed 時隨機產生並保存在密鑰 volume
FLAG_NAMES = ["FLAG_STAFF_ANN", "FLAG_REG", "FLAG_SYS", "FLAG_RCE"]
FIXED_ACCOUNT_ENV = {
    "b11305018": "LAB_STUDENT_PASSWORD",
    "b11305027": "LAB_STUDENT2_PASSWORD",
    "hsiehml": "LAB_SECOPS_PASSWORD",
}

# 真實事件中的帳號，絕不產生
RESERVED = {"chiangfc"}

SEMESTERS = ["1131", "1132", "1141", "1142", "1151", "1152"]
CURRENT_SEM = "1151"
NEXT_SEM = "1152"

GE_DEPT = ("GE", "D-GE", None, "通識教育中心", "Center for General Education", None, "5011")


# ---------------------------------------------------------------- secrets

def _alnum(n: int) -> str:
    return "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(n))


def lab_values() -> tuple[dict[str, str], dict[str, str]]:
    """回傳（旗標, 固定帳號密碼），並寫一份 credentials.txt 給講師查看。"""
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)

    def pick(name: str, make) -> str:
        env = (os.environ.get(name) or "").strip()
        path = SECRETS_DIR / name.lower()
        if env:
            path.write_text(env)
        elif not path.exists():
            path.write_text(make())
        return path.read_text().strip()

    flags = {n: pick(n, lambda: f"NCLU{{{_alnum(24)}}}") for n in FLAG_NAMES}
    passwords = {u: pick(env, lambda: f"Lab@{_alnum(10)}") for u, env in FIXED_ACCOUNT_ENV.items()}
    lines = ["# 國立青嵐大學 Lab：講師專用", ""]
    lines += [f"{u:<10} {pw}" for u, pw in passwords.items()]
    lines += [""] + [f"{n:<15} {v}" for n, v in flags.items()]
    path = SECRETS_DIR / "credentials.txt"
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)
    for n in FLAG_NAMES:
        (SECRETS_DIR / n.lower()).chmod(0o600)
    for env in FIXED_ACCOUNT_ENV.values():
        (SECRETS_DIR / env.lower()).chmod(0o600)
    return flags, passwords


def ensure_secrets() -> dict[str, str]:
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    gen = {
        "db_pass_sso": lambda: secrets.token_urlsafe(24),
        "db_pass_www": lambda: secrets.token_urlsafe(24),
        "db_pass_acade": lambda: secrets.token_urlsafe(24),
        "machine_key_sso": lambda: secrets.token_hex(32),
        "machine_key_acade": lambda: secrets.token_hex(32),
        "flask_secret_sso": lambda: secrets.token_urlsafe(32),
        "flask_secret_acade": lambda: secrets.token_urlsafe(32),
        "flask_secret_www": lambda: secrets.token_urlsafe(32),
        "ws_secret_acade": lambda: secrets.token_urlsafe(24),
        "ws_secret_portal": lambda: secrets.token_urlsafe(24),
        "ws_secret_space": lambda: secrets.token_urlsafe(24),
    }
    out = {}
    for name, make in gen.items():
        path = SECRETS_DIR / name
        if not path.exists():
            path.write_text(make())
            path.chmod(0o644)
        out[name] = path.read_text().strip()
    host = os.environ.get("PGHOST", "db")
    for app, dbname, role in [("sso", "idm", "sso_app"), ("www", "idm", "www_ro"), ("acade", "acade", "acade_app")]:
        (SECRETS_DIR / f"dsn_{app}").write_text(
            f"postgresql://{role}:{out['db_pass_' + app]}@{host}:5432/{dbname}"
        )
    return out


def doc_text(template: str) -> str:
    return template.replace("{domain}", DOMAIN)


# ---------------------------------------------------------------- romanization

SURNAME_WG = {
    "陳": "chen", "林": "lin", "黃": "huang", "張": "chang", "李": "li", "王": "wang", "吳": "wu", "劉": "liu",
    "蔡": "tsai", "楊": "yang", "許": "hsu", "鄭": "cheng", "謝": "hsieh", "洪": "hung", "郭": "kuo", "邱": "chiu",
    "曾": "tseng", "廖": "liao", "賴": "lai", "徐": "hsu", "周": "chou", "葉": "yeh", "蘇": "su", "莊": "chuang",
    "呂": "lu", "江": "chiang", "何": "ho", "蕭": "hsiao", "羅": "lo", "高": "kao", "潘": "pan", "簡": "chien",
    "朱": "chu", "鍾": "chung", "鐘": "chung", "彭": "peng", "游": "yu", "詹": "chan", "胡": "hu", "施": "shih",
    "沈": "shen", "余": "yu", "盧": "lu", "梁": "liang", "趙": "chao", "顏": "yen", "柯": "ko", "翁": "weng",
    "魏": "wei", "孫": "sun", "戴": "tai", "范": "fan", "方": "fang", "宋": "sung", "鄧": "teng", "杜": "tu",
    "傅": "fu", "侯": "hou", "曹": "tsao", "薛": "hsueh", "丁": "ting", "卓": "cho", "馬": "ma", "阮": "juan",
    "董": "tung", "唐": "tang", "溫": "wen", "温": "wen", "藍": "lan", "蔣": "chiang", "石": "shih", "古": "ku",
    "紀": "chi", "姚": "yao", "連": "lien", "馮": "feng", "歐": "ou", "程": "cheng", "湯": "tang", "田": "tien",
    "康": "kang", "姜": "chiang", "白": "pai", "汪": "wang", "鄒": "tsou", "尤": "yu", "巫": "wu", "黎": "li",
    "涂": "tu", "凃": "tu", "龔": "kung", "嚴": "yen", "韓": "han", "袁": "yuan", "金": "chin", "童": "tung",
    "陸": "lu", "夏": "hsia", "柳": "liu", "邵": "shao", "歐陽": "ouyang", "司馬": "ssuma", "張簡": "changchien",
}

_WG_WHOLE = {"zhi": "chih", "chi": "chih", "shi": "shih", "ri": "jih", "zi": "tzu", "ci": "tzu", "si": "ssu",
             "he": "ho", "ke": "ko", "ge": "ko", "le": "le", "e": "o", "er": "erh"}
_WG_INITIALS = [("zh", "ch"), ("ch", "ch"), ("sh", "sh"), ("x", "hs"), ("q", "ch"), ("j", "ch"),
                ("z", "ts"), ("c", "ts"), ("r", "j"), ("b", "p"), ("d", "t"), ("g", "k")]


def wg_syllable(py: str) -> str:
    py = py.lower().replace("ü", "u").replace("v", "u")
    if py in _WG_WHOLE:
        return _WG_WHOLE[py]
    for p, w in _WG_INITIALS:
        if py.startswith(p):
            py = w + py[len(p):]
            break
    py = py.replace("iong", "iung").replace("ong", "ung")
    if py.endswith("ian") or py == "yan":
        py = py[:-2] + "en"
    if py.endswith("ie"):
        py += "h"
    return py


def romanize(surname: str, given: str) -> tuple[str, str]:
    """回傳（帳號前綴, 英文姓名）。江富誠 → ('chiangfc', 'Fu-Cheng Chiang')"""
    sur = SURNAME_WG.get(surname) or "".join(wg_syllable(s) for s in lazy_pinyin(surname, style=Style.NORMAL))
    given_syl = [wg_syllable(s) for s in lazy_pinyin(given, style=Style.NORMAL)]
    account = sur + "".join(s[0] for s in given_syl)
    given_en = "-".join(s.capitalize() if i == 0 else s for i, s in enumerate(given_syl))
    return account, f"{given_en} {sur.capitalize()}"


# ---------------------------------------------------------------- generation

def slots(schedule: str) -> set[tuple[str, int]]:
    """'二2,3,4' → {('二',2),('二',3),('二',4)}"""
    return {(schedule[0], int(p)) for p in schedule[1:].split(",")}


class World:
    def __init__(self):
        self.rng = random.Random(20261217)
        self.fake = Faker("zh_TW")
        self.fake.seed_instance(20261217)
        self.used_accounts = set(RESERVED) | {s[2] for s in data.STAFF}
        self.accounts = []      # idm.accounts rows（不含密碼）
        self.teachers = []      # acade.teachers rows
        self.students = []      # acade.students rows
        self.courses = []       # dicts
        self.enrollments = []   # tuples
        self.corrections = []

    def unique_account(self, base: str) -> str:
        acc, n = base, 2
        while acc in self.used_accounts:
            acc, n = f"{base}{n}", n + 1
        self.used_accounts.add(acc)
        return acc

    def person_name(self, gender: str) -> tuple[str, str]:
        surname = self.fake.last_name()
        given = self.fake.first_name_male() if gender == "男" else self.fake.first_name_female()
        return surname, given

    def phone(self) -> str:
        return f"09{self.rng.randint(10, 99)}-{self.rng.randint(100, 999)}-{self.rng.randint(100, 999)}"

    def build(self):
        self._staff()
        depts = data.DEPARTMENTS + [GE_DEPT]
        for d in depts:
            self._dept_people(d)
        for d in data.DEPARTMENTS:
            self._students(d)
        self._courses(depts)
        self._enrollments()
        self._corrections()

    def _staff(self):
        for acct_type, unit, uid, name, name_en, title, ext, duties, _roles in data.STAFF:
            self.accounts.append(dict(
                user_id=uid, display_name=name, name_en=name_en, account_type=acct_type, unit_code=unit,
                title=title, email=f"{uid}@{DOMAIN}", ext=ext, duties=duties, public_listed=True,
                is_sso_admin=uid in ("hsiehml", "chenyh"),
            ))

    def _dept_people(self, d):
        dept_code, unit_code, _college, dname, _en, _scode, office_ext = d
        titles = ["教授", "教授", "副教授", "副教授", "助理教授", "助理教授", "講師"]
        n = 3 if dept_code == "GE" else 7
        areas = {
            "CSIE": ["資訊安全", "網路系統", "人工智慧", "軟體工程", "資料庫", "計算機結構", "雲端運算", "數位鑑識"],
        }.get(dept_code, ["基礎研究", "應用研究", "跨領域整合", "產學合作"])
        for i in range(n):
            gender = self.rng.choice(["男", "女"])
            surname, given = self.person_name(gender)
            base, name_en = romanize(surname, given)
            uid = self.unique_account(base)
            title = titles[i] if i < len(titles) else "助理教授"
            if i == 0 and dept_code != "GE":
                title = "教授兼系主任"
            ext = f"{office_ext[:2]}{20 + i:02d}"
            research = "、".join(self.rng.sample(areas, k=min(2, len(areas))))
            self.accounts.append(dict(
                user_id=uid, display_name=surname + given, name_en=name_en, account_type="faculty",
                unit_code=unit_code, title=title, email=f"{uid}@{DOMAIN}", ext=ext,
                duties=f"研究領域：{research}", public_listed=True, is_sso_admin=False,
            ))
            self.teachers.append(dict(
                user_id=uid, name=surname + given, dept_code=dept_code, title=title.replace("兼系主任", ""),
                office=f"{dname[:2]}館 {self.rng.randint(2, 6)}{self.rng.randint(1, 20):02d}", ext=ext,
                email=f"{uid}@{DOMAIN}",
            ))
        if dept_code != "GE":
            surname, given = self.person_name("女")
            base, name_en = romanize(surname, given)
            uid = self.unique_account(base)
            self.accounts.append(dict(
                user_id=uid, display_name=surname + given, name_en=name_en, account_type="staff",
                unit_code=unit_code, title="系辦助教", email=f"{uid}@{DOMAIN}", ext=office_ext,
                duties="系務行政、課程與學生事務", public_listed=True, is_sso_admin=False,
            ))

    def _students(self, d):
        dept_code, unit_code, _c, dname, _en, scode, _ext = d
        per_class = 30 if dept_code == "CSIE" else 20
        for enroll_year in (112, 113, 114, 115):
            level = 116 - enroll_year
            for seq in range(1, per_class + 1):
                gender = self.rng.choice(["男", "女"])
                surname, given = self.person_name(gender)
                _, name_en = romanize(surname, given)
                sno = f"B{enroll_year}{scode}{seq:03d}"
                uid = sno.lower()
                birth_year = enroll_year + 1911 - 18
                birthday = date(birth_year, 1, 1) + timedelta(days=self.rng.randint(0, 364))
                letter = self.rng.choice("ABCDEFGHJKLMNPQRSTUVXYWZIO")
                id_masked = f"{letter}{1 if gender == '男' else 2}{'*' * 6}{self.rng.randint(10, 99)}"
                self.students.append(dict(
                    student_no=sno, user_id=uid, name=surname + given, name_en=name_en, gender=gender,
                    dept_code=dept_code, grade_level=level, class_name=f"{dname[:2]}{'一二三四'[level - 1]}",
                    status="在學", enroll_year=enroll_year, birthday=birthday, id_masked=id_masked,
                    phone=self.phone(), email=f"{uid}@{DOMAIN}",
                    address=self.fake.address().replace("\n", ""),
                    guardian_name=surname + self.fake.first_name(), guardian_phone=self.phone(),
                    ability=self.rng.gauss(74, 11),
                ))
                self.accounts.append(dict(
                    user_id=uid, display_name=surname + given, name_en=name_en, account_type="student",
                    unit_code=unit_code, title=f"{dname} {level} 年級", email=f"{uid}@{DOMAIN}", ext=None,
                    duties=None, public_listed=False, is_sso_admin=False,
                ))

    def _catalog(self, dept_code):
        if dept_code == "CSIE":
            return data.CSIE_CATALOG
        if dept_code == "GE":
            return []
        prefix = dept_code[:2]
        out = []
        for i, topic in enumerate(data.GENERIC_TOPICS[dept_code]):
            year, sem = i // 3 + 1, (i % 2) + 1
            req = "必修" if i % 3 != 2 else "選修"
            out.append((f"{prefix}{year}{i:02d}{sem}", topic, None, 3, req, year, sem))
        return out

    def _courses(self, depts):
        teachers_by_dept = {}
        for t in self.teachers:
            teachers_by_dept.setdefault(t["dept_code"], []).append(t["user_id"])
        cid = 0
        for sem in SEMESTERS:
            parity = int(sem[-1])
            for d in depts:
                dept_code = d[0]
                tlist = teachers_by_dept[dept_code]
                slot = 0
                offerings = [c for c in self._catalog(dept_code) if c[6] == parity]
                if dept_code == "GE":
                    offerings = [(c[0], c[1], c[2], c[3], c[4], 0, parity) for c in data.GENERAL_ED]
                for idx, (code, name, name_en, credits, req, year, _p) in enumerate(offerings):
                    cid += 1
                    day = data.WEEKDAYS[(slot + year) % 5]
                    start = [2, 6][slot % 2]
                    periods = ",".join(str(start + k) for k in range(credits))
                    slot += 1
                    cap = 60 if dept_code == "GE" else self.rng.choice([45, 50, 55, 60])
                    self.courses.append(dict(
                        course_id=cid, sem_code=sem, course_code=code, name=name, name_en=name_en,
                        dept_code=dept_code, credits=credits, req_type=req, teacher_id=tlist[(idx + int(sem)) % len(tlist)],
                        capacity=cap, schedule=f"{day}{periods}", room=self.rng.choice(data.ROOMS),
                        description=f"{name}課程，介紹核心概念並搭配實作練習。", year=year,
                        syllabus_file=f"{sem}-{code}.pdf" if self.rng.random() < 0.6 else None,
                    ))

    def _enrollments(self):
        by_key = {}
        for c in self.courses:
            by_key.setdefault((c["sem_code"], c["dept_code"], c["year"]), []).append(c)
        ge = {}
        for c in self.courses:
            if c["dept_code"] == "GE":
                ge.setdefault(c["sem_code"], []).append(c)
        eid = 0
        for s in self.students:
            for sem in SEMESTERS:
                level = int(sem[:3]) - s["enroll_year"] + 1
                if not 1 <= level <= 4:
                    continue
                pool = by_key.get((sem, s["dept_code"], level), [])
                picks = [c for c in pool if c["req_type"] == "必修"]
                if sem != NEXT_SEM:  # 下學期只有系統預選的必修
                    busy = set().union(*(slots(c["schedule"]) for c in picks))
                    electives = [c for c in pool if c["req_type"] != "必修"]
                    want = self.rng.choice([1, 2, 2, 3])
                    for c in self.rng.sample(electives, k=len(electives)) + self.rng.sample(ge[sem], k=len(ge[sem])):
                        if c["dept_code"] == "GE" and any(p["dept_code"] == "GE" for p in picks):
                            continue
                        if c["dept_code"] != "GE" and want == 0:
                            continue
                        if busy & slots(c["schedule"]):
                            continue
                        picks.append(c)
                        busy |= slots(c["schedule"])
                        if c["dept_code"] != "GE":
                            want -= 1
                for c in picks:
                    eid += 1
                    mid = final = score = None
                    submitted = False
                    if sem in (CURRENT_SEM, NEXT_SEM):
                        if sem == CURRENT_SEM:
                            mid = self._score(s["ability"])
                    else:
                        mid, final = self._score(s["ability"]), self._score(s["ability"])
                        score = round(mid * 0.4 + final * 0.6, 0)
                        submitted = True
                    year, half = int(sem[:3]) + 1911, int(sem[-1])
                    selected = datetime(year if half == 1 else year + 1, 8 if half == 1 else 1, 20, 10, tzinfo=TZ)
                    if sem == NEXT_SEM:
                        selected = NOW - timedelta(days=3)
                    self.enrollments.append((eid, c["course_id"], s["student_no"], "選上", selected,
                                             mid, final, score, submitted))

    def _score(self, ability: float) -> float:
        return float(max(15, min(99, round(self.rng.gauss(ability, 9)))))

    def _corrections(self):
        reasons = ["教師成績登錄錯誤", "期末報告成績漏計", "補考成績登錄", "成績計算比例誤植", "學生申請成績複查"]
        past = [e for e in self.enrollments if e[7] is not None and e[7] < 85]
        picks = self.rng.sample(past, 9)
        operators = ["linyt", "linyt", "wangsf", "linyt", "linyt", "wangsf", "linyt", "linyt", "wangsf"]
        for i, e in enumerate(picks):
            old = e[7]
            new = float(min(99, old + self.rng.choice([3, 5, 8, 10, 12])))
            note = "已檢附成績更正申請表" if i % 2 == 0 else ""
            if i == 6:
                note = "flag-placeholder"
            created = NOW - timedelta(days=200 - i * 20, hours=self.rng.randint(0, 6))
            self.corrections.append((e[0], old, new, reasons[i % len(reasons)], operators[i], created, note))


# ---------------------------------------------------------------- database

def admin_conn(dbname="postgres"):
    return psycopg.connect(dbname=dbname, autocommit=True)


def ensure_roles_and_dbs(sec):
    with admin_conn() as conn:
        for role, pw in [("sso_app", sec["db_pass_sso"]), ("www_ro", sec["db_pass_www"]), ("acade_app", sec["db_pass_acade"])]:
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
            verb = "ALTER" if exists else "CREATE"
            conn.execute(sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(
                sql.SQL(verb), sql.Identifier(role), sql.Literal(pw)))
        for dbname in ("idm", "acade"):
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (dbname,)).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
                conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(dbname)))
        conn.execute("GRANT CONNECT ON DATABASE idm TO sso_app, www_ro")
        conn.execute("GRANT CONNECT ON DATABASE acade TO acade_app")


def is_seeded(dbname) -> bool:
    with admin_conn(dbname) as conn:
        return conn.execute("SELECT to_regclass('public.seed_meta') IS NOT NULL AS x").fetchone()[0]


def _hash(pw: str) -> str:
    return generate_password_hash(pw, method=HASH_METHOD)


def hash_all(passwords: list[str]) -> list[str]:
    with ProcessPoolExecutor() as ex:
        return list(ex.map(_hash, passwords, chunksize=32))


def seed_idm(w: World):
    print(f"[seed] idm: {len(w.accounts)} accounts")
    pw = [secrets.token_urlsafe(18) for _ in w.accounts]
    hashes = hash_all(pw)
    with admin_conn("idm") as conn:
        conn.execute((HERE / "schema_idm.sql").read_text())
        with conn.transaction():
            for u in data.UNITS:
                conn.execute("INSERT INTO units VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", u)
            for i, d in enumerate(data.DEPARTMENTS + [GE_DEPT]):
                parent = d[2]
                conn.execute(
                    "INSERT INTO units VALUES (%s,%s,%s,%s,'academic',%s,%s,%s,%s)",
                    (d[1], parent, d[3], d[4], f"037-36{d[6]}", None, f"{d[3]}系辦公室。", 200 + i))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO accounts (user_id, display_name, name_en, account_type, unit_code, title, email, ext,"
                    " duties, public_listed, password_hash, is_sso_admin, password_changed_at)"
                    " VALUES (%(user_id)s,%(display_name)s,%(name_en)s,%(account_type)s,%(unit_code)s,%(title)s,"
                    " %(email)s,%(ext)s,%(duties)s,%(public_listed)s,%(password_hash)s,%(is_sso_admin)s, now())",
                    [{**a, "password_hash": h} for a, h in zip(w.accounts, hashes)])
            apps = [
                ("ACADE", "教務系統", "選課、成績、課表與學籍資料", "/Portal/Launch.aspx?sys=ACADE", "book", True, 1, "{student,faculty,staff}"),
                ("STUAFF", "學務系統", "請假、獎懲、社團與獎助學金", None, "users", False, 2, "{student,faculty,staff}"),
                ("LEAVE", "差勤系統", "教職員請假與加班", None, "clock", False, 3, "{faculty,staff}"),
                ("DOCS", "線上簽核公文", "公文製作與簽核", None, "file", False, 4, "{faculty,staff}"),
                ("PROP", "財產管理系統", "財產登錄、移轉與盤點", None, "box", False, 5, "{faculty,staff}"),
                ("PARK", "停車管理系統", "汽機車停車證申請", None, "car", False, 6, "{student,faculty,staff}"),
                ("MAIL", "校園電子郵件", f"webmail.{DOMAIN}", None, "mail", False, 7, "{student,faculty,staff}"),
            ]
            for a in apps:
                conn.execute("INSERT INTO portal_apps VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", a)
            for i, (unit, cat, title, body) in enumerate(data.NEWS):
                conn.execute(
                    "INSERT INTO news (unit_code, category, title, body, published_at, pinned) VALUES (%s,%s,%s,%s,%s,%s)",
                    (unit, cat, title, body, NOW - timedelta(days=i * 4 + 1, hours=i), i < 2))
            conn.execute(
                "INSERT INTO docs (unit_code, title, slug, body_md, updated_at) VALUES (%s,%s,%s,%s,%s)",
                ("CC-SYS", "校務單一入口（SSO）子系統介接說明 v2.3", "sso-integration", doc_text(data.SSO_INTEGRATION_DOC),
                 datetime(2024, 9, 2, 10, tzinfo=TZ)))
            conn.execute(
                "INSERT INTO docs (unit_code, title, slug, body_md, updated_at) VALUES (%s,%s,%s,%s,%s)",
                ("CC", "全校統一帳號說明", "account", doc_text(data.ACCOUNT_DOC), datetime(2025, 2, 10, 9, tzinfo=TZ)))
            for client_id, name, ops in [
                ("ACADE", "教務系統", "{GetUserIdByGUID,GetUserProfile,AuthenticateUser}"),
                ("PORTAL", "校務單一入口", "{GetGUIDValue,GetUserIdByGUID,GetUserProfile}"),
            ]:
                conn.execute(
                    "INSERT INTO ws_clients (client_id, secret_hash, name, allowed_ops, allowed_cidrs) VALUES (%s,'',%s,%s,%s)",
                    (client_id, name, ops, "{" + CAMPUS_CIDR + "}"))
            _history_idm(conn, w)
            conn.execute("CREATE TABLE seed_meta (seeded_at timestamptz NOT NULL DEFAULT now())")
            conn.execute("INSERT INTO seed_meta DEFAULT VALUES")
        conn.execute("GRANT USAGE ON SCHEMA public TO sso_app, www_ro")
        conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO sso_app")
        conn.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sso_app")
        conn.execute("GRANT SELECT ON units, news, docs, directory_v TO www_ro")


def _history_idm(conn, w: World):
    """近兩週的正常 GUID 簽發與登入紀錄，讓藍隊有「正常基線」可以比對。"""
    rng = random.Random(7)
    students = [a["user_id"] for a in w.accounts if a["account_type"] == "student"]
    staff = [a["user_id"] for a in w.accounts if a["account_type"] in ("faculty", "staff")]
    uas = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.1 Safari/605.1.15",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 19_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    ]
    rows_login, rows_guid = [], []
    for day in range(14, 0, -1):
        for _ in range(rng.randint(25, 45)):
            uid = rng.choice(students if rng.random() < 0.8 else staff)
            ts = NOW - timedelta(days=day, hours=rng.randint(0, 14), minutes=rng.randint(0, 59))
            ip = f"10.{rng.choice([20, 21, 40])}.{rng.randint(1, 250)}.{rng.randint(2, 250)}"
            ua = rng.choice(uas)
            ok = rng.random() > 0.06
            rows_login.append((ts, uid, ip, ua, ok, None if ok else "密碼錯誤"))
            if ok and rng.random() < 0.7:
                g = uuid.UUID(int=rng.getrandbits(128), version=4)
                gts = ts + timedelta(seconds=rng.randint(5, 300))
                rows_guid.append((g, uid, "PORTAL", "ACADE", ip, ua, gts, gts + timedelta(seconds=120),
                                  gts + timedelta(seconds=rng.randint(1, 3)), "ACADE", ip))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO portal_login_log (ts, user_id, client_ip, user_agent, success, reason) VALUES (%s,%s,%s,%s,%s,%s)", rows_login)
        cur.executemany(
            "INSERT INTO sso_guid (guid, user_id, issuer, audience, client_ip, user_agent, created_at, expires_at, consumed_at, consumed_by, consumed_ip)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows_guid)
        audit = [(g[6] + timedelta(seconds=1), "172.30.80.21", "GetUserIdByGUID", "ACADE", "1.1",
                  f'{{"strGUID": "{g[0]}", "strAudience": "ACADE"}}', g[1], None, "NCLU-Acade/3.2") for g in rows_guid]
        cur.executemany(
            "INSERT INTO ws_audit (ts, client_ip, operation, client_id, soap_version, params, result, fault, user_agent) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            audit)


def seed_acade(w: World):
    print(f"[seed] acade: {len(w.students)} students, {len(w.courses)} courses, {len(w.enrollments)} enrollments")
    with admin_conn("acade") as conn:
        conn.execute((HERE / "schema_acade.sql").read_text())
        with conn.transaction():
            for d in data.DEPARTMENTS + [GE_DEPT]:
                college = next((u[2] for u in data.UNITS if u[0] == d[2]), "通識教育中心")
                conn.execute("INSERT INTO departments VALUES (%s,%s,%s,%s,%s)", (d[0], d[3], d[4], college, d[6]))
            for sem in SEMESTERS:
                y, h = sem[:3], sem[-1]
                name = f"{y}學年度第{h}學期"
                cur_flag = sem == CURRENT_SEM
                es = ee = gs = ge = None
                if sem == NEXT_SEM:
                    es, ee = NOW - timedelta(days=7), NOW + timedelta(days=30)
                if sem == CURRENT_SEM:
                    gs, ge = NOW - timedelta(days=20), NOW + timedelta(days=40)
                conn.execute("INSERT INTO semesters VALUES (%s,%s,%s,%s,%s,%s,%s)", (sem, name, cur_flag, es, ee, gs, ge))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO teachers VALUES (%(user_id)s,%(name)s,%(dept_code)s,%(title)s,%(office)s,%(ext)s,%(email)s)",
                    w.teachers)
                cur.executemany(
                    "INSERT INTO students VALUES (%(student_no)s,%(user_id)s,%(name)s,%(name_en)s,%(gender)s,%(dept_code)s,"
                    "%(grade_level)s,%(class_name)s,%(status)s,%(enroll_year)s,%(birthday)s,%(id_masked)s,%(phone)s,"
                    "%(email)s,%(address)s,%(guardian_name)s,%(guardian_phone)s)", w.students)
                cur.executemany(
                    "INSERT INTO courses VALUES (%(course_id)s,%(sem_code)s,%(course_code)s,%(name)s,%(name_en)s,%(dept_code)s,"
                    "%(credits)s,%(req_type)s,%(teacher_id)s,%(capacity)s,%(schedule)s,%(room)s,%(description)s,%(syllabus_file)s)",
                    w.courses)
                with cur.copy("COPY enrollments (enroll_id, course_id, student_no, status, selected_at, midterm, final, score, submitted) FROM STDIN") as cp:
                    for row in w.enrollments:
                        cp.write_row(row)
                cur.executemany(
                    "INSERT INTO grade_corrections (enroll_id, old_score, new_score, reason, operator, created_at, note) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    w.corrections)
                for c in w.corrections:
                    cur.execute("UPDATE enrollments SET score=%s, updated_at=%s, updated_by=%s WHERE enroll_id=%s",
                                (c[2], c[5], c[4], c[0]))
            conn.execute("SELECT setval('courses_course_id_seq', (SELECT max(course_id) FROM courses))")
            conn.execute("SELECT setval('enrollments_enroll_id_seq', (SELECT max(enroll_id) FROM enrollments))")
            for staff in data.STAFF:
                for r in staff[8]:
                    conn.execute("INSERT INTO user_roles (user_id, role, granted_by) VALUES (%s,%s,'chenyh')", (staff[2], r))
            anns = [
                ("115學年度第2學期初選開放", "初選期間請登入本系統完成選課，系統已預選各系必修課程。如有擋修、衝堂問題請洽系辦。", "ALL", "wups", True, 3),
                ("請確認本學期選課結果", "請同學至「課表查詢」確認本學期修課科目，如有錯誤請於期限內向課務組反映。", "STUDENT", "wups", False, 40),
                ("期末成績登錄期限提醒", "請授課教師於期末考後兩週內完成成績登錄並按下「送出」。送出後須經成績更正程序方可修改。", "TEACHER", "linyt", True, 5),
                ("教務系統帳號權限年度清查", "flag-placeholder", "STAFF", "chenyh", True, 12),
                ("寒假期間教務處服務時間", "寒假期間教務處各組服務時間為週一至週五 08:30–16:30。", "ALL", "suyh", False, 20),
                ("114學年度第2學期成績更正截止", "已逾成績更正申請期限，如有特殊情形請簽陳教務長核准。", "STAFF", "wangsf", False, 160),
            ]
            for title, body, aud, by, pinned, days in anns:
                conn.execute(
                    "INSERT INTO announcements (title, body, audience, posted_by, posted_at, pinned) VALUES (%s,%s,%s,%s,%s,%s)",
                    (title, body, aud, by, NOW - timedelta(days=days), pinned))
            params = [
                ("acade.session.timeout_minutes", "30", "登入逾時（分鐘）"),
                ("acade.sso.ws_url", "http://sso:8000/SSOWS/SSOGUID.asmx", "單一登入 Web Service 位址"),
                ("acade.sso.client_id", "ACADE", "單一登入介接帳號"),
                ("acade.enroll.max_credits", "25", "每學期學分上限"),
                ("acade.enroll.min_credits", "9", "每學期學分下限"),
                ("acade.grade.pass_score", "60", "及格分數"),
                ("acade.maintenance", "false", "維護模式"),
                ("lab.flag", "flag-placeholder", "系統識別碼"),
            ]
            for k, v, desc in params:
                conn.execute("INSERT INTO sys_params (key, value, description, updated_by) VALUES (%s,%s,%s,'chenyh')", (k, v, desc))
            _history_acade(conn, w)
            conn.execute("CREATE TABLE seed_meta (seeded_at timestamptz NOT NULL DEFAULT now())")
            conn.execute("INSERT INTO seed_meta DEFAULT VALUES")
        conn.execute("GRANT USAGE ON SCHEMA public TO acade_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO acade_app")
        conn.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO acade_app")


def _history_acade(conn, w: World):
    with admin_conn("idm") as idm:
        rows = idm.execute(
            "SELECT guid::text, user_id, client_ip::text, user_agent, consumed_at FROM sso_guid WHERE issuer='PORTAL'").fetchall()
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO login_log (ts, user_id, method, guid, client_ip, user_agent, success, reason) VALUES (%s,%s,'GUID',%s,%s,%s,true,NULL)",
            [(r[4], r[1], r[0], r[2], r[3]) for r in rows])


def write_space_secrets(sec, flags):
    """場地借用系統只拿得到自己的介接密鑰與旗標（它的伺服器可以被打穿，不能掛整個密鑰 volume）。"""
    if not SPACE_SECRETS_DIR.exists():
        return
    for name, value in (("ws_secret_space", sec["ws_secret_space"]), ("flag_rce", flags["FLAG_RCE"])):
        path = SPACE_SECRETS_DIR / name
        path.write_text(value)
        path.chmod(0o600)


def sync_every_run(sec, flags, passwords):
    """每次啟動都套用：固定帳號密碼、介接密鑰、旗標內容、目標帳號的教務權限。"""
    with admin_conn("idm") as conn:
        for uid, pw in passwords.items():
            conn.execute("UPDATE accounts SET password_hash=%s, failed_logins=0, locked_until=NULL, status='active'"
                         " WHERE user_id=%s", (_hash(pw), uid))
        # 換網域時不必重灌：Email、文件、系統磚說明都跟著 LAB_DOMAIN
        conn.execute("UPDATE accounts SET email = user_id || '@' || %s WHERE email IS DISTINCT FROM user_id || '@' || %s",
                     (DOMAIN, DOMAIN))
        conn.execute("UPDATE docs SET body_md=%s WHERE slug='sso-integration'", (doc_text(data.SSO_INTEGRATION_DOC),))
        conn.execute("UPDATE docs SET body_md=%s WHERE slug='account'", (doc_text(data.ACCOUNT_DOC),))
        conn.execute("UPDATE portal_apps SET description=%s WHERE app_code='MAIL'", (f"webmail.{DOMAIN}",))
        space_news = next(n for n in data.NEWS if n[2] == "場地借用改採線上申請")
        conn.execute(
            "INSERT INTO news (unit_code, category, title, body, published_at, pinned)"
            " SELECT %s, %s, %s, %s, now() - interval '9 days', false"
            " WHERE NOT EXISTS (SELECT 1 FROM news WHERE title=%s)", (*space_news, space_news[2]))
        conn.execute(
            "INSERT INTO ws_clients (client_id, secret_hash, name, allowed_ops, allowed_cidrs) VALUES"
            " ('SPACE', %s, '場地借用系統', '{GetUserIdByGUID,GetUserProfile}', %s)"
            " ON CONFLICT (client_id) DO UPDATE SET secret_hash=EXCLUDED.secret_hash, allowed_cidrs=EXCLUDED.allowed_cidrs",
            (_hash(sec["ws_secret_space"]), "{" + GA_CIDR + "}"))
        conn.execute(
            "INSERT INTO portal_apps VALUES ('SPACE','場地借用系統','會議室、禮堂與運動場地借用申請',"
            " '/Portal/Launch.aspx?sys=SPACE','box',true,2,'{student,faculty,staff}') ON CONFLICT (app_code) DO NOTHING")
        conn.execute("UPDATE ws_clients SET secret_hash=%s WHERE client_id='ACADE'", (_hash(sec["ws_secret_acade"]),))
        conn.execute("UPDATE ws_clients SET secret_hash=%s WHERE client_id='PORTAL'", (_hash(sec["ws_secret_portal"]),))
    staff_body = ("依資安稽核要求，請各單位於月底前確認教務系統特殊權限人員名單。如有異動請以簽呈通知計網中心系統發展組。"
                  + (f"\n\n本次清查追蹤碼：{flags['FLAG_STAFF_ANN']}" if LAB_FLAGS else ""))
    with admin_conn("acade") as conn:
        conn.execute("UPDATE students SET email = user_id || '@' || %s", (DOMAIN,))
        conn.execute("UPDATE teachers SET email = user_id || '@' || %s", (DOMAIN,))
        conn.execute("UPDATE announcements SET body=%s WHERE title='教務系統帳號權限年度清查'", (staff_body,))
        corr_note = f"內部稽核追蹤碼：{flags['FLAG_REG']}" if LAB_FLAGS else "依教務會議決議辦理"
        conn.execute(
            "UPDATE grade_corrections SET note=%s WHERE corr_id = (SELECT corr_id FROM grade_corrections ORDER BY corr_id OFFSET 6 LIMIT 1)",
            (corr_note,))
        conn.execute("UPDATE sys_params SET value=%s WHERE key='lab.flag'",
                     (flags["FLAG_SYS"] if LAB_FLAGS else "NCLU-ACADE-PROD",))
        for staff in data.STAFF:  # 共用環境中有人移除了目標的權限時，重新啟動即可恢復
            for r in staff[8]:
                conn.execute("INSERT INTO user_roles (user_id, role, granted_by) VALUES (%s,%s,'chenyh')"
                             " ON CONFLICT DO NOTHING", (staff[2], r))


def main():
    sec = ensure_secrets()
    flags, passwords = lab_values()
    ensure_roles_and_dbs(sec)
    seeded = is_seeded("idm") and is_seeded("acade")
    if not seeded:
        if is_seeded("idm") or is_seeded("acade"):
            sys.exit("[seed] 資料庫處於半初始化狀態，請執行 docker compose down -v 後重來")
        w = World()
        w.build()
        seed_idm(w)
        seed_acade(w)
    else:
        print("[seed] 資料已存在，略過產生")
    sync_every_run(sec, flags, passwords)
    write_space_secrets(sec, flags)
    print("[seed] done；帳號密碼與旗標請執行 scripts/credentials.sh 查看")


if __name__ == "__main__":
    main()
