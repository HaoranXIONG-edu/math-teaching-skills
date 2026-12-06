---
name: math-problem-explainer
description: Use this skill whenever the user asks to create an HTML explanation page or interactive courseware for specific math exam problems,压轴题, or student Q&A (试卷讲评 / 限时训练精讲 / 压轴题突破). Completely standalone from math-interactive-courseware (which is for .docx worksheet optimization and 40-minute full lessons), powered by its own scripts/compile_explainer.py + layers/ Goodnotes/PPT shell with true-vector fullscreen diagram board and unified synced ink annotation.
---

# 数学试题讲评交互式 HTML 课件生成规范（独立引擎版）

当用户要求为**具体某道/几道数学试题、限时训练、试卷讲评或压轴题**生成交互式讲解 HTML 课件时，严格执行本规范。

> **独立产出规范与共享底座**：本技能保持**独立的试题讲评/压轴题页面结构与封面规范（按题号/专题拆页、`caption/goals` 封面、`fullStem`/`.clue` 审题流）**，**不与 `math-interactive-courseware` 的 40 分钟新授课混用**；底层 `layers/` 与 `scripts/compile_explainer.py` 已通过软链接接入 `~/.gemini/config/skills/_math_shared/html/` 单一真源。严禁从零手写自定义 HTML/CSS 壳子。

---

## 一、独立编译管线与封面结构

1. **分片编写 `chunk*.js`**：
   - $\le 6$ 页可使用 `chunk1.js`（或 `chunk1.js` + `chunk2.js`）；$\ge 7$ 页按题号并发 `invoke_subagent` 编写 `chunk1.js`～`chunkN.js`。
   - `chunk1.js` 开头必须声明：
     - `window.COURSEWARE_BRAND`（$\le 15$ 字，如 `'九年级数学 · 专题精讲'`）
     - `window.COURSEWARE_TITLE`（$\le 15$ 字，如 `'第十四周限时训练难题精讲'`）
     - `window.COURSEWARE_PHASES`（二维数组 `[['主标题', '副标题'], ...]`，按**题号/专题**划分，主标题 $\le 7$ 字、副标题 $\le 10$ 字）。
2. **第 1 页标准讲评封面（`cover: true`）**：
   - 调用 `window.defineSlide({ cover: true, ... })`，必须传入 `chapter`（眉题）、`title`（主标题）、`caption`（副标题）与 `goals`（学习目标数组，**注意字段名为 `goals` 与 `caption`，非 `subtitle`/`objectives`**）。
3. **一键编译命令（本技能独立脚本）**：
   ```bash
   python3 ~/.gemini/config/skills/math-problem-explainer/scripts/compile_explainer.py \
     --title "课题标题" --chunks chunk1.js chunk2.js --output "课题_讲评课件.html"
   ```

---

## 二、零溢出、多问拆页与 PPT 直排板书铁律

1. **零纵向溢出与单页步数上限**：
   - 每页 `layout: 'layout-ppt'` 严格控制在 **3～4 步**，确保在 `1600×900` 全展开状态下左栏板书**零纵向溢出**（`scrollHeight <= clientHeight + 8`），防止右侧几何图被向下拉出屏幕被截断。
2. **多问与双解分类讨论必须拆页**：
   - 含 $\ge 2$ 个实质性小问的解答题、或含双解分类讨论的压轴题（如情形① `∠BGF=60°` 与情形② `∠BGD=60°`），必须拆分为独立页面；后页顶部加 `<div class="prev-known-banner">【前问已知】...</div>` 横幅。
3. **直排红字板书与零剧透**：
   - 题干文本用 `<p>...</p>` 包裹以命中 `30px` 大屏字号；待求填空用 `<span class="screen-blank" data-step="k" data-ans='...'></span>` 原位同步回填（`step = 0` 严禁剧透答案）。
   - 左侧使用 `29px` 加粗红字直排（严禁 `.step` 蓝边小卡片）；**`∵` 与 `∴` 必须各自独立占行**（用 `<br>` 分行）。

4. **完整原题审题浮层与条件点击高亮（`fullStem` + `.clue`）**：
   - 长题干或含数据表的题目可在 `defineSlide` 中传入可选字段 `fullStem`（支持 `<p>` 与 `<table class="stem-data-table">`），题干右上角将自动生成 `📄 完整原题` 按钮；打开浮层后支持底栏通用 `✏️ 批注` 独立存储（`__fullstem` 空间）。
   - 关键条件可用 `<span class="clue" data-note="数学翻译">原题文本</span>` 包裹，初始呈虚线下划线零剧透，课堂点击或点“✨ 逐条高亮”即可荧光黄高亮并弹出橙色翻译胶囊。

---

## 三、教材标准矢量几何制图铁律

