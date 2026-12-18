# NCLU SSO Lab — 內部設計規格（開發用）

> 本檔是各服務實作的共同契約。學生講義與講師手冊在 `docs/`。

## 0. 情境

虛構學校：**國立青嵐大學**（National Chinglan University, NCLU），網域由 `LAB_DOMAIN` 設定，預設 `nclu.yuan-tw.net`。程式與 seed 都從 `LAB_DOMAIN` 組出主機名與 Email，不寫死網域；換網域後重新 `docker compose up -d` 即可（seed 會同步 Email 與文件）。
重建的漏洞鏈（教學主軸，必須忠實重現）：

1. `sso.nclu.yuan-tw.net/SSOWS/SSOGUID.asmx` 的 `GetGUIDValue(strUserId)` **不檢查呼叫端身分**，任何人可替任意帳號寫入一筆 GUID 對應。
   同一服務的其他 operation（`GetUserIdByGUID`、`AuthenticateUser`、`GetUserProfile`）有檢查 SOAP `AuthHeader`（ClientId/ClientSecret），**只有 `GetGUIDValue` 漏掉**——WSDL 看得出來：它的 binding 沒有宣告 `AuthHeader`。
2. `acade.nclu.yuan-tw.net/NCLU/Login.aspx?GUID=<uuid>` 只要能從 SSO 反查到帳號，就直接簽發 `.ASPXAUTH`，不檢查 GUID 的簽發來源（issuer）、對象（audience）、是否已使用。
3. 帳號命名可預測（教職員 = 姓氏威妥瑪拼音 + 名字首字母，例如 `chenyh`），學校官網「行政單位 → 人員」公開 Email，Email 前綴就是全校統一帳號。

攻擊者零憑證：查官網人員名錄 → 選有權限的教職員（註冊組成績管理、計網中心教務系統管理）→ 匿名呼叫 `GetGUIDValue` → 帶 GUID 打 `Login.aspx` → 取得對方的教務系統 session。

**除了上述刻意的漏洞，其他地方都要寫安全**：參數化 SQL、Jinja 自動跳脫、物件層級授權（學生只能看自己）、密碼雜湊、session 不放可竄改資料。我們不要非預期的漏洞干擾教學。

## 1. 模式

環境變數 `LAB_MODE`：

| 值 | SSO `GetGUIDValue` | 教務 `Login.aspx?GUID=` |
|---|---|---|
| `vulnerable`（預設） | 匿名可呼叫；任何字串都寫入對應；issuer=`WS`、audience=NULL | 只要反查得到帳號即登入；不檢查 issuer/audience；不標記已使用；TTL=`GUID_TTL_SECONDS`（預設 120） |
| `patched` | 需要 `AuthHeader`（ClientId/Secret 正確且該 client 有 `GetGUIDValue` 權限）**且**來源 IP 在 client 的 `allowed_cidrs` 內；帳號不存在則 SOAP Fault | 呼叫 `GetUserIdByGUID` 時要求 issuer=`PORTAL`、audience=`ACADE`、未過期（30 秒）、未使用；成功後 SSO 端標記 `consumed_at`（一次性） |

修補模式下合法流程（Portal 登入後點教務系統）必須仍然可用。

## 2. 主機與網路

| 主機名 | 容器 | 內部埠 | 說明 |
|---|---|---|---|
| `www.nclu.yuan-tw.net` | `www` | 8000 | 學校官網 |
| `sso.nclu.yuan-tw.net` | `sso` | 8000 | 校務單一入口 + SSOGUID.asmx + SSO 管理後台 |
| `acade.nclu.yuan-tw.net` | `acade` | 8000 | 教務系統 |
| `ccsys.nclu.yuan-tw.net` | `space` | 8080 | 總務處場地借用管理系統（ASP.NET on Mono，見 8.4） |
| — | `db` | 5432 | PostgreSQL 19，資料庫 `idm`、`acade` |
| — | `proxy` | `${LAB_HTTPS_PORT}` / `${LAB_HTTP_PORT}` | Caddy，`tls internal`，三個主機名的反向代理 |
| — | `toolbox` | — | 攻擊端工作站（profile `tools`） |

