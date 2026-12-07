using System.Net.Http.Headers;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using AetherGazerArchive.Web.Components;
using AetherGazerArchive.Web.Services;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.DataProtection;

var builder = WebApplication.CreateBuilder(args);

var keysDir = OperatingSystem.IsLinux()
    ? "/opt/aether-archive-data/keys"
    : Path.Combine(builder.Environment.ContentRootPath, "Data", "keys");
Directory.CreateDirectory(keysDir);

builder.Services.AddDataProtection()
    .SetApplicationName("AetherGazerArchive")
    .PersistKeysToFileSystem(new DirectoryInfo(keysDir));

builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(options =>
    {
        options.Cookie.Name = "ag_archive_auth";
        options.Cookie.HttpOnly = true;
        options.Cookie.SameSite = SameSiteMode.Lax;
        options.ExpireTimeSpan = TimeSpan.FromMinutes(30);
        options.SlidingExpiration = true;
        options.LoginPath = "/auth";
        options.Events = new CookieAuthenticationEvents
        {
            OnValidatePrincipal = context =>
            {
                var expiresUtc = context.Properties.ExpiresUtc;
                if (expiresUtc.HasValue && expiresUtc.Value > DateTimeOffset.UtcNow.AddMinutes(31))
                {
                    context.RejectPrincipal();
                    return context.HttpContext.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
                }
                return Task.CompletedTask;
            }
        };
    });
builder.Services.AddAuthorization();
builder.Services.AddCascadingAuthenticationState();
builder.Services.AddHttpContextAccessor();

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();

builder.Services.Configure<SmtpOptions>(builder.Configuration.GetSection("Smtp"));
builder.Services.AddHttpClient("sso", client =>
{
    client.Timeout = TimeSpan.FromSeconds(10);
    client.DefaultRequestHeaders.UserAgent.ParseAdd("AetherGazerArchive/1.0");
}).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler
{
    UseCookies = false,
});
builder.Services.AddSingleton<ArchiveDataService>();
builder.Services.AddSingleton<MemorialDbService>();
builder.Services.AddSingleton<EmailService>();
builder.Services.AddSingleton<UserAuthService>();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error", createScopeForErrors: true);
}

app.UseStatusCodePagesWithReExecute("/not-found");
app.UseAuthentication();
app.UseAuthorization();

app.Use(async (ctx, next) =>
{
    if (ctx.User?.Identity?.IsAuthenticated != true && !HttpMethods.IsHead(ctx.Request.Method))
    {
        var p = ctx.Request.Path;
        var skip =
            p.StartsWithSegments("/css") ||
            p.StartsWithSegments("/js") ||
            p.StartsWithSegments("/images") ||
            p.StartsWithSegments("/audio") ||
            p.StartsWithSegments("/videos") ||
            p.StartsWithSegments("/_framework") ||
            p.StartsWithSegments("/_blazor") ||
            p.StartsWithSegments("/auth") ||
            p.StartsWithSegments("/api/auth/me") ||
            p.StartsWithSegments("/api/auth/logout") ||
            p.Equals("/favicon.ico", StringComparison.OrdinalIgnoreCase) ||
            p.Equals("/favicon.png", StringComparison.OrdinalIgnoreCase) ||
            p.Equals("/apple-touch-icon.png", StringComparison.OrdinalIgnoreCase);

        if (!skip && ctx.Request.Cookies.TryGetValue("orbital_sso", out var ssoCookie) && !string.IsNullOrWhiteSpace(ssoCookie))
        {
            try
            {
                var cfg = ctx.RequestServices.GetRequiredService<IConfiguration>();
                var sso = GetSsoConfig(cfg);
                var client = ctx.RequestServices.GetRequiredService<IHttpClientFactory>().CreateClient("sso");
                using var req = new HttpRequestMessage(HttpMethod.Get, $"{sso.Authority}/api/internal/verify?touch=0");
                req.Headers.Add("Cookie", $"orbital_sso={ssoCookie}");
                using var cts = CancellationTokenSource.CreateLinkedTokenSource(ctx.RequestAborted);
                cts.CancelAfter(TimeSpan.FromSeconds(3));
                using var resp = await client.SendAsync(req, cts.Token);
                var signedInFromSso = false;
                if (resp.IsSuccessStatusCode)
                {
                    using var doc = JsonDocument.Parse(await resp.Content.ReadAsStringAsync(cts.Token));
                    var root = doc.RootElement;
                    if (root.TryGetProperty("authenticated", out var authEl) &&
                        authEl.ValueKind == JsonValueKind.True &&
                        root.TryGetProperty("user", out var uEl) &&
                        uEl.ValueKind == JsonValueKind.Object)
                    {
                        var email = uEl.TryGetProperty("email", out var em) ? em.GetString() : null;
                        var uname = uEl.TryGetProperty("username", out var un) ? un.GetString() : null;
                        var dname = uEl.TryGetProperty("display_name", out var dn) ? dn.GetString() : null;
                        var authSvc = ctx.RequestServices.GetRequiredService<UserAuthService>();
                        var profile = await authSvc.UpsertSsoUserAsync(email, uname, dname);
                        await SignInUserAsync(ctx, profile);
                        signedInFromSso = true;
                    }
                }
                if (!signedInFromSso && (resp.StatusCode == System.Net.HttpStatusCode.Unauthorized || resp.IsSuccessStatusCode))
                {
                    ctx.Response.Cookies.Delete("orbital_sso", new CookieOptions
                    {
                        Path = "/",
                        Domain = ".1x2y.uk",
                        Secure = true,
                        SameSite = SameSiteMode.Lax
                    });
                }
            }
            catch
            {
                // Best-effort auto-SSO; ignore transient hub errors
            }
        }
    }
    await next();
});

