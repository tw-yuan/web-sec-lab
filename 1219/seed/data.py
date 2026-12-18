"""國立青嵐大學的固定資料：單位、行政人員、系所、課程目錄、公告。"""

# (unit_code, parent, name, name_en, kind, phone, location, intro, sort)
UNITS = [
    ("PRES", None, "校長室", "Office of the President", "admin", "037-361001", "行政大樓 5F", "綜理全校校務。", 1),
    ("AA", None, "教務處", "Office of Academic Affairs", "admin", "037-361101", "行政大樓 2F", "負責招生、註冊、課務、成績與學籍等教務業務。", 10),
    ("AA-REG", "AA", "註冊組", "Registration Division", "admin", "037-361110", "行政大樓 2F", "辦理學籍、成績、畢業資格審查與各式證明文件。", 11),
    ("AA-CRS", "AA", "課務組", "Curriculum Division", "admin", "037-361120", "行政大樓 2F", "辦理開課、排課、選課與教室調配。", 12),
    ("AA-GEN", "AA", "綜合業務組", "General Affairs Division", "admin", "037-361130", "行政大樓 2F", "辦理招生、教學評量與教學精進計畫。", 13),
    ("SA", None, "學生事務處", "Office of Student Affairs", "admin", "037-361201", "活動中心 2F", "照顧學生生活、社團與身心健康。", 20),
    ("SA-LIFE", "SA", "生活輔導組", "Student Life Division", "admin", "037-361210", "活動中心 2F", "請假、獎懲、兵役與賃居輔導。", 21),
    ("SA-ACT", "SA", "課外活動指導組", "Extracurricular Activities Division", "admin", "037-361220", "活動中心 3F", "社團輔導與學生會業務。", 22),
    ("SA-HEALTH", "SA", "衛生保健組", "Health Center", "admin", "037-361230", "活動中心 1F", "新生健檢、傷病處理與健康促進。", 23),
    ("GA", None, "總務處", "Office of General Affairs", "admin", "037-361301", "行政大樓 1F", "負責採購、營繕、出納、文書與校園環境。", 30),
    ("GA-GEN", "GA", "事務組", "General Services Division", "admin", "037-361310", "行政大樓 1F", "校園安全、車輛停車、場地借用與清潔維護。", 31),
    ("GA-DOC", "GA", "文書組", "Documentation Division", "admin", "037-361320", "行政大樓 1F", "公文收發、檔案管理與印信。", 32),
    ("GA-CASH", "GA", "出納組", "Cashier Division", "admin", "037-361330", "行政大樓 1F", "學雜費收繳、薪資發放與零用金。", 33),
    ("GA-BLD", "GA", "營繕組", "Construction and Maintenance Division", "admin", "037-361340", "行政大樓 B1", "校舍修繕與工程發包。", 34),
    ("GA-PROP", "GA", "保管組", "Property Management Division", "admin", "037-361350", "行政大樓 B1", "財產與宿舍管理。", 35),
    ("RD", None, "研究發展處", "Office of Research and Development", "admin", "037-361401", "綜合大樓 3F", "研究計畫、產學合作與校務研究。", 40),
    ("LIB", None, "圖書館", "Library", "admin", "037-361501", "圖資大樓", "館藏、電子資源與學習共享空間。", 50),
    ("CC", None, "計算機與網路中心", "Computer and Network Center", "admin", "037-361601", "圖資大樓 4F", "校園網路、校務資訊系統與資訊安全。", 60),
    ("CC-SYS", "CC", "系統發展組", "System Development Division", "admin", "037-361610", "圖資大樓 4F", "校務資訊系統開發、維護與單一登入整合。", 61),
    ("CC-NET", "CC", "網路管理組", "Network Division", "admin", "037-361620", "圖資大樓 4F", "校園骨幹網路、無線網路與 DNS。", 62),
    ("CC-SEC", "CC", "資訊安全組", "Information Security Division", "admin", "037-361630", "圖資大樓 4F", "資安事件通報應變、弱點管理與稽核。", 63),
    ("HR", None, "人事室", "Personnel Office", "admin", "037-361701", "行政大樓 3F", "", 70),
    ("ACC", None, "主計室", "Accounting Office", "admin", "037-361801", "行政大樓 3F", "", 80),
    ("ENG", None, "工學院", "College of Engineering", "academic", "037-362001", "工學大樓", "", 100),
    ("BIO", None, "生物資源學院", "College of Bioresources", "academic", "037-363001", "生資大樓", "", 110),
    ("HM", None, "人文及管理學院", "College of Humanities and Management", "academic", "037-364001", "人文大樓", "", 120),
]

