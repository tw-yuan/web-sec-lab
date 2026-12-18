<%@ Page Title="場地資料維護" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="M010.aspx.cs" Inherits="M010Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>M010 場地資料維護</h2>
    <asp:HiddenField ID="Hid_VenueId" runat="server" />
    <table class="form">
        <tr>
            <th><label for="<%= txtCode.ClientID %>">代碼</label></th>
            <td><asp:TextBox ID="txtCode" runat="server" MaxLength="10" Width="100px" /></td>
            <th><label for="<%= txtName.ClientID %>">場地名稱</label></th>
            <td><asp:TextBox ID="txtName" runat="server" MaxLength="40" Width="220px" /></td>
        </tr>
        <tr>
            <th><label for="<%= txtLocation.ClientID %>">位置</label></th>
            <td><asp:TextBox ID="txtLocation" runat="server" MaxLength="40" Width="160px" /></td>
            <th><label for="<%= txtCapacity.ClientID %>">容納人數</label></th>
            <td><asp:TextBox ID="txtCapacity" runat="server" MaxLength="5" Width="80px" /></td>
        </tr>
        <tr>
            <th><label for="<%= txtEquipment.ClientID %>">設備</label></th>
            <td><asp:TextBox ID="txtEquipment" runat="server" MaxLength="100" Width="220px" /></td>
            <th><label for="<%= txtFee.ClientID %>">收費</label></th>
            <td><asp:TextBox ID="txtFee" runat="server" MaxLength="6" Width="80px" />
                <asp:CheckBox ID="chkOpen" runat="server" Text="開放借用" Checked="true" /></td>
        </tr>
        <tr>
            <th></th>
            <td colspan="3">
                <asp:Button ID="But_Save" runat="server" Text="儲存" OnClick="But_Save_Click" CssClass="btn-primary" />
                <asp:Button ID="But_New" runat="server" Text="清除" OnClick="But_New_Click" />
                <asp:Literal ID="litMode" runat="server" />
            </td>
        </tr>
    </table>

    <asp:GridView ID="gvVenues" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        OnRowCommand="gvVenues_RowCommand">
        <Columns>
            <asp:BoundField DataField="code" HeaderText="代碼" />
            <asp:BoundField DataField="name" HeaderText="場地名稱" />
            <asp:BoundField DataField="location" HeaderText="位置" />
            <asp:BoundField DataField="capacity" HeaderText="容納人數" />
            <asp:BoundField DataField="equipment" HeaderText="設備" />
            <asp:BoundField DataField="fee" HeaderText="收費" DataFormatString="{0:N0}" />
            <asp:BoundField DataField="open_text" HeaderText="開放" />
            <asp:TemplateField>
                <ItemTemplate>
                    <asp:LinkButton ID="btnEdit" runat="server" CommandName="EditVenue"
                        CommandArgument='<%# Eval("venue_id") %>' Text="編輯" />
                </ItemTemplate>
            </asp:TemplateField>
        </Columns>
    </asp:GridView>
</asp:Content>
