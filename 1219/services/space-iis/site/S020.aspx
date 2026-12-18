<%@ Page Title="我的申請紀錄" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="S020.aspx.cs" Inherits="S020Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>S020 我的申請紀錄</h2>
    <asp:GridView ID="gvMine" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        DataKeyNames="booking_id" OnRowCommand="gvMine_RowCommand" EmptyDataText="目前沒有申請紀錄。">
        <Columns>
            <asp:BoundField DataField="booking_id" HeaderText="申請編號" />
            <asp:BoundField DataField="use_date" HeaderText="使用日期" />
            <asp:BoundField DataField="time_range" HeaderText="時段" />
            <asp:BoundField DataField="venue_name" HeaderText="場地" />
            <asp:BoundField DataField="purpose" HeaderText="用途" />
            <asp:BoundField DataField="attendees" HeaderText="人數" />
            <asp:BoundField DataField="status" HeaderText="狀態" />
            <asp:BoundField DataField="review_note" HeaderText="審核意見" />
            <asp:TemplateField HeaderText="">
                <ItemTemplate>
                    <asp:LinkButton ID="btnCancel" runat="server" CommandName="CancelBooking"
                        CommandArgument='<%# Eval("booking_id") %>' Text="取消申請"
                        Visible='<%# (string)Eval("status") == "待審核" %>'
                        OnClientClick="return confirm('確定取消這筆申請？');" />
                </ItemTemplate>
            </asp:TemplateField>
        </Columns>
    </asp:GridView>
</asp:Content>
