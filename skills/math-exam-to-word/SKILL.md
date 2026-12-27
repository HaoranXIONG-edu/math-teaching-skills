---
name: math-exam-to-word
description: >-
  Use this skill whenever the user asks to convert a math exam paper, weekly timed training,
  or math questions (from images, PDF, or text) into a Word (.docx) document, or redraw pure
  math exam figures. Covers both general JSON exam-to-Word conversion and the weekly/standard
  6-page exam preset (每周四限时训练 / 统考标准排版, lossless PDF image extraction + <wpg:wgp>
  grouped captions). Powered by docx_exam_builder.py (auto Chinese/English/Italic tokenization,
  space sanitization, LaTeX-to-OMML with fraction size compensation & standard minus) and
  textbook_figure_engine.py (600 DPI PyMuPDF true-vector figures) with Multi-Agent parallel redrawing.
---

# 数学试卷极速转 Word 排版与并发作图技能 (`math-exam-to-word`)

当用户需要将**整份数学试卷**、**每周四限时训练/统考标准卷**或**单道/多道数学试题**（含选择题、填空题、解答题及参考答案）转换为 Word（`.docx`）文档时，必须调用本技能的配套引擎，**严禁从零手写冗长的 `python-docx` Run 切分代码或 `<m:oMath>` XML 拼接代码**。

---

## 📌 统考 / 每周四限时训练 6 页标准模式（Preset）

当用户明确要求**每周四九年级限时训练 / 统考 6 页标准 Word 排版、勘误与原图提取**时，直接启用本技能内置的统考预设规范（详参 [references/weekly-exam-preset.md](./references/weekly-exam-preset.md) 与参考实现 [references/build_standard_exam_ref.py](./references/build_standard_exam_ref.py)）：
- **零格式限制 6 页统考版式**：省略冗长学校前缀，仅设三大标准题型，A4 页边距 `1.8 cm`，严格 1.5 倍行距，零表格零硬分页，统一 `九年级数学  第 X 页（共 Y 页）` 页脚；
- **原图优先与 `<wpg:wgp>` 图注组合**：优先从原 PDF 无损提取内嵌图像（多子图过小时切分重组为 2×2 高清大图），并调用 [group_images_and_captions.py](./scripts/group_images_and_captions.py) 将原图与 `9.5 pt` 宋体居中图注（`（第x题图）`）组合为单一浮动拖动对象。

---

## 🚀 核心提速三板斧（标准执行流水线）

### 第一步：主线程快速提取结构化试卷数据 (`exam_data.json`)
- 主 Agent 扫描试卷图片/PDF，直接将全卷题目整理为一份结构化的 `exam_data.json`（或 Python 字典），交由 [docx_exam_builder.py](./scripts/docx_exam_builder.py) 自动完成：
  1. **自动清除多余空格与 Word 隐形间距**：自动剔除中英文、数字与单位（如 `4m`, `12cm`, `30°`）、运算符两侧的违规空格，关闭 `autoSpaceDE`/`autoSpaceDN`，同时自动保护选择括号 `（    ）` 内的留白。
  2. **自动分词与正斜体分离**：
     - 中文与中文标点 $\to$ `宋体` 正体；
     - 几何顶点、线段字母、代数变量（如 `AB`、`CD`、`E'`、`x`、`y`、`α`、`β`） $\to$ 自动设为 `Times New Roman` **斜体**（`<w:i/>`）；
     - 数字（`0-9`）、计量单位（紧跟数字后的 `m`、`cm`、`s`、`g`）、特定函数与缩写（`Rt`、`sin`、`cos`、`tan`、`I`、`II`）、几何符号（`∠`、`△`、`°`、`∥`、`∽`、`⊥`、`⊙`、`≌`） $\to$ 自动设为 `Times New Roman` **正体**。
  3. **极简内联富文本标记**：
     - 着重号：写 `【dot:不正确】`，自动为每个字添加 `<w:em w:val="dot"/>`；
     - 填空横线：写 `__blank__`（默认8格）或 `__blank:14__` 或 `________`，自动生成带单下划线的标准空白；
     - 强制正体字母：当正文中出现非变量的普通分类字母（如 `【up:A】（艺术素养课程）`）时，用 `【up:A】` 强制保持正体；
     - 文本加粗与下划线：`【bold:文字】`、`【uline:文字】`。
  4. **LaTeX 公式直转 Word 原生 OMML (`$...$`)**：
     - 已内置**标准数学减号 `−`（`U+2212`）转换**与**行内分式字号补偿（`<m:f>` 内部自动放大至 `15 pt` / `w:sz=30`）**。
     - 凡涉及分式、根号、上下标、上划线、方程组，直接在字符串中用 `$...$` 包裹标准 LaTeX：
       - 分式：`$\frac{AD}{AB}=\frac{\sqrt{3}}{2}$`
       - 根式：`$\sqrt{x^2+1}$`、`$\sqrt[3]{a}$`
       - 上下标：`$x_1^2+x_2^2$`、`$S_{\triangle ABC}$`
       - 方程组：`$\begin{cases} x+y=5 \\ 2x-y=1 \end{cases}$`

