# 电影 / 漫威 / 科幻 / 日漫开源镜头参考库与合规视觉转译圣经 (`shot_archetypes_library.md`)

本手册沉淀全球可免费检索或 GitHub 开源的影视与动漫顶级分镜/构图/作画参考库，以及如何合规将其视听语法（构图、透视、光影、运镜、剪辑节奏）转译到「真有此事」Nano Banana + Google Flow 管线，彻底摆脱单一模板审美疲劳。

---

## 一、 电影 / 漫威 / 科幻大片免费镜头与运镜参考库

| 资源 | 网址 | 免费 / 开源属性 | 核心优势与实操用途 |
| :--- | :--- | :--- | :--- |
| **FilmGrab** | `https://film-grab.com/` | 100% 免费免登录 | 近 4,000 部电影高清静帧（含《银翼杀手2049》《盗梦空间》《星际穿越》等），按导演/摄影师/画幅找大片级构图与色板 |
| **Shot.Cafe** | `https://shot.cafe/` | 100% 免费社区工具 | 24,000+ 镜头，强项是**实景打光（practical lamps）、颜色、画幅与 RGB 示波器**细粒度检索 |
| **Eyecandy** | `https://eyecannndy.com/` | 免费动态百科 | **直接按运镜与剪辑技法分类**（Dolly Zoom、Whip Pan、Snorricam、Match Cut、光影转场），写 Google Flow 运镜词前必看 |
| **Movie-Screencaps** | `https://movie-screencaps.com/` | 100% 免费 | 覆盖《复仇者联盟》《沙丘》《盗梦空间》等商业大片 1080p/4K 逐帧图库，支持整片拆解景别递进与切镜节奏 |
| **ScreenMusings** | `https://screenmusings.org/` | 100% 免费 | 主打按**色板（Color Palette）**与摄影师检索蓝光截帧，校准全片体积光配色 |
| **Flim.ai** | `https://flim.ai/` | Freemium（免费无限语义搜） | 200 万+ 电影/剧集/MV 帧，支持自然语言盲搜情绪与构图（如 `"giant sandstorm silhouette"`） |
| **ShotOnWhat?** | `https://shotonwhat.com/` | 免费 | 反查科幻/漫威大片真实焦段、变形宽银幕镜头（Anamorphic）与摄影机规格，直接写入 AI 光学参数 |

---

## 二、 日漫顶级作画（《海贼王》《火影》《鬼灭》《咒术》《巨人》）开源与公开库

| 资源 | 网址 / API | 核心用法 |
| :--- | :--- | :--- |
| **Sakugabooru（首选 · 开放只读 JSON API）** | `https://www.sakugabooru.com/`<br>API 示例：`https://www.sakugabooru.com/post.json?tags=one_piece+impact_frames+order:score&limit=50` | 100% 免费免鉴权！直接用「番剧 Tag + 技法 Tag + `order:score`」捞取全站最高赞神作画：<br>• 番剧：`one_piece`、`naruto`、`kimetsu_no_yaiba`、`jujutsu_kaisen`、`shingeki_no_kyojin`<br>• 技法：`impact_frames`（黑白冲击帧）、`yutapon_cubes`（中村丰几何碎石）、`background_animation`（背动狂转）、`rotation`（360° 环绕）、`smears`（极速残影）、`lightning`、`debris` |
| **Fancaps Anime / Animation Screencaps** | `https://fancaps.net/`<br>`https://animationscreencaps.com/` | 100% 免费单集高清逐帧，补齐 Sakugabooru 之外的**文戏构图、悬疑空镜、人物压迫感特写与景别切换节奏** |
| **Settei Dreams** | `https://setteidreams.net/` | 官方日漫设定集（角色三视图、表情表、建筑布局图），学习如何用极简线条稳住跨镜人物结构 |
| **Character Design References** | `https://characterdesignreferences.com/` | 专业动画 Storyboards（分镜稿）、概念画与剪影设计档案库 |

---

## 三、 GitHub 开源运镜、分镜提示词库与数据集

