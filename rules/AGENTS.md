# 数学教研与课件全局规范

## 1. 通用排版与数学格式铁律（Word / 配图 / 课件通用）
- **中西文零空格**：严禁在中文与字母、数字、运算符、单位之间手动加空格（如 `树AB高4m`、`BE=3m`，不得写 `树 AB 高 4 m`）。
- **正斜体规范**：
  - 中文：正体 `宋体`（SimSun / Songti SC）。
  - 几何顶点、线段字母、代数变量（如 `AB`、`x`、`y`）：`Times New Roman` **斜体**。
  - 数字、计量单位（`m`、`cm`、`s`）、运算符（`=`、`+`、`-`）、函数/判定缩写（`Rt`、`sin`、`cos`、`tan`、`SAS`、`ASA`、`AAS`、`SSS`、`HL`）及几何前缀（`∠`、`△`、`°`、`∥`、`∽`、`≌`）：`Times New Roman` **正体**。
- **结构化公式与标准符号（严禁纯文本拼凑）**：
  - 数学减号/负号统一使用标准 `−`（`U+2212`），严禁在数学表达式与 OMML 中使用连字符 `-`。
  - Word 中使用原生 OMML（`<m:oMath>`），行内分式 `<m:f>` 需做字号补偿（`w:sz=30` 即 `15 pt` 抵消 `0.73x` 缩小，并关闭 `autoSpaceDE`/`autoSpaceDN`）；HTML 课件中使用 `.fraction` 叠置分式与 `<span class="sqrt">` 带顶线根号（含上标时须包 `<span style="display:inline;">`）；配图中分式必须上下叠置、根号必须带完整水平顶线（vinculum），严禁裸写 `a/b` 或无顶线 `√(x)`。
  - **相似证明禁令**：全等（`≌`）可标注 `（SAS）` 等，相似（`∽` / “相似”）后严禁附加 `（AA）`、`（SAS）` 等括号记号。
- **教学用语规范**：严禁出现“秒杀”、“秒得”、“秒解”、“大招”等口语化词汇，统一使用“快速求出”、“直接求得”、“化简求解”等严谨表述。

## 2. 按任务路由到对应技能（具体产出格式见各技能 `SKILL.md`，共享底座位于 `~/.gemini/config/skills/_math_shared/`）
- **学生学案（`.docx`）新建、优化与审计**：使用 `math-worksheet-pipeline`（40 分钟容量守恒、四大板块、反循环证明、反例先行、`textbook_figure_engine.py` 600 DPI 真矢量绘图、原地 XML 修补与印前门禁）。
- **试卷转 Word / 独立配图重绘 / 每周四统考 6 页标准卷**：使用 `math-exam-to-word`（通用 JSON 驱动 `docx_exam_builder.py` + `textbook_figure_engine.py`，配图 $\ge 3$ 张时并发子智能体绘制；每周四限时训练/统考启用 `references/weekly-exam-preset.md` 6 页零表格、PDF 原图提取与 `<wpg:wgp>` 组合图注预设）。
- **波利亚四步法解题讲义图**：使用 `polya-math-diagram`（2600×2160 px，数字角 `∠1, ∠2` 图文联动，大字号标准卷面推导）。
- **整节新授课交互式 HTML 动态讲解课件**：使用 `math-interactive-courseware`（与定稿学案 1:1 对齐、全幅封面与四大教学板块、`layout-ppt` 29px 红字直排板书、`F–J` 版式、内置全屏真矢量画板与统一批注）。
- **试卷讲评 / 压轴题 / 单题精讲 HTML 课件**：使用 `math-problem-explainer`（按题号/专题拆页、`caption/goals` 讲评封面、双解拆页、`fullStem` 完整原题审题浮层与 `.clue` 点击高亮）。
