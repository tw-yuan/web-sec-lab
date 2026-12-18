using System;
using System.Collections.Generic;
using System.Configuration;
using System.Web;
using System.Web.UI;

public partial class LoginPage : Page
{
    protected void Page_Load(object sender, EventArgs e)
    {
        lnkSso.NavigateUrl = ConfigurationManager.AppSettings["SsoPortalUrl"];

        string raw = Request.QueryString["GUID"];
        if (raw == null) return;

        Guid parsed;
        if (!Guid.TryParse(raw.Trim(), out parsed))
        {
            Log(null, raw, false, "GUID 格式錯誤");
            Alert("GUID資料型態錯誤!");
            return;
        }
        string guid = parsed.ToString("D");

        string userId;
        Dictionary<string, string> profile;
        try
        {
            // 舊版介接程式不帶 strAudience；修補後指定本系統
            userId = SsoClient.GetUserIdByGuid(guid, BasePage.IsPatched ? "SPACE" : "");
            if (userId == "")
            {
                Log(null, guid, false, "GUID 查無或逾時");
                Alert("Timeout Error!");
                return;
            }
            profile = SsoClient.GetUserProfile(userId);
        }
        catch (Exception ex)
        {
            Log(null, guid, false, "單一登入介接失敗：" + ex.Message);
            Alert("單一登入服務暫時無法使用，請稍後再試!");
            return;
        }

        if (profile == null || (BasePage.IsPatched && profile["Status"] != "active"))
        {
            Log(userId, guid, false, "查無使用者資料");
            Alert("查無使用者資料!");
            return;
        }

        Session["UserId"] = profile["UserId"];
        Session["UserName"] = profile["DisplayName"];
        Session["AccountType"] = profile["AccountType"];
        Session["UnitCode"] = profile["UnitCode"];
        Session["UnitName"] = profile["UnitName"];

        Db.Execute(
            "INSERT INTO users (user_id, display_name, account_type, unit_code, unit_name, title, last_login)" +
            " VALUES (@p0, @p1, @p2, @p3, @p4, @p5, @p6)" +
            " ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name, account_type=excluded.account_type," +
            " unit_code=excluded.unit_code, unit_name=excluded.unit_name, title=excluded.title, last_login=excluded.last_login",
            profile["UserId"], profile["DisplayName"], profile["AccountType"], profile["UnitCode"],
            profile["UnitName"], profile["Title"], Db.NowText);
        Log(profile["UserId"], guid, true, null);
        Response.Redirect("Default.aspx");
    }

    void Alert(string message)
    {
        litScript.Text = "<script type=\"text/javascript\">alert('" + HttpUtility.JavaScriptStringEncode(message) + "');</script>";
    }

    void Log(string userId, string guid, bool success, string reason)
    {
        Db.Execute(
            "INSERT INTO login_log (ts, user_id, guid, client_ip, user_agent, success, reason) VALUES (@p0, @p1, @p2, @p3, @p4, @p5, @p6)",
            Db.NowText, userId, guid.Length > 64 ? guid.Substring(0, 64) : guid, Request.UserHostAddress,
            Request.UserAgent, success ? 1 : 0, reason);
    }
}
