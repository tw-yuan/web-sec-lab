# NCLU SSO Lab

以 docker compose 部署的資安實務教學環境。Lab 重建一個真實發生過的認證繞過漏洞：校務單一入口的 SOAP 服務 `GetGUIDValue` 可以被匿名呼叫，教務系統又無條件信任 GUID 反查的結果，外部攻擊者只要知道一個教職員帳號名稱，就能不用密碼登入教務系統。

情境學校是虛構的「國立青嵐大學」（`nclu.edu.test`），校名、網域、人員、帳號與 IP 都不對應任何真實學校。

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
| 學校官網 | `https://www.nclu.edu.test/` | 最新消息、行政與學術單位、人員名錄、計網中心文件 |
| 校務單一入口 | `https://sso.nclu.edu.test/Portal/Login.aspx` | 帳密＋驗證碼登入、帳號鎖定、我的系統、變更密碼、登入紀錄 |
| SSO Web Service | `https://sso.nclu.edu.test/SSOWS/SSOGUID.asmx` | ASMX 說明頁、WSDL、SOAP 1.1／1.2 |
| SSO 管理後台 | `https://sso.nclu.edu.test/Admin/Default.aspx` | GUID 簽發紀錄、Web Service 呼叫紀錄、登入紀錄、帳號管理 |
| 教務系統 | `https://acade.nclu.edu.test/NCLU/Login.aspx` | 學生（學籍、課表、成績、加退選）、教師（成績登錄）、註冊組（成績維護）、課務組（開課）、系統管理（權限、Session、參數） |

模擬資料：777 個帳號（680 名學生，8 個學系與通識教育中心的教師，以及行政人員）、6 個學期、366 門課、約 7,400 筆修課與成績紀錄，以及兩週的正常登入紀錄作為藍隊的比對基準。

## 快速開始

需求：Docker Engine 24 以上、Docker Compose v2、2 CPU、2 GB 記憶體。

```bash
docker compose up -d --build
sudo scripts/hosts.sh          # 主機名 → 127.0.0.1
scripts/credentials.sh         # 學員與藍隊帳號的密碼、三面旗標（第一次啟動時隨機產生）
```

瀏覽器先下載 `http://ca.nclu.edu.test/root.crt` 匯入為受信任的根憑證（Burp 也要匯入），再開啟 `https://www.nclu.edu.test/`。攻擊端工作站：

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

- 預設只綁定 `127.0.0.1`。教室共用時改 `LAB_BIND=0.0.0.0`，並確認只在教室網路開放。
- 服務容器與資料庫在 `internal` 網路，無法連外。
- 本環境刻意含有漏洞，不要部署在公開網路上。
