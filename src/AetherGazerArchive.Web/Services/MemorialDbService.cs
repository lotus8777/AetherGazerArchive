using Microsoft.Data.Sqlite;

namespace AetherGazerArchive.Web.Services;

public sealed record GuestbookEntry(
    long Id,
    string Author,
    string FavoriteModifier,
    string Message,
    string CreatedAt,
    string Avatar = "",
    string GameId = "");
public sealed record TributeRank(string Slug, long Count);

public sealed class MemorialDbService
{
    private readonly string _connStr;

    public MemorialDbService(IWebHostEnvironment env, IConfiguration config)
    {
        var dbPath = config["Archive:DbPath"];
        if (string.IsNullOrWhiteSpace(dbPath))
        {
            dbPath = OperatingSystem.IsLinux()
                ? "/opt/aether-archive-data/archive.db"
                : Path.Combine(env.ContentRootPath, "Data", "archive.db");
        }

        var dir = Path.GetDirectoryName(dbPath);
        if (!string.IsNullOrEmpty(dir))
        {
            Directory.CreateDirectory(dir);
        }

        _connStr = $"Data Source={dbPath}";
        InitSchema();
    }

    private void InitSchema()
    {
        using var conn = new SqliteConnection(_connStr);
        conn.Open();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS GuestbookEntries (
                    Id INTEGER PRIMARY KEY AUTOINCREMENT,
                    Author TEXT NOT NULL,
                    FavoriteModifier TEXT NOT NULL DEFAULT '',
                    Message TEXT NOT NULL,
                    CreatedAt TEXT NOT NULL,
                    UserId INTEGER NOT NULL DEFAULT 0,
                    Avatar TEXT NOT NULL DEFAULT '',
                    GameId TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS Tributes (
                    Slug TEXT PRIMARY KEY,
                    Count INTEGER NOT NULL DEFAULT 0
                );
                """;
            cmd.ExecuteNonQuery();
        }

        EnsureGuestbookColumns(conn);
    }

    private static void EnsureGuestbookColumns(SqliteConnection conn)
    {
        var cols = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "PRAGMA table_info(GuestbookEntries)";
            using var r = cmd.ExecuteReader();
            while (r.Read()) cols.Add(r.GetString(1));
        }

        void AddCol(string name, string def)
        {
            if (cols.Contains(name)) return;
            using var alter = conn.CreateCommand();
            alter.CommandText = $"ALTER TABLE GuestbookEntries ADD COLUMN {name} {def}";
            alter.ExecuteNonQuery();
        }

        AddCol("UserId", "INTEGER NOT NULL DEFAULT 0");
        AddCol("Avatar", "TEXT NOT NULL DEFAULT ''");
        AddCol("GameId", "TEXT NOT NULL DEFAULT ''");
    }

    public async Task<List<GuestbookEntry>> GetGuestbookEntriesAsync(int limit = 100)
    {
        var list = new List<GuestbookEntry>();
        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT Id, Author, FavoriteModifier, Message, CreatedAt, Avatar, GameId FROM GuestbookEntries ORDER BY Id DESC LIMIT $limit";
        cmd.Parameters.AddWithValue("$limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            list.Add(new GuestbookEntry(
                reader.GetInt64(0),
                reader.GetString(1),
                reader.GetString(2),
                reader.GetString(3),
                reader.GetString(4),
                reader.GetString(5),
                reader.GetString(6)
            ));
        }
        return list;
    }

    public async Task AddGuestbookEntryAsync(
        string author,
        string favoriteModifier,
        string message,
        long userId = 0,
        string avatar = "",
        string gameId = "")
    {
        var cleanAuthor = string.IsNullOrWhiteSpace(author) ? "匿名管理员" : author.Trim();
        if (cleanAuthor.Length > 30) cleanAuthor = cleanAuthor[..30];
        var cleanMod = (favoriteModifier ?? "").Trim();
        if (cleanMod.Length > 40) cleanMod = cleanMod[..40];
        var cleanMsg = message.Trim();
        if (cleanMsg.Length > 500) cleanMsg = cleanMsg[..500];
        var cleanAvatar = (avatar ?? "").Trim();
        if (cleanAvatar.Length > 200) cleanAvatar = cleanAvatar[..200];
        var cleanGameId = (gameId ?? "").Trim();
        if (cleanGameId.Length > 32) cleanGameId = cleanGameId[..32];

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO GuestbookEntries (Author, FavoriteModifier, Message, CreatedAt, UserId, Avatar, GameId)
            VALUES ($author, $mod, $msg, $ts, $uid, $av, $gid)
            """;
        cmd.Parameters.AddWithValue("$author", cleanAuthor);
        cmd.Parameters.AddWithValue("$mod", cleanMod);
        cmd.Parameters.AddWithValue("$msg", cleanMsg);
        cmd.Parameters.AddWithValue("$ts", DateTimeOffset.UtcNow.ToOffset(TimeSpan.FromHours(8)).ToString("yyyy-MM-dd HH:mm"));
        cmd.Parameters.AddWithValue("$uid", userId);
        cmd.Parameters.AddWithValue("$av", cleanAvatar);
        cmd.Parameters.AddWithValue("$gid", cleanGameId);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<long> GetTributeCountAsync(string slug)
    {
        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT Count FROM Tributes WHERE Slug = $slug";
        cmd.Parameters.AddWithValue("$slug", slug);
        var res = await cmd.ExecuteScalarAsync();
        return res is long l ? l : 0;
    }

    public async Task<long> AddTributeAsync(string slug)
    {
        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO Tributes (Slug, Count) VALUES ($slug, 1)
            ON CONFLICT(Slug) DO UPDATE SET Count = Count + 1
            RETURNING Count;
            """;
        cmd.Parameters.AddWithValue("$slug", slug);
        var res = await cmd.ExecuteScalarAsync();
        return res is long l ? l : 1;
    }

    public async Task<List<TributeRank>> GetTopTributesAsync(int limit = 10)
    {
        var list = new List<TributeRank>();
        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT Slug, Count FROM Tributes ORDER BY Count DESC LIMIT $limit";
        cmd.Parameters.AddWithValue("$limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            list.Add(new TributeRank(reader.GetString(0), reader.GetInt64(1)));
        }
        return list;
    }
}
