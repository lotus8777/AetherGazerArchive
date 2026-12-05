namespace AetherGazerArchive.Web.Models;

public sealed class ModifierInfo
{
    public string Slug { get; set; } = "";
    public string Name { get; set; } = "";
    public string ShortName { get; set; } = "";
    public string Portrait { get; set; } = "";
    public string Rarity { get; set; } = "";
    public string Faction { get; set; } = "";
    public string Element { get; set; } = "";
    public string CombatType { get; set; } = "";
    public string Mechanism { get; set; } = "";
    public string Obtain { get; set; } = "";
    public string FunctorName { get; set; } = "";
    public string FunctorIcon { get; set; } = "";
    public string WeaponModuleIcon { get; set; } = "";
    public string WeaponModel { get; set; } = "";
    public string KeyfromName { get; set; } = "";
    public string KeyfromIcon { get; set; } = "";
    public string KeyfromDesc { get; set; } = "";
    public string KeyfromStory { get; set; } = "";
    public string Bio { get; set; } = "";
    public string OfficialDesc { get; set; } = "";
    public string WeaponDesc { get; set; } = "";
    public List<HeartChainItem> HeartChains { get; set; } = [];
    public string AnecdoteTitle { get; set; } = "";
    public string AnecdoteContent { get; set; } = "";
    public string DrawVideo { get; set; } = "";
    public List<string> VoiceLines { get; set; } = [];
    public List<string> AudioFiles { get; set; } = [];
    public List<SkinGalleryItem> Skins { get; set; } = [];
    public List<SkillInfo> Skills { get; set; } = [];
    public List<ArchiveEntry> Archive { get; set; } = [];
}

public sealed class HeartChainItem
{
    public string Title { get; set; } = "";
    public string Content { get; set; } = "";
}

public sealed class LoreArchiveItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Content { get; set; } = "";
}

public sealed class StoryChapter
{
    public int Id { get; set; }
    public string ChapterNum { get; set; } = "";
    public string Title { get; set; } = "";
    public string Version { get; set; } = "";
    public string ReleaseDate { get; set; } = "";
    public string BbsUrl { get; set; } = "";
    public List<StoryStage> Stages { get; set; } = [];
    public List<StoryDialogue> Dialogues { get; set; } = [];
}

public sealed class StoryStage
{
    public int Id { get; set; }
    public string StageNum { get; set; } = "";
    public string Name { get; set; } = "";
    public List<StoryNode> Nodes { get; set; } = [];
}

public sealed class StoryNode
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Desc { get; set; } = "";
    public string BgmKey { get; set; } = "";
    public List<StoryDialogue> Dialogues { get; set; } = [];
}

public sealed class StorySubtitle
{
    public string Id { get; set; } = "";
    public string Title { get; set; } = "";
    public List<StorySubtitleLine> Lines { get; set; } = [];
}

public sealed class StorySubtitleLine
{
    public double StartSec { get; set; }
    public double EndSec { get; set; }
    public string Content { get; set; } = "";
}

public sealed class StoryDialogue
{
    public string Speaker { get; set; } = "";
    public string Content { get; set; } = "";
}

public sealed class BgmTrack
{
    public string Key { get; set; } = "";
    public string Title { get; set; } = "";
    public string Category { get; set; } = "";
    public string File { get; set; } = "";
    public string Duration { get; set; } = "";
}

public sealed class MusicAlbum
{
    public int Id { get; set; }
    public string AlbumName { get; set; } = "";
    public string VerName { get; set; } = "";
    public string Cover { get; set; } = "";
    public List<MusicAlbumTrack> Tracks { get; set; } = [];
}

public sealed class MusicAlbumTrack
{
    public int Id { get; set; }
    public string Title { get; set; } = "";
    public string Author { get; set; } = "";
    public string Detail { get; set; } = "";
    public string Key { get; set; } = "";
    public string File { get; set; } = "";
    public bool Playable { get; set; }
    public string Duration { get; set; } = "";
}

public sealed class SkinGalleryItem
{
    public string Image { get; set; } = "";
    public string Caption { get; set; } = "";
    public string VideoUrl { get; set; } = "";
}

