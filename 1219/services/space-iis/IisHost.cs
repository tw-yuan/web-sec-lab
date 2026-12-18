// 最小 ASP.NET 主機：用 HttpListener 接 HTTP，交給 System.Web 的 HttpRuntime 處理。
// 讓 Documents/ 底下上傳的 .aspx 會被真正編譯執行（模擬 IIS 的 handler mapping）。
using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Web;
using System.Web.Hosting;

[Serializable]
public class LabRequest {
    public string Verb, Page, Query, Remote, ContentType, Cookie, UserAgent, Host;
    public byte[] Body;
}

[Serializable]
public class LabResponse {
    public int Status = 200;
    public string StatusText = "OK";
    public List<string[]> Headers = new List<string[]>();
    public byte[] Body = new byte[0];
}

class LabWorkerRequest : SimpleWorkerRequest {
    readonly LabRequest req;
    readonly MemoryStream output = new MemoryStream();
    readonly ManualResetEvent done = new ManualResetEvent(false);
    public readonly LabResponse Res = new LabResponse();

    public LabWorkerRequest(LabRequest r) : base(r.Page, r.Query, TextWriter.Null) { req = r; }

    // Mono 的 SimpleWorkerRequest 會把 page 第一個 / 之後當成 PathInfo，這裡改成完整路徑
    string AppPath { get { return HttpRuntime.AppDomainAppVirtualPath; } }
    public override string GetAppPath() { return AppPath; }
    public override string GetAppPathTranslated() { return HttpRuntime.AppDomainAppPath; }
    public override string GetUriPath() { return AppPath.TrimEnd('/') + "/" + req.Page; }
    public override string GetFilePath() { return GetUriPath(); }
    public override string GetPathInfo() { return ""; }
    public override string GetFilePathTranslated() {
        return Path.Combine(HttpRuntime.AppDomainAppPath, req.Page.Replace('/', Path.DirectorySeparatorChar));
    }
    public override string GetQueryString() { return req.Query; }
    public override string GetRawUrl() { return GetUriPath() + (string.IsNullOrEmpty(req.Query) ? "" : "?" + req.Query); }
    public override string GetHttpVerbName() { return req.Verb; }
    public override string GetRemoteAddress() { return req.Remote; }
    public override string GetServerName() { return req.Host; }
    public override byte[] GetPreloadedEntityBody() { return req.Body; }
    public override int GetPreloadedEntityBodyLength() { return req.Body.Length; }
    public override bool IsEntireEntityBodyIsPreloaded() { return true; }
    public override int ReadEntityBody(byte[] buffer, int size) { return 0; }

    public override string GetKnownRequestHeader(int index) {
        switch (index) {
            case HeaderContentType: return req.ContentType;
            case HeaderContentLength: return req.Body.Length > 0 ? req.Body.Length.ToString() : null;
            case HeaderCookie: return req.Cookie;
            case HeaderUserAgent: return req.UserAgent;
            case HeaderHost: return req.Host;
        }
        return null;
    }

    public override void SendStatus(int statusCode, string statusDescription) {
        Res.Status = statusCode;
        Res.StatusText = statusDescription;
    }
    public override void SendKnownResponseHeader(int index, string value) {
        Res.Headers.Add(new[] { GetKnownResponseHeaderName(index), value });
    }
    public override void SendUnknownResponseHeader(string name, string value) {
        Res.Headers.Add(new[] { name, value });
    }
    public override void SendResponseFromMemory(byte[] data, int length) { output.Write(data, 0, length); }
    public override void SendResponseFromFile(string filename, long offset, long length) {
        using (var fs = File.OpenRead(filename)) {
            fs.Seek(offset, SeekOrigin.Begin);
            var buf = new byte[length < 0 ? fs.Length - offset : length];
            int n = fs.Read(buf, 0, buf.Length);
            output.Write(buf, 0, n);
        }
    }
    public override void SendResponseFromFile(IntPtr handle, long offset, long length) {
        throw new NotSupportedException();
    }
    public override void EndOfRequest() {
        Res.Body = output.ToArray();
        done.Set();
    }
    public void Wait() { done.WaitOne(TimeSpan.FromSeconds(60)); }
}

public class AspHost : MarshalByRefObject {
    public override object InitializeLifetimeService() { return null; }
    public LabResponse Handle(LabRequest r) {
        var wr = new LabWorkerRequest(r);
        HttpRuntime.ProcessRequest(wr);
        wr.Wait();
        return wr.Res;
    }
}

public static class Program {
    static AspHost host;
    static string vdir, pdir;
    // 與 web.config 的 maxRequestLength（10 MB）相符，另留 multipart 欄位的空間；超過就不讀進記憶體
    static readonly long maxBody = 12L * 1024 * 1024;
    // IIS 的 hiddenSegments：這些目錄不對外提供
    static readonly string[] hiddenSegments = { "bin", "app_code", "app_data", "app_globalresources", "app_localresources", "app_webreferences", "app_browsers" };
    static readonly object hostLock = new object();