app.UseAntiforgery();

app.MapStaticAssets();

static long TryGetUserId(ClaimsPrincipal? principal) =>
    long.TryParse(principal?.FindFirstValue(ClaimTypes.NameIdentifier), out var id) ? id : 0;

static Task SignInUserAsync(HttpContext ctx, UserProfile user)
{
    var claims = new List<Claim>
    {
        new(ClaimTypes.NameIdentifier, user.Id.ToString()),
        new(ClaimTypes.Email, user.Email),
        new(ClaimTypes.Name, user.Username),
        new("avatar", user.Avatar),
        new("game_id", user.GameId)
    };
    var identity = new ClaimsIdentity(claims, CookieAuthenticationDefaults.AuthenticationScheme);
    var principal = new ClaimsPrincipal(identity);
    ctx.User = principal;
    return ctx.SignInAsync(
        CookieAuthenticationDefaults.AuthenticationScheme,
        principal,
        new AuthenticationProperties
        {
            IsPersistent = true,
            AllowRefresh = true,
            IssuedUtc = DateTimeOffset.UtcNow,
            ExpiresUtc = DateTimeOffset.UtcNow.AddMinutes(30)
        });
}

// Minimal APIs
app.MapGet("/api/search", (string? q, ArchiveDataService archive) =>
    Results.Ok(archive.Search(q ?? "")));

app.MapGet("/api/bgm", (ArchiveDataService archive) =>
    Results.Ok(archive.BgmTracks));

app.MapGet("/api/avatars", (ArchiveDataService archive) =>
    Results.Ok(archive.Avatars));

app.MapGet("/api/decorations", (ArchiveDataService archive) =>
    Results.Ok(new { categories = archive.DecorationCategories, items = archive.Decorations }));

app.MapGet("/api/tribute/{slug}", async (string slug, MemorialDbService db) =>
    Results.Ok(new { slug, count = await db.GetTributeCountAsync(slug) }));

app.MapPost("/api/tribute/{slug}", async (string slug, MemorialDbService db) =>
    Results.Ok(new { slug, count = await db.AddTributeAsync(slug) }));

app.MapGet("/api/auth/me", async (HttpContext ctx, UserAuthService auth) =>
{
    var uid = TryGetUserId(ctx.User);
    if (uid <= 0) return Results.Ok(new { authenticated = false, user = (UserProfile?)null });
    var user = await auth.GetUserByIdAsync(uid);
    return user is not null
        ? Results.Ok(new { authenticated = true, user })
        : Results.Ok(new { authenticated = false, user = (UserProfile?)null });
});

app.MapPost("/api/auth/send-code", async (SendCodeReq req, UserAuthService auth, EmailService emailSvc) =>
{
    var res = await auth.SendCodeAsync(req.Email, req.Purpose, emailSvc);
    return Results.Ok(new
    {
        success = res.Success,
        message = res.Message,
        isDevFallback = res.IsDevFallback,
        devCode = res.DevCode
    });
});

app.MapPost("/api/auth/register", async (RegisterReq req, HttpContext ctx, UserAuthService auth) =>
{
    var res = await auth.RegisterAsync(req.Email, req.Code, req.Username, req.Password, req.GameId, req.Avatar);
    if (!res.Success || res.User is null)
        return Results.BadRequest(new { success = false, message = res.Message });

    await SignInUserAsync(ctx, res.User);
    return Results.Ok(new { success = true, message = res.Message, user = res.User });
});

