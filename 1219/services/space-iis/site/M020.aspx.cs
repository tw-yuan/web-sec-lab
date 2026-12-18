using System;
using System.Data;
using System.Web.UI.WebControls;

public partial class M020Page : ManagePage
{
    const string Select =
        "SELECT b.booking_id, b.use_date, b.start_time || '–' || b.end_time AS time_range, v.name AS venue_name," +
        " COALESCE(u.unit_name || ' ' || u.display_name, b.user_id) AS applicant, b.purpose, b.attendees, b.created_at," +
        " b.status, COALESCE(b.reviewed_by, '') AS reviewed_by, COALESCE(b.reviewed_at, '') AS reviewed_at," +
        " COALESCE(b.review_note, '') AS review_note" +
        " FROM bookings b JOIN venues v ON v.venue_id = b.venue_id LEFT JOIN users u ON u.user_id = b.user_id";

    protected void Page_Load(object sender, EventArgs e)
    {
        if (!IsPostBack) Bind();
    }

    void Bind()
    {
        gvPending.DataSource = Db.Query(Select + " WHERE b.status = '待審核' ORDER BY b.use_date, b.start_time");
        gvPending.DataBind();
        gvDone.DataSource = Db.Query(Select + " WHERE b.status IN ('核准', '駁回') ORDER BY b.reviewed_at DESC LIMIT 20");
        gvDone.DataBind();
    }

    protected void gvPending_RowCommand(object sender, GridViewCommandEventArgs e)
    {
        if (e.CommandName != "Approve" && e.CommandName != "Reject") return;
        long id = Convert.ToInt64(e.CommandArgument);
        DataRow b = Db.One("SELECT * FROM bookings WHERE booking_id = @p0 AND status = '待審核'", id);
        if (b == null) { Bind(); Swal("這筆申請已被處理"); return; }

        string result = "駁回";
        if (e.CommandName == "Approve")
        {
            long clash = Convert.ToInt64(Db.Scalar(
                "SELECT COUNT(*) FROM bookings WHERE venue_id = @p0 AND use_date = @p1 AND status = '核准'" +
                " AND start_time < @p3 AND end_time > @p2 AND booking_id <> @p4",
                b["venue_id"], b["use_date"], b["start_time"], b["end_time"], id));
            if (clash > 0) { Bind(); Swal("該時段已核准其他申請"); return; }
            result = "核准";
        }
        Db.Execute(
            "UPDATE bookings SET status = @p0, reviewed_by = @p1, reviewed_at = @p2, review_note = @p3 WHERE booking_id = @p4 AND status = '待審核'",
            result, UserId, Db.NowText, txtNote.Text.Trim(), id);
        txtNote.Text = "";
        Bind();
        Swal("已" + result + "申請 #" + id);
    }
}
