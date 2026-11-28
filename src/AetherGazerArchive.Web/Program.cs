using AetherGazerArchive.Web.Components;
using AetherGazerArchive.Web.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents()
    .AddInteractiveServerComponents();

builder.Services.AddSingleton<ArchiveDataService>();
builder.Services.AddSingleton<MemorialDbService>();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error", createScopeForErrors: true);
}

app.UseStatusCodePagesWithReExecute("/not-found");
app.UseAntiforgery();

app.MapStaticAssets();

// Minimal API for global search (fast JSON endpoint)
app.MapGet("/api/search", (string? q, ArchiveDataService archive) =>
    Results.Ok(archive.Search(q ?? "")));

app.MapGet("/api/bgm", (ArchiveDataService archive) =>
    Results.Ok(archive.BgmTracks));

app.MapGet("/api/tribute/{slug}", async (string slug, MemorialDbService db) =>
    Results.Ok(new { slug, count = await db.GetTributeCountAsync(slug) }));

app.MapPost("/api/tribute/{slug}", async (string slug, MemorialDbService db) =>
    Results.Ok(new { slug, count = await db.AddTributeAsync(slug) }));

app.MapRazorComponents<App>()
    .AddInteractiveServerRenderMode();

app.Run();