Docker 網路：
- `campus`（`internal: true`，172.30.80.0/24）：db、seed、sso、acade、www、proxy。服務彼此直接連線（例如 acade → `http://sso:8000/SSOWS/SSOGUID.asmx`）。
- `edge`（172.30.81.0/24）：proxy、toolbox。proxy 在 edge 上帶各主機名的 alias。toolbox **連不到** campus。
- `ga`（`internal: true`，172.30.82.0/24）：proxy、sso、space。場地借用系統只在這個網路，連不到 db、acade、www。

Caddy 一律設定 `X-Forwarded-For`。三個 Flask app 都用 `werkzeug.middleware.proxy_fix.ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)`，所以：
- 經 proxy 進來 → `request.remote_addr` = 真實外部來源（edge 網段或 docker gateway）。
- 容器之間直連 → `request.remote_addr` = campus 網段 IP（172.30.80.x）。

公開 URL 由環境變數提供（含埠號，避免非 443 時壞掉）：`WWW_PUBLIC_URL`、`SSO_PUBLIC_URL`、`ACADE_PUBLIC_URL`，例如 `https://sso.nclu.yuan-tw.net:443`。

## 3. 共用函式庫 `common/labcommon`

已實作，直接 import：

- `labcommon.config`：`LAB_MODE`、`is_patched()`、公開 URL、`GUID_TTL_SECONDS`、旗標值 `FLAGS`。
- `labcommon.db`：`query(sql, params) -> list[dict]`、`one(sql, params) -> dict|None`、`execute(sql, params) -> int`（rowcount）、`tx()` context manager（回傳 cursor，dict rows）。連線字串讀 `DATABASE_URL`。
- `labcommon.aspnet`：
  - `FormsAuth(key_hex, cookie_name='.ASPXAUTH', timeout_minutes=30)`：`issue(user_id, data: dict) -> (cookie_value, expires_dt)`；`read(cookie_value) -> dict|None`（含 `uid`、`iat`、`exp`、自訂資料）。AES-256-GCM，輸出大寫 hex，長度與真實 .ASPXAUTH 類似。
  - `new_session_id()`：24 碼 `[a-z0-5]`，同 ASP.NET。
  - `viewstate(page_key) -> str`、`eventvalidation(page_key) -> str`：產生看起來像 WebForms 的 base64 隱藏欄位值（僅裝飾，伺服器不依賴它做授權）。
  - `apply_iis_headers(response)`：加 `X-AspNet-Version: 4.0.30319`、`X-Powered-By: ASP.NET`、`Cache-Control: no-cache, no-store`（給 .aspx/.asmx 回應用）。
- `labcommon.soapclient.SsoWsClient(url, client_id, client_secret)`：`get_user_id_by_guid(guid, audience=None)`、`get_user_profile(user_id)`、`authenticate_user(user_id, password)`、`get_guid_value(user_id)`。SOAP 1.1，自動帶 `AuthHeader`。錯誤丟 `SoapFault(code, message)`。
- `labcommon.web.create_app(name)`：建立 Flask app、套 ProxyFix、設定 Jinja autoescape、`SECRET_KEY` 讀 `FLASK_SECRET_KEY`、時區 Asia/Taipei 工具 `now()`、`fmt_dt` filter。

Python 3.14、Flask 3.1、psycopg 3、lxml、cryptography、requests、gunicorn。不用 ORM（純 SQL）。

## 4. 資料庫 `idm`（SSO 擁有；www 唯讀）

見 `seed/schema_idm.sql`（權威定義）。重點表：

