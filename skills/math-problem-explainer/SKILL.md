---
name: math-problem-explainer
description: Use this skill whenever the user asks to create an HTML explanation page or interactive courseware for specific math exam problems, 压轴题, or student Q&A (试卷讲评 / 限时训练精讲 / 压轴题突破). Standalone from math-interactive-courseware (which builds 40-minute new-lesson courseware from a finalized worksheet). Builds with scripts/compile_explainer.py on the shared layers/ shell (step-by-step board, true-vector fullscreen diagram board, synced ink annotation), then must pass scripts/classroom_audit.mjs in a real browser before delivery.
---

# 数学试题讲评交互式 HTML 课件生成规范（独立引擎版）

当用户要求为**具体某道/几道数学试题、限时训练、试卷讲评或压轴题**生成交互式讲解 HTML 课件时，严格执行本规范。

> 本技能保持**独立的试题讲评页面结构**：按题号/专题拆页、`caption/goals` 封面、`fullStem`/`.clue` 审题流。它**不与 `math-interactive-courseware` 的 40 分钟新授课混用**。底层 `layers/` 与 `scripts/` 通过软链接接入 `~/.gemini/config/skills/_math_shared/html/` 单一真源。严禁从零手写自定义 HTML/CSS 壳子，也不要在 chunk 里覆盖壳子的交互逻辑。

**交付门槛（缺一不可）**：① 编译通过（编译期审查 0 项问题）；② `classroom_audit.mjs` 0 个 ERROR；③ 已逐张查看验收截图；④ 每道题的答案和图中关键点都已独立验算（第三节第 1 条）。

---

## 一、编译管线与封面结构

1. **分片编写 `chunk*.js`**：
   - $\le 6$ 页可使用 `chunk1.js`（或 `chunk1.js` + `chunk2.js`）；$\ge 7$ 页按题号并发 `invoke_subagent` 编写 `chunk1.js`～`chunkN.js`。并发时把本文件第二～四节原文发给每个子智能体。
   - `chunk1.js` 开头必须声明：
     - `window.COURSEWARE_BRAND`（$\le 15$ 字，如 `'九年级数学 · 专题精讲'`）
     - `window.COURSEWARE_TITLE`（$\le 15$ 字，如 `'第十四周限时训练难题精讲'`）
     - `window.COURSEWARE_PHASES`（二维数组 `[['主标题', '副标题'], ...]`，按**题号/专题**划分，主标题 $\le 7$ 字、副标题 $\le 10$ 字）。
2. **第 1 页标准讲评封面（`cover: true`）**：
   - 调用 `window.defineSlide({ cover: true, ... })`，必须传入 `chapter`（眉题）、`title`（主标题）、`caption`（副标题）与 `goals`（学习目标数组）。**字段名是 `goals` 与 `caption`，不是 `subtitle`/`objectives`**。
3. **编译**（`--title` 会写入浏览器标签页标题和导出文件名，用完整课题名）：
   ```bash
   python3 ~/.gemini/config/skills/math-problem-explainer/scripts/compile_explainer.py \
     --title "课题标题" --chunks chunk1.js chunk2.js --output "课题_讲评课件.html"
   ```
   `compile_explainer.py` 与新授课课件的 `compile_courseware.py` 是同一个编译器（都链接到 `_math_shared/html/compile_courseware.py`），只是在本技能里换了个名字。
   编译器会对每页每一步做静态审查（SVG 文字互相遮挡、矩形/椭圆压字、裸斜杠分数、裸 `√`、`data-ans` 引号、相似括号记号、填空步数越界等），并**一次列出全部问题**，以 `[FAIL] 编译期审查未通过：N 项问题` 开头、退出码 1。必须全部修完再重新编译，不要只修第一条。审查不通过时**正式文件保持原样**，本次结果另存为 `<输出名>.failed.html`（只用来排查，不要拿去上课）；通过后正式文件才被替换，残留的 `.failed.html` 会自动删除。

---

## 二、分步板书：页面容量、拆页与 PPT 直排

