---
name: math-interactive-courseware
description: Use this skill whenever the user asks to generate an interactive HTML dynamic presentation courseware (动态讲解课件.html) for a whole new-lesson class on the classroom smartboard, aligned 1:1 with a finalized student worksheet (.docx). Provides the full-screen Goodnotes interactive HTML shell, adaptive PPT-grade layouts (Layouts F–J & layout-ppt), zero-spoiler step-by-step progression rules, and a parallel Multi-Agent build pipeline. Optimizing or editing the worksheet .docx itself belongs to math-worksheet-pipeline; this skill only reads the finalized worksheet.
---

# 新授课交互式 HTML 动态讲解课件开发技能

当用户要求为某节数学课生成交互式 HTML 动态演示课件时，严格执行本规范。课件以定稿学案（`.docx`）为唯一数据源；学案本身的新建、优化、配图重绘与原地修补全部由 `math-worksheet-pipeline` 负责，本技能只读取学案、不修改学案。

---

## 一、两阶段用户确认制开发流水线（严禁跳步）

### 第一阶段：确认学案已定稿（未定稿前严禁写 HTML）
1. **学案未定稿**：用户要求"先优化学案再做课件"，或提供的学案还需修改时，先交给 `math-worksheet-pipeline` 完成学案优化、配图重绘与原地修补，并由用户确认定稿。本技能不直接修改 `.docx`。
2. **学案已定稿**：用只读工具解析定稿学案，导出全部配图并逐张核验顶点字母、线段关系与子图数量：
   ```bash
   python3 <本技能目录>/scripts/inspect_docx_worksheet.py \
     "定稿学案路径.docx" --media-out /tmp/docx_inspect_media --json-out /tmp/docx_inspect_media/audit_report.json
   ```
   课件中需要新画的演示图（如参数驱动动画）用 HTML 层组件绘制；题干几何字母必须与学案配图 1:1 闭合。

### 第二阶段：基于定稿 `.docx` 1:1 生成 `.html` 动态课件
1. **锁定单一数据源（1:1 逐字逐空对齐与媒介自适应继承）**：以定稿 `.docx`（或用户最新确认的学案）的题干、填空数量与位置、选项、数据、子图数量为唯一基准，逐字核对提取《课时定稿蓝图》；**严禁为了套用 `layout-i` 思维导图等花哨版式而擅自改写或扩写学案原题设问**（如学案 `追问2` 仅问思想方法与经验时，不得擅自改成全课知识总结导图），也严禁合并或遗漏学案原有的填空空位（如 `____或____` 必须保留两个空）。若学案 Stage 0 已在 `.build/assets/` 归档了教材原生的彩色生活情境/原型原图，**必须**在 1:1 对应页继承并以 base64（`<img data-asset="<key>" src="data:image/...;base64,...">`）内嵌高清彩图（用于情境导入“实景 ↔ 几何抽象”过渡或 `layout-j` 原型辨析），**严禁使用外部相对路径图片或遗漏已归档的情境彩图**；不改变学案题号、不额外强加未要求的总结页。
2. **弹性并发编写 `chunk*.js`**：
   - $\le 8$ 页启动 `1～2` 个子智能体；常规课（10～18 页）启动 `3` 个子智能体（`chunk1`～`chunk3`）；18+ 页复杂课可拆为 `4～6` 个。
   - `chunk1` 开头必须声明 `window.COURSEWARE_BRAND`（$\le 15$ 字）、`window.COURSEWARE_TITLE`（$\le 15$ 字）、`window.COURSEWARE_PHASES`（必须为二维数组 `[['主标题', '副标题'], ...]`，每项主标题 $\le 7$ 字、副标题 $\le 10$ 字，非封面页 `phase` 索引从 `0` 开始；`stem` 文本必须用 `<p>...</p>` 包裹以命中 `30px` 大屏字号）及第 1 页 `cover: true` 标准封面（调用 `window.renderStandardCover`；标准封面已升级为**全幅宽版学术封面（无右侧定理徽章）**，全学期通用，无需再为每节课配置 `chapterTheme`）。
