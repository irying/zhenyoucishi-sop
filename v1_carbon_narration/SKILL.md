---
name: zelva-twist-shorts
description: 批量挖掘冷门强反转历史/热播剧背景小故事（如《广州风云》十三行秘闻、传记冷门切片、谍战博弈真事），并按 @ZelvaStudio 百万播放标准（全知第三人称现在时生活化冷幽默 + 硬核立信与穿帮反杀剧本 + Nano Banana 2.5D 欧漫冷暖体积光无字首帧 + Google Flow 8秒竖屏真角色动态表演 + 普通话第2版、角色插话与场景拟音 + 飞书直传）制作动画短片的「三智能体协同」工业化生产技能。当用户要求挖掘反转小故事、模仿 ZelvaStudio 做历史/影视原型动画短片、或批量生产竖屏反转故事成片推飞书时必须激活此技能。 也适用于本系列的抖音封面、发布文案及标签。
---

# `@ZelvaStudio` 级反转历史真动态短片工厂 (`zelva-twist-shorts`)

**2026-12-23 · g39_v1**　反转历史短片 carbon_v1 以[G39 高清开头与大字史料卡](/Users/mario/comic/orca_a/流程.md)为准。前两镜用动态源帧单独高码率编码，成片解码逐镜核对。默认 2.4 秒静默史料卡，三组金色标签和 64 px 暖白特粗宋体短句同时显示，另列出处和演绎说明。完整史料留在工程。旧版长片尾、出处口播和自动缩字不适用于本系列。

> Orca 新订单使用 Gemini Carbon 原稿，按 [制片流程](/Users/mario/comic/orca_a/流程.md) 的 carbon_v1 执行。原稿逐镜锁定，只调语气与读法。先取片核听，再离线合成。保留贴合剧情的原声对白及白色译文。按词组校音，字幕用原字，专名与数量单位不断，旁白结束再上史料卡。03 除原八项还需提交原稿、对白、字幕、读音四项实测证据。04 一次交付成片、审片卡、双封面、文案和标签。飞书仅主动推送异常和完成。

> 中文默认用用户选定的 B 版「顺着聊」表演方式，执行[普通话第 2 版与七类题材表演规范](references/light_v2.md)。开头用史实中的反常动作、危险或期限制造悬念，让历史故事自己收尾，不加现代类比。保留第 2 版声线和轻松的聊天语气。已选原稿只调整读法。审核时按此核验，历史样片只参考镜头。


本技能将全套实战验证过的工作流固化为**「三智能体分权制衡（选题猎手 → 执行导演 → 独立毒舌验片官）+ 数据与代码彻底解耦（代码固定为模板，新故事只换 `manifest.json` 内容）」**的批量生产管线。

> **必读参考库（执行前按需加载）**：
> - 7 大实战纠偏血泪红线与视觉声场硬参数：[pitfalls_and_specs.md](./references/pitfalls_and_specs.md)
> - Agent 1（选题猎手 & 剧本策划）提示词蓝图：[agent_1_story_hunter.md](./references/agent_1_story_hunter.md)
> - Agent 2（原画 & Flow 真动态执行导演）工序规范：[agent_2_zelva_producer.md](./references/agent_2_zelva_producer.md)
> - Agent 3（独立毒舌验片官 · 一票否决清单）：[agent_3_director_qc.md](./references/agent_3_director_qc.md)

---

## 一、 三智能体协同架构（每次批量生产标准编排）

主控 Agent（Coordinator）通过 `define_subagent` + `invoke_subagent` 按以下三阶段驱动，杜绝单 Agent 顾此失彼：