# (dept_code, unit_code, college_unit, name, name_en, student_code, office_ext)
DEPARTMENTS = [
    ("CSIE", "D-CSIE", "ENG", "資訊工程學系", "Department of Computer Science and Information Engineering", "05", "2051"),
    ("EE", "D-EE", "ENG", "電機工程學系", "Department of Electrical Engineering", "04", "2041"),
    ("ME", "D-ME", "ENG", "機械與機電工程學系", "Department of Mechanical and Electro-Mechanical Engineering", "03", "2031"),
    ("CE", "D-CE", "ENG", "土木工程學系", "Department of Civil Engineering", "02", "2021"),
    ("HORT", "D-HORT", "BIO", "園藝學系", "Department of Horticulture", "11", "3011"),
    ("FOOD", "D-FOOD", "BIO", "食品科學系", "Department of Food Science", "13", "3031"),
    ("AE", "D-AE", "HM", "應用經濟與管理學系", "Department of Applied Economics and Management", "21", "4011"),
    ("FL", "D-FL", "HM", "外國語文學系", "Department of Foreign Languages and Literature", "22", "4021"),
]

# 固定行政人員。account_type, unit, user_id, 中文名, 英文名, 職稱, 分機, 業務職掌, acade 角色
STAFF = [
    ("faculty", "PRES", "kaocs", "高正勳", "Cheng-Hsun Kao", "校長", "1001", "綜理校務", []),
    ("staff", "PRES", "yehcy", "葉家瑜", "Chia-Yu Yeh", "秘書", "1002", "校長行程安排、校務會議幕僚作業", []),
    ("faculty", "AA", "changwy", "張文彥", "Wen-Yen Chang", "教務長", "1101", "綜理教務業務", []),
    ("staff", "AA", "suyh", "蘇映慧", "Ying-Hui Su", "秘書", "1102", "教務會議、教務處公文與經費控管", []),
    ("staff", "AA-REG", "wangsf", "王淑芬", "Shu-Fen Wang", "組長", "1111", "註冊組業務綜理、學位授予、畢業資格審核", ["REG"]),
    ("staff", "AA-REG", "linyt", "林雅婷", "Ya-Ting Lin", "專員", "1112", "學生成績登錄與管理、成績更正、歷年成績單核發、學分抵免", ["REG"]),
    ("staff", "AA-REG", "lichh", "李家豪", "Chia-Hao Li", "組員", "1113", "學籍異動（休學、退學、復學）、學生證、在學證明", []),
    ("staff", "AA-CRS", "huangcm", "黃志明", "Chih-Ming Huang", "組長", "1121", "課務組業務綜理、教師授課鐘點", ["CRS"]),
    ("staff", "AA-CRS", "wups", "吳佩珊", "Pei-Shan Wu", "組員", "1122", "開課與排課作業、選課系統設定、教室調配", ["CRS"]),
    ("staff", "AA-GEN", "tsaith", "蔡宗翰", "Tsung-Han Tsai", "組長", "1131", "招生業務、教學評量、教學精進計畫", []),
    ("faculty", "SA", "liangcj", "梁政傑", "Cheng-Chieh Liang", "學務長", "1201", "綜理學務業務", []),
    ("staff", "SA-LIFE", "liuch", "劉建宏", "Chien-Hung Liu", "組長", "1211", "學生請假、獎懲、兵役、賃居訪視", []),
    ("staff", "SA-ACT", "chengyw", "鄭雅文", "Ya-Wen Cheng", "組員", "1221", "社團輔導、學生會、場地借用審核", []),
    ("staff", "SA-HEALTH", "hsuml", "許美玲", "Mei-Ling Hsu", "護理師", "1231", "新生健康檢查、傷病處理、校園傳染病防治", []),
    ("faculty", "GA", "tingkc", "丁冠成", "Kuan-Cheng Ting", "總務長", "1301", "綜理總務業務", []),
    ("staff", "GA-GEN", "chiangkh", "江國華", "Kuo-Hua Chiang", "組長", "1311", "事務組業務綜理、校園安全、汽機車停車證核發", []),
    ("staff", "GA-GEN", "yangsh", "楊淑惠", "Shu-Hui Yang", "組員", "1312", "場地借用、清潔維護、公務車派遣", []),
    ("staff", "GA-DOC", "chouyc", "周怡君", "Yi-Chun Chou", "組員", "1321", "公文收發、檔案管理", []),
    ("staff", "GA-CASH", "kuoch", "郭俊宏", "Chun-Hung Kuo", "組長", "1331", "學雜費收繳、退費、薪資發放", []),
    ("staff", "GA-BLD", "tsengcc", "曾建志", "Chien-Chih Tseng", "技士", "1341", "校舍修繕、水電維護", []),
    ("staff", "GA-PROP", "liaomh", "廖美慧", "Mei-Hui Liao", "組員", "1351", "財產登錄盤點、學生宿舍管理", []),
    ("faculty", "RD", "hungwl", "洪偉倫", "Wei-Lun Hung", "研發長", "1401", "綜理研發業務", []),
    ("staff", "LIB", "yusc", "游淑娟", "Shu-Chuan Yu", "組員", "1511", "流通服務、館際合作", []),
    ("faculty", "CC", "hsiaocw", "蕭志偉", "Chih-Wei Hsiao", "主任", "1601", "綜理計網中心業務", []),
    ("staff", "CC-SYS", "chenyh", "陳彥宏", "Yen-Hung Chen", "組長", "1611", "校務資訊系統規劃維護、教務系統帳號權限管理、校園單一登入（SSO）子系統介接", ["SYS"]),
    ("staff", "CC-SYS", "laiky", "賴冠宇", "Kuan-Yu Lai", "工程師", "1612", "學務系統、總務財產系統維護", []),
    ("staff", "CC-NET", "hochh", "何俊賢", "Chun-Hsien Ho", "組長", "1621", "校園骨幹網路、無線網路、DNS 管理", []),
    ("staff", "CC-SEC", "hsiehml", "謝明倫", "Ming-Lun Hsieh", "組長", "1631", "資安事件通報應變、弱點掃描、單一登入稽核", []),
    ("staff", "HR", "lomh", "羅美華", "Mei-Hua Lo", "主任", "1701", "人事業務綜理", []),
    ("staff", "ACC", "chiencc", "簡志豪", "Chih-Hao Chien", "主任", "1801", "主計業務綜理", []),
]

