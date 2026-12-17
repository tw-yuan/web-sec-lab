-- 校務單一入口 / 身分管理資料庫（idm）

CREATE TABLE units (
    unit_code    text PRIMARY KEY,
    parent_code  text REFERENCES units(unit_code),
    name         text NOT NULL,
    name_en      text,
    kind         text NOT NULL CHECK (kind IN ('admin', 'academic')),
    phone        text,
    location     text,
    intro        text,
    sort         int NOT NULL DEFAULT 0
);

CREATE TABLE accounts (
    user_id              text PRIMARY KEY CHECK (user_id = lower(user_id)),
    display_name         text NOT NULL,
    name_en              text,
    account_type         text NOT NULL CHECK (account_type IN ('student', 'faculty', 'staff', 'service')),
    unit_code            text REFERENCES units(unit_code),
    title                text,
    email                text,
    ext                  text,
    duties               text,
    public_listed        boolean NOT NULL DEFAULT false,
    password_hash        text NOT NULL,
    status               text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')),
    failed_logins        int NOT NULL DEFAULT 0,
    locked_until         timestamptz,
    last_login_at        timestamptz,
    password_changed_at  timestamptz,
    is_sso_admin         boolean NOT NULL DEFAULT false,
    created_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX accounts_unit_idx ON accounts(unit_code);

-- GUID 對應表。user_id 刻意沒有 FK：GetGUIDValue 收到什麼字串就寫什麼。
CREATE TABLE sso_guid (
    guid         uuid PRIMARY KEY,
    user_id      text NOT NULL,
    issuer       text NOT NULL CHECK (issuer IN ('PORTAL', 'WS')),
    audience     text,
    client_ip    inet,
    user_agent   text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    consumed_at  timestamptz,
    consumed_by  text,
    consumed_ip  inet
);
CREATE INDEX sso_guid_created_idx ON sso_guid(created_at DESC);
CREATE INDEX sso_guid_user_idx ON sso_guid(user_id);

CREATE TABLE ws_clients (
    client_id      text PRIMARY KEY,
    secret_hash    text NOT NULL,
    name           text NOT NULL,
    allowed_ops    text[] NOT NULL,
    allowed_cidrs  cidr[] NOT NULL DEFAULT '{}',
    enabled        boolean NOT NULL DEFAULT true
);

CREATE TABLE ws_audit (
    id            bigserial PRIMARY KEY,
    ts            timestamptz NOT NULL DEFAULT now(),
    client_ip     inet,
    operation     text,
    client_id     text,
    soap_version  text,
    params        jsonb,
    result        text,
    fault         text,
    user_agent    text
);
CREATE INDEX ws_audit_ts_idx ON ws_audit(ts DESC);

CREATE TABLE portal_login_log (
    id          bigserial PRIMARY KEY,
    ts          timestamptz NOT NULL DEFAULT now(),
    user_id     text,
    client_ip   inet,
    user_agent  text,
    success     boolean NOT NULL,
    reason      text
);
CREATE INDEX portal_login_log_ts_idx ON portal_login_log(ts DESC);

CREATE TABLE portal_sessions (
    session_id   text PRIMARY KEY,
    user_id      text NOT NULL REFERENCES accounts(user_id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    last_seen    timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    client_ip    inet,
    user_agent   text,
    revoked      boolean NOT NULL DEFAULT false
);

CREATE TABLE portal_apps (
    app_code        text PRIMARY KEY,
    name            text NOT NULL,
    description     text,
    launch_url      text,
    icon            text,
    enabled         boolean NOT NULL DEFAULT true,
    sort            int NOT NULL DEFAULT 0,
    audience_types  text[] NOT NULL DEFAULT '{student,faculty,staff}'
);

CREATE TABLE captcha (
    captcha_id  text PRIMARY KEY,
    answer      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    used        boolean NOT NULL DEFAULT false
);

CREATE TABLE news (
    news_id       serial PRIMARY KEY,
    unit_code     text REFERENCES units(unit_code),
    category      text NOT NULL,
    title         text NOT NULL,
    body          text NOT NULL,
    published_at  timestamptz NOT NULL,
    pinned        boolean NOT NULL DEFAULT false
);

CREATE TABLE docs (
    doc_id      serial PRIMARY KEY,
    unit_code   text REFERENCES units(unit_code),
    title       text NOT NULL,
    slug        text NOT NULL UNIQUE,
    body_md     text NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now(),
    public      boolean NOT NULL DEFAULT true
);

CREATE VIEW directory_v AS
SELECT a.user_id, a.display_name, a.name_en, a.unit_code, a.title, a.email, a.ext, a.duties, a.account_type
FROM accounts a
WHERE a.public_listed AND a.status = 'active';