1. **阶段一：派发 `story-hunter`（只挖冷门强反转 & 写第三人称博弈脚本）**
   - `EnableWriteTools: false`（纯调研与剧本打磨，可使用 `search_web` 核查史料）。
   - **硬卡口**：严禁海瑞、苏东坡等大众老梗；专盯热播大剧背景道具/奇葩禁令/小人物撬动大帝国切片；强制回答「开工前 4 问」，剧本必须采用 **100% 全知第三人称（`他 / 名字`）+ 现在进行时现场感**，包含**“建立信任的具体硬手段”**与**“差点穿帮时的临场反杀”**，**新集默认 52～68 秒（9～11 段 + 2.4 秒静默大字史料卡，`hook_shots: 2`，每段 `<= 8.0 秒`；硬验收兼容旧集返修 48～108 秒）**，兼具轻松克制旁白与俏皮黑色冷幽默画面动作。
2. **阶段二：派发 `zelva-producer`（严格按 8 步模板执行，新故事只换 `manifest.json`）**
   - `EnableWriteTools: true`，`EnableSubagentTools: true`（可并行调度 `image-generator` 画无字首帧）。
   - 严禁擅自改回纯 2D SVG 纸片人或静态图推拉 PPT！统一使用固定代码模板 [episode_template_runner.py](./scripts/episode_template_runner.py) 驱动配音导时间轴、Google Flow 真动态生成、感官声场混音与安全区黄字合成。
3. **阶段三：派发 `director-qc`（独立毒舌验片 —— 未拿 `PASS` 严禁推飞书！）**
   - 独立调用 `read_file` 审看成片视频流、抽帧总表与音频转录，逐条核对 [agent_3_director_qc.md](./references/agent_3_director_qc.md) 的 **8 项一票否决红线**（实测帧间光流 `motion_score > 1.8` 真动起来、零第一人称“我”、零年份/数字打架如 `1939 vs 1944`、零 AI 伪文字、零解释性文字木牌、零中文豆腐块、`< 25.5 MB` 飞书原生可播）。

---

## 二、 按顺序锁死的 8 步标准工序（从看样片到飞书交付）

### 第 1 步：看样片、量基准（新赛道立项必做）
运行样片量化脚本 [analyze_samples.py](./scripts/analyze_samples.py) 测量目标爆款的 `WPM`（基准 `152~162 WPM`）、平均切镜时长、动态镜头占比与每秒总览拼图。

### 第 2 步：选冷门强反转故事、写第三人称博弈脚本
由 `story-hunter` 产出候选故事（每条先写**一句话反直觉反转 + 首尾同一道具无缝 Loop 闭环 + 史料出处**）。导演选定后，写出 9～11 段第三人称现在时剧本（前两镜设 `hook_shots: 2` 组成 3～4 秒直球反问开场钩，每段同时写明中文旁白与**单行英文两拍具体角色动作提示词**）。

### 第 3 步：配音并导出实测分句时间表（全片对齐总锚点）
- 统一调用固定模板和 light_audio.py，普通话第 2 版为旁白，1～2 句角色接话。依实测语音生成 audio/words_full.json 和 output/mix_full.json，不回退旧声线。

### 第 4 步：拆静音级分镜（关掉声音也能看懂）
为每段设计明确的镜头语言与俏皮反差动作：**严禁靠举写字木牌交代剧情**！破产就演“抖空蛋篓飞出苍蝇+母鸡啄耳朵”，立威就演“卡着怀表压住真邮戳密信+对面捶胸顿足”，穿帮反杀就演“暗房空海面震怒 → 边憋笑边在照片上画小墓碑剪小报讣告”。

### 第 5 步：定画风与主角锁脸（先画主角 1 张图比对样片，过了再铺全片）

执行[人物辨识与跨镜连续性](references/character_continuity.md)。剧情线索由指定人物独有，逐角色检查原画、动态、同框和封面。

调用 `image-generator`（Nano Banana）严格按 `ZelvaStudio` 2.5D 圣经生成 `9:16` 竖屏首帧：
- **铁律**：2D 欧漫细钢笔手绘人物（分角色设计的五官、表情与交叉排线衣褶）+ 真 3D 透视建筑舞台 + **冷蓝暗室与高窗/台灯暖橙轮廓逆光（Rim Light）** + 浅景深散焦（DoF）；
- **零字铁律**：画面内 **严禁出现任何文字、字母、数字、钟表刻度数字（只画指针）**，彻底杜绝 AI 乱码及 `1939 vs 1944` 年份穿帮。