# 系所課程目錄：(代碼, 名稱, 英文名, 學分, 類別, 建議年級, 學期 1/2)
CSIE_CATALOG = [
    ("CS1011", "計算機概論", "Introduction to Computer Science", 3, "必修", 1, 1),
    ("CS1021", "程式設計（一）", "Programming I", 3, "必修", 1, 1),
    ("CS1022", "程式設計（二）", "Programming II", 3, "必修", 1, 2),
    ("CS1031", "微積分（一）", "Calculus I", 3, "必修", 1, 1),
    ("CS1032", "微積分（二）", "Calculus II", 3, "必修", 1, 2),
    ("CS1042", "數位邏輯", "Digital Logic", 3, "必修", 1, 2),
    ("CS2011", "資料結構", "Data Structures", 3, "必修", 2, 1),
    ("CS2021", "離散數學", "Discrete Mathematics", 3, "必修", 2, 1),
    ("CS2031", "線性代數", "Linear Algebra", 3, "必修", 2, 1),
    ("CS2012", "演算法", "Algorithms", 3, "必修", 2, 2),
    ("CS2022", "計算機組織", "Computer Organization", 3, "必修", 2, 2),
    ("CS2042", "物件導向程式設計", "Object-Oriented Programming", 3, "選修", 2, 2),
    ("CS3011", "作業系統", "Operating Systems", 3, "必修", 3, 1),
    ("CS3021", "計算機網路", "Computer Networks", 3, "必修", 3, 1),
    ("CS3031", "資料庫系統", "Database Systems", 3, "選修", 3, 1),
    ("CS3041", "網頁程式設計", "Web Programming", 3, "選修", 3, 1),
    ("CS3051", "資訊安全概論", "Introduction to Information Security", 3, "選修", 3, 1),
    ("CS3012", "編譯器設計", "Compiler Design", 3, "選修", 3, 2),
    ("CS3022", "網路安全實務", "Network Security Practice", 3, "選修", 3, 2),
    ("CS3032", "軟體工程", "Software Engineering", 3, "必修", 3, 2),
    ("CS3042", "機器學習", "Machine Learning", 3, "選修", 3, 2),
    ("CS4011", "專題實作（一）", "Capstone Project I", 2, "必修", 4, 1),
    ("CS4021", "雲端運算", "Cloud Computing", 3, "選修", 4, 1),
    ("CS4031", "滲透測試與數位鑑識", "Penetration Testing and Digital Forensics", 3, "選修", 4, 1),
    ("CS4012", "專題實作（二）", "Capstone Project II", 2, "必修", 4, 2),
    ("CS4022", "分散式系統", "Distributed Systems", 3, "選修", 4, 2),
]