---

### 第二步：多子智能体并行重绘配图（Multi-Agent 并发加速）
- **强制并发阈值**：
  - 当试卷中需要重绘的配图数量 **$\ge 3$ 张** 时，**严禁主 Agent 串行逐张绘图**！
  - 必须使用 `invoke_subagent`（`TypeName="self"`）将配图任务拆分为 **2～4 个并行批次**（例如每个 Subagent 负责 3～4 道题的配图），在后台同时计算真实几何坐标并调用 [textbook_figure_engine.py](./scripts/textbook_figure_engine.py) 渲染高清真矢量图片（运行前须过 `audit_figure_script.py` 静态检查）。
- **配图引擎分工**：
  - **试卷原题纯享配图 / 解答题常规辅助线附图（默认首选）**：统一调用 [textbook_figure_engine.py](./scripts/textbook_figure_engine.py)（基于 `PyMuPDF` 原生矢量路径，600 DPI 抗锯齿，物理 `cm` 尺寸驱动，顶点零黑圆点，自动沿最大空白扇区碰撞避让；标注顶点一律传真实顶点坐标配合 `smart_label_point` 或 `offset_pt`，严禁手算世界坐标偏移；旧版 PIL 引擎 `exam_figure_engine.py` 仅作历史兼容）。
  - **波利亚解题四步法全景讲义图**：调用 `polya-math-diagram` 技能的 `polya_renderer.py`。

---

### 第三步：一键合成 `.docx` 并校验
所有配图就绪后，执行以下命令秒级合成最终 Word 文档：
```bash
python3 \
  <本技能目录>/scripts/docx_exam_builder.py \
  exam_data.json output.docx
```

---

## 🖥️ LibreOffice 无头转 PDF 校验环境（macOS，已一次性配置）

用 `soffice --headless --convert-to pdf` 把 `.docx` 转成 PDF 做版式校验时，若汉字渲染成方框，根因是 LO 字体列表里没有任何 CJK 轮廓字体（本机无 fontconfig，`fc-list`/`fc-cache` 不可用）。本环境已把常用中文字体安装到 LO profile 的持久目录，启动自动加载、不随 LO 升级丢失：

- 字体目录：`~/Library/Application Support/LibreOffice/4/user/fonts/`（SimSun.ttc / SimHei.ttf / Kaiti.ttf / Fangsong.ttf / NotoSansCJKsc-Regular.otf）
- 重装 LO 或换机后一键恢复：`bash <共享目录>/_math_shared/word/setup_lo_cjk_fonts.sh`
- 已验证可命中的 eastAsia 名：`宋体`/`SimSun`、`黑体`/`SimHei`、`楷体`/`Kaiti`、`仿宋`/`FangSong`、`Noto Sans CJK SC`、`Songti SC`、`STSong`；中文名未精确命中时回退到同族 CJK 字体，不影响版式校验。
- 校验命令：`soffice --headless --convert-to pdf <file.docx> --outdir <dir>`；转前可删 `~/Library/Application Support/LibreOffice/4/cache` 强制重扫字体。
- 注意：不同 CJK 字体字宽不同，回退字体偏窄时可能把标准 6 页压成 5 页；以 SimSun 标准字宽下的页数为准。