1. **单页容量**：
   - **页数跟着内容走，不按步数切**：每页步数不设固定上限，由左栏“全部展开”后的实际高度决定。同一问的连贯推导尽量放在一页，排到接近填满左栏为宜；放不下时，在推理的自然断点拆页（如“证相似”和“用比例求长度”之间），不要为了凑步数把一段推导切到两页。
   - 一页只写一两步、板书留下大半空白，会让课堂多出无谓的翻页。验收脚本发现**同一题相邻两页合起来一页放得下**时会报 WARN，应合并；只有两页的图确实无法共用（如倾斜前后两种视角）时才保留分页，并在图里随步骤切换视角。
   - 壳子会按“全部步骤展开”的高度自动缩小左栏（最低 60%），保证最后一步不出画面，且逐步揭示时字号不跳动。**自动缩小是兜底，不是许可**：验收脚本报“板书已自动缩小到 xx%”（低于 80%）时，必须拆页或精简推导。
   - 课堂上老师可能切到“特大”字号，验收脚本会在特大字号下再查一次溢出。
2. **多问与分类讨论的分页**：
   - 双解分类讨论的压轴题（如情形① `∠BGF=60°` 与情形② `∠BGD=60°`），每种情形至少独立成页。
   - 多个小问按篇幅决定：前一问只是一两步的铺垫（如直接求概率）时，可与下一问同页；每问都有完整推导、一页放不下时再分页。
   - 后页顶部加 `<div class="prev-known-banner">【前问已知】...</div>`（壳子已提供蓝色左条浅底样式）。
3. **直排红字板书与零剧透**：
   - 题干文本用 `<p>...</p>` 包裹，命中 `30px` 大屏字号。
   - 待求填空用 `<span class="screen-blank" data-step="k" data-ans='...'></span>`，按步原位回填；`step = 0` 严禁剧透答案。`data-step` 不得超过本页最大步数。
   - 左侧使用 `29px` 加粗红字直排（严禁 `.step` 蓝边小卡片）；**`∵` 与 `∴` 必须各自独立占行**（用 `<br>` 分行）。
   - 每页最后一行写本问结论（`∴…`），让学生一眼看到答案落点。
4. **图形必须与当前步骤一致**：
   - `renderScene(step, state)` 画出的图必须对应**这一步正在讲的内容**。某一步讲的是特定参数值（如“当 $m=0$ 时”），这一步的图就要用这个值，不能沿用滑块默认值：
     ```js
     const m = step === 1 ? 0 : state.m;   // 第 1 步讲 m=0，图也画 m=0
     ```
   - 参数滑块只在它有意义的步骤出现。第 0 步（读题）不显示滑块，或滑块从第 0 步起就能改变图形。
   - **标注逐步叠加**：前面步骤在图上标出的长度、角弧和角度、直角、点名，后面各步都要保留，只能往上加，不能讲到下一步就消失（不要写 `step >= 2 && step <= 3` 这种只显示几步的条件）。可以变的只有“当前焦点”：底色高亮、加粗变红的线可以移到这一步讲的对象上；表格里的占位字母求出后可以原位换成数值。编译器会对比 `layout-ppt` 页前后两步的短标注（不含汉字的长度、角度、点名、解析式）和角弧，报 `MARKS DISAPPEAR` / `ANGLE ARC DISAPPEARS`。某一步整张图换成另一张图（如从实物示意图换到坐标系）时，`defineSlide` 传 `marksMayReset: [换图的步号]`。
   - **关键线段长随步标注**：题目给出的长度，以及后面推理要用到、算出来的线段长，在它第一次出现的那一步标到图上，之后一直保留（同上条，只加不减）。相等的线段用 `window.drawTickMarks` 画同样条数的短线，不要把同一个数字重复写在几条线上；最后求出的结论线段，到结论那一步再标。长度标签贴着线段放：取线段上一点（中点或 `t` 处），沿法线向外偏 14~22px，分数用 `cv.drawFrac`。可以在 chunk 里写一个小函数统一处理：
     ```js
     // 沿线段 P→Q 的 t 处、法线 side(±1) 方向偏 d 像素写长度；有 num 时写成分数
     function segLabel(cv, P, Q, o) {
       const t = o.t === undefined ? 0.5 : o.t, side = o.side || 1, d = o.d || 16;
       const M = [P[0] + (Q[0] - P[0]) * t, P[1] + (Q[1] - P[1]) * t];
       const sx = cv.px(Q[0]) - cv.px(P[0]), sy = cv.py(Q[1]) - cv.py(P[1]), L = Math.hypot(sx, sy) || 1;
       const nx = -sy / L * side, ny = sx / L * side;
       if (o.num !== undefined) cv.drawFrac(M, { pre: o.pre, num: o.num, den: o.den, post: o.post, dx: nx * (d + 12), dy: ny * (d + 12), size: o.size || 20, color: o.color });
       else cv.drawText(M, o.text, { dx: nx * d, dy: ny * d + 6, fontSize: o.size || 18, weight: 700, color: o.color });
     }
     ```
     标签离两条线的交点远一些，否则学生分不清它标的是哪条线。
   - 同一个结论只在一个步骤里出现：左栏第 $k$ 步已经推出的量（如 $a=1$），对应填空的 `data-step` 也应是 $k$，不要拖到下一步才回填。
