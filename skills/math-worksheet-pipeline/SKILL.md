---
name: math-worksheet-pipeline
description: >-
  End-to-end pipeline for designing, auditing, illustrating, and packaging middle/high school
  math student worksheets (.docx). Enforces pedagogical problem-chain coherence, anti-circular
  proofs, counterexample-first corollary inquiry, print-scaled 2400px+ figures with 0.0% aspect
  distortion, in-place Word XML patching, and a living lessons-learned log.
---

# 数学学案设计、配图与印前质检流水线 (`math-worksheet-pipeline`)

本流水线用于**从零生成新学案**或**原地优化现有学案**。底层 XML 排版细则见 [references/layout-spec.md](./references/layout-spec.md)，高频避坑与历史复盘见 [references/lessons-learned.md](./references/lessons-learned.md)。

---

## Stage 0：课前双源研读（PDF + PPTX）

设计新学案前，先扫描目标目录（如 `Desktop/圆/`）的课本 PDF 与配套 PPTX，**以课本主线与教材原题为基准**，核对上一课时已学定理，杜绝超前引用或循环论证；**凡配套 PPTX 或课本 PDF 中存在教材原生的生活情境导入图或生活原型辨析图，必须提取高清彩色原图归档至工作目录 `.build/assets/<课时>/` 并在 `spec.json` 顶层 `"assets"` 字段登记，且必须将其对应的生活情境与高对比度、打印友好的精简配图实际编入学案对应板块，严禁“只归档不入稿”。** 若教材本课确无原生生活情境图，须在 `spec.json` 中显式声明 `"assets": {}`。

---

## Stage 1：教学逻辑与问题链设计

### 1.1 四大板块定位铁律
1. **一、情境引入 思维激活**：尊重教材原生情境，拒绝生硬编造；**当教材/PPT 有原生生活情境时，必须优先采用**“1 张精炼生活实景/意象图（与 `.build/assets/` 原图同源，经高对比度/清晰裁剪处理）+ 抽象几何任务”的自然过渡，严禁擅自删去教材原生生活情境而退回纯几何开篇，情境与任务合并成段，编号 `1. `；概念新授课可在“二、新知探究”或“三、新知应用”第 1 题安排 1 道轻量级“生活原型图辨析”（3～4 张紧凑横排小图）；若抛出具体待解问题，学完定理后须立即回扣闭环。
2. **二、新知探究 思维生长**：
   - **严禁循环论证、剧透与填空式喂饭**：先直观猜想（留手写位 `猜想：`）再严谨证明；证明设问不剧透方法名（用祈使句或“用所学知识证明”）。
   - **反例冲突法与追问归属**：定理前提否定/条件限制采用空圆反例探究，前置大脑图标（`{"type":"brain"}`）。**铁律：追问只放在“二、新知探究”板块，“三、新知应用”和“四、分层训练”一律不放追问。**
   - **知识归纳双形态**：
     - **仅定理/推论**用**三栏对照表**（`{"type":"table"}`：文字 $\mid$ 图形 $\mid$ 符号），文字留完整关键短语（如 `过半径________` 留给学生填“的外端”），符号语言不漏前提条件；
     - **概念/名词界定**（含纯文字或配图概念）一律用**满版心 0.5 pt 细框概念卡片**（`{"type":"box"}` 单格，或左文右图无中线卡片，1.5 倍行距），不裸排正文、不用三栏定理表、不用易飘移浮动文本框。
3. **三、新知应用 思维迁移**：面向基础，多表征变式，难度单调上升（概念辨析 → 单性质 → 复合跨步 → 综合证明）。
4. **四、分层训练 思维提升**：面向拓展，一题一模型，追求“两问递进”而非题量。

