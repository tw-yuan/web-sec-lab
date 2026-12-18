<%@ Page Title="場地查詢與申請" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="S010.aspx.cs" Inherits="S010Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>S010 場地查詢與申請</h2>

    <asp:GridView ID="gvVenues" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None">
        <Columns>
            <asp:BoundField DataField="code" HeaderText="代碼" />
            <asp:BoundField DataField="name" HeaderText="場地名稱" />
            <asp:BoundField DataField="location" HeaderText="位置" />
            <asp:BoundField DataField="capacity" HeaderText="容納人數" />
            <asp:BoundField DataField="equipment" HeaderText="設備" />
            <asp:BoundField DataField="fee" HeaderText="收費（4 小時）" DataFormatString="{0:N0}" />
            <asp:BoundField DataField="open_text" HeaderText="開放借用" />
        </Columns>
    </asp:GridView>

    <h3>借用申請</h3>
    <table class="form">
        <tr>
            <th><label for="<%= ddlVenue.ClientID %>">場地</label></th>
            <td><asp:DropDownList ID="ddlVenue" runat="server" /></td>
        </tr>
        <tr>
            <th><label for="<%= txtDate.ClientID %>">使用日期</label></th>
            <td><asp:TextBox ID="txtDate" runat="server" MaxLength="10" Width="110px" placeholder="yyyy-mm-dd" />
                <asp:Button ID="btnQuery" runat="server" Text="查詢當日借用情形" OnClick="btnQuery_Click" CausesValidation="false" /></td>
        </tr>
        <tr>
            <th>時段</th>
            <td><asp:DropDownList ID="ddlStart" runat="server" /> 至 <asp:DropDownList ID="ddlEnd" runat="server" /></td>
        </tr>
        <tr>
            <th><label for="<%= txtPurpose.ClientID %>">用途</label></th>
            <td><asp:TextBox ID="txtPurpose" runat="server" MaxLength="100" Width="360px" /></td>
        </tr>
        <tr>
            <th><label for="<%= txtAttendees.ClientID %>">預估人數</label></th>
            <td><asp:TextBox ID="txtAttendees" runat="server" MaxLength="4" Width="80px" /></td>
        </tr>
        <tr>
            <th></th>
            <td><asp:Button ID="btnApply" runat="server" Text="送出申請" OnClick="btnApply_Click" CssClass="btn-primary" /></td>
        </tr>
    </table>

    <asp:Panel ID="pnlDay" runat="server" Visible="false">
        <h3><asp:Literal ID="litDayTitle" runat="server" /></h3>
        <asp:GridView ID="gvDay" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
            EmptyDataText="當日尚無借用申請。">
            <Columns>
                <asp:BoundField DataField="time_range" HeaderText="時段" />
                <asp:BoundField DataField="unit_name" HeaderText="申請單位" />
                <asp:BoundField DataField="status" HeaderText="狀態" />
            </Columns>
        </asp:GridView>
    </asp:Panel>
</asp:Content>