### 第 6 步：驱动 Google Flow 真三维运镜与角色表演
通过 [comic_flow_client.py](./scripts/comic_flow_client.py) 驱动本机专用登录态 Chrome（`~/Library/Application Support/DigitalHumanFlow`），选用 `Omni 1.2 Flash`、`9:16`、`8 秒`（24 点/段）执行 `/animate`：
- 每个镜头必须有明确的**运镜理由**（过肩反打推近、隔着虚化前景后拉、绕桌弧线环绕、跟随踹飞横移）与**连续两拍角色动作**；
- 本地自动按素材+提示词做 SHA-256 缓存，段间停顿 `3.0~3.5s`，遇到登录失效或风控提示立即停机汇报，严禁自动绕过。

### 第 7 步：先出前 3 段（~20 秒）真动态开头小样，过了再铺全片
Orca 批量制作默认全片，按需小样可用 --pilot-clips 3。只预听使用 --audio-only。

### 字幕按意群断句

制片前在每集 manifest.json 的 `caption_terms` 数组列出新出现且不可拆开的年号、人名、地名、船名、机构名和易拆词组。用 `scripts/caption_phrases.py` 统一分词与验收。先按停顿和语义分段，再贴合声波。每条最多 11 字。录音、镜头和相邻字幕都要检查，不能为了均分字数把专名切开。03 复查字幕与旁白，发现拆词退回调整，详见 [字幕断句](references/light_v2.md#字幕断句)。

### 第 8 步：感官声场混音、高悬念零剧透封面、电影片尾极简宋体真事落版、`director-qc` 独立验片与飞书直传
- 用 light_audio.py 在实际动作和笑点处混入拟音，取消全程怀表、心跳和低频铺底。本系列按 G39 规范使用 2.4 秒静默大字卡。成片通过八项核验后由 04 按封面第 2 版包装并走回执队列。

---

## 三、 新故事一键换内容模板用法（代码不动，只换 `manifest.json`）

制作任何新故事（如《广州风云》哥德堡号沉船后的股东回报、假辫子园丁偷茶树等），只需在 `/Users/mario/comic/projects/<story_slug>/` 下生成一份 `manifest.json` 与首帧图目录，直接运行固定模板：

```bash
# 可选本地三镜小样


/Users/mario/Documents/数字人/workbench/.venv/bin/python \
  /Users/mario/.gemini/config/skills/zelva-twist-shorts/scripts/episode_template_runner.py \
  --manifest /Users/mario/comic/projects/<story_slug>/manifest.json \
  --pilot-clips 3

# 合成全片后移交 03 审片


/Users/mario/Documents/数字人/workbench/.venv/bin/python \
  /Users/mario/.gemini/config/skills/zelva-twist-shorts/scripts/episode_template_runner.py \
  --manifest /Users/mario/comic/projects/<story_slug>/manifest.json
```

### 抖音封面与文案默认规范

制作或返修包装先读[双封面与发布标题规范](references/douyin_cover_v2.md)，打开[正常字形参考](assets/douyin-normal-reference.jpg)。使用 [Swift 模板](scripts/douyin_v2.swift) 独立排版 9:16 与 3:4，保留原画和斜黄条，字形等比。仅抖音发布标题 `publish_title` 限 20 字，标点也计入。封面三行无合计字数上限。返修时逐字保留原封面标题，除非用户明确要求改文案。标题单独保存并放在交付文案第一行。旧书法脚本仅供明确复刻旧样时使用。单独改封面不重制或发布视频。

在 /Users/mario/comic 的 Orca 方案 A 中，按 orca_a/流程.md 分工。03 只通过 queue_a.py pass 提交八项核验，04 从已审素材中选图并写 douyin.json，preview 验图后 packed，飞书监控统一按集交付。各室禁止另行直推、改写已审视频或重复发片。此分工优先于上文单独制片的直推步骤。
