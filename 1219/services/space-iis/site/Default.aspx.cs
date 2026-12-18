using System;

public partial class DefaultPage : BasePage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        gvMine.DataSource = Db.Query(
            "SELECT b.use_date, b.start_time || '–' || b.end_time AS time_range, v.name AS venue_name, b.purpose, b.status" +
            " FROM bookings b JOIN venues v ON v.venue_id = b.venue_id" +
            " WHERE b.user_id = @p0 ORDER BY b.use_date DESC, b.start_time DESC LIMIT 5", UserId);
        gvMine.DataBind();

        rptDocs.DataSource = Db.Query("SELECT title, file_name, uploaded_at FROM documents ORDER BY uploaded_at DESC LIMIT 5");
        rptDocs.DataBind();

        if (CanManage())
        {
            long pending = Convert.ToInt64(Db.Scalar("SELECT COUNT(*) FROM bookings WHERE status = '待審核'"));
            pnlPending.Visible = pending > 0;
            litPending.Text = pending.ToString();
        }
    }
}
