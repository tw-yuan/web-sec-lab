<%@ Page Title="首頁" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="Default.aspx.cs" Inherits="DefaultPage" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>首頁</h2>
    <asp:Panel ID="pnlPending" runat="server" CssClass="notice" Visible="false">
        目前有 <asp:Literal ID="litPending" runat="server" /> 筆借用申請待審核。<a href="M020.aspx">前往審核</a>
    </asp:Panel>

    <h3>我的近期申請</h3>
    <asp:GridView ID="gvMine" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        EmptyDataText="目前沒有申請紀錄。">
        <Columns>
            <asp:BoundField DataField="use_date" HeaderText="使用日期" />
            <asp:BoundField DataField="time_range" HeaderText="時段" />
            <asp:BoundField DataField="venue_name" HeaderText="場地" />
            <asp:BoundField DataField="purpose" HeaderText="用途" />
            <asp:BoundField DataField="status" HeaderText="狀態" />
        </Columns>
    </asp:GridView>
    <p><a href="S010.aspx">申請借用場地</a>　<a href="S020.aspx">全部申請紀錄</a></p>

    <h3>借用辦法與表單</h3>
    <asp:Repeater ID="rptDocs" runat="server">
        <HeaderTemplate><ul class="doclist"></HeaderTemplate>
        <ItemTemplate>
            <li><a href='Documents/<%# HttpUtility.HtmlAttributeEncode((string)Eval("file_name")) %>'><%# HttpUtility.HtmlEncode((string)Eval("title")) %></a>
                <span class="muted"><%# HttpUtility.HtmlEncode(((string)Eval("uploaded_at")).Substring(0, 10)) %></span></li>
        </ItemTemplate>
        <FooterTemplate></ul></FooterTemplate>
    </asp:Repeater>
</asp:Content>