3. **一键编译与全页面视觉检验**：
   ```bash
   python3 <本技能目录>/scripts/compile_courseware.py \
     --title "课题标题" --chunks chunk1.js chunk2.js chunk3.js --output "课题_动态讲解课件.html" \
     --spec "路径/spec.json"
   ```
   若学案存在 `spec.json` 或 `.build/assets/<课时>/`，编译时**必须**传入 `--spec "路径/spec.json"` 或 `--assets-dir ".build/assets/<课时>/"`，启用情境彩图落位编译门禁。
   编译通过后，必须运行课堂实测验收脚本（特大字号溢出 + 零遮挡 + 全步态审计），确认 0 ERROR、0 WARN：
   ```bash
   node <本技能目录>/scripts/classroom_audit.mjs "课题_动态讲解课件.html"
   ```

---

## 二、自适应版式选型与课堂 PPT 直排规范（详参 [LAYOUTS.md](./LAYOUTS.md)）

1. **全面废除旧版 `.step` 蓝边编号卡片与 `layout-f` 套框概念卡**：
   - 所有情境引入、问题探究、概念归纳、定理证明、例题解答、选择题解析与分层训练，一律使用 **`layout: 'layout-ppt'`** 搭配 `window.pptExampleLayout`、`window.pptInferDiagram` 或 `window.pptThreeColTable`；
   - **严禁使用 `layout-f` 带“点击展开此要点”的套框卡片**（既浪费版面、又剧透关键词且造成“展开卡片后再点填空”的双重点击）；概念归纳直接将带 `<span class="screen-blank">` 的完整定义句放进 `stem` 原位回填，左侧 `layout-ppt` 直排板书解析、右侧大图同步高亮；
   - 底层 `shell_prefix.html` 已自动将旧版 `layout-a`～`layout-e` 映射到 `layout-ppt`，全卷严禁出现 `.step` 或 `.prob-step-card`。
2. **PPT 板书视觉规范**：
   - **左文右图直排**：左侧解答/证明使用 **`29px` 加粗红字（`#c81e1e`，`line-height: 1.66`）**，顶部对齐紧贴题干下方起笔，点按空白处或按空格键逐行浮现；
   - **板书分三层**：`steps` 条目可写成对象 `{ html, kind }`：`kind: 'given'`（条件/已知，深蓝）、`'reason'`（依据，深灰）、`'conclude'`（结论/答案，红字加框）；不写 `kind` 保持默认红字。每页最终答案或结论那一步**必须**标 `kind: 'conclude'`；
   - **“因为、所以”各占一行**：所有几何证明与推理计算步骤中，**`∵`（因为）与 `∴`（所以）必须分占独立行**（使用 `<br>` 换行或拆分为独立 `steps` 条目，严禁将 `∵ ..., ∴ ...` 挤在同一行），保持卷面证明格式清晰易读；
   - **紧凑胶囊控制栏**：`#controls` 收纳于右上角悬浮胶囊（必须保持 `top: 0`、`overflow: visible`，严禁负偏移遮挡）；滑块与双解切换按钮（`modeButtons` 须带第 3 参 `syncStep`）同行胶囊化排布；
   - **大图直观呈现**：右侧几何/函数图放大至 `460–510px` 宽（常规画布推荐 `width: 490, height: 335`；多问长题干页严禁 `height >= 390` 造成底部裁边，底边含点名时 `padding.bottom >= 24`），顶点字母 `18px`，无多余外框；实际建模函数图须通过 `drawAxes({ yLabel })` 对齐题干因变量（如 `S`、`W`），抛物线尽量画至对称零点；非封面页 `defineSlide` 必配简洁 `navTag`（防导航胶囊退化为 `页3/页4`）。