app.MapPost("/api/auth/login-password", async (LoginPasswordReq req, HttpContext ctx, UserAuthService auth) =>
{
    var res = await auth.LoginWithPasswordAsync(req.Email, req.Password);
    if (!res.Success || res.User is null)
        return Results.BadRequest(new { success = false, message = res.Message });

    await SignInUserAsync(ctx, res.User);
    return Results.Ok(new { success = true, message = res.Message, user = res.User });
});

app.MapPost("/api/auth/login-code", async (LoginCodeReq req, HttpContext ctx, UserAuthService auth) =>
{
    var res = await auth.LoginWithCodeAsync(req.Email, req.Code);
    if (!res.Success || res.User is null)
        return Results.BadRequest(new { success = false, message = res.Message });

    await SignInUserAsync(ctx, res.User);
    return Results.Ok(new { success = true, message = res.Message, user = res.User });
});

app.MapPost("/api/auth/reset-password", async (ResetPasswordReq req, UserAuthService auth) =>
{
    var res = await auth.ResetPasswordAsync(req.Email, req.Code, req.NewPassword);
    return res.Success
        ? Results.Ok(new { success = true, message = res.Message })
        : Results.BadRequest(new { success = false, message = res.Message });
});

app.MapPost("/api/auth/profile", async (UpdateProfileReq req, HttpContext ctx, UserAuthService auth) =>
{
    var uid = TryGetUserId(ctx.User);
    if (uid <= 0) return Results.Unauthorized();

    var res = await auth.UpdateProfileAsync(uid, req.Username, req.GameId, req.Avatar);
    if (!res.Success || res.User is null)
        return Results.BadRequest(new { success = false, message = res.Message });

    await SignInUserAsync(ctx, res.User);
    return Results.Ok(new { success = true, message = res.Message, user = res.User });
});

app.MapPost("/api/auth/logout", async (HttpContext ctx, IConfiguration cfg, IHttpClientFactory httpFactory) =>
{
    await ctx.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
    if (ctx.Request.Cookies.TryGetValue("orbital_sso", out var ssoCookie) && !string.IsNullOrWhiteSpace(ssoCookie))
    {
        try
        {
            var sso = GetSsoConfig(cfg);
            var client = httpFactory.CreateClient("sso");
            using var req = new HttpRequestMessage(HttpMethod.Post, $"{sso.Authority}/api/logout");
            req.Headers.Add("Cookie", $"orbital_sso={ssoCookie}");
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(3));
            await client.SendAsync(req, cts.Token);
        }
        catch
        {
            // ignore
        }
        ctx.Response.Cookies.Append("orbital_sso", "", new CookieOptions
        {
            Domain = ".1x2y.uk",
            Path = "/",
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.Lax,
            Expires = DateTimeOffset.UnixEpoch,
        });
    }
    return Results.Ok(new { success = true });
});

static (string Authority, string ClientId, string ClientSecret, string RedirectUri) GetSsoConfig(IConfiguration cfg)
{
    var authority = (cfg["Sso:Authority"] ?? "https://auth.1x2y.uk").TrimEnd('/');
    var clientId = cfg["Sso:ClientId"] ?? "skzy";
    var clientSecret = cfg["Sso:ClientSecret"] ?? "";
    var redirectUri = cfg["Sso:RedirectUri"] ?? "https://skzy.us.ci/auth/callback";
    return (authority, clientId, clientSecret, redirectUri);
}

static string GetRequestRedirectUri(HttpContext ctx, string fallbackRedirectUri)
{
    var host = ctx.Request.Host.Host.ToLowerInvariant();
    if (host == "aether.1x2y.uk")
        return "https://aether.1x2y.uk/auth/callback";
    if (host == "skzy.us.ci")
        return "https://skzy.us.ci/auth/callback";
    return fallbackRedirectUri;
}

static string NormalizeReturnUrl(string? raw)
{
    var r = (raw ?? "").Trim();
    if (!string.IsNullOrEmpty(r) && r.StartsWith('/') && !r.StartsWith("//") && !r.StartsWith("/auth", StringComparison.OrdinalIgnoreCase))
        return r;
    return "/home";
}

