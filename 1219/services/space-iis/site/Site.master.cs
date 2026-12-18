using System;
using System.Web;
using System.Web.UI;

public partial class SiteMaster : MasterPage
{
    protected void Page_Load(object sender, EventArgs e)
    {
        Page.Title = Page.Title + " - 總務處場地借用管理系統";
        var page = Page as BasePage;
        if (page == null) return;
        string type = page.AccountType == "student" ? "學生" : page.AccountType == "faculty" ? "教師" : "職員";
        litUser.Text = HttpUtility.HtmlEncode(page.UnitName + "　" + page.UserName + "（" + type + "）");
        phManage.Visible = page.CanManage();
    }
}