    // ASP.NET 的 AppDomain 可能因重新編譯次數過多或設定變更而卸載，卸載後重建主機
    static LabResponse Dispatch(LabRequest r) {
        AspHost h = host;
        try {
            return h.Handle(r);
        } catch (Exception e) when (e is AppDomainUnloadedException || e is System.Runtime.Remoting.RemotingException) {
            lock (hostLock) {
                if (ReferenceEquals(h, host)) {
                    Console.Error.WriteLine("asp host unloaded, recreating: " + e.GetType().Name);
                    host = (AspHost)ApplicationHost.CreateApplicationHost(typeof(AspHost), vdir, pdir);
                }
            }
            return host.Handle(r);
        }
    }

    public static void Main(string[] args) {
        vdir = Environment.GetEnvironmentVariable("ASP_VDIR") ?? "/GA/Space";
        pdir = Environment.GetEnvironmentVariable("ASP_PDIR") ?? "/srv/www/GA/Space";
        string port = Environment.GetEnvironmentVariable("ASP_PORT") ?? "8080";
        host = (AspHost)ApplicationHost.CreateApplicationHost(typeof(AspHost), vdir, pdir);
        var listener = new HttpListener();
        listener.Prefixes.Add("http://*:" + port + "/");
        listener.Start();
        Console.WriteLine("asp host ready: " + vdir + " -> " + pdir + " :" + port);
        while (true) {
            var ctx = listener.GetContext();
            ThreadPool.QueueUserWorkItem(_ => Serve(ctx));
        }
    }

    static void Reject(HttpListenerContext ctx, int status) {
        try {
            ctx.Response.StatusCode = status;
            ctx.Response.KeepAlive = false;
            ctx.Response.ContentLength64 = 0;
            ctx.Response.Close();
        } catch { }
    }

    static void Serve(HttpListenerContext ctx) {
        try {
            var url = ctx.Request.Url;
            string path = Uri.UnescapeDataString(url.AbsolutePath);
            if (!path.StartsWith(vdir + "/", StringComparison.OrdinalIgnoreCase)) {
                Reject(ctx, 404);
                return;
            }
            string first = path.Substring(vdir.Length + 1).Split('/')[0].ToLowerInvariant();
            if (Array.IndexOf(hiddenSegments, first) >= 0) {
                Reject(ctx, 404);
                return;
            }
            if (ctx.Request.ContentLength64 > maxBody) {
                Reject(ctx, 413);
                return;
            }
            byte[] body;
            using (var ms = new MemoryStream()) {
                var buf = new byte[81920];
                int n;
                while ((n = ctx.Request.InputStream.Read(buf, 0, buf.Length)) > 0) {
                    ms.Write(buf, 0, n);
                    if (ms.Length > maxBody) {
                        Reject(ctx, 413);
                        return;
                    }
                }
                body = ms.ToArray();
            }
            // 反向代理把真實來源附加在最右邊；最左邊的值可能是使用者自己送的
            string fwd = ctx.Request.Headers["X-Forwarded-For"];
            var r = new LabRequest {
                Verb = ctx.Request.HttpMethod,
                Page = path.Substring(vdir.Length + 1),
                Query = url.Query.TrimStart('?'),
                Remote = string.IsNullOrEmpty(fwd) ? ctx.Request.RemoteEndPoint.Address.ToString() : fwd.Split(',')[fwd.Split(',').Length - 1].Trim(),
                ContentType = ctx.Request.ContentType,
                Cookie = ctx.Request.Headers["Cookie"],
                UserAgent = ctx.Request.UserAgent,
                Host = ctx.Request.Headers["Host"],
                Body = body,
            };
            var res = Dispatch(r);
            ctx.Response.StatusCode = res.Status;
            foreach (var h in res.Headers) {
                string name = h[0];
                if (name.Equals("Content-Length", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("Transfer-Encoding", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("Connection", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("Keep-Alive", StringComparison.OrdinalIgnoreCase)) continue;
                if (name.Equals("Content-Type", StringComparison.OrdinalIgnoreCase)) { ctx.Response.ContentType = h[1]; continue; }
                if (name.Equals("Location", StringComparison.OrdinalIgnoreCase)) { ctx.Response.RedirectLocation = h[1]; continue; }
                // Headers.Add 保留多個 Set-Cookie（AddHeader 會互相覆蓋）
                ctx.Response.Headers.Add(name, h[1]);
            }
            ctx.Response.ContentLength64 = res.Body.Length;
            ctx.Response.OutputStream.Write(res.Body, 0, res.Body.Length);
            ctx.Response.Close();
        } catch (Exception e) {
            Console.Error.WriteLine(e);
            try { ctx.Response.StatusCode = 500; ctx.Response.Close(); } catch { }
        }
    }
}
