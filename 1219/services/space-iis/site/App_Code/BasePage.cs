using System;
using System.Configuration;
using System.Web;
using System.Web.UI;

/// <summary>需要登入的頁面。Session 沒有使用者就回逾時並導回登入頁。</summary>
public class BasePage : Page
{
    public static bool IsPatched
    {
        get { return (ConfigurationManager.AppSettings["LabMode"] ?? "") == "patched"; }
    }

    public string UserId { get { return Session["UserId"] as string; } }
    public string UserName { get { return Session["UserName"] as string; } }
    public string AccountType { get { return Session["AccountType"] as string; } }
    public string UnitCode { get { return Session["UnitCode"] as string; } }
    public string UnitName { get { return Session["UnitName"] as string; } }

    /// <summary>
    /// 可否使用 M 系列管理功能。
    /// 原系統只檢查「是不是教職員」，修補後限總務處事務組。
    /// </summary>
    public bool CanManage()
    {
        if (IsPatched) return UnitCode == "GA-GEN";
        return AccountType == "faculty" || AccountType == "staff";
    }

    protected override void OnInit(EventArgs e)
    {
        if (string.IsNullOrEmpty(UserId))
        {
            Abort("連線逾時，請重新由校務單一入口登入!", "login.aspx");
            return;
        }
        ViewStateUserKey = Session.SessionID;
        base.OnInit(e);
    }

    /// <summary>輸出 alert 後導頁，並結束這次請求。</summary>
    protected void Abort(string message, string target)
    {
        Response.Clear();
        Response.ContentType = "text/html";
        Response.Write("<script type=\"text/javascript\">alert('" + HttpUtility.JavaScriptStringEncode(message)
                       + "');top.location.href='" + target + "';</script>");
        Response.End();
    }

    /// <summary>頁面載入後跳出 SweetAlert 訊息。</summary>
    protected void Swal(string message)
    {
        ClientScript.RegisterStartupScript(GetType(), "swal",
            "swal('" + HttpUtility.JavaScriptStringEncode(message) + "');", true);
    }
}

/// <summary>管理頁（M 系列）。</summary>
public class ManagePage : BasePage
{
    protected override void OnInit(EventArgs e)
    {
        base.OnInit(e);
        if (!CanManage())
            Abort("您沒有使用此功能的權限", "Default.aspx");
    }
}
