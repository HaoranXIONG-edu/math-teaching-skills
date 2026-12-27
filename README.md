# 数学备课助手技能包

这是给 AI 智能体用的一组初中数学备课技能。装好以后，老师用平常说话的方式提要求，比如"帮我做《3.3 切线长定理》的学案"，智能体就会按这里定好的规范把学案、试卷、配图、课件做出来。

做出来的东西是可以直接用的：Word 打开就能打印，课件在教室一体机的浏览器里全屏就能上课。

## 快速开始

1. 下载或克隆完整仓库，并在智能体里打开仓库目录，或把它加入智能体可读取的工作区。
2. 提供教材、试卷或学案，直接用下面表格里的说法交代任务。第一次使用时，可以把这段话加在任务前面。

   > 请先读取仓库里的 `rules/AGENTS.md`，再按任务选择 `skills/` 中的技能并读取它的 `SKILL.md`。如果示例里有 `~/.gemini/config/` 路径，请使用仓库中对应的 `skills/<技能名>/` 或 `_math_shared/` 路径。需要子智能体时，有并行能力就按批次执行，否则按同样的批次依次完成并逐批验收。

需要生成文件时，智能体还要能读取素材、运行对应脚本并写入输出目录。具体环境见[安装与运行](#安装与运行)。

## 能帮你做什么

| 想做的事 | 可以这样跟智能体说 | 你需要提供 | 你会拿到 |
|---|---|---|---|
| **学生学案** | "帮我做《3.3 切线长定理》的学案，课本和 PPT 在桌面的'圆'文件夹里" | 课本 PDF 和配套 PPT；修改旧学案就给原来的 Word 文件 | Word 学案，分"情境引入、新知探究、新知应用、分层训练"四个板块，配好图，留好作答空间 |
| **试卷排成 Word** | "把这份周测 PDF 排成 Word，按每周四限时训练的格式" | 试卷的照片、扫描件、PDF 或文字 | Word 试卷，公式、配图、页码都排好，6 页以内 |
| **解题思路图** | "给这道题画一张解题思路图" | 题目（拍照或文字）和答案 | 一张大图，按"理解题意、拟订计划、实施计划、回顾反思"四步讲清这道题 |
| **新课课件** | "按这份定稿学案做课件" | **已经定稿**的学案 Word 文件 | 网页课件，和学案逐题对应，一步步揭示答案 |
| **讲评课件** | "给第 22、23 题做讲评课件" | 题目和答案 | 网页课件，按题号分页，可以点开原题、高亮关键条件 |

## 每样东西做出来是什么样

### 学案

- 四个板块固定：一、情境引入；二、新知探究；三、新知应用；四、分层训练。
- 新知探究先让学生猜，再证明。证明题不提示用什么方法，也不会在证明之前就用上要证的结论。
- 定理用"文字、图形、符号"三栏表归纳，符号语言里不漏前提条件。
- 新知应用一般 5 到 7 题，由易到难；分层训练 2 到 3 题，每题一个模型。
- 教材里有生活情境图的，会用上原图，后面做课件时也会继承。
- 配图按教材风格画，打印清晰；交点、切点都是算出来的，不会出现"点不在圆上"。
- 你在 Word 里手改过的地方（页边距、字号、留白），以后让智能体再改时会保留。

做完以后请在 Word 里打开看一遍分页。智能体所在的电脑通常没有 Word，分页是估算的，偶尔会和实际差一两行。

### Word 试卷

- 中文和字母、数字之间不会多出空格；变量是斜体，数字和单位是正体；减号是标准的数学减号。
- 公式是 Word 自带的公式，可以双击修改；分数不会比正文小一号。
- 每周四限时训练用固定格式：A4，页边距 1.8 cm，1.5 倍行距，只分选择、填空、解答三种题型，不用表格、不插分页符，方便你自己增删题目。
- 试卷里的图优先从原 PDF 里直接取，不重画；几个小图挤在一行看不清的，会拆开放大排成两行两列。
- 图和下面的"（第x题图）"是一个整体，拖动图片时文字跟着走。

### 解题思路图

一张横版大图，分四块：

- **理解题意、拟订计划**：圈出题目的关键条件，说明为什么不能直接求，用流程图写出思路；
- **解题图示**：画出图形，标出辅助线、对应角（∠1、∠2）、相等的边和要求的边；
- **实施计划**：按考试答题格式写出完整过程；
- **回顾反思**：总结这类题的套路，以及这个模型还能用在哪里。

适合发给学生课后看，或者放在讲评课上讲。

### 新课课件和讲评课件

课件是一个网页文件（`.html`），双击用浏览器打开，按 F11 全屏就能上课，不需要联网，也不需要装 PowerPoint。

- 左边是红字板书，按一下出一行；右边是图，跟着板书一步步加辅助线、标角、涂色。
- 题干里的空，讲到那一步才把答案填进去。刚打开一页时只显示原题，不会提前露出答案或辅助线。
- 新课课件和学案一题一题对应，题目措辞、空的位置都和学案一样，学生对着学案听课不会乱。
- 新课课件每节至少有一页能拖动演示，比如拖动滑块改变正多边形的边数，看中心角怎么变化。
- 选择题可以让学生先举手，老师点选项，当场显示对错。
- 讲评课件里长题目可以点开"📄 完整原题"，关键条件点一下就高亮，并显示这句话翻译成数学是什么意思。

**为什么新课课件一定要等学案定稿？** 课件是照着学案一题一题做的。学案要是还在改，课件就得跟着重做。所以请先把学案改好、确认定稿，再让智能体做课件。

## 上课时怎么操作课件

| 操作 | 怎么做 |
|---|---|
| 下一步 / 下一页 | 空格、回车、→、↓ 或翻页笔"下一页"。先一步步揭示，讲到最后一步再翻页 |
| 上一步 / 上一页 | ←、↑ 或翻页笔"上一页" |
| 回到讲过的页面 | 会停在你离开时的那一步 |
| 把图放大 | 点"⤢ 全屏画板"，可以放大缩小，放大也不糊，还能在上面写画 |
| 在课件上写字 | 点"✏️ 批注"，板书和图上都能写；有橡皮擦，拖动"滑动清屏"清空本页 |
| 腾地方手写 | 点"✎ 留白板书"，暂时隐藏还没讲到的步骤 |
| 临时加一页白纸 | 点"＋ 临时白板"，在当前页后面插一页空白页 |
| 保存板书 | 点"导出PNG"，把当前页连同你写的批注存成图片 |
| 换翻页笔按键 | 点底栏"翻页笔"重新设置 |

批注在这节课里一直保留，刷新页面也不会丢；关掉课件后自动清除，下节课打开是干净的。想提前清空，点批注工具栏里的"新课堂"。

## 一节新课怎么备

以《3.3 切线长定理》为例：

1. 跟智能体说要做这一课的学案，告诉它课本 PDF 和 PPT 放在哪个文件夹。
2. 智能体读教材、设计问题、画图，做好学案交给你。
3. 你在 Word 里打开，看分页，改不满意的地方。小改动可以直接告诉智能体让它改；你自己手改了，也可以把终稿给它，让它记下你的改法，下次做得更接近你的习惯。
4. 学案定稿后，跟智能体说"按定稿学案做课件"。它会先列出准备做成拖动演示的内容让你确认，再做课件。
5. 上课前在一体机上打开课件，用翻页笔从头到尾点一遍。

## 常见问题

**做出来的东西有错怎么办？**
直接告诉智能体哪里不对，比如"第 3 题的图里点 D 的位置不对""分层训练第 2 题太难了，换一道"。它会在原文件上改，不会推倒重来。

**图上的字母、线条能自己改吗？**
Word 试卷里的原图、图注可以直接在 Word 里拖动、修改。学案和课件里的几何图是程序画的，要改图最好告诉智能体，让它重新画。

**为什么学案或思路图里的字体看起来和平时略有不同？**
智能体如果运行在没有宋体和 Times New Roman 的电脑上，画图时会用相近的字体代替。日常使用没有问题；正式印刷的稿子，请负责安装的老师按[字体](#字体)一节把这两种字体配上。

**这些规范是谁定的？**
大部分来自九年级《圆》一章（3.1 到 3.3）的实际备课：老师把 AI 做的学案手改成终稿，再把"哪里做错了、老师怎么改的"整理回来，写进规则。复盘记录在 [`lessons-learned.md`](skills/math-worksheet-pipeline/references/lessons-learned.md) 里，所有技能共用的排版规则在 [`rules/AGENTS.md`](rules/AGENTS.md)。

---

## 安装与运行

### 获取仓库

```bash
git clone https://github.com/HaoranXIONG-edu/math-teaching-skills.git
cd math-teaching-skills
```

每个技能以 `SKILL.md` 为入口，采用 [Agent Skills](https://agentskills.io/specification) 的目录格式。请保留完整仓库结构，技能中的脚本和课件组件通过相对软链接共用 `_math_shared/` 下的文件。Windows 上请先开启开发者模式，再用 `git clone -c core.symlinks=true https://github.com/HaoranXIONG-edu/math-teaching-skills.git` 克隆，确保 Git 正确检出软链接。

### 让智能体读取技能

- **直接使用**。在可访问仓库的智能体会话中使用[快速开始](#快速开始)里的提示词即可。执行命令时，把示例中的 Gemini 技能路径换成仓库里相应技能的路径。例如，从仓库根目录运行 `python3 skills/math-worksheet-pipeline/scripts/build_worksheet.py spec.json`。如果在其他目录运行，请使用脚本的实际绝对路径，并按素材位置填写输入路径。
- **自动发现**。支持 Agent Skills 的客户端可以按各自的文档注册完整技能目录。下表列的是常用的项目级发现目录。用目录软链接注册时，保留原始 checkout，确保客户端能读取链接目标。云端环境需能访问完整仓库和共享文件。使用技能时一起读取 `rules/AGENTS.md`。
- **聊天中使用**。只有聊天界面时，可以上传对应的 `SKILL.md`、`rules/AGENTS.md`、技能引用的材料和题目，请智能体按流程给出教学设计、内容草稿或审阅意见。要生成和验收 Word、配图或交互课件，需要具备对应文件与脚本执行能力的环境。

| 客户端 | 项目级技能目录 | 官方文档 |
|---|---|---|
| Codex | `.agents/skills/` | [Codex 技能目录](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) |
| Claude Code | `.claude/skills/` | [Claude Code 技能目录](https://code.claude.com/docs/en/skills#choose-where-skills-load) |
| GitHub Copilot | `.github/skills/` | [GitHub Copilot 技能目录](https://docs.github.com/en/copilot/concepts/customizations/agent-skills#finding-and-storing-skills) |
| Google Antigravity | `.agents/skills/` | [Antigravity 技能目录](https://antigravity.google/docs/skills/) |

### 安装脚本（Antigravity / WorkBuddy）

在仓库根目录运行 `./install.sh [gemini|workbuddy|all]`（默认 `gemini`）。脚本创建指向仓库的软链接，在仓库里运行 `git pull` 即可更新。

| 位置 | 链接的内容 |
|---|---|
| `~/.gemini/config/skills/`（`gemini`） | `_math_shared`、`math-worksheet-pipeline`、`math-vector-figure`、`math-interactive-courseware`、`math-problem-explainer` |
| `~/.gemini/config/plugins/polya-math-diagram/`（`gemini`） | `rules/AGENTS.md`、`skills/math-exam-to-word`、`skills/polya-math-diagram` |
| `~/.workbuddy/skills/`（`workbuddy`） | `math-worksheet-pipeline`、`math-vector-figure`、`math-exam-to-word`、`polya-math-diagram`、`math-interactive-courseware`、`math-problem-explainer` |

- 同名普通文件或目录会移到对应目录下的 `.backup_math_skills_<日期时间>/`，同名软链接会直接替换。
- 卸载时删除表中的软链接，按需从备份目录恢复原文件。

### 依赖

做 Word 和画图需要 Python 3 和三个包（建议装在虚拟环境里）：

```bash
python3 -m pip install python-docx pymupdf pillow
```

讲评课件交付前要在真浏览器里实测（`classroom_audit.mjs`），需要 Node.js 和 Playwright，在放课件的工作目录里装一次：

```bash
npm i playwright
npx playwright install chromium
```

已经在别处装过 Playwright 的，可以用环境变量 `PLAYWRIGHT_MODULE` 指向它的 `index.mjs`。

### 字体

Word 文档只记字体名，在老师电脑上用老师的字体显示，不用配置。需要字体文件的是画图（几何配图、解题思路图），要用到宋体和 Times New Roman。

`_math_shared/drawing/math_fonts.py` 按这个顺序找字体：

1. 环境变量 `MATH_FONT_SONGTI`、`MATH_FONT_SERIF`、`MATH_FONT_SERIF_ITALIC`、`MATH_FONT_SERIF_BOLD`、`MATH_FONT_GREEK_ITALIC`；
2. `_math_shared/assets/` 里的字体文件，文件名要求见 [`_math_shared/assets/README.md`](_math_shared/assets/README.md)；
3. 系统字体：macOS 的宋体和 Times New Roman，Windows 的 `simsun.ttc` 和 `times.ttf`；Linux 上用思源宋体（Noto Serif CJK SC）、STIXGeneral、Liberation Serif 等开源字体代替；
4. 最后用 `fc-match` 兜底。

运行 `python3 _math_shared/drawing/math_fonts.py` 可以看当前实际用的字体。字体有版权，`_math_shared/assets/` 里的字体文件不进 Git。

### 六个技能对应的文件夹

| 技能文件夹 | 做什么 | 详细规范 |
|---|---|---|
| `math-worksheet-pipeline` | 学案 | [SKILL.md](skills/math-worksheet-pipeline/SKILL.md)、[版式条款](skills/math-worksheet-pipeline/references/layout-spec.md)、[复盘记录](skills/math-worksheet-pipeline/references/lessons-learned.md) |
| `math-vector-figure` | 矢量配图 | [SKILL.md](skills/math-vector-figure/SKILL.md) |
| `math-exam-to-word` | 试卷转 Word | [SKILL.md](skills/math-exam-to-word/SKILL.md)、[每周四限时训练格式](skills/math-exam-to-word/references/weekly-exam-preset.md) |
| `polya-math-diagram` | 解题思路图 | [SKILL.md](skills/polya-math-diagram/SKILL.md) |
| `math-interactive-courseware` | 新课课件 | [SKILL.md](skills/math-interactive-courseware/SKILL.md)、[版式说明](skills/math-interactive-courseware/LAYOUTS.md) |
| `math-problem-explainer` | 讲评课件 | [SKILL.md](skills/math-problem-explainer/SKILL.md) |

### 目录结构

```
math-teaching-skills/
├── install.sh            # 建软链接到 ~/.workbuddy/skills 或 ~/.gemini/config
├── rules/AGENTS.md       # 共用排版规则，以及"什么任务用哪个技能"
├── _math_shared/         # 各技能共用的代码，只在这里改
│   ├── word/             # 生成 Word、在原文件上修改、读取学案、图片和图注组合
│   ├── drawing/          # 矢量绘图、绘图脚本检查、字体查找
│   ├── html/             # 课件编译、浏览器实测、课件外壳和组件
│   └── assets/           # 本机字体（不进 Git）
└── skills/               # 六个技能，见上表
```

各技能 `scripts/`、`layers/` 下的同名文件大多是指向 `_math_shared/` 的相对软链接，比如两种课件的编译器是同一个文件。改共享代码只改 `_math_shared/` 里的原文件，不要把软链接换成复制的文件。新增共享脚本时，在需要它的技能里建相对链接：

```bash
ln -s ../../../_math_shared/word/新脚本.py 新脚本.py
```

### 老师的修改意见怎么沉淀

老师每改一次终稿，按学案技能 `SKILL.md` 第 4 阶段的规则归档：

1. 能用脚本检查出来的，改 `worksheet_builder.py` 或 `build_worksheet.py`，以后自动拦住；
2. 需要人判断的教学或命题问题，写成一句话，加到 `SKILL.md` 和 `lessons-learned.md` 顶部的速查表；
3. 某一课的具体经过，按日期记在 `lessons-learned.md` 后面。

### 已知限制

- 没有 Word 或 LibreOffice 的机器没法把学案转成 PDF 核对分页，只能用 `estimate_layout.py` 估算，最终分页要在 Word 里确认。
- 课件实测脚本能查排版和操作问题，查不出图画错了或答案算错了，这两类要靠验算和人工看截图。