5. **完整原题审题浮层与条件点击高亮（`fullStem` + `.clue`）**：
   - 长题干或含数据表的题目可在 `defineSlide` 中传入 `fullStem`（支持 `<p>` 与 `<table class="stem-data-table">`）。题干右上角会自动生成 `📄 完整原题` 按钮；浮层内批注独立存储在 `__fullstem` 空间。
   - 关键条件用 `<span class="clue" data-note="数学翻译">原题文本</span>` 包裹。初始呈虚线下划线、不剧透；课堂点击或点“✨ 逐条高亮”后变成荧光黄高亮，并弹出橙色翻译胶囊。

---

## 三、数学正确性与矢量制图

1. **答案与关键点必须验算，不能手抄近似数**：
   - 每道题写完后，把最终答案代回原题条件验算一遍（取值范围要验端点和区间内一点）。
   - 图中的关键点（顶点、交点、切点、临界点）**一律由函数表达式算出**，严禁手写小数或手算分数：
     ```js
     const f = x => -1/8 * (x - 2) ** 2 + 5/2;
     const T = [10/3, f(10/3)];           // ✅ 切点必在曲线上
     // const T = [10/3, 80/36];          // ❌ 手算出错，点画在曲线外
     ```
   - 讲解里出现的分母、根号下的式子，要检查是否存在使其为 0 或为负的取值（如 $t=3$ 时 $BP=0$），需要排除时在板书里写出来。
2. **教材标点与像素级防漂移锚定**：几何多边形顶点、交点、垂足（含动点 `F`）**全图零圆点**，优先使用 `cv.labelPoint(pt, label, { color, fontSize: 20 })`（自动沿最大空白张角扇区在恒定像素半径处落字），或用 `cv.drawText(pt, label, { dx, dy, color, fontSize: 20, weight: 400 })` 传**真实顶点坐标 + 像素偏移 `dx/dy`**（必须显式传 `weight: 400`，严禁默认 `700` 粗笨字体；**严禁通过手算修改数学坐标来偏移标签**，否则视野缩放时会压线或漂移；编译期会对偏移 `>36px` 报 `LABEL-DRIFT`）。**函数解析式、直线方程、坐标等长标签同样适用**：锚点取在所标的那条线或那个点上（如直线上一点），只用小偏移贴着它放，标签离对象超过 36px 也报 `LABEL-DRIFT`，不能把 `y=x+3` 放在空白处让学生猜标的是哪条线。仅函数图表格采样点保留精致小圆点（`r: 3.5~4.5`）。
3. **线宽层级与 `step = 0` 纯黑白**：
   - 主图形轮廓线统一 `color: '#000000', width: 2.0`；辅助虚线 `width: 1.35~1.4, dash: '5,4'`。
   - **`step = 0` 严禁渲染 `svgLegendBar`、辅助线、直角标、彩色高亮线或相似色块**，必须是教材黑白原题印刷风。
   - `step >= 1` 再叠加红/蓝辅助虚线、柔和半透明色块（`0.09~0.10`）、直角标 `cv.drawRightAngle`、等长记号 `window.drawTickMarks`、数字角 `window.svgNumberedAngle` 与 `svgLegendBar`。