---

## 📐 `exam_figure_engine.py` 快速作图模板（仅需 15 行代码/图）

```python
import os, sys
sys.path.insert(0, "<本技能目录>/scripts")  # 替换为本 SKILL.md 所在目录下的 scripts 路径
from exam_figure_engine import ExamFigure

# 1. 创建 2400px (300 DPI) 画布并传入真实数学坐标 (y 轴向上为正)
fig = ExamFigure(width_px=2400, height_px=1500)
A, B, C, D = (0, 3), (0, 0), (4, 0), (4, 3)
P = (1.6, 3)

# 2. 自动等比例缩放居中 (预留 22% 边距供字母标注与延长线)
fig.fit_world([A, B, C, D], padding_ratio=0.22, equal_aspect=True)

# 3. 绘制多边形、线段、虚线辅助线、直角符号、角弧、等长短杠
fig.draw_polygon([A, B, C, D], width=6)
fig.draw_segment(A, C, width=5)
fig.draw_segment(B, D, width=5)
fig.draw_right_angle(B, A, C, size_px=36)
fig.draw_angle_arc(C, B, A, label="1", radius_px=58)
fig.draw_tick_marks(A, B, count=2)

# 4. 智能防重叠标注（自动搜索远离所有线段的方向，自动斜体）
fig.smart_label_polygon([A, B, C, D], ["A", "B", "C", "D"])
fig.smart_label_point(P, "P", preferred_deg=90)

# 5. 自动裁边并放大至 ≥2400px 宽度保存 (300 DPI)
fig.save("fig_q6.png")
```

### 多子图并排拼接（如 `图(a)`、`图(b)`、`图(c)`）
```python
ExamFigure.combine_horizontal(
    [fig_a, fig_b, fig_c],
    captions=["图(a)", "图(b)", "图(c)"],
    output_path="fig_q20_combined.png",
    min_width_px=2400
)
```

---

## 📄 `exam_data.json` 标准结构示例

```json
{
  "title": "学府中学2026-2027学年第一学期",
  "subtitle": "九年级期中考试数学学科试卷",
  "meta": "命题人：常丽伟    审题人：赵醌    2026年11月",
  "notes": [
    "说明：1. 全卷共6页。",
    "2. 考试时间为90分钟，满分100分。"
  ],
  "sections": [
    {
      "part_header": "第I卷（选择题共24分）",
      "section_title": "一、选择题（8小题，每小题3分，共24分）",
      "questions": [
        {
          "stem": "3. 如图，在△ABC中，点E，D，F分别在边AB，BC，CA上，且DE∥CA，DF∥AB。下列四个判断中，【dot:不正确】的是（    ）",
          "image": "fig_q3.png",
          "image_width_cm": 5.5,
          "choices": [
            "A. 四边形AEDF是平行四边形",
            "B. 如果AD=EF，则四边形AEDF是矩形",
            "C. 若AD⊥EF，则四边形AEDF是菱形",
            "D. 若AD⊥BC且AB=AC，则四边形AEDF是正方形"
          ],
          "choice_cols": 2
        }
      ]
    },
    {
      "part_header": "第II卷（非选择题共76分）",
      "section_title": "二、填空题（5小题，每小题3分，共15分）",
      "questions": [
        {
          "stem": "9. 已知$\\frac{x}{y}=\\frac{2}{3}$，则$\\frac{x+y}{y}$的值是__blank__。"
        }
      ]
    },
    {
      "section_title": "三、解答题（共7小题，共61分）",
      "questions": [
        {
          "stem": [
            "16.（4+4=8分）如图，在△ABC中，∠C=90°，BD平分∠ABC，按如下步骤作图：",
            "第一步，分别以点B，D为圆心，以大于$\\frac{1}{2}BD$的长为半径作弧，两弧相交于点M和点N；"
          ],
          "subquestions": [
            "（1）求证：四边形BEDF是菱形；",
            "（2）若DC=4，DF=5，求AD的长。"
          ],
          "post_image": "fig_q16.png",
          "post_image_width_cm": 6.0
        }
      ]
    }
  ]
}
```
