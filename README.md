# Math Teaching Skills

一套给 AI 编程助手（Gemini CLI 等支持 `SKILL.md` 的智能体）使用的**中学数学教研技能包**。装好之后，直接用中文对智能体说"帮我做一份学案""把这张试卷转成 Word""给第 23 题做个讲评课件"，它就会按这里的规范和脚本产出可直接打印或上课用的成品。

产出覆盖四类：

- **Word 学案与试卷**：原生 Word 公式（OMML），正斜体、空格、减号都按出版规范自动处理；
- **矢量几何配图**：600 DPI，打印放大不糊；
- **解题讲义图**：波利亚"理解题意 → 拟订计划 → 实施计划 → 回顾反思"四步法全景图；
- **交互式 HTML 课件**：一个单文件网页，能在教室一体机上全屏播放，翻页笔逐步揭示，并能在板书和图上直接批注。

---

## 五个技能

| 技能 | 什么时候用 | 输入 | 产出 |
|---|---|---|---|
| [`math-worksheet-pipeline`](skills/math-worksheet-pipeline/SKILL.md) | 新建或修改学生学案 | 课本 PDF、配套 PPT、已有学案 | 学案 `.docx`（四大板块、配图、印前检查） |
| [`math-exam-to-word`](skills/math-exam-to-word/SKILL.md) | 把试卷或试题转成 Word，或重画试卷配图 | 试卷图片、PDF 或文字 | 试卷 `.docx`；含每周四限时训练 6 页统考版式预设 |
| [`polya-math-diagram`](skills/polya-math-diagram/SKILL.md) | 给一道题画解题思路图 | 题目 | 2600×2160 px 四步法讲义图 |
| [`math-interactive-courseware`](skills/math-interactive-courseware/SKILL.md) | 给一整节新授课做课件 | **已定稿**的学案 `.docx` | 40 分钟交互式 HTML 课件，与学案逐题逐空对齐 |
| [`math-problem-explainer`](skills/math-problem-explainer/SKILL.md) | 试卷讲评、压轴题或单题精讲 | 题目、试卷 | 按题号拆页的讲评 HTML 课件 |

每个技能的完整规范写在各自的 `SKILL.md` 里，智能体会自己读。[`rules/AGENTS.md`](rules/AGENTS.md) 是所有技能共用的排版规则（中西文不加空格、正斜体、标准减号 `−`、相似不加判定括号等），也是"什么任务用哪个技能"的路由表。

### 常见用法

- **备一节新课**：先用 `math-worksheet-pipeline` 做学案，确认定稿后，再用 `math-interactive-courseware` 生成配套课件。课件只读学案、不改学案；学案要改，回到第一步改完再重新生成课件。
- **周测出卷**：把扫描件或 PDF 交给 `math-exam-to-word`，按 6 页统考预设出 Word 卷，原图优先从 PDF 无损提取。
- **讲评课**：用 `math-problem-explainer` 按题号做讲评课件，需要单独发给学生的思路图用 `polya-math-diagram` 出图。

---

## 安装

```bash
git clone https://github.com/HaoranXIONG-edu/math-teaching-skills.git
cd math-teaching-skills
./install.sh
```

`install.sh` 不复制文件，只建软链接，所以以后 `git pull` 就能更新技能。链接位置：

| 链接到 | 内容 |
|---|---|
| `~/.gemini/config/skills/` | `_math_shared`、`math-worksheet-pipeline`、`math-interactive-courseware`、`math-problem-explainer` |
| `~/.gemini/config/plugins/polya-math-diagram/` | `rules/AGENTS.md`、`skills/math-exam-to-word`、`skills/polya-math-diagram` |

- 目标位置已有同名的普通文件或目录时，会先移到 `~/.gemini/config/.backup_math_skills_<时间>/` 再建链接；已有的软链接直接替换。
- 各 `SKILL.md` 里的命令路径都按上面的位置书写。如果你的智能体从别的目录读技能，需要改 `install.sh` 里的 `SKILLS_DIR` 和 `PLUGIN_DIR`。
- **卸载**：删掉上表中的这些软链接即可；需要的话再从备份目录把原文件移回去。

> **Windows 用户**：仓库内部用软链接共享代码。Git for Windows 默认会把软链接检出成普通文本文件，需要开启开发者模式并用 `git clone -c core.symlinks=true ...` 克隆；`install.sh` 需在 Git Bash 或 WSL 中运行。

---

## 依赖

