# V1 老版制片 SOP：`carbon_v1 / g39_v1`（@ZelvaStudio 2.5D 欧漫解说流）

本目录完整归档截至 **2026-12-23** 的老版工业化制片体系（六室 Orca 分权流水线 + 2.5D 欧漫冷幽默解说流），适用于强智斗、冷门奇案、商战反转等叙事解说类题材。

## 文档清单
- [AGENTS.md](./AGENTS.md)：工作区制片总规与六室模型分工（01 编剧 / 02A·02B 原画 / 02C 动态与合成 / 03 独立审片 / 04 抖音包装）
- [流程.md](./流程.md)：Orca 方案 A 完整状态机交接指令、G39 高清开头与 2.4 秒大字史料卡规范
- [黄金开头标准.md](./黄金开头标准.md)：0–3.5 秒两镜直球反问钩（`hook_shots: 2`）与 52–68 秒高完播五维标准
- [人物造型标准.md](./人物造型标准.md)：去通用长尖鼻、角色身份线索归属与跨镜锁脸检查法
- [封面标题参考.md](./封面标题参考.md)：知名人物/地标/品牌关联封面起题法
- [SKILL.md](./SKILL.md)：`zelva-twist-shorts` 技能主规与 8 步标准工序
- [pitfalls_and_specs.md](./pitfalls_and_specs.md)：8 大实战血泪避坑红线库

## 核心脚本（已脱敏）
- [scripts/comic_flow_client.py](./scripts/comic_flow_client.py)：Google Flow `/animate`（`Omni 1.2 Flash` 8s 9:16）浏览器互斥锁与本地 SHA-256 缓存驱动器
- [scripts/episode_template_runner.py](./scripts/episode_template_runner.py)：数据与代码解耦的全片渲染固定模板
- [scripts/voice_v2.py](./scripts/voice_v2.py)：本机离线 Apple Silicon MLX `Qwen3-TTS-12Hz-1.7B-Base-6bit` 旁白与角色补配引擎
- [scripts/light_audio.py](./scripts/light_audio.py)：1.0x 语速测量、静音压缩与 15 种波形拟音合成器
