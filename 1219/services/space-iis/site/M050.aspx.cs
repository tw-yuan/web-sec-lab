using System;
using System.Collections.Generic;
using System.Data;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Web.UI.WebControls;

public partial class M050Page : ManagePage
{
    const string Alphabet = "0123456789abcdefghijklmnopqrstuvwxyz";

    // 修補後才使用：允許的副檔名 → 存檔副檔名
    static readonly Dictionary<string, string> Allowed = new Dictionary<string, string>
    {
        { ".pdf", ".pdf" }, { ".doc", ".doc" }, { ".docx", ".docx" }, { ".odt", ".odt" },
        { ".xls", ".xls" }, { ".xlsx", ".xlsx" }, { ".jpg", ".jpg" }, { ".jpeg", ".jpg" }, { ".png", ".png" },
    };

    protected void Page_Load(object sender, EventArgs e)
    {
        Page.Form.Enctype = "multipart/form-data";
        if (!IsPostBack) Bind();
    }

    void Bind()
    {
        gvDocs.DataSource = Db.Query(
            "SELECT doc_id, title, file_name, orig_name, uploaded_by, uploaded_at FROM documents ORDER BY uploaded_at DESC");
        gvDocs.DataBind();
        litMode.Text = Edit_Status.Value == "Edit" ? "（編輯中）" : "";
    }

    static string RandomName(int length)
    {
        var bytes = new byte[length];
        using (var rng = new RNGCryptoServiceProvider())
            rng.GetBytes(bytes);
        var sb = new StringBuilder(length);
        foreach (byte b in bytes)
            sb.Append(Alphabet[b % Alphabet.Length]);
        return sb.ToString();
    }

    static bool StartsWith(byte[] data, params byte[] magic)
    {
        if (data.Length < magic.Length) return false;
        for (int i = 0; i < magic.Length; i++)
            if (data[i] != magic[i]) return false;
        return true;
    }

    static bool MagicMatches(string ext, byte[] data)
    {
        switch (ext)
        {
            case ".pdf": return StartsWith(data, 0x25, 0x50, 0x44, 0x46);
            case ".png": return StartsWith(data, 0x89, 0x50, 0x4E, 0x47);
            case ".jpg": return StartsWith(data, 0xFF, 0xD8, 0xFF);
            case ".docx":
            case ".xlsx":
            case ".odt": return StartsWith(data, 0x50, 0x4B, 0x03, 0x04);
            case ".doc":
            case ".xls": return StartsWith(data, 0xD0, 0xCF, 0x11, 0xE0);
        }
        return false;
    }

    /// <summary>把上傳檔存進 Documents/，回傳存檔名稱；不合格回傳 null。</summary>
    string SaveUpload(string origName)
    {
        string ext = Path.GetExtension(origName);
        if (IsPatched)
        {
            string safeExt;
            byte[] data = FileUpload1.FileBytes;
            if (!Allowed.TryGetValue(ext.ToLowerInvariant(), out safeExt) || !MagicMatches(safeExt, data)
                || data.Length > 10 * 1024 * 1024)
                return null;
            string name = RandomName(10) + safeExt;
            File.WriteAllBytes(Server.MapPath("~/Documents/" + name), data);
            return name;
        }
        // 原系統：副檔名直接沿用使用者上傳的檔名
        string stored = RandomName(10) + ext;
        FileUpload1.SaveAs(Server.MapPath("~/Documents/" + stored));
        return stored;
    }

    void DeleteFile(string fileName)
    {
        if (string.IsNullOrEmpty(fileName) || Path.GetFileName(fileName) != fileName) return;
        string path = Server.MapPath("~/Documents/" + fileName);
        if (File.Exists(path)) File.Delete(path);
    }

    protected void But_Upload_Click(object sender, EventArgs e)
    {
        bool editing = Edit_Status.Value == "Edit";
        if (!editing && !FileUpload1.HasFile)
        {
            Swal("請選擇檔案");
            Bind();
            return;
        }

        string origName = FileUpload1.HasFile ? Path.GetFileName(FileUpload1.PostedFile.FileName) : null;
        string stored = null;
        if (origName != null)
        {
            stored = SaveUpload(origName);
            if (stored == null)
            {
                Swal("檔案格式不符");
                Bind();
                return;
            }
        }

        string title = txtTitle.Text.Trim();
        if (title == "" && origName != null) title = Path.GetFileNameWithoutExtension(origName);
        if (title == "") title = "未命名文件";

        if (editing)
        {
            long docId;
            DataRow doc = long.TryParse(Hid_DocId.Value, out docId)
                ? Db.One("SELECT * FROM documents WHERE doc_id = @p0", docId) : null;
            if (doc == null)
            {
                Swal("資料不存在");
                But_Cancel_Click(sender, e);
                return;
            }
            if (stored != null)
            {
                Db.Execute("UPDATE documents SET title = @p0, file_name = @p1, orig_name = @p2, uploaded_by = @p3, uploaded_at = @p4 WHERE doc_id = @p5",
                    title, stored, origName, UserId, Db.NowText, docId);
                DeleteFile((string)doc["file_name"]);
            }
            else
            {
                Db.Execute("UPDATE documents SET title = @p0 WHERE doc_id = @p1", title, docId);
            }
        }
        else
        {
            Db.Execute(
                "INSERT INTO documents (title, file_name, orig_name, uploaded_by, uploaded_at) VALUES (@p0, @p1, @p2, @p3, @p4)",
                title, stored, origName, UserId, Db.NowText);
        }

        Hid_FN.Value = stored ?? "";
        Edit_Status.Value = "New";
        Hid_DocId.Value = "";
        txtTitle.Text = "";
        Bind();
        Swal("已存檔完成!!");
    }

    protected void But_Cancel_Click(object sender, EventArgs e)
    {
        Edit_Status.Value = "New";
        Hid_DocId.Value = "";
        txtTitle.Text = "";
        Bind();
    }

    protected void gvDocs_RowCommand(object sender, GridViewCommandEventArgs e)
    {
        long docId;
        if (!long.TryParse(Convert.ToString(e.CommandArgument), out docId)) return;
        DataRow doc = Db.One("SELECT * FROM documents WHERE doc_id = @p0", docId);
        if (doc == null) { Bind(); return; }

        if (e.CommandName == "EditDoc")
        {
            Edit_Status.Value = "Edit";
            Hid_DocId.Value = docId.ToString();
            txtTitle.Text = (string)doc["title"];
            Bind();
        }
        else if (e.CommandName == "DeleteDoc")
        {
            Db.Execute("DELETE FROM documents WHERE doc_id = @p0", docId);
            DeleteFile((string)doc["file_name"]);
            Bind();
            Swal("已刪除");
        }
    }
}
