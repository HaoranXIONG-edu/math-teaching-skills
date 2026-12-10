# math-teaching-skills

这是一组给 AI 智能体用的初中数学备课技能。每个技能是一个文件夹，里面有一份 `SKILL.md`（告诉智能体这类任务该怎么做、有哪些不能碰的规矩）和配套的 Python / JavaScript 脚本。装好之后，可以直接用中文跟智能体说"帮我做《3.3 切线长定理》的学案""把这份周测 PDF 排成 Word""给第 23 题做个讲评课件"，它会照着这里的流程把东西做出来。

目前用的是 Gemini 系列智能体，技能装在 `~/.gemini/config/` 下面。别的能读 `SKILL.md` 的智能体也能用，只是要改一下安装路径（见[安装](#安装)）。

仓库里的规则和脚本，大部分是在九年级《圆》这一章（3.1 到 3.3）的实际备课中一点点攒出来的：老师拿到 AI 生成的学案，手改成终稿，再把"AI 哪里做错了、老师怎么改的"整理回来，能写成脚本检查的就写进脚本，写不成的就补进 `SKILL.md`。这些复盘记录都留在 [`lessons-learned.md`](skills/math-worksheet-pipeline/references/lessons-learned.md) 里。

## 为什么要专门做这套东西

直接让通用 AI 写数学学案、排试卷，内容未必错，但排版和细节上的问题很多，老师改起来比自己做还累。常见的有这些：

- 中文和字母、数字之间被加了空格，写成"树 AB 高 4 m"；
- 变量没有斜体，或者单位 `cm`、函数名 `sin` 被误设成斜体；
- 减号用的是连字符 `-`，不是数学减号 `−`；
- Word 里的行内分式会被自动缩到正文的七成左右，看着比正文小一号；
- 几何配图是位图，打印出来发虚；交点、切点坐标是 AI 心算的，点不在圆上；字母压在线上；
- 课件第一步就把答案画在图上了，或者辅助线一开始就在；
- 相似三角形后面写了"（AA）"，学案里出现"秒杀""大招"这种词。

这套技能的做法是把这些规范尽量交给脚本保证，不靠 AI 每次自觉。比如 `docx_exam_builder.py` 会自动去掉多余空格、按字符类型设正斜体、把 LaTeX 转成 Word 原生公式并放大分式字号；绘图引擎要求交点用公式算，并在脚本里写 `assert` 校验共圆、共线、垂直；课件编译器发现标签压线、裸写的 `√`、`∵` 和 `∴` 挤在同一行等问题会直接报错，不让编译通过。

所有技能共用的排版规则写在 [`rules/AGENTS.md`](rules/AGENTS.md)，这份文件同时也是"什么任务该用哪个技能"的路由表。

## 五个技能

### 学案：`math-worksheet-pipeline`

用来从零做一份学生学案，或者修改已有的学案，产出 `.docx`。

新建学案时，智能体会先去读课本 PDF 和配套 PPT（比如 `Desktop/圆/` 里的），核对上一课时已经学过哪些定理，避免证明时用到还没学的结论。教材或 PPT 里有生活情境图的，要把原图存到 `.build/assets/<课时>/`，并在学案里真正用上；后面做课件时会继承这些图。

学案固定分四个板块：一、情境引入；二、新知探究；三、新知应用；四、分层训练。`SKILL.md` 对每个板块都有具体要求，举几个例子：

- 新知探究先让学生猜想，再证明；证明题的设问不提示方法名。
- 定理前提的必要性用反例来探究（"如果不过半径外端，还是切线吗？"）。
- 追问只放在新知探究里。
- 定理和推论用"文字 | 图形 | 符号"三栏表归纳，概念用细框卡片归纳。
- 新知应用一般 5 到 7 题，难度递增；分层训练 2 到 3 题，每题一个模型。
- 两问的解答题，如果第 (2) 问要用到第 (1) 问的局部条件，必须写明"在（1）的条件下"。

内容定下来后写成一份 `spec.json`，交给装配脚本生成 Word：

```bash
python3 ~/.gemini/config/skills/math-worksheet-pipeline/scripts/build_worksheet.py spec.json
```

`spec.json` 里按顺序列出内容块，可用的块类型有 `banner`（板块横幅）、`p`（段落）、`opts`（选项）、`img` / `qfig`（配图）、`blank`（作答空行）、`table`（三栏表）、`box`（概念卡片）、`brain`（反例探究前的思考图标）等。版心宽度、页眉、行距、表格不跨页、图片不变形这些版式细节都由装配脚本处理，具体条款见 [`layout-spec.md`](skills/math-worksheet-pipeline/references/layout-spec.md)。生成后会自动跑印前检查 `run_preprint_audit()`，图注没闭合、登记了情境图却没用上、图片纵横比被拉伸等问题会直接拦下来。

修改已有学案时不重新生成，而是用 `DocxWorksheetPatcher` 在原文件上改，这样老师手调过的页边距、字号、留白都能保留。

服务器上一般没有 Word，没法转 PDF 看分页，所以另外有一个 `estimate_layout.py` 按 Word 的排版规则估算每页用了多少、还剩多少空间，用来发现末页几乎全空、题干和图被分到两页这类问题。估算结果是近似的，交付时仍建议老师在 Word 里打开确认一下分页。

### 试卷转 Word：`math-exam-to-word`

把试卷图片、PDF 或文字转成 Word 试卷，也可以单独重画试卷里的几何图。

做法是先让智能体把整份卷子整理成一份 `exam_data.json`，再一条命令生成 `.docx`：

```bash
python3 ~/.gemini/config/plugins/polya-math-diagram/skills/math-exam-to-word/scripts/docx_exam_builder.py \
  exam_data.json output.docx
```

JSON 里题干照常写，公式用 `$...$` 包 LaTeX，几种常用格式用简单标记表示：

```json
{
  "stem": "3. 如图，在△ABC中，DE∥CA，DF∥AB。下列判断中，【dot:不正确】的是（    ）",
  "image": "fig_q3.png",
  "image_width_cm": 5.5,
  "choices": ["A. 四边形AEDF是平行四边形", "B. 如果AD=EF，则四边形AEDF是矩形", "…"],
  "choice_cols": 2
}
```

`【dot:不正确】` 会变成着重号，`__blank__` 是填空横线，`【up:A】` 表示这个字母是分类名、不按变量设斜体，`$\frac{x}{y}$` 会变成 Word 原生公式。完整的结构示例在 `SKILL.md` 里。

需要重画的配图有 3 张以上时，`SKILL.md` 要求智能体开几个子任务并行画，不要一张张排队。

每周四的九年级限时训练有一套固定版式，写在 [`weekly-exam-preset.md`](skills/math-exam-to-word/references/weekly-exam-preset.md)：A4、页边距 1.8 cm、1.5 倍行距、控制在 6 页以内，只设选择、填空、解答三种题型，不用表格、不插硬分页符，方便老师后面自己增删。这类试卷优先从原 PDF 里无损提取原图，原图里几个子图挤在一行太小的，切开重排成 2×2 大图。图和下面的"（第x题图）"会组合成一个整体，老师拖动图片时图注跟着走，图注字号也不随图片缩放。

### 解题思路图：`polya-math-diagram`

给一道题（多是几何题、压轴题、一题多解的题）画一张 2600×2160 px 的讲义图，按波利亚解题四步法分成四块：

- 左上"理解题意"和"拟订计划"：圈出题眼，说明为什么不能直接求，再用分支流程图写出思路，只讲怎么想，不写算式；
- 右上"解题图示"：按真实坐标画出几何图，辅助线、对应角（用 ∠1、∠2 编号）、等长记号、所求的边都标出来；
- 中间"实施计划"：按中考答题格式写完整过程，每一步前面有"导角""勾股""相似"这类动作标签；
- 底部"回顾反思"：总结解题套路，以及这个模型还能用在哪些题上。

图里的分式是上下叠起来的，根号带顶线，变量用 Times New Roman 斜体。小于 25° 的窄角，角的编号会用引出线拉到外面标，不挤在角里。

### 新授课课件：`math-interactive-courseware`

给一整节新课（40 分钟）做交互式 HTML 课件，在教室一体机上用浏览器全屏放。

这个技能有一条硬规定：只根据**已经定稿的学案**来做，并且和学案逐题逐空对齐。题目的措辞、填空的个数和位置、子图数量都照学案来，不能为了版面好看改题，也不能自己加一页学案里没有的总结。学案还要改的话，先回到 `math-worksheet-pipeline` 改完、老师确认定稿，再来做课件。

页面内容按页写在几个 `chunk*.js` 里（页数多时分给几个子任务并行写），然后编译成一个 HTML：

```bash
python3 ~/.gemini/config/skills/math-interactive-courseware/scripts/compile_courseware.py \
  --title "课题" --chunks chunk1.js chunk2.js chunk3.js \
  --output "课题_动态讲解课件.html" --spec "路径/spec.json"
```

传 `--spec` 时，编译器会检查学案里登记的情境图是否都放进了课件。

课件的主要板式是"左文右图"：左边是 29px 的红色板书，按空格或翻页笔一行行出现；右边是和当前步骤同步的几何图。题干里的空在讲到那一步时原位填上答案。第 0 步只显示黑白的原题图，辅助线、角标、颜色高亮都从第 1 步开始才出现，避免一上来就剧透。另外还有多解对比、填表、思维导图小结、多图辨析等几种版式，在 [`LAYOUTS.md`](skills/math-interactive-courseware/LAYOUTS.md) 里有说明。

`SKILL.md` 还要求每节课至少有一页能拖动参数的演示（比如拖滑块改正多边形的边数，看中心角怎么变），并且对应学案里的一个问题；选择题做成可以点选、当场判对错的形式。

### 讲评课件：`math-problem-explainer`

用于试卷讲评、限时训练讲评、压轴题专题或单题精讲，产出也是 HTML 课件。它和新授课课件用同一个编译器和同一套课件外壳，但页面按题号或专题来拆。

几个和新授课不同的地方：

- 封面写的是这次讲评的目标（`caption` 和 `goals` 字段）；
- 长题干可以挂一个"完整原题"浮层，关键条件做成可点的高亮，点开显示这句话翻译成数学是什么意思；
- 分类讨论的每种情形至少单独一页；
- 每一页放多少由板书展开后的实际高度决定，不按固定步数切。两页合起来一页放得下时，验收脚本会提示合并。

这个技能对正确性要求更严：每道题的答案都要代回原题验算，图里的切点、交点必须由函数表达式算出来，不许手抄近似数。

编译通过以后，还要用 `classroom_audit.mjs` 在真浏览器里实测一遍：

```bash
node ~/.gemini/config/skills/math-problem-explainer/scripts/classroom_audit.mjs \
  "课题_讲评课件.html" --shots audit_shots
```

脚本按 1920×1080 把每一页每一步都按到底，检查最后一步有没有超出画面（包括老师切到特大字号的情况）、第 0 步有没有剧透、填空是不是都填上了、图里的字有没有互相遮挡或小于 16px，还会试一遍翻页笔前进后退、全屏画板、插入白板、导出图片这些课堂操作。每页存 `step0` 和 `final` 两张截图。ERROR 必须清零，截图也要一张张看过才能交付，因为"图画错了"这种问题脚本是查不出来的。

### 两种课件都自带的课堂功能

这些功能在课件外壳里已经做好，写页面时不需要额外代码：

- 空格、回车、方向键和翻页笔都是先揭示下一步，讲到最后一步再翻页；后退键同理；
- 翻回讲过的页面，停在离开时的那一步；
- 全屏画板：把当前步骤的图放大到全屏，可在 50% 到 320% 之间缩放（矢量图，放大不糊），可以在上面写画；
- 批注：板书区和图上都能直接写。刷新页面不会丢，关掉课件后自动清除，下节课打开不会留着上节课的笔迹；
- "留白板书"一键隐藏还没讲到的步骤，腾出地方手写；
- 在当前页后面临时插一页空白页；
- 把当前页连同批注导出成 PNG；
- 翻页笔的按键可以重新设定。

## 一节新课的完整流程

以《3.3 切线长定理》为例，大致是这样：

1. 跟智能体说要做这一课时的学案，告诉它课本 PDF 和 PPT 放在哪个文件夹。
2. 智能体读教材，设计四个板块的问题，画配图，写 `spec.json`，用 `build_worksheet.py` 生成学案，通过印前检查后交给你。
3. 你在 Word 里打开，确认分页，改不满意的地方。改动较小的，可以让智能体用原地修补的方式改；你自己手改的终稿，可以让智能体对比后把经验记进 `lessons-learned.md`。
4. 确认学案定稿，跟智能体说"按定稿学案做课件"。它会先列出本课准备做成交互演示的变量请你确认，再写页面、编译、截图检查。
5. 上课前在一体机上打开 HTML 文件试一遍翻页笔。

## 安装

```bash
git clone https://github.com/HaoranXIONG-edu/math-teaching-skills.git
cd math-teaching-skills
./install.sh
```

`install.sh` 不复制文件，只在下面这些位置建软链接，指回你克隆下来的仓库。以后在仓库里 `git pull`，技能就跟着更新了。

| 位置 | 链接的内容 |
|---|---|
| `~/.gemini/config/skills/` | `_math_shared`、`math-worksheet-pipeline`、`math-interactive-courseware`、`math-problem-explainer` |
| `~/.gemini/config/plugins/polya-math-diagram/` | `rules/AGENTS.md`、`skills/math-exam-to-word`、`skills/polya-math-diagram` |

如果这些位置原来已经有同名的文件或文件夹（不是软链接），脚本会先把它们移到 `~/.gemini/config/.backup_math_skills_<日期时间>/`，不会直接覆盖。原来就是软链接的，直接替换。

各 `SKILL.md` 里的命令路径都是按上面的位置写的。如果你的智能体从别的目录读技能，要改 `install.sh` 开头的 `SKILLS_DIR` 和 `PLUGIN_DIR`，`SKILL.md` 里的命令路径也要跟着改。

卸载：删掉上表里建的那些软链接即可，需要的话再从备份文件夹把原来的东西移回去。

Windows 上要注意：仓库内部用软链接共享代码，而 Git for Windows 默认会把软链接检出成只有一行路径的文本文件。需要先打开 Windows 的开发者模式，再用 `git clone -c core.symlinks=true ...` 克隆；`install.sh` 要在 Git Bash 或 WSL 里运行。

## 依赖

做 Word 学案、试卷和配图需要 Python 3 和三个包：

```bash
pip install python-docx pymupdf pillow
```

建议装在虚拟环境里，不要装到系统 Python。

讲评课件的浏览器实测（`classroom_audit.mjs`）还需要 Node.js 和 Playwright。在放课件的工作目录里装一次即可：

```bash
npm i playwright
npx playwright install chromium
```

如果机器上别处已经装过 Playwright，也可以不重复装，用环境变量 `PLAYWRIGHT_MODULE` 指向它的 `index.mjs`。

## 字体

Word 文档本身只写字体名，在老师电脑上用老师的字体显示，不需要额外配置。需要字体文件的是画图：几何配图和解题思路图是脚本直接渲染出来的，要用到中文宋体和 Times New Roman。

字体由 `_math_shared/drawing/math_fonts.py` 统一查找，依次找：

1. 环境变量：`MATH_FONT_SONGTI`、`MATH_FONT_SERIF`、`MATH_FONT_SERIF_ITALIC`、`MATH_FONT_SERIF_BOLD`、`MATH_FONT_GREEK_ITALIC`，直接指定字体文件路径；
2. `_math_shared/assets/` 目录里的字体文件，文件名要求见 [`_math_shared/assets/README.md`](_math_shared/assets/README.md)；
3. 系统字体：macOS 自带的宋体和 Times New Roman，Windows 的 `simsun.ttc` 和 `times.ttf`；
4. 最后用 `fc-match` 找一个能用的。

Linux 服务器上一般没有宋体和 Times New Roman，可以用开源字体代替：思源宋体（Noto Serif CJK SC）代替宋体，STIXGeneral 或 Liberation Serif 代替 Times New Roman。把字体文件放进 `_math_shared/assets/` 就行，不需要 root 权限，下载方法在那份 README 里。替代字体和原版字形略有差别，日常出图够用；正式印刷的稿子，建议在有宋体和 Times New Roman 的电脑上出图，或者把这两个字体文件放进 `_math_shared/assets/`。

字体有版权，体积也大，所以 `_math_shared/assets/` 里的字体文件不进 Git。

想看当前机器实际用的是哪些字体，运行：

```bash
python3 _math_shared/drawing/math_fonts.py
```

## 目录结构

```
math-teaching-skills/
├── install.sh                  # 建软链接到 ~/.gemini/config
├── rules/AGENTS.md             # 共用排版规则和技能路由表
├── _math_shared/               # 共用代码，只在这里改
│   ├── word/                   # 生成 Word、原地修补、读取学案、图片和图注组合
│   ├── drawing/                # 矢量绘图引擎、绘图脚本检查、字体查找
│   ├── html/                   # 课件编译器、浏览器实测脚本、课件外壳和组件
│   └── assets/                 # 本机字体（不进 Git）
└── skills/
    ├── math-worksheet-pipeline/      # 学案
    ├── math-exam-to-word/            # 试卷转 Word
    ├── polya-math-diagram/           # 解题思路图
    ├── math-interactive-courseware/  # 新授课课件
    └── math-problem-explainer/       # 讲评课件
```

五个技能用到的很多底层代码是相同的，比如学案和试卷都要用同一个 Word 生成器，两种课件用同一个编译器。这些代码只在 `_math_shared/` 里保存一份，各技能 `scripts/` 和 `layers/` 下的同名文件大多是指向这里的相对软链接。例如新授课课件的 `compile_courseware.py` 和讲评课件的 `compile_explainer.py` 其实是同一个文件。

`_math_shared/` 里主要的几个文件：

- `word/docx_exam_builder.py`：把结构化的题目数据写成 Word。处理空格、正斜体、着重号、填空线，把 LaTeX 转成 Word 原生公式，并放大行内分式的字号。
- `word/docx_inplace_patcher.py`：在已有的 `.docx` 上直接修改，比如换图时保证图片不变形。
- `word/inspect_docx_worksheet.py`：只读地解析一份学案，导出全部配图和结构信息，做课件前用它读学案。
- `word/group_images_and_captions.py`：把图片和图注组合成一个能整体拖动的 Word 对象。
- `drawing/textbook_figure_engine.py`：基于 PyMuPDF 的矢量绘图引擎，按排版尺寸（厘米）出 600 DPI 的图，线宽、字号全卷统一，标签自动找空白处放。
- `drawing/audit_figure_script.py`：绘图脚本运行前的静态检查。
- `html/compile_courseware.py`：课件编译器，编译时逐页逐步检查，一次列出所有问题。
- `html/classroom_audit.mjs`：在真浏览器里逐步实测课件。

`drawing/exam_figure_engine.py` 是早期基于 PIL 的绘图引擎，只为兼容旧脚本保留，新图都用 `textbook_figure_engine.py`。

## 修改和维护

改共享代码时，只改 `_math_shared/` 里的原文件，所有技能会同时生效。不要把某个技能里的软链接换成一份复制的文件，否则以后两边会越改越不一样。

新增一个共享脚本，在需要它的技能里用相对路径建链接，例如在 `skills/<技能>/scripts/` 下：

```bash
ln -s ../../../_math_shared/word/新脚本.py 新脚本.py
```

每次老师手改了终稿，学案技能的 `SKILL.md` 第 4 阶段规定了经验怎么归档：

1. 能用脚本检查出来的，直接改 `worksheet_builder.py` 或 `build_worksheet.py`，以后自动拦住；
2. 需要人判断的教学或命题问题，精简成一句话，写进 `SKILL.md` 和 `lessons-learned.md` 顶部的速查表；
3. 具体某一课的来龙去脉，按日期记在 `lessons-learned.md` 后面。

这样 `SKILL.md` 不会越写越长，同样的错误也不会一犯再犯。

请不要提交有版权的字体文件。`_math_shared/assets/` 下的 `.ttf`、`.ttc`、`.otf` 已经在 `.gitignore` 里排除了。

## 已知限制

- 技能里的命令路径写死为 `~/.gemini/config/...`，换别的智能体要改路径。
- 服务器上没有 Word 或 LibreOffice 时，没法把学案转成 PDF 核对分页，只能用 `estimate_layout.py` 估算，最终分页要在 Word 里确认。
- Linux 上用替代字体画的图，字形和宋体、Times New Roman 有细微差别。
- 课件实测脚本能查排版和交互问题，查不出"图画错了"或"答案算错了"，这两类问题要靠验算和人工看截图。