public sealed class SkillInfo
{
    public string Slot { get; set; } = "";
    public string Icon { get; set; } = "";
    public string Name { get; set; } = "";
    public string Element { get; set; } = "";
    public string Cooldown { get; set; } = "";
    public string Cost { get; set; } = "";
    public string Description { get; set; } = "";
}

public sealed class ArchiveEntry
{
    public string Label { get; set; } = "";
    public string Value { get; set; } = "";
}

public sealed class SkinItem
{
    public string Name { get; set; } = "";
    public string Faction { get; set; } = "";
    public string Image { get; set; } = "";
    public string ModifierName { get; set; } = "";
    public string ModifierSlug { get; set; } = "";
    public string Obtain { get; set; } = "";
    public string VideoUrl { get; set; } = "";
}

public sealed class FunctorItem
{
    public string FunctorName { get; set; } = "";
    public string FunctorIcon { get; set; } = "";
    public string WeaponModuleIcon { get; set; } = "";
    public string WeaponModel { get; set; } = "";
    public string ModifierName { get; set; } = "";
    public string ModifierSlug { get; set; } = "";
    public string Faction { get; set; } = "";
    public string WeaponDesc { get; set; } = "";
    public string KeyfromName { get; set; } = "";
    public string KeyfromIcon { get; set; } = "";
    public string KeyfromDesc { get; set; } = "";
    public string KeyfromStory { get; set; } = "";
}

public sealed class SigilItem
{
    public string Name { get; set; } = "";
    public string Category { get; set; } = "";
    public string Icon { get; set; } = "";
    public string Quote { get; set; } = "";
    public List<string> Badges { get; set; } = [];
    public string Effect { get; set; } = "";
}

public sealed class CgCategory
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public List<CgItem> Items { get; set; } = [];
}

public sealed class CgItem
{
    public string Title { get; set; } = "";
    public string Image { get; set; } = "";
}

public sealed class WallpaperCategory
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public List<WallpaperItem> Items { get; set; } = [];
}

public sealed class WallpaperItem
{
    public string Title { get; set; } = "";
    public string Alt { get; set; } = "";
    public string Resolution { get; set; } = "";
    public string Image { get; set; } = "";
}

public sealed class StoryData
{
    public List<MainStoryItem> Main { get; set; } = [];
    public List<EventStoryItem> Events { get; set; } = [];
    public List<CharStoryItem> Chars { get; set; } = [];
}

public sealed class MainStoryItem
{
    public string Chapter { get; set; } = "";
    public string Title { get; set; } = "";
    public string Version { get; set; } = "";
    public string ReleaseDate { get; set; } = "";
    public string Summary { get; set; } = "";
    public string BbsUrl { get; set; } = "";
}

public sealed class EventStoryItem
{
    public string Title { get; set; } = "";
    public string Version { get; set; } = "";
    public string ReleaseDate { get; set; } = "";
    public string Summary { get; set; } = "";
    public string BbsUrl { get; set; } = "";
}

public sealed class CharStoryItem
{
    public string ModifierName { get; set; } = "";
    public string Story { get; set; } = "";
}

public sealed class WorldData
{
    public List<FactionInfo> Factions { get; set; } = [];
    public List<GlossaryItem> Glossary { get; set; } = [];
    public List<TimelineItem> Timeline { get; set; } = [];
}

public sealed class FactionInfo
{
    public string Name { get; set; } = "";
    public string Color { get; set; } = "";
    public string Icon { get; set; } = "";
    public string Description { get; set; } = "";
    public string SourceName { get; set; } = "";
    public string SourceUrl { get; set; } = "";
}

public sealed class GlossaryItem
{
    public string Term { get; set; } = "";
    public string Definition { get; set; } = "";
}

public sealed class TimelineItem
{
    public string Era { get; set; } = "";
    public string Event { get; set; } = "";
}

public sealed record SearchResult(string Category, string Title, string Subtitle, string Url, string? Image = null);

public sealed class AvatarItem
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public string Category { get; set; } = "";
    public string Faction { get; set; } = "";
    public string Image { get; set; } = "";
}