| 用途 | 需要 |
|---|---|
| Word 学案与试卷、配图、讲义图 | Python 3，以及 `python-docx`、`pymupdf`、`pillow` |
| HTML 课件的课堂实测（`classroom_audit.mjs`） | Node.js 与 Playwright |

```bash
pip install python-docx pymupdf pillow   # 建议装在虚拟环境里
npm i playwright                         # 只有讲评课件验收需要
```

`classroom_audit.mjs` 会先读环境变量 `PLAYWRIGHT_MODULE`（指向 Playwright 的 `index.mjs`），找不到再用当前目录下的 `playwright`。

## 字体

配图和讲义图需要中文宋体和 Times New Roman。`_math_shared/drawing/math_fonts.py` 统一查找字体，按以下顺序：

1. **环境变量**：`MATH_FONT_SONGTI`、`MATH_FONT_SERIF`、`MATH_FONT_SERIF_ITALIC`、`MATH_FONT_SERIF_BOLD`、`MATH_FONT_GREEK_ITALIC`；
2. **`_math_shared/assets/` 里的字体文件**：放原版宋体、Times New Roman，或思源宋体、STIXGeneral、Liberation Serif 等开源替代字体。文件名要求见 [`_math_shared/assets/README.md`](_math_shared/assets/README.md)。这个目录里的字体不进 Git；
3. **系统字体**：macOS 宋体与 Times New Roman；Windows `simsun.ttc` 与 `times.ttf`；Linux 上用 Noto Serif CJK SC、AR PL UMing 代替宋体，Liberation Serif 代替 Times New Roman，STIXGeneral 作希腊字母；
4. **最后用 `fc-match` 兜底**。

查看本机实际用到了哪些字体：

```bash
python3 _math_shared/drawing/math_fonts.py
```

替代字体与原版字形略有差别。**正式印刷稿**建议在装有宋体和 Times New Roman 的机器上出图，或把这两种字体放进 `_math_shared/assets/`。

---

## 目录结构

```
math-teaching-skills/
├── install.sh                  # 软链接到 ~/.gemini/config
├── rules/AGENTS.md             # 全局排版规则 + 技能路由表
├── _math_shared/               # 共享底座：所有脚本的唯一真源
│   ├── word/                   # Word 生成、原地修补、学案解析、图片图注组合
│   ├── drawing/                # 600 DPI 矢量绘图引擎、配图审查、字体查找
│   ├── html/                   # 课件编译器、课堂实测脚本、课件外壳与组件
│   └── assets/                 # 本机字体（不进 Git）
└── skills/
    ├── math-worksheet-pipeline/
    ├── math-exam-to-word/
    ├── polya-math-diagram/
    ├── math-interactive-courseware/
    └── math-problem-explainer/
```

### 共享底座

五个技能是相互独立的产品，但底层能力只写一份，放在 `_math_shared/`。各技能 `scripts/` 和 `layers/` 下的同名文件大多是指向这里的**相对软链接**。比如两个课件技能的编译器 `compile_courseware.py` 和 `compile_explainer.py` 是同一个文件。

主要组件：

- **`word/docx_exam_builder.py`**：结构化题目数据转 Word。自动去掉多余空格，中文用宋体、变量用 Times New Roman 斜体、数字和单位用正体；LaTeX 转原生 OMML 公式，并补偿行内分式字号；统一使用标准减号 `−`。
- **`word/docx_inplace_patcher.py`、`inspect_docx_worksheet.py`**：在不重建文档的前提下修补学案，以及只读解析学案、导出全部配图。
- **`drawing/textbook_figure_engine.py`**：基于 PyMuPDF 的 600 DPI 矢量几何绘图。
- **`html/compile_courseware.py`**：把分片编写的课件拼成单个 HTML，并逐页逐步做静态审查（文字遮挡、裸写分式、裸写根号、填空越界等），一次列出全部问题。
- **`html/classroom_audit.mjs`**：在真实浏览器里把每页每一步按到底，检查课堂上会出的问题，并逐页截图。

---

## 修改与贡献

- **改共享代码，只改 `_math_shared/` 里的原文件**。软链接会让所有技能同时生效；不要把软链接替换成文件副本。
- 新增共享脚本时，在需要它的技能里用相对路径建链接，例如在 `skills/<技能>/scripts/` 下执行 `ln -s ../../../_math_shared/word/xxx.py xxx.py`。
- 排版规则只写在 `rules/AGENTS.md` 和各 `SKILL.md`，脚本实现与之保持一致。
- `_math_shared/assets/` 下的字体文件（`.ttf`/`.ttc`/`.otf`）已在 `.gitignore` 中排除，请勿提交有版权的字体。