- `units(unit_code PK, parent_code, name, name_en, kind['admin','academic'], phone, location, intro, sort)`
- `accounts(user_id PK 小寫, display_name, name_en, account_type['student','faculty','staff','service'], unit_code, title, email, ext, duties, public_listed, password_hash[werkzeug scrypt], status['active','disabled'], failed_logins, locked_until, last_login_at, password_changed_at, is_sso_admin, created_at)`
- `sso_guid(guid uuid PK, user_id text 無 FK, issuer['PORTAL','WS'], audience, client_ip inet, user_agent, created_at, expires_at, consumed_at, consumed_by, consumed_ip)`
- `ws_clients(client_id PK, secret_hash, name, allowed_ops text[], allowed_cidrs cidr[], enabled)` — seed 建 `ACADE`（允許 GetUserIdByGUID/GetUserProfile/AuthenticateUser）、`PORTAL`（允許 GetGUIDValue，cidr = campus 網段）。secret 由環境變數 `WS_SECRET_ACADE`、`WS_SECRET_PORTAL` 提供，seed 時雜湊存入。
- `ws_audit(id, ts, client_ip, operation, client_id, soap_version, params jsonb, result, fault, user_agent)` — **每一次** asmx POST 都要記錄（含 fault）。
- `portal_login_log(id, ts, user_id, client_ip, user_agent, success, reason)`
- `portal_sessions(session_id PK, user_id, created_at, last_seen, expires_at, client_ip, user_agent, revoked)`
- `portal_apps(app_code PK, name, description, launch_url, icon, enabled, sort, audience_types text[])` — `ACADE` 啟用，其他（學務、總務財產、停車、公文、電子郵件、請假）`enabled=false` 顯示「維護中」或外連。
- `captcha(captcha_id PK, answer, created_at, used)`
- `news(news_id, unit_code, category, title, body, published_at, pinned)` — 官網最新消息。
- `docs(doc_id PK, unit_code, title, slug, body_md, updated_at, public)` — 官網文件頁（含計網中心「校園單一登入介接說明」）。
- VIEW `directory_v`：`public_listed` 的 user_id、display_name、unit_code、title、email、ext、duties。www 只用這個 view。

## 5. 資料庫 `acade`（教務系統擁有）

見 `seed/schema_acade.sql`。重點：

- `departments(dept_code PK, name, name_en, college, office_ext)`
- `semesters(sem_code PK '1141', name, is_current, enroll_start, enroll_end, grade_start, grade_end)`
- `students(student_no PK 大寫, user_id UNIQUE 小寫, name, name_en, gender, dept_code, grade_level, class_name, status, enroll_year, birthday, id_masked, phone, email, address, guardian_name, guardian_phone)`
- `teachers(user_id PK, name, dept_code, title, office, ext, email)`
- `courses(course_id PK, sem_code, course_code, name, name_en, dept_code, credits, req_type['必修','選修','通識'], teacher_id, capacity, schedule, room, description)`
- `enrollments(enroll_id PK, course_id, student_no, status['選上','退選'], selected_at, midterm, final, score, submitted, updated_at, updated_by)`
- `grade_corrections(corr_id PK, enroll_id, old_score, new_score, reason, operator, created_at, note)`
- `user_roles(user_id, role['REG','CRS','SYS'], granted_by, granted_at)` — 教務特殊權限。
- `announcements(ann_id PK, title, body, audience['ALL','STUDENT','TEACHER','STAFF'], posted_by, posted_at, pinned)`
- `login_log(id, ts, user_id, method['GUID','PASSWORD'], guid, client_ip, user_agent, success, reason)`
- `sessions(session_id PK, user_id, roles text[], created_at, last_seen, expires_at, client_ip, user_agent, revoked)`
- `sys_params(key PK, value, description, updated_at, updated_by)`

教務系統角色解析（登入時）：
1. `students` 有此 user_id → `STU`
2. `teachers` 有 → `TCH`
3. `user_roles` 的每一列 → `REG` / `CRS` / `SYS`
4. 以上皆無，但 SSO `GetUserProfile` 回報 account_type 為 faculty/staff → `STF`（一般教職員：公告、全校課程查詢、個人資料）
5. 都沒有 → 拒絕：`alert('查無使用者資料!')`

一個人可有多角色（例如老師兼課務組），選單合併。

## 6. 旗標（`LAB_FLAGS=true` 時存在，值由環境變數給）

- `FLAG_STAFF_ANN`：教務系統 audience=`STAFF` 的置頂內部公告內文（任何教職員角色看得到，學生看不到）。→ 證明接管任一教職員。
- `FLAG_REG`：`grade_corrections` 某筆紀錄的 `note`（只有 REG 看得到的「成績更正紀錄」頁）。→ 證明拿到成績管理權限。
- `FLAG_SYS`：`sys_params` 的 `lab.flag`（只有 SYS 看得到的「系統參數」頁）。→ 證明拿到教務系統管理權限。

旗標由 seed 寫入資料；`LAB_FLAGS=false` 時改寫成普通內容。`lab.*` 系統參數在教務系統內唯讀。管理畫面（SSO 後台、教務登入紀錄）只顯示 GUID 前 8 碼。