使用 `window.createCoordCanvas({ ..., equalAspect: true })` 基于真实几何/函数方程坐标绘图，遵循以下 5 条视觉规范：
1. **教材标点与细斜体铁律**：几何多边形顶点、交点、垂足（含动点 `F`）**全图零圆点**，一律用 `cv.drawText(pt, label, { color, fontSize: 20, weight: 400 })` 标出**常规细斜体 `Times New Roman`（必须显式传 `weight: 400`，严禁默认 `700` 粗笨字体）**；仅函数图表格采样点保留精致小圆点（`r: 3.5~4.5`）。
2. **线宽层级与严格 `step = 0` 纯黑白色调**：
   - 主图形轮廓线统一 `color: '#000000', width: 2.0`；辅助虚线 `width: 1.35~1.4, dash: '5,4'`。
   - **`step = 0` 严禁渲染 `svgLegendBar`、严禁画任何辅助线、直角辅助标、彩色高亮线或相似色块**，必须 100% 呈纯粹教材黑白原题印刷风；`step >= 1` 再叠加红/蓝辅助虚线、柔和半透明色块（`0.09~0.10`）、直角标 `cv.drawRightAngle`、等长记号 `window.drawTickMarks`、数字角 `window.svgNumberedAngle` 与 `svgLegendBar`。
3. **顶点字母外侧避让**：所有顶点字母必须置于图形外侧留白处，绝不压线或被辅助线穿过。
4. **图例条显式类型**：调用 `window.svgLegendBar([...])` 时，每项**必须显式指定 `type: 'line' | 'dash' | 'dot' | 'angle'`**（禁止省略 `type` 导致默认全变成 `∠` 图标）。
5. **函数图等比例兼容**：当函数图横纵坐标量纲悬殊时，将纵坐标按比例缩放（如 `y / 15`）传入 `equalAspect: true` 画布，并手动绘制真实刻度标签，杜绝椭圆变形或 `NON-EQUAL-ASPECT` 报错。

---

## 四、全屏画板与唯一通用批注同步规范

本技能 `layers/` 已原生内置**题目图形全屏画板**与**唯一通用 Goodnotes 批注引擎**，编写 `chunk*.js` 时无需任何额外代码：
1. **真矢量高清缩放**：全屏画板采用动态调整 `<svg>` 真实宽度的方式缩放（`50% ~ 320%`），任意倍率放大均保持印刷级锐度，禁止位图 `scale()` 模糊。
2. **画板独立分步标注**：画板顶栏自带 **`原图` | `◀` | `标注 x/y` | `▶` | `全显`**，与原题板书步骤解耦；进入画板自动隐藏 `.svg-legend-bar` 图例条。
3. **单一通用批注，1:1 零错位同步**：全界面仅保留底栏一套 **`✏️ 批注`** 工具，严禁在画板内再做第二套批注按钮；在画板中批注时自动隔离存储在 `__fullboard` 空间，且增量绘制与整图重绘共用同一平移缩放矩阵，拖动/缩放图形时批注 1:1 同步跟随、零错位零延迟。

---

## 五、数学排版与公式避坑铁律

1. **中西文零空格**：中文与字母、数字、运算符、单位之间严禁加空格；严禁出现“秒杀”、“秒得”、“大招”等口语。
2. **根号内上标写法**：因 `.sqrt > span` 为 `inline-flex`，根号内含上标时**必须**包裹 `<span style="display:inline;">`（如 `5<sup>2</sup>−4<sup>2</sup>` 写为 `<span class="sqrt"><span class="num"><span style="display:inline;">5<sup>2</sup>−4<sup>2</sup></span></span></span>`），否则 `<sup>2</sup>` 会失效平齐。
3. **`data-ans` 单引号与平方写法**：`data-ans` 内含 HTML 时必须用单引号 `data-ans='...'`；平方统一写 `<sup>2</sup>`（禁止裸 Unicode `²` 导致回填丢失）。
4. **字符与相似规范**：几何顶点撇号使用标准半角 `A'`（勿用全角 `A′`）；相似 `∽` 后严禁附加 `（AA）`/`（SAS）` 等括号记号；思维导图（`layout-i`）右侧说明精简至两行以内，防止 `...` 省略号截断。

---

## 六、无头 Chrome 实测验收清单

每次编译后，必须使用无头 Chrome（或 Playwright）实测：
1. **`1600×900` 全页遍历**：全部页面展开态零控制台报错、零纵向溢出（`scrollHeight <= clientHeight + 8`）、填空回填完整、图例图标正确、无标签压线。
2. **`1280×720` 非 1:1 缩放屏画板验证**：打开全屏画板 → 验证独立分步标注与 `.svg-legend-bar` 隐藏 → 放大至 `200%` 验证 `<svg>` 真实宽度放大 → 用底栏通用 `✏️ 批注` 画线并切触控平移，确认笔迹与图形 1:1 同步零错位、退出不污染原页。