public sealed class VideoItem
{
    public string Id { get; set; } = "";
    public string Category { get; set; } = "";
    public string CategoryName { get; set; } = "";
    public string Title { get; set; } = "";
    public string ModifierName { get; set; } = "";
    public string ModifierSlug { get; set; } = "";
    public string Faction { get; set; } = "";
    public string SkinName { get; set; } = "";
    public string VideoUrl { get; set; } = "";
    public string PosterUrl { get; set; } = "";
    public long SizeBytes { get; set; }
    public bool HasAudio { get; set; }
}

public sealed class AchievementCategory
{
    public int Id { get; set; }
    public string Key { get; set; } = "";
    public string Name { get; set; } = "";
    public string Icon { get; set; } = "";
    public int Count { get; set; }
}

public sealed class AchievementReward
{
    public int ItemId { get; set; }
    public string Name { get; set; } = "";
    public string Icon { get; set; } = "";
    public int Count { get; set; }
}

public sealed class AchievementItem
{
    public int Id { get; set; }
    public int TypeId { get; set; }
    public string TypeKey { get; set; } = "";
    public string TypeName { get; set; } = "";
    public string TypeIcon { get; set; } = "";
    public string Name { get; set; } = "";
    public string Desc { get; set; } = "";
    public int Need { get; set; }
    public bool IsHide { get; set; }
    public List<AchievementReward> Rewards { get; set; } = [];
}

public sealed class AchievementStoryItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public int UnlockPoint { get; set; }
    public string Desc { get; set; } = "";
}

public sealed class DecorationCategory
{
    public string Key { get; set; } = "";
    public string Name { get; set; } = "";
    public int Count { get; set; }
}

public sealed class DecorationItem
{
    public int Id { get; set; }
    public string Category { get; set; } = "";
    public string CategoryName { get; set; } = "";
    public string Name { get; set; } = "";
    public string Desc { get; set; } = "";
    public string Obtain { get; set; } = "";
    public string Image { get; set; } = "";
    public bool IsDynamic { get; set; }
    public string Resource { get; set; } = "";
    public string SubGroup { get; set; } = "";
}

public sealed class GameItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Category { get; set; } = "";
    public string CategoryName { get; set; } = "";
    public int Rare { get; set; }
    public string Desc { get; set; } = "";
    public string Icon { get; set; } = "";
}

public sealed class EnemySkill
{
    public string Name { get; set; } = "";
    public string Desc { get; set; } = "";
}

public sealed class EnemyItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public int RaceId { get; set; }
    public string RaceName { get; set; } = "";
    public int TypeId { get; set; }
    public string TypeName { get; set; } = "";
    public string Desc { get; set; } = "";
    public List<string> Information { get; set; } = [];
    public List<EnemySkill> Skills { get; set; } = [];
    public string Image { get; set; } = "";
}

public sealed class ServantItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public int Rare { get; set; }
    public string Faction { get; set; } = "";
    public string Desc { get; set; } = "";
    public string EffectDesc { get; set; } = "";
    public string Story { get; set; } = "";
    public string ModifierSlug { get; set; } = "";
    public string ModifierName { get; set; } = "";
    public string Image { get; set; } = "";
}

public sealed class ComboHeroRef
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Slug { get; set; } = "";
    public string Portrait { get; set; } = "";
}

public sealed class ComboSkillItem
{
    public int Id { get; set; }
    public int SkillId { get; set; }
    public string Name { get; set; } = "";
    public string Desc { get; set; } = "";
    public List<ComboHeroRef> Heroes { get; set; } = [];
    public string Icon { get; set; } = "";
}

public sealed class ChatEmojiItem
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public int CategoryId { get; set; }
    public string CategoryName { get; set; } = "";
    public string Desc { get; set; } = "";
    public string Image { get; set; } = "";
}

public sealed class SpecialLetterItem
{
    public int Id { get; set; }
    public string Title { get; set; } = "";
    public string Sender { get; set; } = "";
    public string SendDate { get; set; } = "";
    public int HeroId { get; set; }
    public string ModifierSlug { get; set; } = "";
    public string Avatar { get; set; } = "";
    public string Content { get; set; } = "";
}
