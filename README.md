# 真有此事｜AI 反转历史短片双轨制片 SOP 仓库

本仓库沉淀「真有此事」反转历史动画短片工厂的两套完整工业化制片 SOP 与可执行脚本：

| 版本 | 目录 | 定位与风格 | 核心链路 | 适用题材 |
| :--- | :--- | :--- | :--- | :--- |
| **V1 老版 SOP**<br>`carbon_v1 / g39_v1` | [v1_carbon_narration/](./v1_carbon_narration/) | **@ZelvaStudio 2.5D 欧漫解说叙事流**<br>（轻松聊感旁白 + 角色原声插话 + 无 BGM 干声拟音 + 2.4s 大字史料卡 + 六室 Orca 流水线） | 01 编剧 → 02A/B Nano Banana 2.5D 欧漫首帧 → 02C Flow 8s 真动态 + MLX 旁白 + 15 种拟音 → 03 独立验收 → 04 抖音双封面队列交付 | 强博弈、冷幽默、商战/奇案/智斗类反转历史（如十三行、宋慈、金融奇案） |
| **V2.8 最新版 SOP**<br>`anime_cinema_v1`<br>*(2026-12-25 全面升级)* | [v2_anime_cinema/](./v2_anime_cinema/) | **「Step 0 三方 PK × 六色六质 / 凡人斩神百米巨兽 × 电影级自然混音」**<br>（80% 热血剧场国漫皮 + 20% 好莱坞大片骨 + 十二大代码硬断言红线 + 43 首零撞曲电影原声库） | **Step 0 三方盲评 PK & 2×3 概念主视觉拍板** → 预验双封面 → 原生 0.00s 零重复 10 镜首帧 → Flow 脱敏 8s 真动态（108+ 镜连续 0 拦截）→ `jieba` 不断词 68px 暖白特粗黑 + 82px 金字 + 三行史料落版 + 电影三轨自然混音 | 全朝代跨题材大片（医神/古建/科技/金融/奇案/抗战/治水/基建），尤其适合**凡人斩百米虚化巨兽**与超级视觉奇观 |

---

## V1 → V2.8 核心演进对比（2026-12-25 实战 22 集验证）

| 维度 | V1 老版 (`carbon_v1 / g39_v1`) | V2.8 最新版 (`anime_cinema_v1`) |
| :--- | :--- | :--- |
| **前期立项闸门** | 单模型直接写本开机 | **新增强制 Step 0**：三方独立多模型（导演 × 算法 × 红队）8 选 6 盲评 PK，落盘 `STEP0_BIBLE.md` + 2×3 概念主视觉拍板（零浪费直接复用为 `S07` 封面母帧） |
| **画面与防撞脸** | 2.5D 欧漫细黑钢笔舞台喜剧感 | **「六色六质」与「六兽六色 · 百米虚化巨兽」矩阵**：80% 热血剧场国漫皮 + 20% 好莱坞大片骨，单批 6 集严锁 6 套独立色域与巨兽剪影，彻底告别“全系黑夜爆金光” |
| **第一屏与字幕** | 1.0x 密集解说 + 角色对白，72px 明黄静态字幕 | **原生 0.00s 炸裂第一屏（代码硬断言 10 镜 0 重复）** + **`jieba` 词典级不断词 68px 暖白特粗黑 + 仅 2 处 82px 亮金重点** + **片尾 2.35s 居中三行金色真实史料落版** |
| **音频与防聒噪** | 停用 BGM，仅 15 种合成拟音 | **43 首免版税电影原声库（22 集主原声零撞车 + 专属情绪尾奏）** + 双层频谱动态包络（0–4 镜低通柔化压至 `0.16–0.25`，仅第 7 镜燃一次）+ 削刺耳频段电影人声 |
| **码率与交付** | 单文件 `< 25.5 MB` | **双码率解耦**：本地保留 `85–125 MB`（`CRF 16`）抖音高码率母版 + 自动生成 `< 19.5 MB` 飞书审片版 |
| **风控与稳定性** | 仅规避画面乱码 | **十二大硬约束红线库** + Flow 物理光学脱敏词典（创 **108+ 镜连续 0 拦截**纪录）+ Nano Banana 单路自愈与 `HTTP 429` 配额断点自动续跑 |

---

## 目录导航

- 老版 V1 全套文档与脚本：[v1_carbon_narration/README.md](./v1_carbon_narration/README.md)
- 新版 V2.8 完整实战 SOP：[v2_anime_cinema/SOP.md](./v2_anime_cinema/SOP.md)
- **Step 0 三方盲评 PK 作战手册（含「六色六质」与「六兽六色」范式）**：[v2_anime_cinema/STEP0_PK_PLAYBOOK.md](./v2_anime_cinema/STEP0_PK_PLAYBOOK.md)
- **十二大坏毛病强约束红线库（代码断言 + 流程闸门）**：[v2_anime_cinema/REDLINES_HARD_CONSTRAINTS.md](./v2_anime_cinema/REDLINES_HARD_CONSTRAINTS.md)
- **开源大片 & 日漫镜头参考库（Sakugabooru / Shot.Cafe / FilmGrab 等）**：[v2_anime_cinema/shot_archetypes_library.md](./v2_anime_cinema/shot_archetypes_library.md)
- 最新核心渲染引擎（22 集零撞曲 + `jieba` 不断词 68px）：[v2_anime_cinema/scripts/cinema_v27_master_engine.py](./v2_anime_cinema/scripts/cinema_v27_master_engine.py)
- 新版 V2 实战定稿样板配置：[v2_anime_cinema/examples/](./v2_anime_cinema/examples/)
