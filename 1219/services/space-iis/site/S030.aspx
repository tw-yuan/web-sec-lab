<%@ Page Title="借用辦法與表單" Language="C#" MasterPageFile="~/Site.master" AutoEventWireup="true" CodeFile="S030.aspx.cs" Inherits="S030Page" %>
<asp:Content ID="Content1" ContentPlaceHolderID="ContentPlaceHolder1" runat="server">
    <h2>S030 借用辦法與表單</h2>
    <asp:GridView ID="gvDocs" runat="server" AutoGenerateColumns="false" CssClass="grid" GridLines="None"
        EmptyDataText="目前沒有資料。">
        <Columns>
            <asp:BoundField DataField="title" HeaderText="名稱" />
            <asp:TemplateField HeaderText="檔案">
                <ItemTemplate><a href='Documents/<%# HttpUtility.HtmlAttributeEncode((string)Eval("file_name")) %>'>檔案下載</a></ItemTemplate>
            </asp:TemplateField>
            <asp:BoundField DataField="uploaded_date" HeaderText="更新日期" />
        </Columns>
    </asp:GridView>
</asp:Content>
