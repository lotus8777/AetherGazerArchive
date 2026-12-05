using System.Security.Claims;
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
        options.ExpireTimeSpan = TimeSpan.FromDays(30);
        options.SlidingExpiration = true;
        options.LoginPath = "/auth";
    });
builder.Services.AddAuthorization();
builder.Services.AddCascadingAuthenticationState();
builder.Services.AddHttpContextAccessor();

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();

builder.Services.Configure<SmtpOptions>(builder.Configuration.GetSection("Smtp"));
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
    return ctx.SignInAsync(
        CookieAuthenticationDefaults.AuthenticationScheme,
        new ClaimsPrincipal(identity),
        new AuthenticationProperties
        {
            IsPersistent = true,
            ExpiresUtc = DateTimeOffset.UtcNow.AddDays(30)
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

app.MapPost("/api/auth/logout", async (HttpContext ctx) =>
{
    await ctx.SignOutAsync(CookieAuthenticationDefaults.AuthenticationScheme);
    return Results.Ok(new { success = true });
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