3. **专用高阶版式（`G–J`）**：
   - `layout-g`：多解法对比 / 正误辨析（2/3 列卡片 + 点评 + 末步 `summary`）；
   - `layout-h`：教研级交互对比表格（`headers` + `cells` + `summary`）；表格单元格**默认水平与垂直居中**、大屏大字号（表头 `24–28px`、正文 `24–30px`、分式 `0.96em`、行高 `78–112px`）；仅当表格以长段文字说明为主时显式传 `align: 'left'`；首列由外壳自动包 `.layout-h-key-pill` 胶囊，**严禁在首列内容里再嵌套 `<span class="pill-tag">` 造成双层套框**；表头严禁出现未转义反斜杠 `\\` 等杂字符，必须与定稿学案表头 1:1 一致；学生填表类问题加 `revealBy: 'cell'`，除首列外每格单独一步揭晓，且**支持上课时点击任意空格单独翻开该格**（也保留“下一步/全部展开”）；
   - `layout-i`：全屏交互式思维导图 / 课堂小结（`window.renderMindMapScene`）；
   - `layout-j`：多图网格条件辨析（支持 `cols: 2 / 3 / 4 / 5`，如学案有 5 个并排图则用 `cols: 5` 单行呈现）。

---

## 三、零剧透、多问拆页与 SVG 几何绘制规范

1. **一题一页 & 多问拆页防漏图**：每个追问独立成页，直接在页面顶部展示该问所需的完整原题（不改写为“【前问已知】”蓝条，也不使用遮挡页面的弹窗浮层；超长题干单独设一页“审题与条件提取页”配合 `.clue` 直接点击划重点）；含 $\ge 3$ 小问、数据表+多问或不同小问对应不同配图（如坐标系图与“如图2”几何图）时必须拆页精讲，单页保持 2～4 步。
2. **零剧透（`step = 0`）**：
   - 题干填空/括号必须用 `<span class="screen-blank" data-step="k" data-ans="..."></span>`（选择题加 `choice-blank`）原位同步回填；
   - `step = 0` 时仅画原题图形（无配图题仅画空白坐标系），辅助线、数字角与色块在 `step >= 1` 后浮现；
   - **题目问什么，`step = 0` 就不能画什么**：如题目问“图案中是正几边形”，初始图中不得预先描出这些正多边形（虚线也不行）；
   - **高亮累积**：`renderScene` 中按步高亮一律写 `step >= k`，图例随步累积（`items.slice(0, step)`）；只有明确要“只看当前一步”时才写 `step === k`。