## 7. 已知帳號（seed 固定）

| 用途 | 帳號 | 密碼來源 |
|---|---|---|
| 學員自己的學生帳號 | `b11305018`（資工系三年級） | `LAB_STUDENT_PASSWORD`，留空則隨機 |
| 第二個學生帳號（測試 IDOR 用） | `b11305027` | `LAB_STUDENT2_PASSWORD`，留空則隨機 |
| 藍隊：計網中心資安組 | `hsiehml` | `LAB_SECOPS_PASSWORD`，留空則隨機（is_sso_admin） |
| 目標：教務處註冊組（成績） | `linyt` | 隨機（不公開） |
| 目標：計網中心系統發展組（教務系統管理） | `chenyh` | 隨機 |
| 其他教職員 | 依名錄 | 隨機 |

固定帳號以外的密碼全部隨機（seed 時產生，不輸出）。固定帳號與旗標的實際值寫在密鑰 volume 的 `credentials.txt`，用 `scripts/credentials.sh` 查看。這三個固定帳號不會被鎖定、不能自行改密碼（`LAB_PROTECTED_ACCOUNTS`）。

## 8. 服務規格摘要

### 8.1 SSO（`services/sso`）
路徑（全部 `.aspx` 風格，Flask route 直接用這些字串）：
- `/` → 302 `/Portal/Login.aspx`
- `/Portal/Login.aspx` GET/POST：帳號、密碼、驗證碼（`SSO_CAPTCHA=true` 時）。連續失敗 5 次鎖 15 分鐘。成功 → 302 `/Portal/Default.aspx`（若有 `ReturnUrl` 且為站內相對路徑才跟隨）。
- `/Portal/Captcha.ashx?id=` PNG（Pillow）
- `/Portal/Default.aspx`：個人資訊 + 系統磚（portal_apps）。
- `/Portal/Launch.aspx?sys=ACADE`：登入狀態下，**在伺服器端**寫入一筆 `sso_guid`（issuer=PORTAL、audience=ACADE、TTL：vulnerable=`GUID_TTL_SECONDS`、patched=30）→ 302 到 `${ACADE_PUBLIC_URL}/NCLU/Login.aspx?GUID=<guid>`。
- `/Portal/ChangePassword.aspx`、`/Portal/Logout.aspx`、`/Portal/LoginHistory.aspx`（自己的登入紀錄）
- `/Admin/Default.aspx`（is_sso_admin）：GUID 簽發紀錄（篩選 issuer / IP / 帳號 / 時間）、Web Service 呼叫紀錄、Portal 登入紀錄、帳號查詢與解鎖。藍隊用。
- `/robots.txt`：`Disallow: /SSOWS/`、`Disallow: /Admin/`
- `/SSOWS/SSOGUID.asmx`：
  - GET 無參數 → ASMX 服務說明頁（模仿 .NET 4 自動產生頁，含 tempuri.org 提醒段落，列出 operations）
  - GET `?op=<Name>` → 該 operation 的 SOAP 1.1 / 1.2 範例；文字 “The test form is only available for requests from the local machine.”
  - GET `?WSDL`（不分大小寫）→ WSDL。`GetGUIDValue` 的 binding operation **沒有** `soap:header`；其他 operation 有 `AuthHeader`。
  - GET `?disco` → disco 文件
  - POST SOAP 1.1（`text/xml` + `SOAPAction`）與 SOAP 1.2（`application/soap+xml; action=`）
  - POST `/SSOWS/SSOGUID.asmx/<Op>` → 500 `Request format is unrecognized for URL unexpectedly ending in '/<Op>'.`
  - Operations（namespace `http://tempuri.org/`）：`HelloWorld()`、`GetGUIDValue(strUserId)`、`GetUserIdByGUID(strGUID, strAudience)`、`AuthenticateUser(strUserId, strPassword)`→`OK`/`FAIL`/`LOCKED`/`DISABLED`、`GetUserProfile(strUserId)`→ 複合型別 `UserProfile{UserId,DisplayName,AccountType,UnitCode,UnitName,Title,Email,Status}`（不存在則空 result）
  - `GetUserIdByGUID` 回傳：找到且有效 → 帳號字串；找不到/過期 → 空字串。patched 時另檢查 issuer/audience/consumed，並在成功時設定 consumed。
  - Fault 文字模仿 ASP.NET：`System.Web.Services.Protocols.SoapException: Server did not recognize the value of HTTP Header SOAPAction: ...`、`Unauthorized client.` 等。