4. **标角度必须画角弧**：图中写 `45°`、`∠1` 这类角标注时，必须同时用 `cv.drawAngleArc(顶点, 边上一点, 另一边上一点, r)` 画出角弧（自动画在小于 180° 的一侧；要弧和编号一起画可用 `window.svgNumberedAngle`），角度数字的锚点取在角弧上（平分线与弧的交点），再沿平分线往外偏一点。只写数字不画弧，学生分不清标的是哪个角；编译器对以 `∠` 开头或以 `°` 结尾、附近没有角弧的图中文字报 `ANGLE LABEL WITHOUT ARC`。**相等的角**按教材画法，用相同的弧标记（都画单弧，或都画双弧），不要在图里写 `∠AEB`、`∠C` 这类长文字，角名写在左栏板书里。
5. **标签不压线、不互相遮挡**：所有顶点字母和坐标标签放在图形外侧留白处，绝不压线或被辅助线穿过。两个标签靠近时（如 $P(2,0)$ 与 $B(3,0)$、坐标轴名 $x(\mathrm{m})$ 与端点坐标），把其中一个移到另一侧，或只留字母、坐标写进左栏。编译器和验收脚本都会报遮挡。
6. **图中数学排版**（`svgAutoFormatText` 自动处理，按下列写法输入即可）：
   - 数字分数直接写 `51/20`、`(2,5/2)`、`x=10/3`，会自动排成上下叠置的竖式分数（字号较小，只适合坐标和数值）。**含字母的分数、函数解析式里的系数分数**一律用 `cv.drawFrac(点, { pre, num, den, post, dx, dy, fontSize, color, anchor })`，如 `cv.drawFrac(pt, { pre: 'y=', num: '2', den: '9', post: 'x²+1' })`、`cv.drawFrac(pt, { num: 'k', den: '2' })`。图中文字残留 `k/2`、`a/b` 这类斜杠分数时编译报 `BARE SLASH FRACTION`（速度单位 `m/s`、`km/h` 除外）。`drawText` 不认 `\frac`，不要往里写 LaTeX。
   - 下标写 `y_max`、`x_{12}`，会自动排成下标；也可直接用 `x₁`。上标在图中用 Unicode 上标字符（`x²`），不要写 `x^2`（HTML 板书里仍按第四节第 4 条写 `<sup>2</sup>`）。
   - 负号写 `-` 或 `−` 都可以，会统一成标准减号 `−`；负分数 `−2/3` 的负号自动放在分数线前。
   - 根号写 `√(x+1)` 或 `√3`，自动带顶线。
7. **图中字号**：刻度数字和标签在 1920 宽投影上不小于 16px，验收脚本会按实际渲染尺寸检查。
8. **图例条显式类型**：`window.svgLegendBar([...])` 每项**必须显式指定 `type: 'line' | 'dash' | 'dot' | 'angle' | 'tri'`**（省略 `type` 会全部变成 `∠` 图标）。
9. **函数图等比例**：横纵坐标量纲悬殊时，将纵坐标按比例缩放（如 `y / 15`）传入 `equalAspect: true` 画布，并手动绘制真实刻度标签，杜绝椭圆变形或 `NON-EQUAL-ASPECT` 报错。

---

## 四、文字排版与公式避坑

1. **中西文零空格**：中文与字母、数字、运算符、单位之间严禁加空格；严禁出现“秒杀”、“秒得”、“大招”等口语。
2. **变量一律斜体（壳子自动处理）**：`stem`、`fullStem`、`prompt` 和 `steps` 里的拉丁字母由壳子自动转成 Times New Roman 斜体，直接写 `AB=2`、`∠ABE`、`y=ax²+1` 即可，`data-ans` 同样自动处理。以下保持正体，也无需手动处理：数字后的单位（`0.3m`、`5cm`）、函数名（`sin`、`log`）、判定缩写（`SAS`、`HL`）、单独的选项字母（`A．`）。需要正体时：个别字母包 `<span class="upright">A</span>`；整页都是代号而不是变量（如概率题的卡片 `A`～`D`）时，`defineSlide` 传 `uprightLetters: true`。验收脚本会扫描板书和题干，列出仍是正体的字母。
3. **根号内上标**：因 `.sqrt > span` 为 `inline-flex`，根号内含上标时**必须**包裹 `<span style="display:inline;">`，否则 `<sup>2</sup>` 会失效平齐。例如 `5<sup>2</sup>−4<sup>2</sup>` 写为：
   `<span class="sqrt"><span class="num"><span style="display:inline;">5<sup>2</sup>−4<sup>2</sup></span></span></span>`
