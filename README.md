# 深空之眼档案馆 (AetherGazerArchive)

《深空之眼》非官方同人纪念档案馆网站源码（[https://skzy.us.ci/](https://skzy.us.ci/)），基于 **.NET 10 Blazor Web App (SSR + Minimal API + SQLite)** 构建，数据来自《深空之眼》BWIKI 与游戏客户端 `v5.3.6` 资源解包。

## 功能特性
- **修正者图鉴**（84 名修正者）：神系/关键词即时筛选、技能与档案、1-5 级心链档案全文、角色逸闻、语音台词与 **中文语音试听**、SQLite 致敬计数。
- **全站功能**：`Ctrl+K` 全站实时搜索（`/api/search`）、图片高清灯箱预览、全局浮动 **BGM 播放器**（12 首游戏原声）。
- **剧情档案**：57 个主线章节、856 个关卡剧情节点与对白阅读器（`/story/{id}`）。
- **世界观与图鉴**：六大神系、76 条设定名词、世界线、157 篇官方档案文献、70 套皮肤、82 套刻印、84 件权钥、700 张 CG、265 张壁纸与涂装精选立绘。
- **管理员纪念留言墙**（`/guestbook`）：基于 `Microsoft.Data.Sqlite` 持久化留言与致敬榜 Top 10。

## 目录结构
- `src/AetherGazerArchive.Web/`：.NET 10 Blazor Web App 主工程
- `data/`：结构化 JSON 数据（修正者、皮肤、权钥、刻印、剧情、文献、BGM 等）
- `scripts/`：HTML 数据迁移、客户端 `v5.3.6` 配置合并、音频转码等工具脚本