app.MapGet("/auth", (HttpContext ctx, IConfiguration cfg, string? mode, string? returnUrl) =>
{
    var sso = GetSsoConfig(cfg);
    var redirectUri = GetRequestRedirectUri(ctx, sso.RedirectUri);
    var safeReturn = NormalizeReturnUrl(returnUrl);
    var state = Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant();
    ctx.Response.Cookies.Append("ag_sso_state", $"{state}|{safeReturn}", new CookieOptions
    {
        HttpOnly = true,
        Secure = true,
        SameSite = SameSiteMode.Lax,
        MaxAge = TimeSpan.FromMinutes(10),
        Path = "/auth",
    });

    var authorizeUrl =
        $"{sso.Authority}/#/authorize?client_id={Uri.EscapeDataString(sso.ClientId)}" +
        $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
        $"&state={Uri.EscapeDataString(state)}" +
        $"&scope=openid+profile+email&auto=1";

    var targetHash = mode == "register" ? "/register" : mode == "reset" ? "/reset" : "/login";
    var dest = $"{sso.Authority}/#{targetHash}?return_to={Uri.EscapeDataString(authorizeUrl)}";
    return Results.Redirect(dest, permanent: false);
});

app.MapGet("/auth/callback", async (HttpContext ctx, IConfiguration cfg, IHttpClientFactory httpFactory, UserAuthService auth, string? code, string? state) =>
{
    var cookieVal = ctx.Request.Cookies["ag_sso_state"];
    ctx.Response.Cookies.Delete("ag_sso_state", new CookieOptions { Path = "/auth" });

    if (string.IsNullOrWhiteSpace(code) || string.IsNullOrWhiteSpace(state) || string.IsNullOrWhiteSpace(cookieVal))
        return Results.Redirect("/auth");

    var sep = cookieVal.IndexOf('|');
    var expectedState = sep > 0 ? cookieVal[..sep] : cookieVal;
    var returnUrl = NormalizeReturnUrl(sep > 0 ? cookieVal[(sep + 1)..] : "/home");

    if (!CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(state.Trim()),
            Encoding.UTF8.GetBytes(expectedState.Trim())))
    {
        return Results.Redirect("/auth");
    }

    var sso = GetSsoConfig(cfg);
    if (string.IsNullOrWhiteSpace(sso.ClientSecret))
        return Results.Problem("SSO ClientSecret is not configured", statusCode: 500);

    var redirectUri = GetRequestRedirectUri(ctx, sso.RedirectUri);
    var client = httpFactory.CreateClient("sso");
    var tokResp = await client.PostAsJsonAsync($"{sso.Authority}/oauth/token", new
    {
        code,
        client_id = sso.ClientId,
        client_secret = sso.ClientSecret,
        redirect_uri = redirectUri,
    });
    if (!tokResp.IsSuccessStatusCode)
        return Results.Redirect("/auth");

    using var tokDoc = JsonDocument.Parse(await tokResp.Content.ReadAsStringAsync());
    var accessToken = tokDoc.RootElement.TryGetProperty("access_token", out var atEl) ? atEl.GetString() : null;
    if (string.IsNullOrWhiteSpace(accessToken))
        return Results.Redirect("/auth");

    using var infoReq = new HttpRequestMessage(HttpMethod.Get, $"{sso.Authority}/oauth/userinfo");
    infoReq.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
    var infoResp = await client.SendAsync(infoReq);
    if (!infoResp.IsSuccessStatusCode)
        return Results.Redirect("/auth");

    using var infoDoc = JsonDocument.Parse(await infoResp.Content.ReadAsStringAsync());
    var root = infoDoc.RootElement;
    var email = root.TryGetProperty("email", out var emEl) ? emEl.GetString() : null;
    var prefUser = root.TryGetProperty("preferred_username", out var puEl) ? puEl.GetString() : null;
    var name = root.TryGetProperty("name", out var nmEl) ? nmEl.GetString() : null;

    var profile = await auth.UpsertSsoUserAsync(email, prefUser, name);
    await SignInUserAsync(ctx, profile);
    return Results.Redirect(returnUrl);
});

app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();

internal sealed record SendCodeReq(string? Email, string? Purpose);
internal sealed record RegisterReq(string? Email, string? Code, string? Username, string? Password, string? GameId, string? Avatar);
internal sealed record LoginPasswordReq(string? Email, string? Password);
internal sealed record LoginCodeReq(string? Email, string? Code);
internal sealed record ResetPasswordReq(string? Email, string? Code, string? NewPassword);
internal sealed record UpdateProfileReq(string? Username, string? GameId, string? Avatar);