1. **`Rylaispirit/cinematic-video-prompt-skill`** (`https://github.com/Rylaispirit/cinematic-video-prompt-skill`) — 700+ 电影镜头角度、运镜轨迹、布光、构图与调色英文标准词典，可直接挂载为 Agent 提示词组件。
2. **`ai-boost/awesome-image-video-prompts`** (`https://github.com/ai-boost/awesome-image-video-prompts`) — ~3.8k Stars，覆盖 Veo / Kling / Seedance 的图生视频与文生视频实战公式。
3. **`agbelemi/google-flow-scripting-skill`** & **`aliswl20/Veo-3-Json-Prompt`** — 专为 Google Flow / Veo 3.1 设计的「冻结全局主体块 + 增量修改 action/camera」结构化 JSON 分镜蓝图。
4. **`sirioberati/ai-filmmaking-camera-control-seedance-2-5`** — 137 种电影运镜调度标准词库。
5. **`aiandcivilization/Img2Vid-Prompts`** — 专攻首帧图生视频的「动词 + 副词」精准运动语法，大幅降低画面畸变。
6. **`KytraScript/SakugaDataset`（Sakuga-42M）** — 4,200 万关键帧开源动画研究数据集。
7. **`bytedance/Shot2Story`** & **`movienet/movienet-tools`** — 电影景别/运镜开源分类数据集与逐镜自然语言描述基准。

---

## 四、 合规转译红线与四大跨风格原创配方

> **铁律（三绝不 + 三只学）**：绝不喂影视截帧洗稿、绝不复用版权角色外貌与 IP 符号、绝不在 Prompt 写版权角色名；**只提取镜头焦段/几何构图、冷暖体积光动力学、背动/巨物尺度/碎块物理与冲击帧剪辑节奏**，套入原创中国历史人物与器物。

### 风格 1：漫威《奇异博士》镜像空间 × 《骇客帝国》密码矩阵
- **适用题材**：古代金融防伪（`G50` 日昇昌 56 字密押诗）、科举密码（`G45` 微书汗衫）、商战账本拆局。
- **核心视觉语言**：荷兰倾斜广角（Dutch angle）+ 建筑/纸张纤维三维几何折射折叠 + 悬空发光金色几何光环与密文符纹 + 假票触发猩红报错裂成玻璃碎片。

### 风格 2：硬核科幻《沙丘》巨物压迫 × 《星际穿越》时空觉醒
- **适用题材**：国宝文物觉醒（`G49` 宝鸡何尊）、超级古代工程（`D07-08` 紫禁城 70 公里冰滑道运 300 吨巨石、`G31` 北宋 12 米水运仪象台）。
- **核心视觉语言**：16mm 超广极低仰角 + `1:20` 巨物压迫尺度（Megalophobia）+ 冷峻工业废土/极寒雪原雾霭 + 一道撕裂暗室的液态熔金神光穿透三千年时空。

### 风格 3：《海贼王》霸王色威压 × 暗黑帝王/商业狂人
- **适用题材**：帝王财技（`G47` 汉武帝一尺白鹿皮强卖四十万）、商业狂人（`G28` 牟其中罐头换苏联大客机）、战火突围（`D04-06` 卢作孚宜昌大撤退）。
- **核心视觉语言**：14mm 夸张广角透视畸变 + 极端实体重量反差（一尺白皮压垮金山铜钱车）+ 霸王色黑红能量气浪与闪电裂地 + 狂风掀衣的绝代狂气。

### 风格 4：《火影忍者》无限封印术 × 疾风传高速反差喜剧
- **适用题材**：鉴宝造假与荒诞反转（`G48` 乾隆狂题 55 处《富春山居图》假画、`G18` 张大千高仿骗过欧美名馆、`G17` 大清国库脱衣防盗反少 925 万两）。
- **核心视觉语言**：高速背动环绕（`background_animation`）+ 残影连击（`smears`）+ 赤红发光印章/封印符阵高速连砸轰炸 → 瞬间急停切回冷色调死寂暗匣反差收尾。
