<%@ Page Language="C#" AutoEventWireup="true" CodeFile="login.aspx.cs" Inherits="LoginPage" EnableViewState="false" %>
<!DOCTYPE html>
<html lang="zh-Hant-TW">
<head runat="server">
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>登入 - 總務處場地借用管理系統</title>
    <link rel="stylesheet" href="Content/site.css" />
</head>
<body class="login">
    <form id="form1" runat="server">
        <div class="login-box">
            <img src="Images/nclu-logo.svg" alt="" width="72" height="72" />
            <h1>總務處場地借用管理系統</h1>
            <p class="school">國立青嵐大學</p>
            <asp:HyperLink ID="lnkSso" runat="server" CssClass="btn-primary" Text="由校務單一入口登入" />
        </div>
        <asp:Literal ID="litScript" runat="server" />
    </form>
</body>
</html>