GENERIC_TOPICS = {
    "EE": ["電路學", "電子學", "訊號與系統", "電磁學", "控制系統", "通訊原理", "嵌入式系統", "電力電子", "數位訊號處理", "半導體元件", "微處理機", "電機機械"],
    "ME": ["靜力學", "動力學", "材料力學", "熱力學", "流體力學", "機械設計", "自動控制", "機構學", "機電整合", "製造程序", "振動學", "電腦輔助設計"],
    "CE": ["工程圖學", "測量學", "結構學", "土壤力學", "鋼筋混凝土", "水文學", "營建管理", "基礎工程", "交通工程", "鋼結構設計", "工程地質", "防災工程"],
    "HORT": ["園藝學", "植物學", "作物生理", "果樹學", "蔬菜學", "花卉學", "設施園藝", "植物保護", "景觀設計", "園產品處理", "土壤肥料", "植物育種"],
    "FOOD": ["食品化學", "食品微生物", "食品加工", "食品分析", "營養學", "食品衛生安全", "食品工程", "生物化學", "發酵學", "食品法規", "感官品評", "食品包裝"],
    "AE": ["經濟學", "會計學", "統計學", "管理學", "財務管理", "行銷管理", "計量經濟", "農業經濟", "國際貿易", "資訊管理", "投資學", "產業分析"],
    "FL": ["英文作文", "英語會話", "英國文學", "美國文學", "語言學概論", "翻譯", "西洋文學概論", "英語語音學", "商用英文", "第二語言習得", "日文", "口譯"],
}

GENERAL_ED = [
    ("GE1101", "大學國文", "College Chinese", 2, "通識"),
    ("GE1102", "大一英文", "Freshman English", 2, "通識"),
    ("GE2101", "藝術與生活", "Art and Life", 2, "通識"),
    ("GE2102", "憲法與人權", "Constitution and Human Rights", 2, "通識"),
    ("GE2103", "永續發展與環境", "Sustainability and Environment", 2, "通識"),
    ("GE2104", "AI 時代的資訊素養", "Information Literacy in the AI Era", 2, "通識"),
]

ROOMS = ["工學 101", "工學 205", "工學 307", "生資 112", "生資 210", "人文 301", "人文 402", "綜合 501", "電腦教室 A", "電腦教室 B"]
WEEKDAYS = "一二三四五"

NEWS = [
    ("AA-CRS", "教務", "115學年度第2學期初選開放公告", "115學年度第2學期初選開放時間如下，請同學於期限內登入教務系統完成選課，逾期不予受理。各系必修課程已由系統預選，請自行確認。如有衝堂或擋修問題，請洽各系辦公室。"),
    ("AA-REG", "教務", "115學年度第1學期期末成績登錄時程", "請授課教師於期末考後兩週內至教務系統完成成績登錄並送出。成績送出後如需更正，須填寫成績更正申請表經系主任、院長核章後送註冊組辦理。"),
    ("AA-REG", "教務", "申請歷年成績單及在學證明線上服務上線", "即日起同學可透過教務系統線上申請歷年成績單（中、英文）及在學證明，繳費後於三個工作天內至註冊組領取。"),
    ("CC-SYS", "資訊", "校務單一入口系統維護公告", "為提升服務品質，校務單一入口（SSO）將於本週六 08:00–12:00 進行系統更新，維護期間各子系統將暫停登入服務，造成不便敬請見諒。"),
    ("CC-SEC", "資訊", "近期釣魚郵件提醒", "近期有不明人士冒用本中心名義寄送「信箱容量已滿」通知信，請勿點擊信中連結或輸入帳號密碼。本中心不會以 Email 要求您提供密碼。"),
    ("CC-NET", "資訊", "宿舍網路骨幹設備更換", "學生宿舍網路骨幹交換機將於下週三凌晨更換，預計中斷 30 分鐘。"),
    ("GA-GEN", "總務", "場地借用改採線上申請", "即日起本校會議室、禮堂及運動場地借用一律改採線上申請，請登入校務單一入口後點選「場地借用系統」。借用辦法與收費標準請於系統內「借用辦法與表單下載」查閱。"),
    ("GA-GEN", "總務", "115學年度汽機車停車證申請", "教職員工生停車證受理申請中，請至校務單一入口登入停車管理系統填寫申請。"),
    ("GA-PROP", "總務", "寒假期間宿舍留宿登記", "寒假期間如需留宿，請於期限內向保管組登記。"),
    ("SA-LIFE", "學務", "學生請假系統操作說明", "學生請假請一律透過線上系統辦理，公假須檢附相關證明。"),
    ("SA-HEALTH", "學務", "流感疫苗校園接種", "本校將於活動中心辦理流感疫苗接種，請攜帶健保卡。"),
    ("RD", "研發", "大專學生研究計畫校內說明會", "說明會將介紹申請流程與歷年得獎經驗，歡迎同學踴躍參加。"),
    ("LIB", "圖書", "期末考週延長開館", "期末考週圖書館延長開館至晚間 12 點。"),
]

