using System;
using System.Data;
using System.Web.UI.WebControls;

public partial class M010Page : ManagePage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        if (!IsPostBack) Bind();
    }

    void Bind()
    {
        gvVenues.DataSource = Db.Query(
            "SELECT venue_id, code, name, location, capacity, equipment, fee," +
            " CASE is_open WHEN 1 THEN '是' ELSE '否' END AS open_text FROM venues ORDER BY code");
        gvVenues.DataBind();
        litMode.Text = Hid_VenueId.Value == "" ? "（新增）" : "（編輯 " + Server.HtmlEncode(txtCode.Text) + "）";
    }

    protected void gvVenues_RowCommand(object sender, GridViewCommandEventArgs e)
    {
        if (e.CommandName != "EditVenue") return;
        DataRow r = Db.One("SELECT * FROM venues WHERE venue_id = @p0", Convert.ToInt64(e.CommandArgument));
        if (r == null) return;
        Hid_VenueId.Value = r["venue_id"].ToString();
        txtCode.Text = (string)r["code"];
        txtName.Text = (string)r["name"];
        txtLocation.Text = (string)r["location"];
        txtCapacity.Text = r["capacity"].ToString();
        txtEquipment.Text = r["equipment"] as string ?? "";
        txtFee.Text = r["fee"].ToString();
        chkOpen.Checked = Convert.ToInt64(r["is_open"]) == 1;
        Bind();
    }

    protected void But_New_Click(object sender, EventArgs e)
    {
        Hid_VenueId.Value = "";
        txtCode.Text = txtName.Text = txtLocation.Text = txtCapacity.Text = txtEquipment.Text = txtFee.Text = "";
        chkOpen.Checked = true;
        Bind();
    }

    protected void But_Save_Click(object sender, EventArgs e)
    {
        int capacity, fee;
        string code = txtCode.Text.Trim(), name = txtName.Text.Trim(), location = txtLocation.Text.Trim();
        if (code == "" || name == "" || location == "") { Swal("代碼、名稱、位置為必填"); Bind(); return; }
        if (!int.TryParse(txtCapacity.Text.Trim(), out capacity) || capacity <= 0) { Swal("容納人數格式錯誤"); Bind(); return; }
        if (!int.TryParse(txtFee.Text.Trim(), out fee) || fee < 0) { Swal("收費格式錯誤"); Bind(); return; }

        try
        {
            if (Hid_VenueId.Value == "")
            {
                Db.Execute(
                    "INSERT INTO venues (code, name, location, capacity, equipment, fee, is_open) VALUES (@p0, @p1, @p2, @p3, @p4, @p5, @p6)",
                    code, name, location, capacity, txtEquipment.Text.Trim(), fee, chkOpen.Checked ? 1 : 0);
            }
            else
            {
                Db.Execute(
                    "UPDATE venues SET code = @p0, name = @p1, location = @p2, capacity = @p3, equipment = @p4, fee = @p5, is_open = @p6" +
                    " WHERE venue_id = @p7",
                    code, name, location, capacity, txtEquipment.Text.Trim(), fee, chkOpen.Checked ? 1 : 0,
                    Convert.ToInt64(Hid_VenueId.Value));
            }
        }
        catch (Mono.Data.Sqlite.SqliteException)
        {
            Swal("場地代碼重複");
            Bind();
            return;
        }
        Swal("已存檔完成!!");
        But_New_Click(sender, e);
    }
}
