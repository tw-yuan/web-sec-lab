-- 教務系統資料庫（acade）

CREATE TABLE departments (
    dept_code   text PRIMARY KEY,
    name        text NOT NULL,
    name_en     text,
    college     text NOT NULL,
    office_ext  text
);

CREATE TABLE semesters (
    sem_code      text PRIMARY KEY,
    name          text NOT NULL,
    is_current    boolean NOT NULL DEFAULT false,
    enroll_start  timestamptz,
    enroll_end    timestamptz,
    grade_start   timestamptz,
    grade_end     timestamptz
);

CREATE TABLE students (
    student_no      text PRIMARY KEY CHECK (student_no = upper(student_no)),
    user_id         text NOT NULL UNIQUE CHECK (user_id = lower(user_id)),
    name            text NOT NULL,
    name_en         text,
    gender          text NOT NULL CHECK (gender IN ('男', '女')),
    dept_code       text NOT NULL REFERENCES departments(dept_code),
    grade_level     int NOT NULL,
    class_name      text NOT NULL,
    status          text NOT NULL DEFAULT '在學' CHECK (status IN ('在學', '休學', '退學', '畢業')),
    enroll_year     int NOT NULL,
    birthday        date,
    id_masked       text,
    phone           text,
    email           text,
    address         text,
    guardian_name   text,
    guardian_phone  text
);

CREATE TABLE teachers (
    user_id    text PRIMARY KEY CHECK (user_id = lower(user_id)),
    name       text NOT NULL,
    dept_code  text REFERENCES departments(dept_code),
    title      text NOT NULL,
    office     text,
    ext        text,
    email      text
);

CREATE TABLE courses (
    course_id    serial PRIMARY KEY,
    sem_code     text NOT NULL REFERENCES semesters(sem_code),
    course_code  text NOT NULL,
    name         text NOT NULL,
    name_en      text,
    dept_code    text NOT NULL REFERENCES departments(dept_code),
    credits      int NOT NULL,
    req_type     text NOT NULL CHECK (req_type IN ('必修', '選修', '通識')),
    teacher_id   text REFERENCES teachers(user_id),
    capacity     int NOT NULL,
    schedule     text NOT NULL,
    room         text,
    description  text,
    syllabus_file text,
    UNIQUE (sem_code, course_code)
);

CREATE TABLE enrollments (
    enroll_id    serial PRIMARY KEY,
    course_id    int NOT NULL REFERENCES courses(course_id),
    student_no   text NOT NULL REFERENCES students(student_no),
    status       text NOT NULL DEFAULT '選上' CHECK (status IN ('選上', '退選')),
    selected_at  timestamptz NOT NULL DEFAULT now(),
    midterm      numeric(5,2),
    final        numeric(5,2),
    score        numeric(5,2),
    submitted    boolean NOT NULL DEFAULT false,
    updated_at   timestamptz,
    updated_by   text,
    UNIQUE (course_id, student_no)
);

CREATE TABLE grade_corrections (
    corr_id     serial PRIMARY KEY,
    enroll_id   int NOT NULL REFERENCES enrollments(enroll_id),
    old_score   numeric(5,2),
    new_score   numeric(5,2),
    reason      text NOT NULL,
    operator    text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    note        text
);

CREATE TABLE user_roles (
    user_id     text NOT NULL,
    role        text NOT NULL CHECK (role IN ('REG', 'CRS', 'SYS')),
    granted_by  text,
    granted_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role)
);

CREATE TABLE announcements (
    ann_id     serial PRIMARY KEY,
    title      text NOT NULL,
    body       text NOT NULL,
    audience   text NOT NULL CHECK (audience IN ('ALL', 'STUDENT', 'TEACHER', 'STAFF')),
    posted_by  text,
    posted_at  timestamptz NOT NULL DEFAULT now(),
    pinned     boolean NOT NULL DEFAULT false
);

CREATE TABLE login_log (
    id          bigserial PRIMARY KEY,
    ts          timestamptz NOT NULL DEFAULT now(),
    user_id     text,
    method      text NOT NULL CHECK (method IN ('GUID', 'PASSWORD')),
    guid        text,
    client_ip   inet,
    user_agent  text,
    success     boolean NOT NULL,
    reason      text
);
CREATE INDEX login_log_ts_idx ON login_log(ts DESC);

CREATE TABLE sessions (
    session_id  text PRIMARY KEY,
    user_id     text NOT NULL,
    roles       text[] NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    last_seen   timestamptz NOT NULL DEFAULT now(),
    expires_at  timestamptz NOT NULL,
    client_ip   inet,
    user_agent  text,
    revoked     boolean NOT NULL DEFAULT false
);

CREATE TABLE sys_params (
    key          text PRIMARY KEY,
    value        text NOT NULL,
    description  text,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    updated_by   text
);