SSO_INTEGRATION_DOC = """\
本文件提供委外廠商與校內各單位開發之子系統，串接「校務單一入口」使用。若有疑問請洽計算機與網路中心系統發展組（分機 1611）。

## 一、登入流程

1. 使用者於 `https://sso.{domain}/Portal/Login.aspx` 以全校統一帳號登入。
2. 使用者點選子系統圖示後，入口網站呼叫 `GetGUIDValue` 為該使用者產生一組 GUID，並將瀏覽器導向子系統登入頁：
   `https://<子系統>/Login.aspx?GUID=<GUID>`
3. 子系統以 `GetUserIdByGUID` 反查 GUID 對應之帳號。
4. 反查成功後，子系統自行建立使用者登入狀態。

GUID 有效時間為 2 分鐘，逾時請使用者重新由入口網站進入。

## 二、Web Service

| 項目 | 內容 |
|---|---|
| 服務位址 | `https://sso.{domain}/SSOWS/SSOGUID.asmx` |
| WSDL | `https://sso.{domain}/SSOWS/SSOGUID.asmx?WSDL` |
| 協定 | SOAP 1.1 / SOAP 1.2 |
| 命名空間 | `http://tempuri.org/` |

| 方法 | 參數 | 說明 |
|---|---|---|
| `GetGUIDValue` | `strUserId` | 產生 GUID（入口網站使用） |
| `GetUserIdByGUID` | `strGUID`、`strAudience` | 以 GUID 反查帳號；查無或逾時回傳空字串 |
| `AuthenticateUser` | `strUserId`、`strPassword` | 驗證帳號密碼，回傳 `OK`、`FAIL`、`LOCKED`、`DISABLED` |
| `GetUserProfile` | `strUserId` | 取得姓名、身分別、單位、職稱 |

子系統呼叫時須於 SOAP Header 帶入 `AuthHeader`（`ClientId`、`ClientSecret`），請以公文向計網中心申請介接帳號。

```xml
<soap:Header>
  <AuthHeader xmlns="http://tempuri.org/">
    <ClientId>申請取得之 ClientId</ClientId>
    <ClientSecret>申請取得之 ClientSecret</ClientSecret>
  </AuthHeader>
</soap:Header>
```

## 三、帳號格式

- 學生：學號（英文字母小寫），例如 `b11305001`
- 教職員：姓氏拼音全拼 ＋ 名字拼音字首（依護照英文姓名），例如王小明為 `wanghm`（重複者加數字）

## 四、版本紀錄

| 版本 | 日期 | 說明 |
|---|---|---|
| v2.3 | 113/09/02 | 新增 `strAudience` 參數 |
| v2.2 | 111/03/15 | 新增 `GetUserProfile` |
| v2.0 | 108/07/01 | 改為 Web Service 介接，停用舊版 DB Link |
"""

ACCOUNT_DOC = """\
## 帳號

本校教職員工生使用「全校統一帳號」登入各項資訊服務（校務單一入口、電子郵件、無線網路、教務系統）。

- 學生帳號為學號，Email 為 `學號@{domain}`。
- 教職員帳號於報到時由人事室通知計網中心開通，Email 為 `帳號@{domain}`。

## 密碼

- 新生與新進人員的初始密碼以書面通知，首次登入請立即變更。
- 密碼連續輸入錯誤 5 次將鎖定 15 分鐘。
- 忘記密碼請攜帶證件至圖資大樓 4F 服務台辦理。
"""
