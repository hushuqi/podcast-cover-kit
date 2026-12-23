# 播客四端封面 · Podcast Cover Kit

给 Codex 一期节目的标题、逐字稿和原版 Logo，拿到 **4 张分别排版的 PNG 封面**，再加 **1 条 120～150 字的微信听友群文案**。第一次可以看图选风格，下期可以沿用。

**当前版本 2.4.0**　[下载 ZIP](https://github.com/hushuqi/podcast-cover-kit/archive/refs/heads/main.zip) · [安装与升级](#安装与升级) · [使用示例](#使用示例) · [版本记录](CHANGELOG.md) · [自动测试](https://github.com/hushuqi/podcast-cover-kit/actions)

## 一期节目会得到什么

| 平台 | 输出尺寸 | 如何排版 |
| --- | --- | --- |
| 小宇宙 | 1500 × 1500 | 方图突出标题关键词，缩小后仍能读清 |
| B 站视频播客 | 1280 × 720 | 横版分开标题和人物，右下角给时长标记留位 |
| 微信视频号 | 1280 × 1600 | 竖版重新安排人物和标题，避开右侧及底部控件 |
| 微信公众号 | 900 × 383 | 宽幅头图保留主体、标题和完整 Logo |

四张图共用本期的设计方向，每张都按画幅调整构图和断行。听友群文案从逐字稿里找一个细节、分歧或问题，给听众一个点开节目的理由。没有逐字稿时只能根据标题写简短预告。

## 快速开始

**第一步，安装。** 把下面这句话复制给 Codex，也可以按文末的[分系统说明](#安装与升级)手动安装。

```text
请从 https://github.com/hushuqi/podcast-cover-kit 安装播客四端封面。SKILL.md 在仓库根目录。按我的系统检查运行环境、依赖和中文字体。如果装过，请先检查版本，保留我改过的文件和节目档案。
```

**第二步，发素材。** 安装后新开一个对话，上传逐字稿和完整 Logo。可选上传现场合照、视频截图、往期成稿或品牌字体。注明哪张图用来认人、哪张用来参考排版。

```text
$podcast-cover-kit 给《下班以后》做这期的四张封面和听友群文案。
标题是「城市里的树，谁来照顾？」。第一张图是节目 Logo，第二张是嘉宾合照。
保留两位嘉宾的面部特征，先让我看看六款选样。
```

**第三步，选一款。** 回复「用 03，放大‘谁来照顾？’」即可。想直接出成品，第一条消息里加上「帮我选，直接做四张」。如果已经确定风格，发参考图即可跳过选样。

**第四步，下期复用。** 满意后说「记住《下班以后》的这套风格和原版 Logo」。下次在同一项目里用相同节目名，发新标题和逐字稿即可。每期会重新构思画面。

## 使用示例

| 想做什么 | 直接这样说 |
| --- | --- |
| 沿用以前的设计 | 参考附件里三张往期成稿，保留配色和标题层级，画面按这期内容重新做。 |
| 保留真人 | 用合照里的两位嘉宾，脸和眼镜保持原样，允许调整姿势。 |
| 指定字体 | 用我上传的思源黑体 Heavy 排主标题，副标题用 Bold。 |
| 调整一张 | 只改 B 站版，标题移到左侧，右下角别放字。其他三张不动。 |
| 单独修 Logo | 只换成附件里的原版 Logo，保留下方小字和四边留白。 |
| 只写文案 | 根据逐字稿写一条 120～150 字的微信听友群文案，从嘉宾的分歧写起。 |
| 临时换风格 | 这次用电影海报风，不改以后默认的样式。 |
| 和同事共享 | 导出节目样式 JSON，不带逐字稿、人物照片和 Logo。 |

## 设计与排版

- **六款选样**　01 科技杂志、02 新闻纪实、03 趣味插画、04 视频播客、05 极简高级、06 电影海报。07 表示「帮我选」。不必记编号，可以直接描述想要的效果。
- **按选题设计**　以「城市里的树，谁来照顾？」为例，纪实版可以聚焦街边养护现场，插画版可以把树下交错的管线画成一团待解的结。参考往期时只沿用视觉规律。
- **中文排版**　按字形测量标题，保护关键词和专有名词，支持逐版指定断行。02 新闻纪实默认方版把 Logo 居中放在顶部，标题框与 Logo 框至少相隔 60 像素。
- **人物与品牌**　优先使用本期原照保留脸部细节。Logo 由本地脚本等比叠加，保留原有留白、底色和小字。人物、标题和标识都需要在最终缩略图上复核。
- **节目档案**　只有明确要求记住时才保存。可以单独保存样式、原版 Logo 或二者。默认保存在项目的 `.podcast-cover-kit` 下。分享样式时，另行提供有权使用的字体和原标。

制作新画面需要可用的图像生成或编辑工具。Codex 负责读稿、构思画面和撰写文案，本地脚本负责参考图分析、排字、合成和尺寸检查。只有脚本、没有底图时，可以预览纯色排版。

## 版本更新

| 版本 | 主要变化 |
| --- | --- |
| 2.4.0 | 自动选择 Swift 或 Python，Windows、Linux 与 macOS 沿用同一份任务和节目档案格式。 |
| 2.3.1 | 修正 02 新闻纪实方版中 Logo 和标题过近的问题。 |
| 2.3.0 | 先对照同一节目的往期成稿，统一字族，按主次放大重点词。 |
| 2.2.0 | 六款预览结合当期内容，趣味插画按节目情节设计，支持单款替换。 |
| 2.1.0 | 看图选编号、自动推荐、口语微调，按节目记住样式和原版 Logo。 |
| 2.0.0 | 增加六种风格、指定字体、参考图分析和可共享的样式文件。 |
| 1.0 | 四端封面、真人参考、原标合成和微信听友群文案。 |

各版本详情和旧任务迁移说明见[更新记录](CHANGELOG.md)。

## 安装与升级

[下载源码 ZIP](https://github.com/hushuqi/podcast-cover-kit/archive/refs/heads/main.zip) 并完整解压，在包含 `SKILL.md` 的目录执行命令。脚本默认安装到当前用户的 Codex 技能目录。升级可识别的未修改旧版时会先备份。遇到本地修改或 Git 管理的目录，请先核对差异，保留自定义内容。

| 系统 | 自动选择 | 需要准备 |
| --- | --- | --- |
| macOS，有可用的 Swift 工具链 | Swift | 无需安装 Python 依赖 |
| Windows | Python | Python 3.10 或更新版本、Pillow、fontTools |
| Linux 或没有 Swift 的 Mac | Python | 同上，精简系统还需准备中文字体 |

### macOS 有 Swift

```sh
zsh scripts/install.command
sh scripts/cover --backend
sh scripts/cover --version
```

### Windows

在 PowerShell 中执行。如果没有 `py` 命令，可将首行的 `py -3` 换成 `python`。

```powershell
py -3 -m venv "$HOME/.venvs/podcast-cover-kit"
$Python = "$HOME/.venvs/podcast-cover-kit/Scripts/python.exe"
& $Python -m pip install -r scripts/requirements.txt
& $Python scripts/install.py
& $Python scripts/cover.py --backend
& $Python scripts/cover.py --version
```

### Linux 或没有 Swift 的 macOS

```sh
python3 -m venv "$HOME/.venvs/podcast-cover-kit"
. "$HOME/.venvs/podcast-cover-kit/bin/activate"
python -m pip install -r scripts/requirements.txt
python scripts/install.py
sh scripts/cover --backend
sh scripts/cover --version
```

新对话可自动查找上面的虚拟环境。已有兼容环境时可直接在该环境中安装。请使用有权使用的字体、图片、标识和节目素材。

## 常见问题

**输入名称后找不到工具怎么办？** 安装完成后新开对话，输入 `$podcast-cover-kit`，或在技能列表里找「播客四端封面」。仍未显示时，让 Codex 检查当前使用的技能目录里是否有 `podcast-cover-kit/SKILL.md`，留意解压后是否多套了一层目录。

**同一份任务换台电脑为什么效果不同？** 安装包不附带字体。先确认两端用的是相同版本的字款，再确认排版引擎和底图。截图只能估算字重。明确指定的字体缺失或不能显示某些字时，脚本会停下来提示。要尽量复现成稿，可共享样式 JSON、原图、原版 Logo、相同字体和逐版断行。

**可以继续用以前的配置吗？** 可以。1.0 已排字底稿可以继续合成原标，2.0 的样式文件仍可加载。原来的 Swift 脚本入口保留。跨系统移动任务时，建议将图片路径写成相对于任务文件的路径。

## 脚本与测试

[任务示例](SKILL.md) · [选样、档案、字体和参考图参数](references/styles.md) · [三系统测试记录](https://github.com/hushuqi/podcast-cover-kit/actions/workflows/cover-kit.yml)

在源码目录准备好 `job.json`。Windows 把命令开头的 `sh scripts/cover` 换成 `& $Python scripts/cover.py`。输出请使用新目录或新文件名，避免覆盖已有成品。

```sh
sh scripts/cover --status job.json
sh scripts/cover --plan job.json
sh scripts/cover --preview job.json proof.png
sh scripts/cover job.json output
sh scripts/cover --analyze previous.png
```

跨平台检查运行 `python tests/portable.py`。在 macOS 上还可分别运行 `python3 tests/smoke.py` 和 `python3 tests/smoke.py --python` 对照两套实现。测试使用临时素材。不同引擎的文字测量会有细微差异，测试核对尺寸、排版规则、原标和档案兼容性。