4. **`data-ans` 单引号与平方写法**：`data-ans` 内含 HTML 时必须用单引号 `data-ans='...'`；平方统一写 `<sup>2</sup>`（禁止裸 Unicode `²`，否则回填会丢失）。
5. **字符与相似规范**：几何顶点撇号使用标准半角 `A'`（勿用全角 `A′`）；相似 `∽` 后严禁附加 `（AA）`/`（SAS）` 等括号记号；思维导图（`layout-i`）右侧说明精简到两行以内，防止被 `...` 截断。
6. **小结页**：左栏写方法要点，右栏只放示意图或结构图，不要把左栏文字在右侧图里再写一遍小字版。

---

## 五、壳子已内置的课堂功能（chunk 中无需任何代码）

| 功能 | 行为 |
| --- | --- |
| 逐步揭示 | 空格、回车、→、↓、PageDown 和翻页笔“下一页”都是**先揭示下一步，到最后一步再翻页**；←、↑、PageUp 先回退一步，到第 0 步再翻回上一页。点击板书区也会前进一步 |
| 记住进度 | 翻回讲过的页面时保持离开时的步骤 |
| 全屏画板 | 打开时显示当前步骤和当前滑块参数下的图；画板顶栏 `原图`/`◀`/`标注 x/y`/`▶`/`全显` 可独立切换标注；若当前步骤含交互滑块/模式按钮，画板顶栏下方同步显示交互控件条实时拖动演示；`50%～320%` 真矢量缩放 |
| 批注 | 底栏唯一一套 `✏️ 批注`；画板内批注隔离存储在 `__fullboard`，平移缩放时 1:1 跟随。批注只在本次课堂有效：刷新页面不丢，关闭课件后自动删除，下次打开没有残留；批注工具栏 `新课堂` 按钮可确认后一键清空全部批注；橡皮擦显示实际擦除范围圈，橡皮弹窗内“滑动清屏”拖到底清空本页（可撤销） |
| 留白板书 | 只作用于当前页，翻页自动恢复 |
| 临时白板 | 在当前页后插入空白页，插入后其余页面的画板、批注不错位 |
| 导出 PNG | 导出当前页（含批注）；浏览器不支持整页导出时只导出批注，并如实提示 |
| 翻页笔设置 | 底栏 `翻页笔` 可重新绑定按键 |

---

## 六、浏览器实测验收（编译通过后必须执行）

1. **运行验收脚本**（需要 Node 与 Playwright；首次在课件工作目录执行 `npm i playwright && npx playwright install chromium`，或用 `PLAYWRIGHT_MODULE` 指向已有的 `playwright/index.mjs`）：
   ```bash
   node ~/.gemini/config/skills/math-problem-explainer/scripts/classroom_audit.mjs "课题_讲评课件.html" --shots audit_shots
   ```
   脚本在 1920×1080 下逐页把每一步按到底，检查：
   - 最后一步板书是否出画面（含特大字号），自动缩小是否低于 80%
   - 第 0 步是否剧透，最后一步填空是否全部回填，回填答案的变量是否斜体
   - 图中文字是否互相遮挡、是否小于 16px、是否残留未排版的 `_` 下标
   - 翻页笔逐步/回退、翻回保留进度、全屏画板跟随步骤、插入白板后画板不错图、留白板书不带到下一页、导出 PNG 有下载
   - 控制台报错、浏览器标签页标题残留
2. **ERROR 必须清零**；WARN 逐条判断，能改就改，保留的要在交付时说明理由。
3. **逐张查看截图**：`audit_shots/` 里每页有 `step0` 与 `final` 两张。重点看：图是否与这一步的讲解一致（对照左栏板书逐条核对），标签是否压线，分数和下标是否排对，图是否被裁切；板书里已经算出的关键线段长是否都标到了图上，标签是否一眼能看出属于哪条线。脚本查不出“图画错了”，只有看图和第三节第 1 条的验算能查出来。
4. **交付时告诉老师**（一两句即可）：空格/翻页笔逐步揭示、← 回退一步；`⤢ 全屏画板` 放大看图；上次的批注打开时可选择清空。
