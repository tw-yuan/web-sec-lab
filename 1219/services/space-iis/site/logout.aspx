<%@ Page Language="C#" EnableViewState="false" %>
<script runat="server">
    protected void Page_Load(object sender, EventArgs e)
    {
        Session.Abandon();
        Response.Redirect("login.aspx");
    }
</script>
