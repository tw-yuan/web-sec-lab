using System;
using System.Collections.Generic;
using System.Configuration;
using System.IO;
using System.Net;
using System.Security;
using System.Text;
using System.Xml;

public class SsoException : Exception
{
    public SsoException(string message) : base(message) { }
}

/// <summary>校務單一入口 SSOGUID.asmx 介接（SOAP 1.1，帶 AuthHeader）。</summary>
public static class SsoClient
{
    const string Ns = "http://tempuri.org/";
    const string SoapNs = "http://schemas.xmlsoap.org/soap/envelope/";

    static string Setting(string key)
    {
        return ConfigurationManager.AppSettings[key] ?? "";
    }

    static XmlElement Call(string op, IDictionary<string, string> args)
    {
        var body = new StringBuilder();
        foreach (var kv in args)
            body.AppendFormat("<{0}>{1}</{0}>", kv.Key, SecurityElement.Escape(kv.Value ?? ""));

        string envelope =
            "<?xml version=\"1.0\" encoding=\"utf-8\"?>" +
            "<soap:Envelope xmlns:soap=\"" + SoapNs + "\">" +
            "<soap:Header><AuthHeader xmlns=\"" + Ns + "\">" +
            "<ClientId>" + SecurityElement.Escape(Setting("SsoClientId")) + "</ClientId>" +
            "<ClientSecret>" + SecurityElement.Escape(Setting("SsoClientSecret")) + "</ClientSecret>" +
            "</AuthHeader></soap:Header>" +
            "<soap:Body><" + op + " xmlns=\"" + Ns + "\">" + body + "</" + op + "></soap:Body>" +
            "</soap:Envelope>";

        var req = (HttpWebRequest)WebRequest.Create(Setting("SsoWsUrl"));
        req.Method = "POST";
        req.ContentType = "text/xml; charset=utf-8";
        req.Headers.Add("SOAPAction", "\"" + Ns + op + "\"");
        req.UserAgent = "NCLU-GA-Space/2.1";
        req.Timeout = 8000;
        req.Proxy = null;
        byte[] payload = Encoding.UTF8.GetBytes(envelope);
        req.ContentLength = payload.Length;
        using (var s = req.GetRequestStream())
            s.Write(payload, 0, payload.Length);

        string text;
        try
        {
            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var r = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                text = r.ReadToEnd();
        }
        catch (WebException ex)
        {
            if (ex.Response == null) throw new SsoException(ex.Message);
            using (var r = new StreamReader(ex.Response.GetResponseStream(), Encoding.UTF8))
                text = r.ReadToEnd();
        }

        var doc = new XmlDocument { XmlResolver = null };
        doc.LoadXml(text);
        var nsm = new XmlNamespaceManager(doc.NameTable);
        nsm.AddNamespace("soap", SoapNs);
        nsm.AddNamespace("t", Ns);
        var fault = doc.SelectSingleNode("//soap:Fault/faultstring", nsm);
        if (fault != null) throw new SsoException(fault.InnerText);
        var result = doc.SelectSingleNode("//t:" + op + "Result", nsm) as XmlElement;
        if (result == null) throw new SsoException("missing " + op + "Result");
        return result;
    }

    /// <summary>以 GUID 反查帳號；查無或逾時回傳空字串。</summary>
    public static string GetUserIdByGuid(string guid, string audience)
    {
        var args = new Dictionary<string, string> { { "strGUID", guid }, { "strAudience", audience } };
        return Call("GetUserIdByGUID", args).InnerText.Trim();
    }

    /// <summary>取得使用者資料；查無回傳 null。</summary>
    public static Dictionary<string, string> GetUserProfile(string userId)
    {
        var el = Call("GetUserProfile", new Dictionary<string, string> { { "strUserId", userId } });
        var profile = new Dictionary<string, string>();
        foreach (XmlNode child in el.ChildNodes)
            if (child.NodeType == XmlNodeType.Element)
                profile[child.LocalName] = child.InnerText;
        string uid;
        return profile.TryGetValue("UserId", out uid) && uid != "" ? profile : null;
    }
}
