# 深空之眼档案馆 (AetherGazerArchive)

《深空之眼》（Aether Gazer）非官方同人纪念档案馆网站源码，线上站点：[https://skzy.us.ci/](https://skzy.us.ci/)

- 项目仓库：[GitHub · lotus8777/AetherGazerArchive](https://github.com/lotus8777/AetherGazerArchive)
- 维护者联系：[Telegram (@kirbyofpopstar)](https://t.me/kirbyofpopstar) · [X (@capybalago)](https://x.com/capybalago)

基于 **.NET 10 Blazor Web App（Interactive Server + Minimal API）+ SQLite** 构建，数据整合自深空之眼 BWIKI、官方壁纸接口与游戏客户端 `v5.3.6` 资源解包（Unity AssetBundle、配置表、视频与音频）。界面采用「低饱和未来档案室 + 纸质卷宗细节 + 游戏原画」双主题设计（支持 **夜间档案库 / 纸质卷宗 / 自动**）。

> 往事如星，爱意永明。本站为玩家自发维护的纪念档案馆，与勇仕网络及《深空之眼》官方无关；游戏素材版权归原权利方所有。

## 项目背景

- 国服于 **2022 年 4 月 22 日**公测开服。
- 国服于 **2026 年 7 月 23 日**（V5.2）停止内容更新，**2026 年 9 月 17 日**转为陪伴服（数据封存、仍可登录）。
- 本站旨在在陪伴服关闭前，系统保存修正者设定、权钥与钥从、心链档案、主线剧情、美术资源、游戏影像与游戏原声，供管理员们随时回访盖亚世界。

媒体文件（图片、音频、视频、3D 模型）体积较大，**不在本 Git 仓库内**；仓库只保存源码与结构化 JSON 数据，JSON/数据库中记录的是相对媒体路径。

## 功能特性

### 页面

| 路由 | 页面 |
| --- | --- |
| `/` | 档案馆展示入口页（Gateway）：动态背景影像、唯一「进入档案馆」主入口、纪念影像弹窗、管理员纪念贴纸与馆员留言、档案状态卡（公测/陪伴服天数、v5.3.6 馆藏规模与最后整理日期）、`01`–`04` 编号分类入口 |
| `/home` | 档案馆首页：档案状态栏、原画首屏与编号展板、今日推荐档案 / 最近整理 / 从这里开始回顾三入口、`COLLECTION 01–06` 编号馆藏目录、盖亚世界势力与组织架构关系图、年份锚点与封存印章纵向大事记 |
| `/modifiers` | 修正者图鉴：桌面端左侧固定筛选栏 / 移动端可收起「筛选档案」抽屉、已选标签与一键清除、**图鉴墙 / 目录表**双模式切换 |
| `/modifiers/{slug}` | 修正者详情：立绘、技能、档案、心链 1–5 级全文、逸闻、语音台词与中文语音试听、抽卡动画播放、皮肤画廊、权钥/钥从页签 |
| `/story`、`/story/{id}` | 剧情档案：主线章节目录与对白阅读器（关卡节点、字幕） |
| `/world` | 世界观：`WORLD / 01–04` 六大神系、设定名词、世界线、官方档案文献卷宗 |
| `/skins` | 皮肤画廊（含 DLC 皮肤动态视频预览） |
| `/videos` | 游戏影像库：按剧情过场、皮肤动态、角色抽卡、活动与卡池分类筛选，支持灯箱弹窗播放与 MP4 下载 |
| `/sigils` | 刻印图鉴：套装效果与徽章 |
| `/functors`、`/keyfroms` | 权钥图鉴与钥从图鉴（含 **权钥 3D 彩色模型**：Three.js GLTF 查看器，可旋转/缩放） |
| `/cg` | CG 画廊（八大分类，高清灯箱预览） |
| `/wallpapers` | 壁纸库（官方壁纸、角色立绘壁纸、涂装精选、版本横/竖屏壁纸等） |
| `/music` | 原声音乐馆：专辑浏览与唱片机播放（含《问剑何从》等版本原声） |
| `/guestbook` | 管理员纪念留言墙与致敬榜 Top 10 |
| `/auth`、`/profile` | 账号注册/登录（邮箱验证码 + 密码）、个人资料与头像选择 |

### 全站能力

- **双主题切换**：支持 **夜间档案库**（低饱和深蓝灰档案室）与 **纸质卷宗**（暖调档案纸与微网格）实时切换及跟随系统，顶部导航收敛为「修正者、剧情、世界观、媒体库 + 档案分类」并适配移动端单行滚动与抽屉目录。
- **全局档案检索**：`Ctrl+K` 或顶部检索栏（「检索档案 / 输入角色、章节、物品」）唤起，`GET /api/search?q=` 实时检索修正者、皮肤、权钥、钥从、刻印、设定、文献与剧情。
- **BGM 播放器**：全局浮动播放器，曲目由 `GET /api/bgm` 提供；音乐馆页支持按专辑切换与收藏。
- **致敬计数**：修正者详情页可致敬，`GET/POST /api/tribute/{slug}` 持久化至 SQLite。
- **图片与视频灯箱**：CG、壁纸、立绘支持高清灯箱预览（过场插图同时用作页面随机背景）；游戏影像与宣传视频支持全屏弹窗播放与下载。
- **账号系统**：Cookie 认证（30 天滑动过期）+ 邮箱验证码（MailKit/SMTP，未配置时可走开发回退），接口见下文 API 一览。

## 内容规模

以下数字以仓库 `data/*.json` 实查为准（2026-12-05），运行时经脚本导入 SQLite 后供站点读取：

| 内容 | 数量 | 数据文件 |
| --- | --- | --- |
| 修正者 | 84 名（含 3,360 条语音台词、420 条中文语音文件，84 名均有中文语音） | `modifiers.json` |
| 主线剧情 | 40 章 / 742 关卡 / 950 个剧情节点 | `story_chapters.json`（另有 `story.json` 40 主线 + 46 活动索引） |
| 剧情字幕 | 17 组 | `story_subtitles.json` |
| CG | 826 张（主线 246、支线 175、背景 151、心链 59、过场 55、特殊 14、角色活动 23、心链高清 103） | `cg.json` |
| 壁纸 | 709 张（官方壁纸 264、角色立绘壁纸 201、涂装精选 14、版本横屏 116、版本竖屏 114） | `wallpapers.json` |
| 游戏影像 | 302 部（剧情过场 67、皮肤动态 51、角色抽卡 119、活动与卡池 65） | `videos.json` |
| 皮肤 | 101 套 | `skins.json` |
| 刻印 | 82 套 | `sigils.json` |
| 权钥 / 钥从 | 84 件 / 84 名 | `functors.json` |
| 官方档案文献 | 157 篇 | `lore_archives.json` |
| 世界观 | 六大神系、76 条设定名词、25 条世界线事件 | `world.json` |
| 原声音乐 | BGM 514 首；音乐专辑 38 张 / 477 首曲目 | `bgm.json`、`music_albums.json` |
| 头像 | 476 个（账号头像选择） | `avatars.json` |
| 版本记录 | 47 个版本（官方 BBS 抓取） | `bbs_versions.json` |

## 技术栈

- **框架**：.NET 10、ASP.NET Core Blazor Web App（Razor Components + Interactive Server Render Mode）
- **数据**：SQLite（`Microsoft.Data.Sqlite` 11.0.0），单文件 `archive.db`；启动时由 `ArchiveDataService` 全量加载至内存供页面与搜索使用
- **邮件**：MailKit 5.0.0（注册/登录/重置密码验证码）
- **前端**：原生 CSS（`wwwroot/css/app.css`，衬线标题 + 无衬线正文 + 等宽编号）+ 原生 JS（`wwwroot/js/archive.js`）；权钥 3D 查看器基于 Three.js（`wwwroot/vendor/three/`、`wwwroot/js/weapon3d.js`）
- **认证**：Cookie Authentication + DataProtection 密钥持久化
- **数据工具**：Python 3 脚本（`scripts/`），负责解包合并、JSON → SQLite 迁移、音频/视频提取与同步等离线管线

## 目录结构

```text
AetherGazerArchive/
├── README.md
├── data/                              # 结构化 JSON 数据（站点内容源）
│   ├── modifiers.json                 # 修正者（技能/心链/语音/档案）
│   ├── story_chapters.json            # 主线剧情章节与对白
│   ├── story.json / story_subtitles.json
│   ├── world.json                     # 神系/名词/世界线
│   ├── lore_archives.json             # 官方档案文献
│   ├── skins.json / sigils.json / functors.json
│   ├── cg.json / wallpapers.json / videos.json
│   ├── bgm.json / music_albums.json
│   └── avatars.json / bbs_versions.json
├── scripts/                           # 离线数据管线（Python）
│   ├── migrate_json_to_sqlite.py      # JSON → archive.db（核心迁移）
│   ├── merge_game_data.py             # 客户端配置合并
│   ├── extract_*.py                   # 客户端资源提取（BGM/皮肤/视频/武器模型等）
│   ├── build_video_catalog.py         # 游戏影像目录构建
│   ├── fetch_bbs_official.py 等        # 官方 BBS 版本与图片抓取
│   └── transcode_voices.py 等          # 语音转码、美术包同步
└── src/
    └── AetherGazerArchive.Web/        # Blazor Web App 主工程（net10.0）
        ├── Program.cs                 # 服务注册、认证、Minimal APIs
        ├── Models/ArchiveModels.cs    # 数据模型
        ├── Services/
        │   ├── ArchiveDataService.cs  # SQLite 只读加载与全站搜索
        │   ├── MemorialDbService.cs   # 留言墙/致敬持久化
        │   ├── UserAuthService.cs     # 注册/登录/验证码
        │   └── EmailService.cs        # SMTP 发信
        ├── Components/
        │   ├── Pages/                 # 各路由页面（见上表）
        │   ├── Layout/                # MainLayout / ShowcaseLayout
        │   └── Shared/                # AvatarPicker 等共享组件
        └── wwwroot/                   # CSS/JS/Three.js（不含业务媒体）
```

## 数据管线

```text
BWIKI 页面 + 客户端 v5.3.6 解包资源
        │  scripts/extract_*.py、merge_*.py、fetch_*.py、build_video_catalog.py
        ▼
data/*.json（结构化内容，可版本管理）
        │  scripts/migrate_json_to_sqlite.py
        ▼
archive.db（SQLite，规范化表）
        │  ArchiveDataService 启动加载
        ▼
Blazor 页面 + Minimal API（/api/search、/api/bgm 等）
```

媒体文件（WebP 图片、MP3 音频、MP4 视频、GLB 模型）由提取与同步脚本上传至服务器媒体目录，路径写入 JSON/数据库，不进 Git。

## 本地运行

前置条件：.NET 10 SDK、Python 3。

```bash
# 1. 生成数据库（默认输出至 src/AetherGazerArchive.Web/Data/archive.db）
python3 scripts/migrate_json_to_sqlite.py

# 2. 运行站点
dotnet run --project src/AetherGazerArchive.Web
```

说明：

- 数据库路径默认：Linux 为 `/opt/aether-archive-data/archive.db`，其他平台为项目 `Data/archive.db`；可用配置项 `Archive:DbPath` 覆盖。数据库缺失时应用会直接报错退出。
- 邮件验证码在 `appsettings.json` 的 `Smtp` 节配置；留空且 `AllowDevFallback=true` 时走开发回退（接口返回开发验证码），生产环境请配置真实 SMTP 并关闭回退。
- 本地缺少服务器媒体文件时，页面文字与结构可正常浏览，但图片/音频/视频会 404；完整复现需另行同步媒体目录。

## API 一览

均为 Minimal API（`Program.cs`）：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/search?q=` | 全站搜索（最多 24 条） |
| GET | `/api/bgm` | BGM 曲目列表 |
| GET | `/api/avatars` | 头像列表 |
| GET / POST | `/api/tribute/{slug}` | 查询 / 增加修正者致敬数 |
| GET | `/api/auth/me` | 当前登录状态 |
| POST | `/api/auth/send-code` | 发送邮箱验证码 |
| POST | `/api/auth/register` | 注册（邮箱 + 验证码 + 密码） |
| POST | `/api/auth/login-password` | 密码登录 |
| POST | `/api/auth/login-code` | 验证码登录 |
| POST | `/api/auth/reset-password` | 重置密码 |
| POST | `/api/auth/profile` | 修改用户名/游戏 ID/头像（需登录） |
| POST | `/api/auth/logout` | 退出登录 |

## 已知缺口与后续计划

- 部分心链记录仍为模板化文本，待对照游戏配置逐条复核；天垣系个别技能冷却与档案仍不完整，个别修正者页面待复审。
- 修正者英文名（`name_en`）尚未补全；皮肤获取方式仍有缺失项。
- 后续方向：继续补全文本细节与缺失素材、优化移动端体验与加载性能；配队/强度类主观内容暂不纳入。

## 致谢与声明

- 数据来源：深空之眼 BWIKI（wiki.biligame.com/dhmmr）、《深空之眼》游戏客户端资源、官方壁纸库与官方 BBS 版本公告。
- 本站为非官方同人纪念项目，仅供学习与纪念交流；《深空之眼》及相关素材的版权与商标归勇仕网络等原权利方所有。如权利方提出异议，将及时下架相关内容。