### 8.2 教務系統（`services/acade`）
WebForms 風格、frameset，路徑前綴 `/NCLU/`：
- `/` → 302 `/NCLU/Login.aspx`
- `/NCLU/Login.aspx`
  - GET 無 GUID：登入頁（帳號、密碼，下方「由校務單一入口登入」連結）。`__VIEWSTATE` 等隱藏欄位。
  - POST：用 `AuthenticateUser` 驗證後建立 session。
  - GET `?GUID=`：
    - 非 UUID 格式 → 200，登入頁 + `<script>alert('GUID資料型態錯誤!');</script>`，**不設任何 cookie**
    - 反查得空字串 → 200，登入頁 + `<script>alert('Timeout Error!');</script>`，不設 cookie
    - 反查到帳號但教務無此人且 SSO 無 profile → `alert('查無使用者資料!')`
    - 成功 → 200，`Set-Cookie: ASP.NET_SessionId=...; path=/; HttpOnly; SameSite=Lax`、`Set-Cookie: .ASPXAUTH=<HEX>; expires=+30m; path=/; HttpOnly; SameSite=Lax`，body 內含 `<script type="text/javascript">top.location.href = 'MainFrame.aspx';</script>`
    - 每次都寫 `login_log`
- `/NCLU/MainFrame.aspx`：frameset（`Top.aspx` / `Menu.aspx` / `Home.aspx`）
- 未登入或逾時存取任何頁 → 200 `<script>alert('Timeout Error!');top.location.href='/NCLU/Login.aspx';</script>`
- `/NCLU/Logout.aspx`
- 功能頁（依角色）：`/NCLU/STU/*.aspx`（學籍、課表、歷年成績、加退選）、`/NCLU/TCH/*.aspx`（授課、名單、成績登錄送出）、`/NCLU/REG/*.aspx`（學生查詢、成績維護、成績更正紀錄）、`/NCLU/CRS/*.aspx`（開課、選課期間）、`/NCLU/SYS/*.aspx`（權限、登入紀錄、系統參數、Session 管理）、`/NCLU/PUB/*.aspx`（公告、全校課程查詢、個人資料）
- `/NCLU/utility/DownloadFile.aspx?id=`：下載課程大綱（需登入；只服務資料庫中存在的檔案 id，不接受路徑）

### 8.3 官網（`services/www`）
- `/`：首頁（最新消息、快速連結：校務單一入口、教務系統、行政單位）
- `/news/`、`/news/<id>`
- `/units/`：行政單位列表；`/units/<unit_code>`：單位介紹 + 人員（`directory_v`：姓名、職稱、分機、Email、業務職掌）
- `/docs/<slug>`：計網中心文件（Markdown 轉 HTML），包含 `sso-integration`（給委外廠商的 SSO 介接說明，提到 `SSOGUID.asmx` 與流程）
- `/robots.txt`、`/sitemap.xml`
- 用 `www_ro` 唯讀帳號連 idm。

### 8.4 總務處場地借用管理系統（`services/space-iis`）

重建第二個真實漏洞：場地借用系統的 M050「場地借用辦法管理」上傳功能不檢查副檔名，檔案以原副檔名存進 `Documents/`，該目錄仍由 ASP.NET 處理，上傳的 `.aspx` 會被編譯執行。前置條件是登入，而登入可以用 8.1／8.2 同一條 GUID 漏洞鏈取得。

**技術：** 真正的 ASP.NET WebForms，跑在 Debian trixie 的 Mono 6.12（`mono-devel`）。`IisHost.cs` 是自寫的最小主機（HttpListener → `HttpRuntime.ProcessRequest`），取代已從 Debian 移除的 XSP。頁面用 `.aspx` + `CodeFile` 或 `<script runat="server">`，共用程式放 `App_Code/`，執行時由 ASP.NET 動態編譯。資料庫用 SQLite（`Mono.Data.Sqlite`，`/srv/data/space.db`）。Session 用 InProc，cookie 為 `ASP.NET_SessionId`。

**主機與路徑：** `https://ccsys.<LAB_DOMAIN>/GA/Space/`。Caddy 把 `/` 轉到 `/GA/Space/login.aspx`。

