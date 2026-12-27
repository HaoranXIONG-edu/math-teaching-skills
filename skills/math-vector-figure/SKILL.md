---
name: math-vector-figure
description: >-
  Standalone publication-grade math vector figure skill for Chinese middle/high school textbooks,
  worksheets, and exam papers. Powered by textbook_figure_engine.py (PyMuPDF 600 DPI true-vector
  paths, physical cm-driven sizing, calibrated 0.65/0.45 pt line hierarchy, 7.5 pt math fonts,
  function curves with y-clipping, shaded polygons, and AST solvability auditing).
---

# 中学数学教材与试卷标准矢量配图技能 (`math-vector-figure`)

当需要为学案、试卷、讲义或单道数学题绘制**教材/中考试卷标准纯矢量配图**（平面几何、平面直角坐标系、函数图像、阴影区域、多联子图）时，调用本技能及配套引擎 [textbook_figure_engine.py](./scripts/textbook_figure_engine.py)。

> 注：如需生成包含“理解题意、拟订计划、实施计划、回顾反思”四步文字框架的讲义大图，请改用 `polya-math-diagram`；本技能专注**纯图形/坐标系配图**。

---

## 1. 出版级校准基准（北师大/人教版教材 + 正式中考试卷）

引擎已内置下列物理尺寸与视觉基准（以常见 `3.5–4.5 cm` 单题小图为准，全卷自动统一）：
- **线宽层级**：
  - 几何主线（`main_lw_pt`）：**`0.65 pt`**
  - 坐标轴 / 辅助虚线 / 角弧 / 直角符号（`aux_lw_pt`）：**`0.45 pt`**（虚线节奏 `[2.0 1.5]`）
  - 函数曲线（`curve_lw_pt`）：**`0.65 pt`**（`lineCap=1` 圆头平滑收口，支持 `y_clip` 齐平裁剪）
- **字号与字体**：
  - 图内顶点/变量标注：**`7.5 pt`**（拉丁字母 `Times New Roman` 斜体，希腊字母 `STIXGeneral` 斜体，数字/计量单位/`Rt`/`sin`/`cos`/`tan` 正体，中文宋体）；
  - 角内数字（`∠1, ∠2`）：**`6.6 pt`**（`0.88 × font_pt`）；
  - 多联子图图注：**`8.0 pt`** 宋体居中。
- **标点与避让**：
  - **顶点零黑点铁律**：多边形顶点、线段交点、切点一律不画黑圆点；仅圆心与孤立点用 `draw_point_dot()` 画 `0.95 pt` 精致小圆点。
  - **锐角防刺穿**：`draw_polygon` 默认使用 `lineJoin=1`（圆角衔接），避免小锐角顶点斜接外伸刺穿坐标轴或函数曲线。
  - **紧凑外推与基线对齐**：`smart_label_point` 默认外推 `dist_pt=3.5`；`draw_axes` 紧凑放置 `x`、`y`、`O`；同在 $x$ 轴上的点标签推荐用 `draw_math_label_world(P, ..., offset_pt=(0.0, 5.5))` 与原点 `O` 保持水平基线对齐。
- **阴影与印刷适配**：
  - `draw_shaded_polygon(points, mode="gray" | "hatch")`：支持 `12%` 浅灰填充或 `45°` 细斜线剖面，适配黑白激光打印与油印。

---

## 2. 标准执行工作流

1. **公式推导坐标 + `assert` 硬校验**：
   - 严禁手算硬编码交点、切点、垂足坐标；必须由解析/几何公式直接算出，并写 `assert` 验证共圆、共线、垂直、在曲线上或等长关系。
   - 若题目含坐标轴上的自由动点（其坐标在等面积/“拉窗帘”等计算中消去），在该行末尾加 `# MOVING_POINT_ON_AXIS` 注释；**自由动点选点须避开使连线与曲线相切、夹角过小或产生视觉干扰交点的位置**。
2. **静态可解性审计（运行前必过）**：
   ```bash
   python3 <本技能目录>/scripts/audit_figure_script.py draw_figs.py
   ```
3. **并发阈值**：需要绘制/重绘的配图 **$\ge 3$ 张**时，使用 `invoke_subagent`（`TypeName="self"`）拆分为 2～4 个并行批次同时生成。
4. **无剧透原则**：未证垂直不画直角符号，待证切线不标待证侧切点；反证/反例偏角须肉眼可辨（$\ge 35^\circ$）。
5. **强制视觉终验（不可跳过）**：出图后必须用 `read_file` **亲眼抽检所有新绘 PNG 图**，确认线宽层次分明、字母无压线或压曲线、同轴点基线对齐、无被裁边。

---

## 3. 快速制图模板

### 模板 A：平面几何图（圆、多边形、角弧与拼接）
```python
from textbook_figure_engine import TextbookFigure

fig = TextbookFigure(width_cm=3.8, height_cm=3.2)
O, A, B = (0.0, 0.0), (2.0, 0.0), (1.0, math.sqrt(3.0))
assert abs(math.hypot(B[0], B[1]) - 2.0) < 1e-9

fig.fit_world([O, A, B], margin_pt=8.0)
fig.draw_circle(O, 2.0)
fig.draw_polygon([O, A, B], closed=True)
fig.draw_point_dot(O)
fig.draw_angle_arc(O, A, B, label="1")
fig.smart_label_polygon([O, A, B], ["O", "A", "B"])
fig.save("fig_geom.png", dpi=600)
```

### 模板 B：平面直角坐标系与函数图像（自动断枝 + 齐平裁剪）
```python
from textbook_figure_engine import TextbookFigure

fig = TextbookFigure(width_cm=3.8, height_cm=3.1)
k = 4.0
P = (2.0, k / 2.0)
M = (P[0], 0.0)
assert abs(P[0] * P[1] - k) < 1e-9

x_rng, y_rng = (-0.6, 5.0), (-0.6, 4.6)
fig.fit_world([(x_rng[0], y_rng[0]), (x_rng[1], y_rng[1])], margin_pt=8.0)
fig.draw_axes(x_rng, y_rng, origin_label="O", x_label="x", y_label="y")
fig.draw_hyperbola(k, (0.3, 4.6), y_clip=(-0.2, 4.3))
fig.draw_segment(P, M)
fig.draw_right_angle(M, (0.0, 0.0), P)
fig.smart_label_point(P, "P", preferred_deg=45)
fig.draw_math_label_world(M, "M", offset_pt=(0.0, 6.0))
fig.save("fig_func.png", dpi=600)
```
