-- 總務處場地借用管理系統（GA/Space）資料庫，SQLite
PRAGMA journal_mode = WAL;

CREATE TABLE users (
    user_id       TEXT PRIMARY KEY,
    display_name  TEXT NOT NULL,
    account_type  TEXT NOT NULL,
    unit_code     TEXT,
    unit_name     TEXT,
    title         TEXT,
    last_login    TEXT
);

CREATE TABLE venues (
    venue_id   INTEGER PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    location   TEXT NOT NULL,
    capacity   INTEGER NOT NULL,
    equipment  TEXT,
    fee        INTEGER NOT NULL DEFAULT 0,
    is_open    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE bookings (
    booking_id   INTEGER PRIMARY KEY,
    venue_id     INTEGER NOT NULL REFERENCES venues(venue_id),
    user_id      TEXT NOT NULL,
    use_date     TEXT NOT NULL,          -- yyyy-MM-dd
    start_time   TEXT NOT NULL,          -- HH:mm
    end_time     TEXT NOT NULL,
    purpose      TEXT NOT NULL,
    attendees    INTEGER NOT NULL,
    status       TEXT NOT NULL DEFAULT '待審核' CHECK (status IN ('待審核', '核准', '駁回', '取消')),
    created_at   TEXT NOT NULL,
    reviewed_by  TEXT,
    reviewed_at  TEXT,
    review_note  TEXT
);

CREATE TABLE documents (
    doc_id       INTEGER PRIMARY KEY,
    title        TEXT NOT NULL,
    file_name    TEXT NOT NULL,          -- Documents/ 底下的實際檔名
    orig_name    TEXT NOT NULL,
    uploaded_by  TEXT NOT NULL,
    uploaded_at  TEXT NOT NULL
);

CREATE TABLE login_log (
    id          INTEGER PRIMARY KEY,
    ts          TEXT NOT NULL,
    user_id     TEXT,
    guid        TEXT,
    client_ip   TEXT,
    user_agent  TEXT,
    success     INTEGER NOT NULL,
    reason      TEXT
);
