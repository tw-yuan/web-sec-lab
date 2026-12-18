INSERT INTO venues (code, name, location, capacity, equipment, fee, is_open) VALUES
 ('A101', '國際會議廳', '綜合大樓 1F', 280, '投影機、音響、同步口譯設備、講台', 6000, 1),
 ('A201', '第一會議室', '行政大樓 2F', 40, '投影機、視訊會議設備', 1000, 1),
 ('A202', '第二會議室', '行政大樓 2F', 24, '電視螢幕、白板', 800, 1),
 ('A301', '第三會議室', '行政大樓 3F', 18, '電視螢幕', 600, 1),
 ('B001', '活動中心大禮堂', '活動中心 1F', 600, '舞台燈光、音響、投影機', 8000, 1),
 ('B201', '活動中心多功能教室', '活動中心 2F', 80, '投影機、木地板、鏡牆', 1500, 1),
 ('C101', '體育館羽球場', '體育館 1F', 120, '羽球網柱 6 組', 1200, 1),
 ('C201', '體育館韻律教室', '體育館 2F', 50, '音響、鏡牆', 800, 1),
 ('L401', '圖資大樓研討室', '圖資大樓 4F', 30, '投影機、白板', 0, 1),
 ('L402', '圖資大樓電腦教室', '圖資大樓 4F', 60, '電腦 60 台、廣播教學系統', 3000, 0);

INSERT INTO documents (title, file_name, orig_name, uploaded_by, uploaded_at) VALUES
 ('國立青嵐大學場地借用辦法（115年3月修正）', 'k7d2m9qx4a.pdf', '場地借用辦法_1150312.pdf', 'yangsh', '2026-03-12 10:21:00'),
 ('場地收費標準', 'p3w8e1rt6b.pdf', '場地收費標準.pdf', 'yangsh', '2026-03-12 10:24:00'),
 ('場地借用申請表（紙本）', 'z5n0c2hv8j.pdf', '場地借用申請表.pdf', 'chiangkh', '2025-09-01 09:05:00');

INSERT INTO bookings (venue_id, user_id, use_date, start_time, end_time, purpose, attendees, status, created_at, reviewed_by, reviewed_at, review_note) VALUES
 (1, 'tsaith', date('now', '+8 hours', '+12 days'), '09:00', '17:00', '115學年度大學入學招生說明會', 220, '核准', datetime('now', '+8 hours', '-6 days'), 'yangsh', datetime('now', '+8 hours', '-5 days'), NULL),
 (2, 'suyh', date('now', '+8 hours', '+3 days'), '14:00', '16:00', '教務會議', 30, '核准', datetime('now', '+8 hours', '-4 days'), 'yangsh', datetime('now', '+8 hours', '-4 days'), NULL),
 (5, 'chengyw', date('now', '+8 hours', '+20 days'), '18:00', '21:30', '學生會期末晚會', 450, '待審核', datetime('now', '+8 hours', '-2 days'), NULL, NULL, NULL),
 (7, 'b11305027', date('now', '+8 hours', '+5 days'), '18:00', '20:00', '資工系羽球隊練習', 24, '待審核', datetime('now', '+8 hours', '-1 days'), NULL, NULL, NULL),
 (9, 'b11305018', date('now', '+8 hours', '+7 days'), '13:00', '15:00', '專題討論', 6, '待審核', datetime('now', '+8 hours', '-1 days'), NULL, NULL, NULL),
 (6, 'liuch', date('now', '+8 hours', '-10 days'), '10:00', '12:00', '賃居安全宣導', 60, '核准', datetime('now', '+8 hours', '-20 days'), 'chiangkh', datetime('now', '+8 hours', '-19 days'), NULL),
 (3, 'hochh', date('now', '+8 hours', '+2 days'), '10:00', '11:00', '網路設備廠商會議', 8, '駁回', datetime('now', '+8 hours', '-3 days'), 'yangsh', datetime('now', '+8 hours', '-3 days'), '該時段已安排設備維修');
