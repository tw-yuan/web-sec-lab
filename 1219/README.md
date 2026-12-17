# NCLU SSO Lab

以 docker compose 部署的資安實務教學環境。Lab 重建一個真實發生過的認證繞過漏洞：校務單一入口的 SOAP 服務 `GetGUIDValue` 可以被匿名呼叫，教務系統又無條件信任 GUID 反查的結果，外部攻擊者只要知道一個教職員帳號名稱，就能不用密碼登入教務系統。

情境學校是虛構的「國立青嵐大學」，校名、人員、帳號與 IP 都不對應任何真實學校。網域預設為 `nclu.yuan-tw.net`，可用 `LAB_DOMAIN` 改成其他網域。

## 架構

```mermaid
flowchart LR
  subgraph edge["edge 網路"]
    attacker["toolbox<br/>攻擊端工作站"]
  end
  browser["學員瀏覽器 / Burp"] -->|443| proxy
  attacker --> proxy
  subgraph campus["campus 網路（internal）"]
    proxy["proxy<br/>Caddy，內部 CA"]
    www["www<br/>學校官網"]
    sso["sso<br/>校務單一入口<br/>SSOGUID.asmx"]
    acade["acade<br/>教務系統"]
    db[("PostgreSQL 19<br/>idm / acade")]
    proxy --> www & sso & acade
    acade -->|SOAP + AuthHeader| sso
    www -->|唯讀| db
    sso --> db
    acade --> db
  end
```

| 服務 | 網址 | 內容 |
|---|---|---|
| 學校官網 | `https://www.nclu.yuan-tw.net/` | 最新消息、行政與學術單位、人員名錄、計網中心文件 |
| 校務單一入口 | `https://sso.nclu.yuan-tw.net/Portal/Login.aspx` | 帳密＋驗證碼登入、帳號鎖定、我的系統、變更密碼、登入紀錄 |
| SSO Web Service | `https://sso.nclu.yuan-tw.net/SSOWS/SSOGUID.asmx` | ASMX 說明頁、WSDL、SOAP 1.1／1.2 |
| SSO 管理後台 | `https://sso.nclu.yuan-tw.net/Admin/Default.aspx` | GUID 簽發紀錄、Web Service 呼叫紀錄、登入紀錄、帳號管理 |
| 教務系統 | `https://acade.nclu.yuan-tw.net/NCLU/Login.aspx` | 學生（學籍、課表、成績、加退選）、教師（成績登錄）、註冊組（成績維護）、課務組（開課）、系統管理（權限、Session、參數） |

模擬資料：777 個帳號（680 名學生，8 個學系與通識教育中心的教師，以及行政人員）、6 個學期、366 門課、約 7,400 筆修課與成績紀錄，以及兩週的正常登入紀錄作為藍隊的比對基準。

## 快速開始

需求：Docker Engine 24 以上、Docker Compose v2、2 CPU、2 GB 記憶體。

```bash
cp .env.example .env           # 已設定 nclu.yuan-tw.net、Let's Encrypt（ssl@ncse.tw）、對外開放
docker compose up -d --build
scripts/credentials.sh         # 學員與藍隊帳號的密碼、三面旗標（第一次啟動時隨機產生）
```

網域與憑證有兩種用法：

| 用法 | DNS | `.env` | 學員端 |
|---|---|---|---|
| 正式網域、正式憑證（`.env.example` 的設定） | `www`、`sso`、`acade` 三筆（或 `*.nclu.yuan-tw.net` 萬用）A 紀錄指到 Lab 主機；用 Cloudflare 時設成 DNS only（灰雲） | `LAB_TLS=ssl@ncse.tw`、`LAB_BIND=0.0.0.0` | 直接開網址 |
| 本機或內網（沒有 `.env` 時的預設） | 不設 DNS，執行 `sudo scripts/hosts.sh [Lab IP]` | `LAB_TLS=internal`、`LAB_BIND=127.0.0.1` | 改 hosts，下載 `http://ca.nclu.yuan-tw.net/root.crt` 匯入瀏覽器與 Burp |

正式憑證由 Caddy 自動向 Let's Encrypt 申請，網際網路要能連到 Lab 主機的 80 與 443 埠。Cloudflare 的代理（橘雲）會改寫 `Server` 標頭、把來源 IP 換成 Cloudflare 的 IP，也可能被 WAF 擋下 SOAP 請求，所以要關掉。

開啟 `https://www.nclu.yuan-tw.net/`。攻擊端工作站：

```bash
docker compose --profile tools run --rm toolbox
```

## 模式

| `LAB_MODE` | 行為 |
|---|---|
| `vulnerable`（預設） | 重現原始漏洞 |
| `patched` | `GetGUIDValue` 需服務憑證與來源網段；教務系統只接受入口網站簽發、對象相符、30 秒內、一次性的 GUID |

```bash
LAB_MODE=patched docker compose up -d
```

## 教材

| 文件 | 對象 |
|---|---|
| [`docs/student-handout.md`](docs/student-handout.md) | 學員：情境、範圍、規則、報告格式 |
| [`docs/blue-team-handout.md`](docs/blue-team-handout.md) | 藍隊學員：事件調查任務 |
| [`docs/instructor-guide.md`](docs/instructor-guide.md) | 講師：部署、完整解答、旗標、藍隊參考答案、修補模式、討論題、評分 |
| [`solutions/`](solutions/) | 講師：解題腳本 |
| [`DESIGN.md`](DESIGN.md) | 開發者：各服務的介面契約與資料模型 |

學員拿得到這個 repo 就等於拿到解答（旗標與密碼仍是每套環境隨機產生）。發給學員時只提供講義、網址與帳號密碼。

## 目錄

```
compose.yaml          服務定義
.env.example          可調整的設定
proxy/Caddyfile       反向代理、IIS 標頭、存取紀錄
seed/                 資料庫結構與模擬資料產生器
common/labcommon/     共用：設定、資料庫、.ASPXAUTH 票據、SOAP 用戶端
services/sso/         校務單一入口、SSOGUID.asmx、管理後台
services/acade/       教務系統
services/www/         學校官網
toolbox/              攻擊端工作站（curl、ffuf、zeep、httpie）
solutions/            解題腳本
tests/e2e.py          端對端測試
scripts/              credentials、hosts、export-ca、reset
docs/                 講義與講師手冊
```

## 測試

```bash
tests/run.sh vulnerable   # 24 項：偵察面、錯誤回應、合法流程、攻擊鏈、藍隊後台
tests/run.sh patched      # 18 項：攻擊被擋、合法流程正常、GUID 一次性
solutions/run.sh          # 解題腳本，印出三面旗標
```

`tests/run.sh` 會暫時關閉驗證碼並切換模式，測完恢復 `.env` 的設定。

## 重置

```bash
scripts/reset.sh
```

刪除所有資料、紀錄、密鑰、CA 與 `workspace/` 內的檔案，重新產生相同的學校資料。沒有在 `.env` 指定的密碼與旗標會重新隨機產生。

## 安全注意事項

- 沒有 `.env` 時只綁定 `127.0.0.1`；`.env.example` 的正式部署設定會對外開放，建議用防火牆只開放給上課的來源 IP，課程結束後關閉。
- 服務容器與資料庫在 `internal` 網路，無法連外。
- 本環境刻意含有漏洞，不要部署在公開網路上。
