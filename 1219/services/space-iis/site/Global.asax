<%@ Application Language="C#" %>
<script runat="server">
    void Application_BeginRequest(object sender, EventArgs e)
    {
        // 與 IIS 相同，.aspx 回應帶上 charset
        if (Request.Path.EndsWith(".aspx", StringComparison.OrdinalIgnoreCase))
            Response.Charset = "utf-8";
    }
</script>