3. **SVG 与公式硬规范（编译脚本自动门禁拦截）**：
   - 必须使用 `window.createCoordCanvas({ ..., equalAspect: true })` 传入真实数学坐标绘图，严禁口算像素或省略 `equalAspect: true` 导致圆/弧椭圆变形；
   - 严禁在 SVG 内嵌套子 `<svg>`；
   - 页面内审题可直接对题干关键条件包 `<span class="clue" data-note="数学翻译">原题文本</span>`，点击即可荧光高亮并显示胶囊翻译（不使用遮挡页面的“完整原题”弹窗浮层）。
   - 严禁在 HTML 裸写 `√`（必须用 `<span class="sqrt"><span class="num">...</span></span>`；根号内含上标时**必须**包裹 `<span style="display:inline;">`）或前置 `⌒`（必须用 `window.arcHtml('CD')`）；
   - `data-ans` 内含 HTML 时必须用单引号 `data-ans='...'`；平方统一写 `<sup>2</sup>`（禁止裸 Unicode `²`）；顶点撇号用半角 `A'`（勿用 `A′`）；数学减号用 `−`（`U+2212`）；
   - 严禁在 SVG `<text>` 中裸写未转义 `<`（应写 `&lt;` 或经 `svgAutoFormatText`）及单行斜杠分式（图中 `k/2`、`y=2/9x²+1` 这类斜杠分数编译报错；含字母的分数和解析式用 `cv.drawFrac(pt, { pre, num, den, post })`，复杂分式卡片用 `window.svgFoLabel` + `.fraction`）；标角度数时同时用 `cv.drawAngleArc(顶点, p1, p2, r)` 画角弧；`defineSlide` 的 `stem`、`fullStem`、`prompt`、`steps` 以及 `renderBody` 返回内容与 `pptExampleLayout` 动态行里的拉丁字母均由壳子 `cwItalicizeLetters` 自动转斜体（`sinA`、`cosB`、`tanC` 等零空格函数+字母组合自动拆分为正体函数名+斜体字母；单位、判定缩写与选项字母含 `选A`、`pptChoices` 选项徽标保持正体；变量紧跟计量单位如 `x<span class="upright">m</span>`、`x<span class="upright">cm</span>` 与教材页码缩写 `<span class="upright">P</span>155` 须显式包 `<span class="upright">` 锁定正体；整页代号用 `uprightLetters: true`，单处正体用 `<span class="upright">`）；
   - **教材标准 SVG 制图规范**：几何多边形顶点、交点、垂足**全图零圆点**，优先用 `cv.labelPoint(pt, label, { color, fontSize: 20 })` 自动沿最大空白扇区落字，或用 `cv.drawText(pt, label, { dx, dy, color, fontSize: 20, weight: 400 })` 传真实顶点坐标加像素偏移（必须显式传 `weight: 400`，**严禁手算世界坐标偏移**，防缩放漂移 `LABEL-DRIFT`）；`step = 0` 必须 100% 呈纯粹黑白原题印刷风（严禁渲染 `svgLegendBar`、辅助线、直角标或彩色高亮）；`step >= 1` 调用 `window.svgLegendBar([...], { width })` 时，每项文案字段为 `text`（非 `label`）且**必须显式指定 `type: 'line' | 'dash' | 'dot' | 'angle'`**，并通过 `cv.raw(...)` 注入画布；
   - `<foreignObject>` 与 `<text>` 零碰撞重叠；相似（`∽`）后严禁括号标注 `（AA）` / `（SAS）`。
   - **编译门禁新增（报错即拦截）**：①点名、短标注压在线段、多边形边、圆、圆弧上（标注要用 `dx/dy` 移到线条外侧；落在边上的点如垂足，标注放到边的内侧）；②图例中的 `line/dash` 颜色在当步图中找不到同色线条；③同一行同时出现 `∵` 与 `∴`；④坐标写成全角 `（x，y）`（必须半角 `(x, y)`，题干也一样）；⑤绘图接口传入它不认识的参数（会被静默忽略，如过去给 `drawSegment` 传 `arrow`）。
   - 坐标轴等带箭头线段用 `cv.drawSegment(p1, p2, { arrow: true | 'start' | 'both' })`；整套坐标系优先用 `cv.drawAxes(...)`；`cv.drawText` 支持 `italic: true/false`。
   - **全屏画板与常驻环形批注**：`layers/` 已原生内置真矢量全屏画板（`pptFullBoard`，支持 `50%~320%` 真实 `<svg>` 宽度缩放与独立分步标注）及 Drawboard 风格右侧常驻环形轮盘批注（`58×58 px` 浅色小圆钮，单击激活并展开轮盘，双击/扇区/`Esc` 快捷退出，支持智能触控穿透与批注期直接翻页）。默认批注工具锁定为**红笔实线**（`#d94040`, `dashed: false`），开启批注、切回红/蓝笔扇区及退出重开时均自动清零 `inkToolProfiles.pen.dashed` 防止虚线残留。
   - **正文与图形闭合规范**：正文严禁中西文/数字/符号间加空格；凡正文引用 `图n`，须在图下或同页闭合标注；不剧透的已知边长与特殊角须在图中标注；反证法/反例图须保持明显视觉落差（如倾斜角 $\ge 35^\circ$）。
