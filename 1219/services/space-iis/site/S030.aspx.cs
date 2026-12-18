using System;

public partial class S030Page : BasePage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        gvDocs.DataSource = Db.Query(
            "SELECT title, file_name, substr(uploaded_at, 1, 10) AS uploaded_date FROM documents ORDER BY uploaded_at DESC");
        gvDocs.DataBind();
    }
}