### 1.2 选题与命题硬约束（AP / TR / N）
- **应用题量与选题原则（AP）**：学案面向不同层次班级/学生通用、供教师按学情选讲，应用题量一般为 **5～7 题**（覆盖直接应用、逆向求量、跨学科/生活应用、割补阴影及中档综合，宁缺毋滥，不为凑数硬塞题）；每题须紧扣本节核心概念或定理（允许自然串联前置知识，但**严禁收入与本节主题脱节的纯旧知题**）；优先精选难度适中、有代表性的教材例习题（不设硬性占比，偏难或纯字母抽象推导归入“四、分层训练”或舍弃）；单题推理步数 $\ge 2$（概念辨析除外）；零同质换皮；选项同构且干扰项有明确错因；收官题面向中档具象综合（一般为两小问解答题）。
- **分层题量与强依赖（TR）**：一般 **2～3 题**（每题 **1～2 问**、彼此模型独立不换皮，供不同层次班级按需选讲）。多问解答题保持第(1)问纯推理/铺垫，第(2)问加条件求值且须通过遮蔽测试（依赖第(1)问结论），并含至少一次列方程或连续两次勾股/相似。
  - **TR-1 局部条件显式继承**：若第(1)问引入局部假设（`若……`），第(2)问依赖该假设或第(1)问结论时，**必须显式写明“在（1）的条件下，”**。
- **编号与书写（N）**：
  - **学习目标精简**：每条控制在 **1 行左右（≤ 38 字）**，用“掌握/理解/会/能”直述可测目标；
  - **板块内独立起编**：情境编 `1. `，探究从 **`问题1`** 起编，跨板块回扣统一写“由情境引入可知”；应用、分层各自从 `1. ` 起编，**阿拉伯数字题号后统一加半角空格**；
  - 独立练习与分层题统一写“如图”；正文不编 `图n` 时，双联子图内不带 `图n` 前缀。

---

## Stage 2：教材标准矢量配图与强制视觉终验

1. **教材标准矢量底座（默认首选）**：统一调用 [scripts/textbook_figure_engine.py](./scripts/textbook_figure_engine.py)（基于 `PyMuPDF` 原生矢量路径，600 DPI 抗锯齿输出，真矢量圆弧与尖锐斜接拐角 `miter join`；旧版 PIL 引擎 `exam_figure_engine.py` 仅作历史兼容）。
   - **物理尺寸驱动**：按 Word 排版宽/高传入 `width_cm / height_cm`，全卷自动统一主线 `0.85 pt`、辅助虚线/角弧/直角符号 `0.55 pt`、标注字号 `9.0 pt`（拉丁字母 `Times New Roman Italic`、希腊字母 `STIXGeneralItalic`、数字/单位正体、中文宋体）、直角符号 `4.5 pt`；多联子图用 `TextbookFigure.combine_horizontal()` 矢量横拼。
   - **教材标点与避让铁律**：多边形顶点、线段交点、切点**一律不画黑圆点**，仅圆心和孤立点画 `1.05 pt` 精致小圆点；标注顶点一律传**真实顶点坐标**配合 `smart_label_point`（自动沿最大空白张角扇区避让）或 `draw_math_label_world(..., offset_pt=(...))` 磅值偏移，**严禁手算修改世界坐标来偏移字母**；相连折线用 `draw_polygon(..., closed=False)` 保尖锐拐角；圆周/圆弧自动纳入碰撞避让；孤立点作图探究用 `draw_work_box()` 加浅灰虚线作图区域框。
2. **严禁手算硬编码交点/切点坐标**：所有交点、切点、垂足必须用公式/代码直接推导，并在脚本中写 **`assert` 几何硬校验**（共圆、共线、垂直、等长）；运行前先过 [scripts/audit_figure_script.py](./scripts/audit_figure_script.py)。
3. **无剧透、图号闭合与已知量标注原则**：
   - **无剧透**：未证垂直不画直角符号，待证切线不标待证侧切点；但**题干已明确的直角**（如 $\angle ACB=90^\circ$）须标直角符号，教材原题尽量保持课本原朝向。
   - **图号闭合**：凡正文引用 `图n`，对应配图下方必须带 `图n` 图注；后续问题复用前图时须明确写明（如“由情境引入中的图1”）或旁配简化小图，杜绝跨页悬空引用。
   - **已知量显性标注**：不涉及剧透的题干已知边长与特殊角（如 $OP=10$、$\angle OPT=30^\circ$）原则上直接标在几何图上（与教材原图保持一致）。
   - **反证法/反例图视觉落差**：反证法假设偏转角（如 $\ge 35^\circ$）或反例偏差必须肉眼一眼可辨，严禁似是而非的微偏角。
