using System;
using System.Web.UI.WebControls;

public partial class S020Page : BasePage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        if (!IsPostBack) Bind();
    }

    void Bind()
    {
        gvMine.DataSource = Db.Query(
            "SELECT b.booking_id, b.use_date, b.start_time || '–' || b.end_time AS time_range, v.name AS venue_name," +
            " b.purpose, b.attendees, b.status, COALESCE(b.review_note, '') AS review_note" +
            " FROM bookings b JOIN venues v ON v.venue_id = b.venue_id" +
            " WHERE b.user_id = @p0 ORDER BY b.booking_id DESC", UserId);
        gvMine.DataBind();
    }

    protected void gvMine_RowCommand(object sender, GridViewCommandEventArgs e)
    {
        if (e.CommandName != "CancelBooking") return;
        long id;
        if (!long.TryParse(Convert.ToString(e.CommandArgument), out id)) return;
        int n = Db.Execute(
            "UPDATE bookings SET status = '取消' WHERE booking_id = @p0 AND user_id = @p1 AND status = '待審核'",
            id, UserId);
        Bind();
        Swal(n > 0 ? "申請已取消" : "這筆申請無法取消");
    }
}