**隔離：** 容器只在 `ga` 網路（172.30.82.0/24，成員：proxy、sso、space），連不到 db、acade、www 的內部埠；Caddy 對來自 ga 網段、要連 www／sso／acade 的請求回 403（`deny_ga`），所以只剩 `sso:8000`（SOAP 必要）可達。`IisHost.cs` 在讀入 body 前檢查大小（12 MB，超過回 413），比照 IIS hiddenSegments 隱藏 `bin`、`App_Code` 等目錄，來源 IP 取 `X-Forwarded-For` 最右邊的值。只掛 `space_secrets`（`ws_secret_space`、`flag_rce`），不掛 `lab_secrets`。`/srv/www/GA/Space` 由 root 擁有、iis 唯讀；`Documents/`（volume `space_docs`）與 `/srv/data`（volume `space_data`）iis 可寫。程式以 `iis`（uid 10002）執行。

**web.config**（entrypoint 由 `init/web.config.template` 產生）：`connectionStrings/SpaceDb`、`appSettings`：`SsoWsUrl`、`SsoClientId=SPACE`、`SsoClientSecret`、`SsoPortalUrl`、`LabMode`、`SystemTag`（= `FLAG_RCE`）。`.config` 由 ASP.NET 禁止下載，只有拿到程式執行權限才讀得到。

**頁面：**

| 路徑 | 說明 | 權限 |
|---|---|---|
| `login.aspx` | 無 GUID：顯示「由校務單一入口登入」按鈕（連到 `SsoPortalUrl`）。有 GUID：格式錯 → 200 + `alert('GUID資料型態錯誤!')`；反查空字串 → `alert('Timeout Error!')`；查無 profile → `alert('查無使用者資料!')`；成功 → 寫 Session 並 **302 `Default.aspx`**（Set-Cookie `ASP.NET_SessionId`）。每次寫 `login_log`。vulnerable 呼叫 `GetUserIdByGUID(strGUID, "")`；patched 帶 `strAudience=SPACE`。成功後呼叫 `GetUserProfile` 取得姓名、身分、單位，寫入 `users`。 | 公開 |
| `logout.aspx` | 清 Session → login.aspx | 登入 |
| `Default.aspx` | 首頁：使用者資訊、我的申請摘要、最新借用辦法 | 登入 |
| `S010.aspx` | 場地查詢與申請：場地清單（GridView）、選場地＋日期＋起訖時間＋用途＋人數送出；檢查時段衝突（同場地、同日、時間重疊、狀態為待審核或核准）、人數不超過容量、不能申請過去日期、`is_open=0` 不能申請 | 登入 |
| `S020.aspx` | 我的申請：列出自己的申請，可取消「待審核」 | 登入 |
| `S030.aspx` | 借用辦法與表單下載：列出 `documents`，連結 `Documents/<file_name>` | 登入 |
| `M010.aspx` | 場地資料維護：GridView 編輯名稱、地點、容量、設備、收費、開放；新增場地 | 管理 |
| `M020.aspx` | 申請審核：待審核清單，核准／駁回（備註） | 管理 |
| `M050.aspx` | 場地借用辦法管理：表單（標題 `txtTitle`、`FileUpload1`、隱藏 `Edit_Status`、`Hid_FN`、按鈕 `But_Upload` 文字「儲存」）＋清單（標題、`<a href='Documents/xxx.ext'>檔案下載</a>`、上傳者、時間、刪除） | 管理 |
| `Error.htm` | 一般錯誤頁（customErrors） | 公開 |

Master page `Site.master` 內有 `ContentPlaceHolder1`，因此表單欄位名稱是 `ctl00$ContentPlaceHolder1$FileUpload1`、`ctl00$ContentPlaceHolder1$But_Upload`、`ctl00$ContentPlaceHolder1$Edit_Status`、`ctl00$ContentPlaceHolder1$Hid_FN`，與真實案例相同。M050 的 `<form>` 要 `enctype="multipart/form-data"`。

**管理權限（M 系列）：**
- vulnerable：任何 `account_type` 為 faculty 或 staff 的人（真實案例：事務組以外的教職員也能進）。學生 → `alert('您沒有使用此功能的權限')` 回 Default。
- patched：只有 `unit_code = 'GA-GEN'`（總務處事務組）。

