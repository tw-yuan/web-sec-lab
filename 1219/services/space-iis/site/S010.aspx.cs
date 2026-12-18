using System;
using System.Data;
using System.Globalization;
using System.Web.UI.WebControls;

public partial class S010Page : BasePage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        gvVenues.DataSource = Db.Query(
            "SELECT code, name, location, capacity, equipment, fee," +
            " CASE is_open WHEN 1 THEN '開放' ELSE '暫停借用' END AS open_text FROM venues ORDER BY code");
        gvVenues.DataBind();

        if (IsPostBack) return;
        foreach (DataRow r in Db.Query("SELECT venue_id, code, name FROM venues WHERE is_open = 1 ORDER BY code").Rows)
            ddlVenue.Items.Add(new ListItem(r["code"] + " " + r["name"], r["venue_id"].ToString()));
        for (int m = 8 * 60; m <= 22 * 60; m += 30)
        {
            string t = (m / 60).ToString("00") + ":" + (m % 60).ToString("00");
            if (m < 22 * 60) ddlStart.Items.Add(t);
            if (m > 8 * 60) ddlEnd.Items.Add(t);
        }
        ddlStart.SelectedValue = "09:00";
        ddlEnd.SelectedValue = "12:00";
        txtDate.Text = Db.Now.AddDays(7).ToString("yyyy-MM-dd");
    }

    bool TryDate(out DateTime date)
    {
        return DateTime.TryParseExact(txtDate.Text.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture,
            DateTimeStyles.None, out date);
    }

    void ShowDay(long venueId, string date)
    {
        var venue = Db.One("SELECT name FROM venues WHERE venue_id = @p0", venueId);
        if (venue == null) return;
        pnlDay.Visible = true;
        litDayTitle.Text = Server.HtmlEncode(venue["name"] + "　" + date + " 借用情形");
        gvDay.DataSource = Db.Query(
            "SELECT b.start_time || '–' || b.end_time AS time_range, COALESCE(u.unit_name, '') AS unit_name, b.status" +
            " FROM bookings b LEFT JOIN users u ON u.user_id = b.user_id" +
            " WHERE b.venue_id = @p0 AND b.use_date = @p1 AND b.status IN ('待審核', '核准') ORDER BY b.start_time",
            venueId, date);
        gvDay.DataBind();
    }

    protected void btnQuery_Click(object sender, EventArgs e)
    {
        DateTime date;
        long venueId;
        if (!TryDate(out date) || !long.TryParse(ddlVenue.SelectedValue, out venueId))
        {
            Swal("請選擇場地與日期");
            return;
        }
        ShowDay(venueId, date.ToString("yyyy-MM-dd"));
    }

    protected void btnApply_Click(object sender, EventArgs e)
    {
        DateTime date;
        long venueId;
        int attendees;
        string start = ddlStart.SelectedValue, end = ddlEnd.SelectedValue;
        string purpose = txtPurpose.Text.Trim();

        if (!long.TryParse(ddlVenue.SelectedValue, out venueId)) { Swal("請選擇場地"); return; }
        if (!TryDate(out date)) { Swal("請輸入正確的使用日期"); return; }
        if (date.Date <= Db.Now.Date) { Swal("請至少於使用日前一天提出申請"); return; }
        if (date.Date > Db.Now.Date.AddDays(120)) { Swal("僅受理 120 天內的借用申請"); return; }
        if (string.CompareOrdinal(start, end) >= 0) { Swal("結束時間必須晚於開始時間"); return; }
        if (purpose.Length == 0) { Swal("請填寫用途"); return; }
        if (!int.TryParse(txtAttendees.Text.Trim(), out attendees) || attendees <= 0) { Swal("請填寫預估人數"); return; }

        var venue = Db.One("SELECT name, capacity, is_open FROM venues WHERE venue_id = @p0", venueId);
        if (venue == null || Convert.ToInt64(venue["is_open"]) != 1) { Swal("此場地暫停借用"); return; }
        if (attendees > Convert.ToInt64(venue["capacity"])) { Swal("預估人數超過場地容納人數"); return; }

        string day = date.ToString("yyyy-MM-dd");
        long clash = Convert.ToInt64(Db.Scalar(
            "SELECT COUNT(*) FROM bookings WHERE venue_id = @p0 AND use_date = @p1 AND status IN ('待審核', '核准')" +
            " AND start_time < @p3 AND end_time > @p2", venueId, day, start, end));
        if (clash > 0)
        {
            ShowDay(venueId, day);
            Swal("該時段已有其他申請，請改選其他時段");
            return;
        }

        Db.Execute(
            "INSERT INTO bookings (venue_id, user_id, use_date, start_time, end_time, purpose, attendees, status, created_at)" +
            " VALUES (@p0, @p1, @p2, @p3, @p4, @p5, @p6, '待審核', @p7)",
            venueId, UserId, day, start, end, purpose, attendees, Db.NowText);
        txtPurpose.Text = "";
        txtAttendees.Text = "";
        ShowDay(venueId, day);
        Swal("申請已送出，請等候總務處審核");
    }
}
