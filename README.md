# Math Teaching Skills (`math-teaching-skills`)

中学数学教研、学案、试卷、矢量配图与交互式 HTML 课件技能套件，采用**“共享底座统一 + 上层产出独立”**双层架构。

## 架构概览

- **`_math_shared/`**（单一真源，各技能通过相对软链接复用）
  - `word/`：`docx_exam_builder.py`（自动零空格、正斜体分词、LaTeX 转原生 OMML、分式 `w:sz=30` 补偿、标准减号 `−`、关闭 `autoSpaceDE/DN`）、`docx_inplace_patcher.py`、`inspect_docx_worksheet.py`、`group_images_and_captions.py`（`<wpg:wgp>` 图片与独立字号图注组合）。
  - `drawing/`：`textbook_figure_engine.py`（PyMuPDF 600 DPI 真矢量绘图）、`audit_figure_script.py`、`exam_figure_engine.py`、`math_fonts.py`（跨平台字体查找，所有绘图脚本共用）。
  - `assets/`：本机字体放这里，不进 Git，说明见 `assets/README.md`。
  - `html/`：`compile_courseware.py`（编译 + 每页每步静态审查，一次列出全部问题）、`classroom_audit.mjs`（Playwright 真浏览器课堂实测验收与逐页截图）与 `layers/`（全屏真矢量画板 `pptFullBoard`、统一同步批注引擎、按需 `fullStem`/`.clue` 审题浮层、翻页笔逐步揭示）。
- **`rules/AGENTS.md`**：全局数学排版铁律与技能路由表。
- **`skills/`**：5 个职责互不重叠的独立技能：
  1. `math-worksheet-pipeline`：学生学案（`.docx`）新建、原地修补与印前门禁。
  2. `math-exam-to-word`：通用 JSON 试卷转 Word、并发矢量重绘，含 `references/weekly-exam-preset.md`（每周四统考 6 页标准预设）。
  3. `polya-math-diagram`：2600×2160 px 波利亚四步法解题全景讲义图。
  4. `math-interactive-courseware`：40 分钟新授课交互式 HTML 动态讲解课件（只读定稿学案并 1:1 对齐；学案的修改交给 `math-worksheet-pipeline`）。
  5. `math-problem-explainer`：试卷讲评 / 压轴题 / 单题精讲 HTML 课件。

## 一键部署到本机

```bash
git clone https://github.com/HaoranXIONG-edu/math-teaching-skills.git
cd math-teaching-skills
./install.sh
```

`install.sh` 把各技能软链接到 Gemini 的配置目录（`~/.gemini/config/skills/` 与 `~/.gemini/config/plugins/polya-math-diagram/`），原有的同名文件会先备份。各 `SKILL.md` 里的命令路径都按这个位置书写。

## 依赖与字体

- Python 依赖：`pymupdf`、`pillow`、`python-docx`；课堂实测 `classroom_audit.mjs` 另需 Node 与 Playwright。
- 字体由 `_math_shared/drawing/math_fonts.py` 统一查找，macOS、Windows、Linux 都能直接运行：
  1. 环境变量 `MATH_FONT_SONGTI`、`MATH_FONT_SERIF`、`MATH_FONT_SERIF_ITALIC`、`MATH_FONT_SERIF_BOLD`、`MATH_FONT_GREEK_ITALIC`；
  2. `_math_shared/assets/` 里的本机字体（如 macOS 宋体单字面 `SongtiRegular.ttf`，约 20 MB，有版权，不进 Git）；没有原版字体的服务器也可以把思源宋体、STIXGeneral、Liberation Serif 等开源替代字体放进去，见 `_math_shared/assets/README.md`；
  3. 系统字体：macOS 宋体 / Times New Roman，Windows `simsun.ttc` / `times.ttf`，Linux 上用 Noto Serif CJK SC、AR PL UMing 代替宋体，Liberation Serif 代替 Times New Roman，STIXGeneral 作希腊字母；
  4. 最后用 `fc-match` 兜底。
- 运行 `python3 _math_shared/drawing/math_fonts.py` 可查看本机实际用到的字体。Linux 上的替代字体与 macOS 原字体字形略有差别，正式印刷稿建议在装有宋体和 Times New Roman 的机器上出图，或把这两种字体放进 `_math_shared/assets/`。