**M050 上傳：**
- vulnerable：不檢查副檔名與內容。存檔名 = 10 碼 `[0-9a-z]` 隨機 + `Path.GetExtension(原檔名)`（保留原大小寫）。存到 `Server.MapPath("~/Documents/")`。寫 `documents`、`Hid_FN` 設為新檔名、`Edit_Status` 回到 New，回應用 `swal('已存檔完成!!')`（本地 `Scripts/swal.js` 簡易實作，不外連 CDN）。
- patched：白名單 `.pdf .doc .docx .odt .xls .xlsx .jpg .jpeg .png`，比對檔頭（PDF `%PDF`、PNG、JPEG、ZIP 系 `PK\x03\x04`、OLE `D0 CF 11 E0`），存檔副檔名由伺服器依白名單決定（小寫），大小上限 10 MB；失敗 → `swal('檔案格式不符')`。另外 entrypoint 會在 `Documents/` 放 `web.config` 清掉 handler，所有檔案只當靜態檔。
- 刪除：刪資料列與檔案（只刪 `documents` 裡有登記的檔名，不接受路徑）。

**其他要求：** 除了 M050 上傳與 M 系列授權過寬（以及沿用的 GUID 漏洞），其他地方都要安全：SQL 一律參數化、輸出用 `Server.HtmlEncode`／控制項預設編碼、`ViewStateMac` 維持預設開啟、物件授權（S020 只能取消自己的申請）。介面是 2012 年代 WebForms 風格（GridView、Master page、左側選單），臺灣正體中文，不外連資源。

## 9. UI 方向

全部介面文字用臺灣正體中文。依組織規範：介面元素精簡，不放引導性註解或說明小字，讓介面自己說話；要過 hallmark 的底線（對比、鍵盤焦點、`prefers-reduced-motion`、手機版不破版），避開它列的反模式（標題上方 eyebrow 小標、拉寬字距的大寫標籤、標題只把一個字上色、表單假送出）。

- 校徽：`common/assets/nclu-logo.svg`（原創，山形＋風線），各服務在 Dockerfile 複製進自己的 static。
- 字體：`"Noto Sans TC", "PingFang TC", "Microsoft JhengHei", system-ui, sans-serif`，不外連 Google Fonts（Lab 可能離線）。不使用任何 CDN，所有資源本地供應。
- 校色：青嵐綠 `#0f5c57`、深色 `#0b3d3a`、淡底 `#eef5f4`、強調 `#c8102e`（極少量）。
- **SSO 入口**：現代、正式、乾淨。登入頁左側校徽與校名，右側登入卡；登入後是「我的系統」磚牆。
- **教務系統**：刻意做成 2012 年代 ASP.NET WebForms 樣子：frameset、頂端校名橫幅、左側樹狀選單、GridView 風格表格（表頭 `#5d7b9d` 白字、交錯列底色）、`Verdana, "新細明體", PMingLiU` 字型、按鈕是系統預設樣式。仍要可讀、對比足夠。
- **官網**：一般大學官網：頂部導覽（關於青嵐、行政單位、學術單位、最新消息、校務單一入口）、首頁最新消息清單、單位頁人員表格。

## 10. 開發測試

`compose.dev.yaml` 把 PostgreSQL 開到本機 `127.0.0.1:15432`：

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d db seed
mkdir -p .dev-secrets
docker compose run --rm --no-deps -v "$PWD/.dev-secrets:/out" seed sh -c 'cp /run/lab-secrets/* /out/'
sed -i 's/@db:5432/@localhost:15432/' .dev-secrets/dsn_*

cd services/<svc>
PYTHONPATH=../../common LAB_SECRETS_DIR=../../.dev-secrets \
  DB_SECRET=dsn_<svc> FLASK_SECRET_NAME=flask_secret_<svc> LAB_MODE=vulnerable \
  flask --app app run -p <port>
```

本機埠慣例：sso 18001、acade 18002、www 18003。本機跑 acade 時設定 `SSO_WS_URL=http://127.0.0.1:18001/SSOWS/SSOGUID.asmx`；SSO 的 `ws_clients.allowed_cidrs` 只允許 campus 網段，本機測試要暫時加入 `127.0.0.1/32`。

整合測試用 `tests/run.sh vulnerable|patched`。
