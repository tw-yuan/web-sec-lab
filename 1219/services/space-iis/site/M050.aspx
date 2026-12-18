<%@ Page Title="場地借用辦法管理" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="M050.aspx.cs" Inherits="M050Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>M050 場地借用辦法管理</h2>
    <asp:HiddenField ID="Edit_Status" runat="server" Value="New" />
    <asp:HiddenField ID="Hid_FN" runat="server" />
    <asp:HiddenField ID="Hid_DocId" runat="server" />
    <table class="form">
        <tr>
            <th><label for="<%= txtTitle.ClientID %>">名稱</label></th>
            <td><asp:TextBox ID="txtTitle" runat="server" MaxLength="80" Width="420px" /></td>
        </tr>
        <tr>
            <th><label for="<%= FileUpload1.ClientID %>">檔案</label></th>
            <td><asp:FileUpload ID="FileUpload1" runat="server" /></td>
        </tr>
        <tr>
            <th></th>
            <td>
                <asp:Button ID="But_Upload" runat="server" Text="儲存" OnClick="But_Upload_Click" ValidationGroup="A" CssClass="btn-primary" />
                <asp:Button ID="But_Cancel" runat="server" Text="取消" OnClick="But_Cancel_Click" CausesValidation="false" />
                <asp:Literal ID="litMode" runat="server" />
            </td>
        </tr>
    </table>

    <asp:GridView ID="gvDocs" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        OnRowCommand="gvDocs_RowCommand" EmptyDataText="目前沒有資料。">
        <Columns>
            <asp:BoundField DataField="title" HeaderText="名稱" />
            <asp:TemplateField HeaderText="檔案">
                <ItemTemplate><a href='Documents/<%# HttpUtility.HtmlAttributeEncode((string)Eval("file_name")) %>'>檔案下載</a></ItemTemplate>
            </asp:TemplateField>
            <asp:BoundField DataField="orig_name" HeaderText="原始檔名" />
            <asp:BoundField DataField="uploaded_by" HeaderText="上傳者" />
            <asp:BoundField DataField="uploaded_at" HeaderText="上傳時間" />
            <asp:TemplateField>
                <ItemTemplate>
                    <asp:LinkButton ID="btnEdit" runat="server" CommandName="EditDoc" CommandArgument='<%# Eval("doc_id") %>' Text="編輯" />
                    <asp:LinkButton ID="btnDelete" runat="server" CommandName="DeleteDoc" CommandArgument='<%# Eval("doc_id") %>' Text="刪除"
                        OnClientClick="return confirm('確定刪除？');" />
                </ItemTemplate>
            </asp:TemplateField>
        </Columns>
    </asp:GridView>
</asp:Content>
