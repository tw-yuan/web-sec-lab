<%@ Page Title="借用申請審核" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="M020.aspx.cs" Inherits="M020Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>M020 借用申請審核</h2>
    <p>
        <label for="<%= txtNote.ClientID %>">審核意見</label>
        <asp:TextBox ID="txtNote" runat="server" MaxLength="100" Width="360px" />
    </p>
    <h3>待審核</h3>
    <asp:GridView ID="gvPending" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        OnRowCommand="gvPending_RowCommand" EmptyDataText="目前沒有待審核的申請。">
        <Columns>
            <asp:BoundField DataField="booking_id" HeaderText="編號" />
            <asp:BoundField DataField="use_date" HeaderText="使用日期" />
            <asp:BoundField DataField="time_range" HeaderText="時段" />
            <asp:BoundField DataField="venue_name" HeaderText="場地" />
            <asp:BoundField DataField="applicant" HeaderText="申請人" />
            <asp:BoundField DataField="purpose" HeaderText="用途" />
            <asp:BoundField DataField="attendees" HeaderText="人數" />
            <asp:BoundField DataField="created_at" HeaderText="申請時間" />
            <asp:TemplateField>
                <ItemTemplate>
                    <asp:LinkButton ID="btnApprove" runat="server" CommandName="Approve" CommandArgument='<%# Eval("booking_id") %>' Text="核准" />
                    <asp:LinkButton ID="btnReject" runat="server" CommandName="Reject" CommandArgument='<%# Eval("booking_id") %>' Text="駁回" />
                </ItemTemplate>
            </asp:TemplateField>
        </Columns>
    </asp:GridView>

    <h3>最近審核</h3>
    <asp:GridView ID="gvDone" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        EmptyDataText="尚無審核紀錄。">
        <Columns>
            <asp:BoundField DataField="booking_id" HeaderText="編號" />
            <asp:BoundField DataField="use_date" HeaderText="使用日期" />
            <asp:BoundField DataField="venue_name" HeaderText="場地" />
            <asp:BoundField DataField="applicant" HeaderText="申請人" />
            <asp:BoundField DataField="status" HeaderText="結果" />
            <asp:BoundField DataField="reviewed_by" HeaderText="審核人" />
            <asp:BoundField DataField="reviewed_at" HeaderText="審核時間" />
            <asp:BoundField DataField="review_note" HeaderText="意見" />
        </Columns>
    </asp:GridView>
</asp:Content>
