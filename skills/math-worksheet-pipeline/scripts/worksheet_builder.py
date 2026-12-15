#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reusable Word (.docx) worksheet assembly & pre-print audit helper for math-worksheet-pipeline.
Works out-of-the-box with ./assets/worksheet_template.docx and ./scripts/docx_exam_builder.py.
"""

import copy
import io
import os
import sys
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image
from docx import Document
from docx.shared import Cm
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

_HERE = os.path.dirname(os.path.abspath(__file__))
_SKILL_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import docx_exam_builder as deb

# ---------------------------------------------------------------------------
# Patch docx_exam_builder for centered OMML arcs (\overarc / \widehat)
# ---------------------------------------------------------------------------
_orig_has_2d = deb._has_2d_math_structure
def _patched_has_2d(latex: str) -> bool:
    if r"\overarc" in latex or r"\widehat" in latex:
        return True
    return _orig_has_2d(latex)
deb._has_2d_math_structure = _patched_has_2d

_orig_parse_latex_into = deb._parse_latex_into
def _patched_parse_latex_into(container, latex: str, bold=False, size_pt=None):
    if r"\overarc" in latex or r"\widehat" in latex:
        s = latex.replace(r"\overarc", r"\widetilde").replace(r"\widehat", r"\widetilde")
        _orig_parse_latex_into(container, s, bold=bold, size_pt=size_pt)
        for acc in list(container.iter(qn("m:acc"))):
            chr_el = acc.find("./m:accPr/m:chr", {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math"})
            if chr_el is not None and chr_el.get(qn("m:val")) == "˜":
                acc.tag = qn("m:groupChr")
                accPr = acc.find(qn("m:accPr"))
                accPr.tag = qn("m:groupChrPr")
                chr_el.set(qn("m:val"), "︵")
                pos_el = OxmlElement("m:pos")
                pos_el.set(qn("m:val"), "top")
                vjc_el = OxmlElement("m:vertJc")
                vjc_el.set(qn("m:val"), "bot")
                accPr.append(pos_el)
                accPr.append(vjc_el)
        return
    _orig_parse_latex_into(container, latex, bold=bold, size_pt=size_pt)
deb._parse_latex_into = _patched_parse_latex_into

_orig_append_smart_math = deb.append_smart_math
def _patched_append_smart_math(p_elem, latex: str, bold=False, size_pt=None):
    if r"\overarc" in latex or r"\widehat" in latex:
        p_elem.append(deb.latex_to_omath(latex, bold=bold, size_pt=size_pt))
        return
    _orig_append_smart_math(p_elem, latex, bold=bold, size_pt=size_pt)
deb.append_smart_math = _patched_append_smart_math


DEFAULT_TEMPLATE_PATH = os.path.join(_SKILL_ROOT, "assets", "worksheet_template.docx")


def init_from_template(template_path: str = DEFAULT_TEMPLATE_PATH):
    """Load the built-in worksheet template, extract header/banner XMLs, and clear body."""
    doc = Document(template_path)
    body = doc._body._body
    children = list(body)
    tpl = {
        "title": copy.deepcopy(children[0]),
        "spacer": copy.deepcopy(children[1]),
        "obj1": copy.deepcopy(children[2]),
        "obj2": copy.deepcopy(children[3]),
        "banner1": copy.deepcopy(children[5]),
        "banner2": copy.deepcopy(children[6]),
        "banner3": copy.deepcopy(children[7]),
        "banner4": copy.deepcopy(children[8]),
    }
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    sec = doc.sections[0]
    printable_cm = (sec.page_width - sec.left_margin - sec.right_margin) / 360000.0
    return doc, tpl, printable_cm


def clone_para_into_body(doc, template_p_elem, new_text: str = None):
    cloned = copy.deepcopy(template_p_elem)
    if new_text is not None:
        t_elems = cloned.findall(".//w:t", {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})
        if t_elems:
            t_elems[0].text = new_text
            for extra_t in t_elems[1:]:
                extra_t.text = ""
    body = doc._body._body
    sectPr = body.find(qn("w:sectPr"))
    if sectPr is not None:
        sectPr.addprevious(cloned)
    else:
        body.append(cloned)
    return cloned


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_cell_borders(cell, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side, cfg in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        el = OxmlElement(f"w:{side}")
        if cfg is None:
            el.set(qn("w:val"), "none")
        else:
            val, sz, color = cfg
            el.set(qn("w:val"), val)
            el.set(qn("w:sz"), str(sz))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_cell_margins(cell, top=60, bottom=60, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_picture_exact(paragraph, img_path: str, width_cm: float):
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    height_cm = width_cm * (h_px / w_px)
    run = paragraph.add_run()
    run.add_picture(img_path, width=Cm(width_cm), height=Cm(height_cm))


def add_right_floating_picture(paragraph, img_path: str, width_cm: float, printable_cm: float = None, v_offset_cm: float = 0.0):
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    height_cm = width_cm * (h_px / w_px)
    run = paragraph.add_run()
    inline_shape = run.add_picture(img_path, width=Cm(width_cm), height=Cm(height_cm))

    drawing = inline_shape._inline.getparent()
    inline = inline_shape._inline
    extent = inline.find(qn("wp:extent"))
    docPr = inline.find(qn("wp:docPr"))
    graphic = inline.find(qn("a:graphic"))

    anchor = OxmlElement("wp:anchor")
    anchor.set("distT", "0")
    anchor.set("distB", "0")
    anchor.set("distL", "114300")
    anchor.set("distR", "0")
    anchor.set("simplePos", "0")
    anchor.set("relativeHeight", "251660288")
    anchor.set("behindDoc", "0")
    anchor.set("locked", "0")
    anchor.set("layoutInCell", "1")
    anchor.set("allowOverlap", "1")

    simplePos = OxmlElement("wp:simplePos")
    simplePos.set("x", "0")
    simplePos.set("y", "0")
    anchor.append(simplePos)

    posH = OxmlElement("wp:positionH")
    posH.set("relativeFrom", "margin")
    pc = 18.46 if printable_cm is None else float(printable_cm)
    offH = OxmlElement("wp:posOffset")
    offH.text = str(int(round(max(0.0, pc - width_cm) * 360000)))
    posH.append(offH)
    anchor.append(posH)

    posV = OxmlElement("wp:positionV")
    posV.set("relativeFrom", "paragraph")
    offV = OxmlElement("wp:posOffset")
    offV.text = str(int(round(v_offset_cm * 360000)))
    posV.append(offV)
    anchor.append(posV)

    anchor.append(extent)
    effectExtent = OxmlElement("wp:effectExtent")
    for k in ("l", "t", "r", "b"):
        effectExtent.set(k, "0")
    anchor.append(effectExtent)

    wrapSq = OxmlElement("wp:wrapSquare")
    wrapSq.set("wrapText", "bothSides")
    anchor.append(wrapSq)

    anchor.append(docPr)
    anchor.append(OxmlElement("wp:cNvGraphicFramePr"))
    anchor.append(graphic)

    drawing.remove(inline)
    drawing.append(anchor)


def add_para(doc, text: str, size_pt: float = 10.5, after_twips: int = 80, left_indent_twips: int = None, align: str = None):
    p = doc.add_paragraph()
    deb.set_paragraph_spacing(p, before_twips=0, after_twips=after_twips, line_twips=320, align=align, left_indent_twips=left_indent_twips)
    if text:
        deb.fill_rich_paragraph(p, text, size_pt=size_pt)
    return p


def add_blank_lines(doc, count: int = 3):
    for _ in range(count):
        p = doc.add_paragraph()
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=100, line_twips=320)


def add_question_with_right_figure(doc, lines: list, img_path: str, img_width_cm: float, blank_lines: int = 3):
    for idx, line in enumerate(lines):
        p = doc.add_paragraph()
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=60, line_twips=320)
        if idx == 0:
            add_right_floating_picture(p, img_path, img_width_cm)
        deb.fill_rich_paragraph(p, line, size_pt=10.5)
    add_blank_lines(doc, blank_lines)


def add_three_col_table(doc, printable_cm: float, word_text: str, fig_path: str, fig_caption: str, sym_lines: list):
    th_tbl = doc.add_table(rows=2, cols=3)
    th_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    w0 = round(printable_cm * 0.34, 2)
    w1 = round(printable_cm * 0.25, 2)
    w2 = round(printable_cm - w0 - w1, 2)
    col_w = [w0, w1, w2]
    headers = ["文字语言", "图形语言", "符号语言"]
    for j, h in enumerate(headers):
        cell = th_tbl.cell(0, j)
        cell.width = Cm(col_w[j])
        set_cell_shading(cell, "D9E6F2")
        set_cell_borders(cell, top=("single", 8, "2B5B84"), bottom=("single", 6, "2B5B84"), left=("single", 4, "8EAADB"), right=("single", 4, "8EAADB"))
        set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
        p = cell.paragraphs[0]
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=0, line_twips=260, align="center")
        deb.fill_rich_paragraph(p, f"【bold:{h}】", size_pt=10.5)

    c0, c1, c2 = th_tbl.cell(1, 0), th_tbl.cell(1, 1), th_tbl.cell(1, 2)
    for j, c in enumerate((c0, c1, c2)):
        c.width = Cm(col_w[j])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_borders(c, top=("single", 6, "2B5B84"), bottom=("single", 8, "2B5B84"), left=("single", 4, "8EAADB"), right=("single", 4, "8EAADB"))
        set_cell_margins(c, top=80, bottom=80, left=80, right=80)

    p_c0 = c0.paragraphs[0]
    deb.set_paragraph_spacing(p_c0, before_twips=0, after_twips=0, line_twips=300)
    deb.fill_rich_paragraph(p_c0, word_text, size_pt=10)

    p_c1 = c1.paragraphs[0]
    deb.set_paragraph_spacing(p_c1, before_twips=0, after_twips=20, line_twips=240, align="center")
    add_picture_exact(p_c1, fig_path, 3.3)
    if fig_caption:
        p_c1_cap = c1.add_paragraph()
        deb.set_paragraph_spacing(p_c1_cap, before_twips=0, after_twips=0, line_twips=240, align="center")
        deb.fill_rich_paragraph(p_c1_cap, fig_caption, size_pt=9.5)

    for idx, sl in enumerate(sym_lines):
        p = c2.paragraphs[0] if idx == 0 else c2.add_paragraph()
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=30, line_twips=260)
        deb.fill_rich_paragraph(p, sl, size_pt=10)

    add_para(doc, "", after_twips=60)


def run_preprint_audit(docx_path: str):
    """Verify OMML arcs, unparsed tags, and 0.0% image aspect ratio distortion."""
    with zipfile.ZipFile(docx_path) as z:
        doc_xml = z.read("word/document.xml").decode("utf-8")
        rels_xml = z.read("word/_rels/document.xml.rels").decode("utf-8")
        root = ET.fromstring(doc_xml)
        rels = ET.fromstring(rels_xml)

    ns = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    all_wt = "".join(t.text or "" for t in root.findall(".//w:t", ns))
    issues = []
    for bad in ["【bold", "【src", "丄", "__blank", "$", "\\overarc", "X.X.X"]:
        if bad in all_wt:
            issues.append(f"Unparsed/placeholder token found: {bad}")
    if len(root.findall(".//m:acc", ns)) > 0:
        issues.append("Found <m:acc>; use <m:groupChr> for multi-letter arcs.")

    r_ns = ns["r"]
    rid_to_target = {r.get("Id"): r.get("Target") for r in rels}
    max_err = 0.0
    ext_sync_bad = []
    with zipfile.ZipFile(docx_path) as z:
        for drawing in root.findall(".//w:drawing", ns):
            ext = drawing.find(".//wp:extent", ns)
            blip = drawing.find(".//a:blip", ns)
            if ext is None or blip is None:
                continue
            cx, cy = int(ext.get("cx")), int(ext.get("cy"))
            target = "word/" + rid_to_target[blip.get(f"{{{r_ns}}}embed")]
            w_px, h_px = Image.open(io.BytesIO(z.read(target))).size
            err = abs((cx / cy) - (w_px / h_px)) / (w_px / h_px) * 100
            max_err = max(max_err, err)
            if err > 0.05:
                issues.append(f"Image distortion {err:.2f}% on {target}")
            # Word 按 pic:spPr/a:xfrm/a:ext 渲染、按 wp:extent 排版，两处不一致会看着被压扁
            a_exts = [(int(e.get("cx")), int(e.get("cy")))
                      for e in drawing.findall(".//a:ext", ns)
                      if e.get("cx") and e.get("cy")]
            if any(abs(ax - cx) > 2 or abs(ay - cy) > 2 for ax, ay in a_exts):
                ext_sync_bad.append(target.split("/")[-1])

    # ------------------- 版式几何门禁（Stage 3.5） -------------------
    import re as _re

    W = f"{{{ns['w']}}}"
    WP = f"{{{ns['wp']}}}"
    M_NS = f"{{{ns['m']}}}"
    for p in root.iter(f"{W}p"):
        ptxt = "".join(
            el.text or ""
            for el in p.iter()
            if el.tag in (f"{W}t", f"{M_NS}t")
        )
        stripped = _re.sub(r"[\(\[][^\(\)\[\]]*[\)\]]", "", ptxt)
        if "," in stripped:
            issues.append(f"ASCII comma outside parentheses (use Chinese '，'): {ptxt[:32]}")
    warnings = []
    if ext_sync_bad:
        warnings.append(
            "a:ext differs from wp:extent (Word lays out by wp:extent but renders by a:ext): "
            + ", ".join(sorted(set(ext_sync_bad))))

    sec = root.find(f".//{W}sectPr")
    printable_emu = None
    if sec is not None:
        pgsz, pmar = sec.find(f"{W}pgSz"), sec.find(f"{W}pgMar")
        if pgsz is not None and pmar is not None:
            twips = (int(pgsz.get(f"{W}w"))
                     - int(pmar.get(f"{W}left") or 0)
                     - int(pmar.get(f"{W}right") or 0))
            printable_emu = twips * 635
    printable_cm = (printable_emu / 360000.0) if printable_emu else 18.46

    # 1) 任何图文对象（含矢量横幅线、浮动图）不得超出版心
    for kind in ("anchor", "inline"):
        for obj in root.iter(f"{WP}{kind}"):
            ext = obj.find(f"{WP}extent")
            if ext is None:
                continue
            right_emu = int(ext.get("cx"))
            if kind == "anchor":
                off = obj.find(f"{WP}positionH/{WP}posOffset")
                if off is not None and off.text:
                    right_emu += int(off.text)
            if printable_emu and right_emu > printable_emu * 1.002:
                docpr = obj.find(f"{WP}docPr")
                nm = docpr.get("name") if docpr is not None else kind
                issues.append(
                    f"Object wider than print area: {nm} "
                    f"{right_emu / 360000:.2f}cm > {printable_cm:.2f}cm"
                )

    # 2) 浮动配图所在段落必须设右缩进避让
    #    wrapNone（无环绕）不设缩进必然压字；wrapSquare 会自动绕排，
    #    但不设缩进时每行可用宽度随图形宽度浮动，折行位置不可控，故降为警告
    for p in root.iter(f"{W}p"):
        anchors = [a for a in p.iter(f"{WP}anchor")
                   if any(True for _ in a.iter(f"{{{ns['a']}}}blip"))]
        if not anchors:
            continue
        txt = "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        if not txt:
            continue  # 图形独占段落，无文字可压
        cxmax = max(int(a.find(f"{WP}extent").get("cx")) for a in anchors
                    if a.find(f"{WP}extent") is not None)
        ind = p.find(f"{W}pPr/{W}ind")
        right = int(ind.get(f"{W}right") or 0) if ind is not None else 0
        if right * 635 >= cxmax * 0.95:
            continue
        # 粗估：若整段单行就能排完且停不到图形区左侧，则不可能压图
        est_cm = sum(0.37 if ord(ch) > 0x2E80 else 0.20 for ch in txt)
        if est_cm <= printable_cm - cxmax / 360000.0:
            continue
        snippet = txt[:16]
        wraps = [c.tag.split("}")[1] for a in anchors for c in a if "wrap" in c.tag]
        if "wrapSquare" in wraps and "wrapNone" not in wraps:
            warnings.append(
                f"Square-wrapped figure without right indent (line breaks vary): {snippet}"
            )
        else:
            issues.append(
                f"Floating figure without right indent (text overlaps figure): {snippet}"
            )

    # 3) 表格：列宽不得超版心（已解除 cantSplit 限制以支持自由分页）
    for idx, tbl in enumerate(root.iter(f"{W}tbl"), 1):
        grid = tbl.find(f"{W}tblGrid")
        if grid is not None:
            total_cm = sum(int(g.get(f"{W}w") or 0)
                           for g in grid.findall(f"{W}gridCol")) / 567.0
            if total_cm > printable_cm + 0.05:
                issues.append(
                    f"Table {idx} width {total_cm:.2f}cm exceeds print area {printable_cm:.2f}cm"
                )

    # 4) 页脚与页码（个人偏好，不阻断）
    with zipfile.ZipFile(docx_path) as z:
        parts = z.namelist()
    if not any(n.startswith("word/footer") for n in parts):
        warnings.append(
            "No footer part: pages carry no page numbers (acceptable if the teacher removed it)"
        )

    # 5) 图号连续性（图 1、图 2、图 4 这种跳号必须拦下）
    nums = sorted({int(n) for n in _re.findall(r"图\s*(\d+)", all_wt)})
    if nums:
        missing = [n for n in range(1, max(nums) + 1) if n not in nums]
        if missing:
            issues.append(
                "Figure numbering gap: missing 图"
                + ",".join(str(n) for n in missing)
                + f" (highest referenced 图{max(nums)})"
            )

    # 6) 自由排版模式：不强制要求 keepNext

    # 7) 题号用全角点（TL-13）
    fullwidth_nums = _re.findall(r"\d\s*．", all_wt)
    if fullwidth_nums:
        warnings.append(
            "Full-width numbering dot found (use '1. ' instead): "
            + ", ".join(dict.fromkeys(fullwidth_nums))
        )

    # 8) 正文中文字体白名单（TL-14）：粘贴题常带入新宋体／仿宋
    allowed_ea = {"宋体", "楷体", "黑体", "华文中宋", "微软雅黑"}
    bad_fonts = {}
    for run in root.iter(f"{W}r"):
        rf = run.find(f"{W}rPr/{W}rFonts")
        if rf is None:
            continue
        ea = rf.get(f"{W}eastAsia")
        if not ea or ea in allowed_ea:
            continue
        t = "".join(x.text or "" for x in run.iter(f"{W}t"))
        if t.strip():
            bad_fonts.setdefault(ea, t.strip()[:12])
    for fnt, snippet in bad_fonts.items():
        warnings.append(
            f"Non-standard Chinese font '{fnt}' in body (expect 宋体/楷体/黑体): {snippet}"
        )

    # 9) 图注缺失（TL-9）：逐图号校验正文引用的“图n”是否均有对应图注（独立段或表格单元格内）
    caption_nums = set()
    for p in root.iter(f"{W}p"):
        txt = "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        m = _re.fullmatch(r"图\s*(\d+)", txt)
        if m:
            caption_nums.add(int(m.group(1)))
    if nums:
        missing_caps = sorted(set(nums) - caption_nums)
        if missing_caps:
            issues.append(
                "Figure caption missing for referenced figures: "
                + ", ".join(f"图{n}" for n in missing_caps)
            )

    # 10) docGrid 吸附（TL-11）
    grid = sec.find(f"{W}docGrid") if sec is not None else None
    if grid is not None:
        gtype = grid.get(f"{W}type")
        if gtype == "none":
            warnings.append(
                "docGrid type='none' is not a valid ST_DocGrid value; use 'default'"
            )
        elif gtype == "lines":
            for p in root.iter(f"{W}p"):
                sp = p.find(f"{W}pPr/{W}spacing")
                if sp is not None and sp.get(f"{W}line") == "320" \
                        and sp.get(f"{W}lineRule") in (None, "auto"):
                    warnings.append(
                        "docGrid type='lines' with line=320 auto: Word snaps body text to 31.2pt rows"
                    )
                    break

    # 11) 粘贴残留：字符型缩进（TL-14）
    char_ind_hits = []
    for p in root.iter(f"{W}p"):
        ind = p.find(f"{W}pPr/{W}ind")
        if ind is not None and any(ind.get(f"{W}{k}") for k in
                                   ("leftChars", "hangingChars", "firstLineChars")):
            char_ind_hits.append("".join(t.text or "" for t in p.iter(f"{W}t"))[:14])
    if char_ind_hits:
        warnings.append(
            "Character-based indent (paste/template residue, use twips): "
            f"{len(char_ind_hits)} 处，首处「{char_ind_hits[0]}」")

    # 12) 追问归属铁律：追问仅限“二、新知探究”，三/四板块严禁放追问
    body_el = root.find(f"{W}body")
    body_ps = body_el.findall(f"{W}p") if body_el is not None else []
    cur_sec = 0
    for p in body_ps:
        txt = "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        if "一、情境引入" in txt:
            cur_sec = 1
        elif "二、新知探究" in txt:
            cur_sec = 2
        elif "三、新知应用" in txt:
            cur_sec = 3
        elif "四、分层训练" in txt:
            cur_sec = 4
        if cur_sec in (3, 4) and _re.match(r"^追问\s*\d*", txt):
            issues.append(
                f"追问不允许放在第{cur_sec}板块（仅限二、新知探究）：{txt[:24]}"
            )

    # 13) 学习目标精简红线：单条建议 ≤ 42 字（约 1 行）
    top_ps = ["".join(t.text or "" for t in p.iter(f"{W}t")).strip()
              for p in body_ps[:8]]
    for idx_p, txt in enumerate(top_ps):
        if txt.startswith("学习目标："):
            body_obj = txt[len("学习目标："):].strip()
            if len(body_obj) > 42:
                warnings.append(
                    f"学习目标第1条偏长（{len(body_obj)}字 > 42字，建议精简至1行）：{body_obj[:24]}…"
                )
            if idx_p + 1 < len(top_ps) and _re.match(r"^2\.", top_ps[idx_p + 1]):
                obj2_txt = top_ps[idx_p + 1]
                if len(obj2_txt) > 42:
                    warnings.append(
                        f"学习目标第2条偏长（{len(obj2_txt)}字 > 42字，建议精简至1行）：{obj2_txt[:24]}…"
                    )
            break

    # 14) 题号半角空格检查（TL-13）：如 '1.快速' 应为 '1. 快速'（排除 '3.3.2' 章节号）
    missing_sp_nums = []
    for p in body_ps:
        txt = "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        m = _re.match(r"^(\d+\.)([^\s\d\.])", txt)
        if m:
            missing_sp_nums.append(txt[:10])
    if missing_sp_nums:
        warnings.append(
            "Question number missing half-width space after dot (TL-13, use '1. '): "
            + ", ".join(missing_sp_nums[:4])
        )

    # 15) 中西文零空格检查：严禁中文与字母、数字、运算符/几何符号间加空格
    cn_en_space_hits = []
    for p in root.iter(f"{W}p"):
        txt = "".join(t.text or "" for t in p.iter(f"{W}t")).strip()
        if not txt:
            continue
        cleaned = _re.sub(r"^\d+(?:\.\d+)*\s+", "", txt)
        cleaned = _re.sub(r"^[（(]\d+[）)]\s+", "", cleaned)
        cleaned = _re.sub(r"(?:^|\s)[A-D]\.\s+", " ", cleaned)
        cleaned = _re.sub(r"_\s+|\s+_", "_", cleaned)
        for m in _re.finditer(
            r"[\u4e00-\u9fff] [A-Za-z0-9⊙∠△⊥∥]|[A-Za-z0-9°] [\u4e00-\u9fff]",
            cleaned,
        ):
            snippet = cleaned[max(0, m.start() - 4):min(len(cleaned), m.end() + 4)]
            cn_en_space_hits.append(snippet)
    if cn_en_space_hits:
        warnings.append(
            f"Chinese-ASCII/symbol space found ({len(cn_en_space_hits)} 处，须零空格): "
            + " | ".join(dict.fromkeys(cn_en_space_hits[:4]))
        )

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "printable_cm": round(printable_cm, 3),
        "max_distortion_pct": round(max_err, 4),
    }