4. **步进同步图形标注规范（对标波利亚解题图示）**：
   - **数字角图文联动**：涉及导角、等角代换或全等/相似对应角，须在右侧 SVG 对应步骤用 `window.svgNumberedAngle(cv.pt(V), cv.pt(P1), cv.pt(P2), '1', ...)` 同步标出数字角（同顶点多角采用阶梯半径防重叠），左侧板书同步使用 `∠1, ∠2` 联动表述；
   - **等长与垂直记号**：涉及等长线段（切线长、等腰边、半径、中点）须用 `window.drawTickMarks(cv, p1, p2, count, color)` 同步绘制 `/` 或 `//`；涉及垂直必画 `cv.drawRightAngle`；
   - **边长/参数与顶部微缩图例闭环**：左侧每步涉及的边长、设元参数（如 `x, 10-r`）须在对应线段外侧同步标注，且在 `step >= 1` 时配合 `padding.top: 42～44` 使用 `window.svgLegendBar(...)` 展示本步关键结论图例。

---

## 四、课堂讲评设计硬规范（生成 chunk 前先列表给用户确认）

1. **“动态”要有下限**：新知探究环节至少 1 页参数驱动演示（`slider` 或拖动），且对应学案中的一个问题。动手前先列《本课核心变量 → 交互方式》表，例如“正 n 边形：n（3～12 滑块）→ 中心角、边心距、周长÷直径”。滑块页用 `renderBody` 让板书数值随参数实时变化；若滑块默认值随步骤切换，须传 `onStepChange(step, state)` 同步更新，播放轨迹动画时调用 `window.cwRuntime.refreshSceneOnly()` 防掉帧。
2. **先问后答**：每道题 `step = 0` 用 `prompt: '...'` 给出面向学生的“想一想”提问（显示在板书区，第 1 步后自动消失）；操作提示只放在讲解进度条，不占板书区。
3. **选择题可点选**：题干选项用 `window.pptChoices({ options, answer, cols, explain, retry })`（学生举手作答后老师点选项看对错），不要用静态的 `renderChoices`；答案仍由 `choice-blank` 在最后一步回填。
4. **模型贯穿**：同一模型（如“半径 R、边心距 r、半边长”组成的直角三角形）在后续每道题中用同一配色，并在图例写模型名。
5. **多模式页**：`modeButtons` 切换时外壳会按模式各自记住步数（新模式从第 0 步讲起，切回恢复原步数）；只写 `renderBody` 的页，全屏画板自动取其中第一张 SVG 分步标注。
6. **批注只在本次课堂有效**：刷新页面不丢，关闭课件后自动删除（不写 localStorage），批注轮盘下方 `新课堂` 按钮可确认后清空全部批注。橡皮擦支持 4 档范围选择与当前页清空。

---

## 五、核心全局 API 白名单（已前置挂载于 `shell_prefix.html`）

- **页面与组件**：`window.defineSlide(cfg)`、`window.renderStandardCover(cfg)`、`window.pptExampleLayout`、`window.pptInferDiagram`、`window.pptThreeColTable`、`window.renderMindMapScene`、`window.renderMultiPanelScene`、`window.renderChoices(items, cols)`（静态）、`window.pptChoices(cfg)`（可点选）、`window.formalProofStep(lines)`、`window.arcHtml(letters)`。
- **坐标与标注**：`window.createCoordCanvas(opts)`、`window.svgLegendBar(items, opts)`、`window.svgNumberedAngle(v, p1, p2, num, opts)`、`window.drawTickMarks(cv, p1, p2, count, color)`、`window.svgCalloutTag(anchor, rect, html, opts)`、`window.svgFoLabel`、`window.svgFoCard`、`window.svgAutoFormatText`、`window.draw3DFoldCircle` / `window.toggle3DFoldAnim`。
- **交互控件**：`slider(key, label, min, max, val, step, unit)`、`modeButtons(key, cur, [[val, label, syncStep], ...])`、`stepBar`、`isManualOverride` / `setManualOverride`。
- **三层组件库**：`layers/math_components.js`（公式与函数/数轴/箱线图）、`layers/ui_components.js`（题干/填空/选项/表格组件）、`layers/annotation_components.js`（批注画板与 8 种尺规作图工具）。