4. **强制视觉终验（不可跳过）**：出图后必须用 `read_file` **亲眼抽检所有含圆、切线、交点的新绘 PNG 图**，确认点位严丝合缝、无字母粘连或压圆弧、无圆心偏移，再进入 Stage 3。

---

## Stage 3：Word 装配、原地修补与印前门禁

**铁律：新建走 `build_worksheet.py`，改旧走 `DocxWorksheetPatcher`，禁止在会话里现写整装或修补脚本。**

- **新建学案**：编写 `spec.json` 并运行：
  ```bash
  python3 ~/.gemini/config/skills/math-worksheet-pipeline/scripts/build_worksheet.py spec.json
  ```
  支持块类型：`banner / p / opts / img / blank / spacer / qfig / brain / subtitle / table / box`。单小题配图一律用 `qfig`（右对齐 `wrapSquare` 清爽模式），仅宽幅双/三联图用 `img` 置题干下方；Stage 0 归档至 `.build/assets/` 的高清彩色情境/原型原图须保留并在 `spec.json` 顶层 `"assets"` 字段登记，且**每个已登记资产均须在 `blocks` 中实际使用**（直接引用路径、在对应配图块标注 `"asset_key": "<key>"`，或在 `assets.<key>` 对象中用 `"worksheet": "<文件名>"` 映射至已入稿的学案配图），否则 `build_worksheet.py` 门禁直接阻断。
- **改现有学案**：先用 `inspect_docx_worksheet.py` 反解查看，再走 [scripts/docx_inplace_patcher.py](./scripts/docx_inplace_patcher.py) 的 `DocxWorksheetPatcher` 原地修补（换图统一调用 `replace_media_and_clear_crop({"imageX.png": "新图.png"})` 锁定 `0.0%` 纵横比）。修补时保留原稿页边距、页眉、`12pt` 字号与 `1.5` 倍行距，所有填空与网格保持空白；需重绘的配图 $\ge 3$ 张时并发子智能体绘制，每个重绘脚本运行前先通过 `audit_figure_script.py` 静态检查。（本规则由 `math-interactive-courseware` 第一阶段移交而来：课件技能只读学案，学案的一切修改都在本技能完成。）
- **交付门禁**：必须通过 `run_preprint_audit()` 且 `ok=True`（阻断项清零，包含 `spec.assets` 落位核验、逐图号图注闭合校验、中西文零空格提示及最大畸变 `0.0%`）；因本机无 LibreOffice 自动转 PDF，交付前须说明已过结构与视觉核图校验，建议教师打开确认分页。
- **分页自查**：用 [scripts/estimate_layout.py](./scripts/estimate_layout.py) 推算每页占用与余量（`python3 estimate_layout.py 学案.docx`），查页数异常、末页几乎空白、图与题干被分到两页；页余量 < 0.5 cm 视为危险。判读口径见 `references/lessons-learned.md` 经验 26。

---

## Stage 4：复盘分流机制（持续进化）

每次教师手调终稿复盘后，按优先级将新经验分流沉淀，避免文档膨胀：
1. **能写进脚本门禁 / 装配器的** $\to$ 直接改 `worksheet_builder.py` / `build_worksheet.py`（最高优先级，永不再犯）；
2. **需 AI 审题或教学决策把关的** $\to$ 精炼成 1 句话写入本 `SKILL.md` 及 `lessons-learned.md` 顶部速查表；
3. **具体课时案例与背景** $\to$ 归档至 `lessons-learned.md` 底部。
