using System;
using System.Configuration;
using System.Data;
using Mono.Data.Sqlite;

/// <summary>場地借用系統資料存取（SQLite）。參數一律用 @p0、@p1… 綁定。</summary>
public static class Db
{
    static string ConnectionString
    {
        get { return ConfigurationManager.ConnectionStrings["SpaceDb"].ConnectionString; }
    }

    public static SqliteConnection Open()
    {
        var conn = new SqliteConnection(ConnectionString);
        conn.Open();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "PRAGMA busy_timeout = 5000; PRAGMA foreign_keys = ON;";
            cmd.ExecuteNonQuery();
        }
        return conn;
    }

    static SqliteCommand Build(SqliteConnection conn, string sql, object[] args)
    {
        var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        for (int i = 0; i < args.Length; i++)
            cmd.Parameters.AddWithValue("@p" + i, args[i] ?? DBNull.Value);
        return cmd;
    }

    public static DataTable Query(string sql, params object[] args)
    {
        using (var conn = Open())
        using (var cmd = Build(conn, sql, args))
        using (var reader = cmd.ExecuteReader())
        {
            var table = new DataTable();
            table.Load(reader);
            return table;
        }
    }

    public static DataRow One(string sql, params object[] args)
    {
        var t = Query(sql, args);
        return t.Rows.Count > 0 ? t.Rows[0] : null;
    }

    public static int Execute(string sql, params object[] args)
    {
        using (var conn = Open())
        using (var cmd = Build(conn, sql, args))
            return cmd.ExecuteNonQuery();
    }

    public static object Scalar(string sql, params object[] args)
    {
        using (var conn = Open())
        using (var cmd = Build(conn, sql, args))
            return cmd.ExecuteScalar();
    }

    /// <summary>台灣時間（容器沒有時區資料，直接以 UTC+8 計算）。</summary>
    public static DateTime Now
    {
        get { return DateTime.UtcNow.AddHours(8); }
    }

    public static string NowText
    {
        get { return Now.ToString("yyyy-MM-dd HH:mm:ss"); }
    }
}
