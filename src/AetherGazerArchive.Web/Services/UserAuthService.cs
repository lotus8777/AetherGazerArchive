using System.Net.Mail;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.Sqlite;

namespace AetherGazerArchive.Web.Services;

public sealed record UserProfile(long Id, string Email, string Username, string GameId, string Avatar, string CreatedAt);

public sealed record AuthResult(bool Success, string Message, UserProfile? User = null);

public sealed record SendCodeOutcome(bool Success, string Message, bool IsDevFallback = false, string? DevCode = null);

public sealed class UserAuthService
{
    private const int Pbkdf2Iterations = 100_000;
    private readonly string _connStr;
    private readonly string _defaultAvatar;

    public UserAuthService(IWebHostEnvironment env, IConfiguration config, ArchiveDataService archive)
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
        _defaultAvatar = archive.Avatars.FirstOrDefault()?.Image ?? "";
        InitSchema();
    }

    private void InitSchema()
    {
        using var conn = new SqliteConnection(_connStr);
        conn.Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS Users (
                Id INTEGER PRIMARY KEY AUTOINCREMENT,
                Email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                Username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                PasswordHash TEXT NOT NULL,
                GameId TEXT NOT NULL DEFAULT '',
                Avatar TEXT NOT NULL DEFAULT '',
                CreatedAt TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS EmailVerificationCodes (
                Id INTEGER PRIMARY KEY AUTOINCREMENT,
                Email TEXT NOT NULL,
                Purpose TEXT NOT NULL,
                CodeHash TEXT NOT NULL,
                ExpiresAtUtc INTEGER NOT NULL,
                CreatedAtUtc INTEGER NOT NULL,
                Attempts INTEGER NOT NULL DEFAULT 0,
                Consumed INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS IX_EmailCodes_Lookup
                ON EmailVerificationCodes(Email, Purpose, CreatedAtUtc);
            """;
        cmd.ExecuteNonQuery();
    }

    public static bool IsValidEmail(string? raw, out string normalized)
    {
        normalized = (raw ?? "").Trim().ToLowerInvariant();
        if (normalized.Length is < 5 or > 120) return false;
        try
        {
            var addr = new MailAddress(normalized);
            return string.Equals(addr.Address, normalized, StringComparison.OrdinalIgnoreCase) && normalized.Contains('.');
        }
        catch
        {
            return false;
        }
    }

    private string SanitizeAvatar(string? avatar)
    {
        var av = (avatar ?? "").Trim().TrimStart('/');
        if (string.IsNullOrEmpty(av)) return _defaultAvatar;
        if (av.Contains("..") || av.Contains('\\') || av.Length > 200) return _defaultAvatar;
        if (av.StartsWith("images/avatars/", StringComparison.OrdinalIgnoreCase) ||
            av.StartsWith("images/decorations/avatars/", StringComparison.OrdinalIgnoreCase) ||
            av.StartsWith("images/icons/", StringComparison.OrdinalIgnoreCase))
        {
            return av;
        }
        return _defaultAvatar;
    }

    private static string CleanGameId(string? raw)
    {
        var g = (raw ?? "").Trim();
        return g.Length > 32 ? g[..32] : g;
    }

    private static string HashPassword(string password)
    {
        Span<byte> salt = stackalloc byte[16];
        RandomNumberGenerator.Fill(salt);
        var hash = Rfc2898DeriveBytes.Pbkdf2(password, salt, Pbkdf2Iterations, HashAlgorithmName.SHA256, 32);
        return $"pbkdf2${Pbkdf2Iterations}${Convert.ToBase64String(salt)}${Convert.ToBase64String(hash)}";
    }

    private static bool VerifyPassword(string password, string stored)
    {
        var parts = stored.Split('$');
        if (parts.Length != 4 || parts[0] != "pbkdf2" || !int.TryParse(parts[1], out var iters))
            return false;
        try
        {
            var salt = Convert.FromBase64String(parts[2]);
            var expected = Convert.FromBase64String(parts[3]);
            var actual = Rfc2898DeriveBytes.Pbkdf2(password, salt, iters, HashAlgorithmName.SHA256, expected.Length);
            return CryptographicOperations.FixedTimeEquals(actual, expected);
        }
        catch
        {
            return false;
        }
    }

    private static string HashVerificationCode(string email, string purpose, string code)
    {
        var input = Encoding.UTF8.GetBytes($"{email}:{purpose}:{code}");
        return Convert.ToHexString(SHA256.HashData(input));
    }

    public async Task<SendCodeOutcome> SendCodeAsync(string? rawEmail, string? rawPurpose, EmailService emailSvc)
    {
        if (!IsValidEmail(rawEmail, out var email))
            return new SendCodeOutcome(false, "请输入正确的邮箱地址");

        var purpose = (rawPurpose ?? "").Trim().ToLowerInvariant();
        if (purpose is not ("register" or "login" or "reset"))
            return new SendCodeOutcome(false, "不支持的验证码用途");

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        var exists = await EmailExistsAsync(conn, email);
        if (purpose == "register" && exists)
            return new SendCodeOutcome(false, "该邮箱已注册，请直接登录");
        if (purpose is "login" or "reset" && !exists)
            return new SendCodeOutcome(false, "该邮箱尚未注册");

        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        await using (var coolCmd = conn.CreateCommand())
        {
            coolCmd.CommandText = """
                SELECT MAX(CreatedAtUtc) FROM EmailVerificationCodes
                WHERE Email = $email AND Purpose = $purpose
                """;
            coolCmd.Parameters.AddWithValue("$email", email);
            coolCmd.Parameters.AddWithValue("$purpose", purpose);
            var lastObj = await coolCmd.ExecuteScalarAsync();
            if (lastObj is long lastTs && now - lastTs < 60)
            {
                var wait = 60 - (now - lastTs);
                return new SendCodeOutcome(false, $"发送过于频繁，请 {wait} 秒后再试");
            }
        }

        await using (var hourCmd = conn.CreateCommand())
        {
            hourCmd.CommandText = """
                SELECT COUNT(*) FROM EmailVerificationCodes
                WHERE Email = $email AND CreatedAtUtc > $since
                """;
            hourCmd.Parameters.AddWithValue("$email", email);
            hourCmd.Parameters.AddWithValue("$since", now - 3600);
            var cnt = (long)(await hourCmd.ExecuteScalarAsync() ?? 0L);
            if (cnt >= 10)
                return new SendCodeOutcome(false, "1 小时内发送次数已达上限，请稍后再试");
        }

        var code = RandomNumberGenerator.GetInt32(0, 1_000_000).ToString("D6");
        var codeHash = HashVerificationCode(email, purpose, code);

        long rowId;
        await using (var insCmd = conn.CreateCommand())
        {
            insCmd.CommandText = """
                INSERT INTO EmailVerificationCodes (Email, Purpose, CodeHash, ExpiresAtUtc, CreatedAtUtc, Attempts, Consumed)
                VALUES ($email, $purpose, $hash, $exp, $now, 0, 0)
                RETURNING Id;
                """;
            insCmd.Parameters.AddWithValue("$email", email);
            insCmd.Parameters.AddWithValue("$purpose", purpose);
            insCmd.Parameters.AddWithValue("$hash", codeHash);
            insCmd.Parameters.AddWithValue("$exp", now + 600);
            insCmd.Parameters.AddWithValue("$now", now);
            rowId = (long)(await insCmd.ExecuteScalarAsync() ?? 0L);
        }

        var sendRes = await emailSvc.SendVerificationCodeAsync(email, code, purpose);
        if (!sendRes.Success)
        {
            await using var delCmd = conn.CreateCommand();
            delCmd.CommandText = "DELETE FROM EmailVerificationCodes WHERE Id = $id";
            delCmd.Parameters.AddWithValue("$id", rowId);
            await delCmd.ExecuteNonQueryAsync();
            return new SendCodeOutcome(false, sendRes.Message);
        }

        return new SendCodeOutcome(true, sendRes.Message, sendRes.IsDevFallback, sendRes.DevCode);
    }

    public async Task<AuthResult> RegisterAsync(
        string? rawEmail,
        string? rawCode,
        string? rawUsername,
        string? password,
        string? rawGameId,
        string? rawAvatar)
    {
        if (!IsValidEmail(rawEmail, out var email))
            return new AuthResult(false, "请输入正确的邮箱地址");

        var code = (rawCode ?? "").Trim();
        if (code.Length != 6 || !code.All(char.IsAsciiDigit))
            return new AuthResult(false, "请输入 6 位数字邮箱验证码");

        var username = (rawUsername ?? "").Trim();
        if (username.Length is < 2 or > 24 || username.Any(char.IsControl))
            return new AuthResult(false, "用户名长度需为 2 至 24 个字符");

        if (string.IsNullOrEmpty(password) || password.Length < 6 || password.Length > 100)
            return new AuthResult(false, "密码长度需为 6 至 100 个字符");

        var gameId = CleanGameId(rawGameId);
        var avatar = SanitizeAvatar(rawAvatar);
        var createdAt = DateTimeOffset.UtcNow.ToOffset(TimeSpan.FromHours(8)).ToString("yyyy-MM-dd HH:mm");

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        if (await EmailExistsAsync(conn, email))
            return new AuthResult(false, "该邮箱已注册，请直接登录");

        if (await UsernameExistsAsync(conn, username))
            return new AuthResult(false, "该用户名已被占用，请更换一个");

        var (codeOk, codeErr) = await VerifyAndConsumeCodeAsync(conn, email, "register", code);
        if (!codeOk)
            return new AuthResult(false, codeErr);

        var pwHash = HashPassword(password);
        try
        {
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = """
                INSERT INTO Users (Email, Username, PasswordHash, GameId, Avatar, CreatedAt)
                VALUES ($email, $username, $hash, $gameId, $avatar, $createdAt)
                RETURNING Id;
                """;
            cmd.Parameters.AddWithValue("$email", email);
            cmd.Parameters.AddWithValue("$username", username);
            cmd.Parameters.AddWithValue("$hash", pwHash);
            cmd.Parameters.AddWithValue("$gameId", gameId);
            cmd.Parameters.AddWithValue("$avatar", avatar);
            cmd.Parameters.AddWithValue("$createdAt", createdAt);
            var id = (long)(await cmd.ExecuteScalarAsync() ?? 0L);

            return new AuthResult(true, "注册成功，欢迎来到深空之眼档案馆！",
                new UserProfile(id, email, username, gameId, avatar, createdAt));
        }
        catch (SqliteException ex) when (ex.SqliteErrorCode == 19)
        {
            return new AuthResult(false, "邮箱或用户名已被占用");
        }
    }

    public async Task<AuthResult> LoginWithPasswordAsync(string? rawEmail, string? password)
    {
        if (!IsValidEmail(rawEmail, out var email))
            return new AuthResult(false, "请输入正确的邮箱地址");
        if (string.IsNullOrEmpty(password))
            return new AuthResult(false, "请输入密码");

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT Id, Email, Username, PasswordHash, GameId, Avatar, CreatedAt
            FROM Users WHERE Email = $email
            """;
        cmd.Parameters.AddWithValue("$email", email);
        await using var r = await cmd.ExecuteReaderAsync();
        if (!await r.ReadAsync())
            return new AuthResult(false, "邮箱或密码错误");

        var storedHash = r.GetString(3);
        if (!VerifyPassword(password, storedHash))
            return new AuthResult(false, "邮箱或密码错误");

        var user = new UserProfile(r.GetInt64(0), r.GetString(1), r.GetString(2), r.GetString(4), r.GetString(5), r.GetString(6));
        return new AuthResult(true, "登录成功", user);
    }

    public async Task<AuthResult> LoginWithCodeAsync(string? rawEmail, string? rawCode)
    {
        if (!IsValidEmail(rawEmail, out var email))
            return new AuthResult(false, "请输入正确的邮箱地址");

        var code = (rawCode ?? "").Trim();
        if (code.Length != 6 || !code.All(char.IsAsciiDigit))
            return new AuthResult(false, "请输入 6 位数字验证码");

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        var user = await LoadUserByEmailAsync(conn, email);
        if (user is null)
            return new AuthResult(false, "该邮箱尚未注册");

        var (ok, err) = await VerifyAndConsumeCodeAsync(conn, email, "login", code);
        if (!ok)
            return new AuthResult(false, err);

        return new AuthResult(true, "登录成功", user);
    }

    public async Task<AuthResult> ResetPasswordAsync(string? rawEmail, string? rawCode, string? newPassword)
    {
        if (!IsValidEmail(rawEmail, out var email))
            return new AuthResult(false, "请输入正确的邮箱地址");

        var code = (rawCode ?? "").Trim();
        if (code.Length != 6 || !code.All(char.IsAsciiDigit))
            return new AuthResult(false, "请输入 6 位数字验证码");

        if (string.IsNullOrEmpty(newPassword) || newPassword.Length < 6 || newPassword.Length > 100)
            return new AuthResult(false, "新密码长度需为 6 至 100 个字符");

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        if (!await EmailExistsAsync(conn, email))
            return new AuthResult(false, "该邮箱尚未注册");

        var (ok, err) = await VerifyAndConsumeCodeAsync(conn, email, "reset", code);
        if (!ok)
            return new AuthResult(false, err);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "UPDATE Users SET PasswordHash = $hash WHERE Email = $email";
        cmd.Parameters.AddWithValue("$hash", HashPassword(newPassword));
        cmd.Parameters.AddWithValue("$email", email);
        await cmd.ExecuteNonQueryAsync();

        return new AuthResult(true, "密码已重置，请使用新密码登录");
    }

    public async Task<UserProfile?> GetUserByIdAsync(long id)
    {
        if (id <= 0) return null;
        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT Id, Email, Username, GameId, Avatar, CreatedAt FROM Users WHERE Id = $id";
        cmd.Parameters.AddWithValue("$id", id);
        await using var r = await cmd.ExecuteReaderAsync();
        return await r.ReadAsync()
            ? new UserProfile(r.GetInt64(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetString(5))
            : null;
    }

    public async Task<AuthResult> UpdateProfileAsync(long userId, string? rawUsername, string? rawGameId, string? rawAvatar)
    {
        var username = (rawUsername ?? "").Trim();
        if (username.Length is < 2 or > 24 || username.Any(char.IsControl))
            return new AuthResult(false, "用户名长度需为 2 至 24 个字符");

        var gameId = CleanGameId(rawGameId);
        var avatar = SanitizeAvatar(rawAvatar);

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        await using (var dupCmd = conn.CreateCommand())
        {
            dupCmd.CommandText = "SELECT 1 FROM Users WHERE Username = $u AND Id != $id LIMIT 1";
            dupCmd.Parameters.AddWithValue("$u", username);
            dupCmd.Parameters.AddWithValue("$id", userId);
            if (await dupCmd.ExecuteScalarAsync() is not null)
                return new AuthResult(false, "该用户名已被其他管理员占用");
        }

        await using (var updCmd = conn.CreateCommand())
        {
            updCmd.CommandText = """
                UPDATE Users
                SET Username = $u, GameId = $gid, Avatar = $av
                WHERE Id = $id
                """;
            updCmd.Parameters.AddWithValue("$u", username);
            updCmd.Parameters.AddWithValue("$gid", gameId);
            updCmd.Parameters.AddWithValue("$av", avatar);
            updCmd.Parameters.AddWithValue("$id", userId);
            await updCmd.ExecuteNonQueryAsync();
        }

        var updated = await GetUserByIdAsync(userId);
        return updated is not null
            ? new AuthResult(true, "个人资料已更新", updated)
            : new AuthResult(false, "用户不存在");
    }

    public async Task<UserProfile> UpsertSsoUserAsync(string? rawEmail, string? preferredUsername, string? displayName)
    {
        var email = (rawEmail ?? "").Trim().ToLowerInvariant();
        if (string.IsNullOrWhiteSpace(email))
        {
            var fallback = (preferredUsername ?? "user").Trim().ToLowerInvariant();
            email = $"{fallback}@1x2y.uk";
        }

        await using var conn = new SqliteConnection(_connStr);
        await conn.OpenAsync();

        var existing = await LoadUserByEmailAsync(conn, email);
        if (existing is not null)
            return existing;

        var pref = (preferredUsername ?? "").Trim();
        if (!string.IsNullOrEmpty(pref))
        {
            await using var byNameCmd = conn.CreateCommand();
            byNameCmd.CommandText = "SELECT Id, Email, Username, GameId, Avatar, CreatedAt FROM Users WHERE Username = $u";
            byNameCmd.Parameters.AddWithValue("$u", pref);
            await using var nr = await byNameCmd.ExecuteReaderAsync();
            if (await nr.ReadAsync())
            {
                return new UserProfile(
                    nr.GetInt64(0),
                    nr.GetString(1),
                    nr.GetString(2),
                    nr.GetString(3),
                    nr.GetString(4),
                    nr.GetString(5));
            }
        }

        var candidate = (displayName ?? pref).Trim();
        if (candidate.Length < 2)
            candidate = email.Split('@')[0].Trim();
        if (candidate.Length < 2)
            candidate = "管理员" + RandomNumberGenerator.GetInt32(100, 999);
        if (candidate.Length > 24)
            candidate = candidate[..24];

        var username = candidate;
        for (var suffix = 2; await UsernameExistsAsync(conn, username); suffix++)
        {
            var tag = $"_{suffix}";
            var stem = candidate.Length + tag.Length > 24 ? candidate[..(24 - tag.Length)] : candidate;
            username = stem + tag;
        }

        var pwHash = $"sso${Convert.ToHexString(RandomNumberGenerator.GetBytes(24))}";
        var createdAt = DateTimeOffset.UtcNow.ToOffset(TimeSpan.FromHours(8)).ToString("yyyy-MM-dd HH:mm");
        await using var insCmd = conn.CreateCommand();
        insCmd.CommandText = """
            INSERT INTO Users (Email, Username, PasswordHash, GameId, Avatar, CreatedAt)
            VALUES ($email, $username, $hash, '', $avatar, $createdAt)
            RETURNING Id;
            """;
        insCmd.Parameters.AddWithValue("$email", email);
        insCmd.Parameters.AddWithValue("$username", username);
        insCmd.Parameters.AddWithValue("$hash", pwHash);
        insCmd.Parameters.AddWithValue("$avatar", _defaultAvatar);
        insCmd.Parameters.AddWithValue("$createdAt", createdAt);
        var id = (long)(await insCmd.ExecuteScalarAsync() ?? 0L);

        return new UserProfile(id, email, username, "", _defaultAvatar, createdAt);
    }

    private static async Task<bool> EmailExistsAsync(SqliteConnection conn, string email)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT 1 FROM Users WHERE Email = $e LIMIT 1";
        cmd.Parameters.AddWithValue("$e", email);
        return await cmd.ExecuteScalarAsync() is not null;
    }

    private static async Task<bool> UsernameExistsAsync(SqliteConnection conn, string username)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT 1 FROM Users WHERE Username = $u LIMIT 1";
        cmd.Parameters.AddWithValue("$u", username);
        return await cmd.ExecuteScalarAsync() is not null;
    }

    private static async Task<UserProfile?> LoadUserByEmailAsync(SqliteConnection conn, string email)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT Id, Email, Username, GameId, Avatar, CreatedAt FROM Users WHERE Email = $e";
        cmd.Parameters.AddWithValue("$e", email);
        await using var r = await cmd.ExecuteReaderAsync();
        return await r.ReadAsync()
            ? new UserProfile(r.GetInt64(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetString(5))
            : null;
    }

    private static async Task<(bool Ok, string Error)> VerifyAndConsumeCodeAsync(
        SqliteConnection conn,
        string email,
        string purpose,
        string code)
    {
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        await using var findCmd = conn.CreateCommand();
        findCmd.CommandText = """
            SELECT Id, CodeHash, ExpiresAtUtc, Attempts
            FROM EmailVerificationCodes
            WHERE Email = $email AND Purpose = $purpose AND Consumed = 0
            ORDER BY Id DESC
            LIMIT 1
            """;
        findCmd.Parameters.AddWithValue("$email", email);
        findCmd.Parameters.AddWithValue("$purpose", purpose);

        await using var r = await findCmd.ExecuteReaderAsync();
        if (!await r.ReadAsync())
            return (false, "请先获取邮箱验证码");

        var id = r.GetInt64(0);
        var expectedHash = r.GetString(1);
        var exp = r.GetInt64(2);
        var attempts = r.GetInt32(3);
        await r.CloseAsync();

        if (exp < now)
            return (false, "验证码已过期，请重新获取");
        if (attempts >= 5)
            return (false, "验证码错误次数过多，请重新获取");

        var actualHash = HashVerificationCode(email, purpose, code);
        if (!string.Equals(actualHash, expectedHash, StringComparison.OrdinalIgnoreCase))
        {
            await using var attCmd = conn.CreateCommand();
            attCmd.CommandText = "UPDATE EmailVerificationCodes SET Attempts = Attempts + 1 WHERE Id = $id";
            attCmd.Parameters.AddWithValue("$id", id);
            await attCmd.ExecuteNonQueryAsync();
            return (false, "验证码不正确，请检查后重试");
        }

        await using var consumeCmd = conn.CreateCommand();
        consumeCmd.CommandText = "UPDATE EmailVerificationCodes SET Consumed = 1 WHERE Id = $id";
        consumeCmd.Parameters.AddWithValue("$id", id);
        await consumeCmd.ExecuteNonQueryAsync();
        return (true, "");
    }
}
