# Math Teaching Skills (`math-teaching-skills`)

中学数学教研、学案、试卷、矢量配图与交互式 HTML 课件技能套件，采用**“共享底座统一 + 上层产出独立”**双层架构。

## 架构概览

- **`_math_shared/`**（单一真源，各技能通过相对软链接复用）
  - `word/`：`docx_exam_builder.py`（自动零空格、正斜体分词、LaTeX 转原生 OMML、分式 `w:sz=30` 补偿、标准减号 `−`、关闭 `autoSpaceDE/DN`）、`docx_inplace_patcher.py`、`inspect_docx_worksheet.py`、`group_images_and_captions.py`（`<wpg:wgp>` 图片与独立字号图注组合）。
  - `drawing/`：`textbook_figure_engine.py`（PyMuPDF 600 DPI 真矢量绘图）、`audit_figure_script.py`、`exam_figure_engine.py`。
  - `html/`：`compile_courseware.py`（编译 + 每页每步静态审查，一次列出全部问题）、`classroom_audit.mjs`（Playwright 真浏览器课堂实测验收与逐页截图）与 `layers/`（全屏真矢量画板 `pptFullBoard`、统一同步批注引擎、按需 `fullStem`/`.clue` 审题浮层、翻页笔逐步揭示）。
- **`rules/AGENTS.md`**：全局数学排版铁律与技能路由表。
- **`skills/`**：5 个职责互不重叠的独立技能：
  1. `math-worksheet-pipeline`：学生学案（`.docx`）新建、原地修补与印前门禁。
  2. `math-exam-to-word`：通用 JSON 试卷转 Word、并发矢量重绘，含 `references/weekly-exam-preset.md`（每周四统考 6 页标准预设）。
  3. `polya-math-diagram`：2600×2160 px 波利亚四步法解题全景讲义图。
  4. `math-interactive-courseware`：40 分钟新授课交互式 HTML 动态讲解课件（与定稿学案 1:1 对齐）。
  5. `math-problem-explainer`：试卷讲评 / 压轴题 / 单题精讲 HTML 课件。

## 一键部署到本机

```bash
git clone https://github.com/HaoranXIONG-edu/math-teaching-skills.git
cd math-teaching-skills
./install.sh
```

> 说明：`_math_shared/assets/SongtiRegular.ttf`（约 20 MB macOS 宋体字库）默认不纳入 Git 追踪；若目标机器未放置该文件，`textbook_figure_engine.py` 会自动回退到系统 `/System/Library/Fonts/Supplemental/Songti.ttc`。
