#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数学试卷极速转 Word 排版与 OMML 公式引擎 (docx_exam_builder.py)
严格遵循《数学试题转 Word（.docx）排版与配图规范》：
1. 自动清除中英文、数字、运算符与单位之间的多余空格；
2. 自动分词：中文 -> 宋体正体；几何顶点/代数变量 -> Times New Roman 斜体；
   数字/单位/运算符/几何符号(∠, △, °, ∥, ∽, ⊥, Rt, sin, cos, tan) -> Times New Roman 正体；
3. 支持内联标记：【dot:不正确】(着重号)、【uline:文字】或 __blank__ (填空下划线)、【bold:文字】、【up:A】(强制正体字母)；
4. 内置 LaTeX ($...$) -> Word 原生 OMML (<m:oMath>) 递归转换器（支持分式、根号、上下标、括号、上划线、方程组）。
"""

import json
import os
import re
import sys
import docx
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

# 保持正体的特定英文缩写、函数名与罗马数字（含竞赛题目常见人名/地名）
UPRIGHT_WORDS = {
    "Rt", "sin", "cos", "tan", "cot", "sec", "csc",
    "log", "ln", "lg", "max", "min", "mod", "gcd", "lcm",
    "I", "II", "III", "IV", "V", "VI", "cm", "mm", "km", "kg", "mg", "mL", "kΩ", "mA", "Ω", "mile", "gal",
    "AM", "PM", "AMC", "AIME", "MAA",
    "Portia", "Lara", "Chantal", "Jean", "Tom", "Hiram", "Frieda", "Blackwell",
    "Jonie", "Ravon", "Oscar", "Aditi", "Tyrone", "Kim", "Ang", "Ben", "Jasmin",
    "Menkara", "Lopez", "Elmer", "Emily", "Una", "Chris", "Silva", "Camila",
    "Euclid", "Amelia", "Alicia", "Beth", "Janet", "Barb", "Breadus", "Maureen",
    "Abdul", "Chiang", "Bharat", "Sonya", "Carl", "Amy", "Bomani", "Charlie",
    "Daria", "Zelda", "Hugo", "Andrew", "Betsy", "Mathville", "Ash", "Agnes",
    "Carlos", "MacDonald", "McGregor", "Frances", "Emmy", "Max", "Horace",
    "Vera", "Melanie", "Dazzler", "Abby", "Cyrus", "Elroy", "Bruna", "Jerry",
    "Maddy", "Suzanne", "Mike", "Daniel", "Ted", "Jones", "Jackson",
}

# 跟在数字后面时必须保持正体的计量单位
UNITS_AFTER_NUM = {"cm", "mm", "km", "dm", "kg", "mg", "m", "s", "h", "g", "L", "mL", "kΩ", "mA", "Ω", "V", "A"}

# 保持正体的希腊字母或数学常数（如 π），其余希腊字母如 α, β, θ 默认斜体
ITALIC_GREEK = set("αβγδεζηθικλμνξοπρστυφχψωΔ")


def clean_math_spaces(text: str) -> str:
    """
    自动清除违规空格（保留括号内留空如（    ）及选项前缀 'A. '）：
    - 中文与字母/数字/符号/$ 之间的空格
    - 数字与单位（m, cm, s, °）之间的空格
    - 运算符（=, +, -, <, >, ∥, ∽, ⊥）两侧的多余空格
    """
    if not text:
        return ""

    # 保护括号内的留白，如 （    ） 或 (    )
    placeholders = {}
    def _protect(match):
        key = f"__SPACE_GUARD_{len(placeholders)}__"
        placeholders[key] = match.group(0)
        return key

    text = re.sub(r"[（\(]\s+[）\)]", _protect, text)
    # 保护选项开头 "A. " .. "F. " 或 "(A) " .. "(F) "
    text = re.sub(r"(?:^|(?<=\t)|(?<=\n))([A-F]\.\s|\([A-F]\)\s?)", _protect, text)

    # 保护 $...$ 数学公式内部不被空格清理破坏，但先清除中文与 $ 之间的空格
    cjk_pat = r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]"
    text = re.sub(f"({cjk_pat})[ \\u00a0]+(\\$)", r"\1\2", text)
    text = re.sub(f"(\\$)[ \\u00a0]+({cjk_pat})", r"\1\2", text)
    text = re.sub(r"\$[^\$]+\$", _protect, text)

    # 1. 移除中文字符（含中文标点）与英文/数字/符号之间的空格
    non_cjk_pat = r"[A-Za-z0-9_∠△°∥∽⊥⊙≌▱=+\-<>≤≥≠±×÷:∶]"
    text = re.sub(f"({cjk_pat})[ \\u00a0]+({non_cjk_pat})", r"\1\2", text)
    text = re.sub(f"({non_cjk_pat})[ \\u00a0]+({cjk_pat})", r"\1\2", text)

    # 2. 移除数字与单位/字母之间的空格，例如 "4 m" -> "4m", "4.5 cm" -> "4.5cm"
    text = re.sub(r"(\d+(?:\.\d+)?)[ \u00a0]+(cm|mm|km|dm|kg|mg|mL|m|s|h|g|L|°)(?![A-Za-z])", r"\1\2", text)

    # 3. 移除常见二元符号两侧空格
    text = re.sub(r"[ \u00a0]*([=+\-<>≤≥≠±×÷∥∽⊥≌])[ \u00a0]*", r"\1", text)
    # 几何前缀符号如 △ ABC -> △ABC, ∠ 1 -> ∠1
    text = re.sub(r"([∠△⊙▱])[ \u00a0]+([A-Za-z0-9])", r"\1\2", text)

    # 还原受保护内容（逆序还原以支持嵌套保护）
    for key, val in reversed(list(placeholders.items())):
        text = text.replace(key, val)
    return text


def set_run_font(rPr_elem, italic=False, bold=False, size_pt=None, underline=False, dot_em=False, color_hex=None, vert_align=None):
    """为 w:rPr 设置标准中西文字体（宋体 + Times New Roman）及正斜体、上下标属性"""
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    rFonts.set(qn("w:eastAsia"), "宋体")
    rFonts.set(qn("w:cs"), "Times New Roman")
    rPr_elem.append(rFonts)

    if size_pt is not None:
        val = str(int(round(size_pt * 2)))
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), val)
        szCs = OxmlElement("w:szCs")
        szCs.set(qn("w:val"), val)
        rPr_elem.append(sz)
        rPr_elem.append(szCs)

    if bold:
        rPr_elem.append(OxmlElement("w:b"))
        rPr_elem.append(OxmlElement("w:bCs"))

    if italic:
        rPr_elem.append(OxmlElement("w:i"))
        rPr_elem.append(OxmlElement("w:iCs"))

    if underline:
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        rPr_elem.append(u)

    if dot_em:
        em = OxmlElement("w:em")
        em.set(qn("w:val"), "dot")
        rPr_elem.append(em)

    if color_hex:
        c = OxmlElement("w:color")
        c.set(qn("w:val"), color_hex.lstrip("#"))
        rPr_elem.append(c)

    if vert_align in ("superscript", "subscript"):
        va = OxmlElement("w:vertAlign")
        va.set(qn("w:val"), vert_align)
        rPr_elem.append(va)


def add_styled_run(p_elem, text: str, italic=False, bold=False, size_pt=None, underline=False, dot_em=False, color_hex=None, vert_align=None):
    """向段落或容器添加带完整 w:rPr 的 w:r"""
    if not text:
        return
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    set_run_font(rPr, italic=italic, bold=bold, size_pt=size_pt, underline=underline, dot_em=dot_em, color_hex=color_hex, vert_align=vert_align)
    r.append(rPr)
    t = OxmlElement("w:t")
    if text.startswith(" ") or text.endswith(" ") or "  " in text:
        t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    p_elem.append(r)


# ==============================================================================
# LaTeX -> Word OMML (<m:oMath>) 原生公式转换器 (强制 Times New Roman 字体)
# ==============================================================================

def _create_m_run(text: str, italic=False, bold=False, size_pt=None):
    """
    创建 OMML 内部的 <m:r> 节点。
    关键：<m:rPr> 中仅放置 <m:nor/> (Normal Text)，绝不添加 <m:sty/>！
    这样 Word / WPS 才会 100% 放弃 Cambria Math 数学字体替换，
    完全遵从 <w:rPr> 中的 Times New Roman 与 <w:i/> 斜体设置！
    """
    mr = OxmlElement("m:r")
    mrPr = OxmlElement("m:rPr")
    mrPr.append(OxmlElement("m:nor"))
    mr.append(mrPr)

    wrPr = OxmlElement("w:rPr")
    set_run_font(wrPr, italic=italic, bold=bold, size_pt=size_pt)
    mr.append(wrPr)

    mt = OxmlElement("m:t")
    norm_text = text.replace("-", "\u2212") if text else text
    if norm_text.startswith(" ") or norm_text.endswith(" "):
        mt.set(qn("xml:space"), "preserve")
    mt.text = norm_text
    mr.append(mt)
    return mr


def _extract_brace_group(s: str, pos: int):
    """从 pos 位置提取 {...} 的内容，返回 (content, next_pos)"""
    if pos >= len(s):
        return "", pos
    if s[pos] != "{":
        # 单个字符或反斜杠命令
        if s[pos] == "\\":
            m = re.match(r"\\[A-Za-z]+", s[pos:])
            if m:
                return m.group(0), pos + m.end()
        return s[pos], pos + 1
    depth = 0
    start = pos + 1
    i = pos
    while i < len(s):
        if s[i] == "{" and (i == 0 or s[i - 1] != "\\"):
            depth += 1
        elif s[i] == "}" and (i == 0 or s[i - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return s[start:i], i + 1
        i += 1
    return s[start:], len(s)


LATEX_SYMBOLS = {
    r"\triangle": ("△", False),
    r"\angle": ("∠", False),
    r"\perp": ("⊥", False),
    r"\parallel": ("∥", False),
    r"\sim": ("∽", False),
    r"\cong": ("≌", False),
    r"\odot": ("⊙", False),
    r"\circ": ("°", False),
    r"\times": ("×", False),
    r"\div": ("÷", False),
    r"\pm": ("±", False),
    r"\mp": ("∓", False),
    r"\cdot": ("·", False),
    r"\le": ("≤", False),
    r"\leq": ("≤", False),
    r"\ge": ("≥", False),
    r"\geq": ("≥", False),
    r"\ne": ("≠", False),
    r"\neq": ("≠", False),
    r"\approx": ("≈", False),
    r"\infty": ("∞", False),
    r"\alpha": ("α", True),
    r"\beta": ("β", True),
    r"\gamma": ("γ", True),
    r"\theta": ("θ", True),
    r"\sigma": ("σ", True),
    r"\lambda": ("λ", True),
    r"\mu": ("μ", True),
    r"\pi": ("π", False),
    r"\Delta": ("Δ", False),
    r"\Omega": ("Ω", False),
    r"\omega": ("ω", True),
    r"\sin": ("sin", False),
    r"\cos": ("cos", False),
    r"\tan": ("tan", False),
    r"\cot": ("cot", False),
    r"\Rt": ("Rt", False),
    r"\gcd": ("gcd", False),
    r"\bmod": (" mod ", False),
    r"\prime": ("′", False),
    r"\lfloor": ("⌊", False),
    r"\rfloor": ("⌋", False),
    r"\equiv": ("≡", False),
    r"\cup": ("∪", False),
    r"\cap": ("∩", False),
    r"\in": ("∈", False),
    r"\diamond": ("⋄", False),
    r"\to": ("→", False),
    r"\rightarrow": ("→", False),
    r"\implies": ("⇒", False),
    r"\Rightarrow": ("⇒", False),
    r"\iff": ("⇔", False),
    r"\Leftrightarrow": ("⇔", False),
    r"\mid": ("∣", False),
    r"\phi": ("φ", True),
    r"\min": ("min", False),
    r"\max": ("max", False),
    r"\lcm": ("lcm", False),
    r"\cdots": ("⋯", False),
    r"\ldots": ("…", False),
    r"\dots": ("…", False),
    r"\sum": ("∑", False),
    r"\prod": ("∏", False),
    r"\ell": ("ℓ", True),
    r"\%": ("%", False),
    r"\$": ("$", False),
    r"\{": ("{", False),
    r"\}": ("}", False),
    r"\,": (" ", False),
    r"\;": (" ", False),
    r"\quad": ("  ", False),
}


def _append_math_Runs_from_plain(container, text: str, bold=False, size_pt=None, force_upright=False):
    """将纯文本片段切分为正体/斜体 <m:r> 并加入 container"""
    if not text:
        return
    # 识别 Rt, sin, cos, tan 或单字母/数字
    token_re = re.compile(r"(Rt|sin|cos|tan|cot|cm|mm|km|kg|[A-Za-z]+|\d+(?:\.\d+)?|[α-ωΑ-Ω]|.)")
    for m in token_re.finditer(text):
        tok = m.group(0)
        if tok.isspace():
            continue
        if force_upright:
            is_ital = False
        elif tok in UPRIGHT_WORDS:
            is_ital = False
        elif re.match(r"^[A-Za-z]+$", tok):
            is_ital = True
        elif tok in ITALIC_GREEK and tok != "π" and tok != "Δ":
            is_ital = True
        else:
            is_ital = False
        container.append(_create_m_run(tok, italic=is_ital, bold=bold, size_pt=size_pt))


def _attach_sub_sup(parent_container, base_nodes, sub_str, sup_str, bold=False, size_pt=None):
    """构建上下标节点 (<m:sSub>, <m:sSup>, <m:sSubSup>)"""
    if sub_str is not None and sup_str is not None:
        node = OxmlElement("m:sSubSup")
        e = OxmlElement("m:e")
        for bn in base_nodes:
            e.append(bn)
        sub = OxmlElement("m:sub")
        _parse_latex_into(sub, sub_str, bold=bold, size_pt=size_pt)
        sup = OxmlElement("m:sup")
        _parse_latex_into(sup, sup_str, bold=bold, size_pt=size_pt)
        node.append(e)
        node.append(sub)
        node.append(sup)
        parent_container.append(node)
    elif sub_str is not None:
        node = OxmlElement("m:sSub")
        e = OxmlElement("m:e")
        for bn in base_nodes:
            e.append(bn)
        sub = OxmlElement("m:sub")
        _parse_latex_into(sub, sub_str, bold=bold, size_pt=size_pt)
        node.append(e)
        node.append(sub)
        parent_container.append(node)
    elif sup_str is not None:
        node = OxmlElement("m:sSup")
        e = OxmlElement("m:e")
        for bn in base_nodes:
            e.append(bn)
        sup = OxmlElement("m:sup")
        _parse_latex_into(sup, sup_str, bold=bold, size_pt=size_pt)
        node.append(e)
        node.append(sup)
        parent_container.append(node)
    else:
        for bn in base_nodes:
            parent_container.append(bn)


def _consume_scripts(s: str, pos: int):
    """检查 pos 位置是否紧跟 _ 或 ^ 上下标，返回 (sub_str, sup_str, next_pos)"""
    sub_str = None
    sup_str = None
    while pos < len(s):
        while pos < len(s) and s[pos] == " ":
            pos += 1
        if pos < len(s) and s[pos] == "_":
            sub_str, pos = _extract_brace_group(s, pos + 1)
        elif pos < len(s) and s[pos] == "^":
            sup_str, pos = _extract_brace_group(s, pos + 1)
        elif pos < len(s) and s[pos] == "'":
            # 撇号如 E' 或 x'
            if sup_str is None:
                sup_str = "′"
            else:
                sup_str += "′"
            pos += 1
        else:
            break
    return sub_str, sup_str, pos


def _parse_latex_into(container, latex: str, bold=False, size_pt=None):
    """递归解析 LaTeX 字符串并把生成的 OMML 子节点加入 container"""
    s = latex.strip().replace("-", "\u2212")
    i = 0
    n = len(s)

    while i < n:
        if s[i].isspace():
            i += 1
            continue

        # 1. 处理 \begin{cases} ... \end{cases} 方程组
        if s.startswith(r"\begin{cases}", i):
            end_idx = s.find(r"\end{cases}", i)
            if end_idx == -1:
                end_idx = n
            body = s[i + len(r"\begin{cases}"):end_idx].strip()
            rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]

            d = OxmlElement("m:d")
            dPr = OxmlElement("m:dPr")
            begChr = OxmlElement("m:begChr")
            begChr.set(qn("m:val"), "{")
            endChr = OxmlElement("m:endChr")
            endChr.set(qn("m:val"), "")
            dPr.append(begChr)
            dPr.append(endChr)
            d.append(dPr)

            de = OxmlElement("m:e")
            eqArr = OxmlElement("m:eqArr")
            for row_str in rows:
                # 移除对齐符 &
                row_clean = row_str.replace("&", "")
                row_e = OxmlElement("m:e")
                _parse_latex_into(row_e, row_clean, bold=bold, size_pt=size_pt)
                eqArr.append(row_e)
            de.append(eqArr)
            d.append(de)
            container.append(d)
            i = end_idx + len(r"\end{cases}")
            continue

        # 2. 处理分式 \frac{num}{den} 或 \dfrac{num}{den}
        if s.startswith(r"\frac", i) or s.startswith(r"\dfrac", i):
            cmd_len = 6 if s.startswith(r"\dfrac", i) else 5
            i += cmd_len
            while i < n and s[i].isspace():
                i += 1
            num_str, i = _extract_brace_group(s, i)
            while i < n and s[i].isspace():
                i += 1
            den_str, i = _extract_brace_group(s, i)

            f = OxmlElement("m:f")
            fPr = OxmlElement("m:fPr")
            ftype = OxmlElement("m:type")
            ftype.set(qn("m:val"), "bar")
            fPr.append(ftype)
            f.append(fPr)

            frac_size_pt = 15.0 if (size_pt is None or size_pt <= 11.5) else round(size_pt / 0.73, 1)
            num_e = OxmlElement("m:num")
            _parse_latex_into(num_e, num_str, bold=bold, size_pt=frac_size_pt)
            den_e = OxmlElement("m:den")
            _parse_latex_into(den_e, den_str, bold=bold, size_pt=frac_size_pt)
            f.append(num_e)
            f.append(den_e)

            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [f], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 3. 处理根式 \sqrt[deg]{rad} 或 \sqrt{rad}
        if s.startswith(r"\sqrt", i):
            i += 5
            while i < n and s[i].isspace():
                i += 1
            deg_str = None
            if i < n and s[i] == "[":
                close_b = s.find("]", i)
                if close_b != -1:
                    deg_str = s[i + 1:close_b]
                    i = close_b + 1
            while i < n and s[i].isspace():
                i += 1
            rad_str, i = _extract_brace_group(s, i)

            rad = OxmlElement("m:rad")
            radPr = OxmlElement("m:radPr")
            degHide = OxmlElement("m:degHide")
            degHide.set(qn("m:val"), "0" if deg_str else "1")
            radPr.append(degHide)
            rad.append(radPr)

            deg_e = OxmlElement("m:deg")
            if deg_str:
                _parse_latex_into(deg_e, deg_str, bold=bold, size_pt=size_pt)
            rad_e = OxmlElement("m:e")
            _parse_latex_into(rad_e, rad_str, bold=bold, size_pt=size_pt)
            rad.append(deg_e)
            rad.append(rad_e)

            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [rad], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 4. 处理上划线 \overline{AB} 与下划线 \underline{ab} 及波浪号 \tilde{p}
        if s.startswith(r"\overline", i) or s.startswith(r"\underline", i):
            is_under = s.startswith(r"\underline", i)
            i += 10 if is_under else 9
            while i < n and s[i].isspace():
                i += 1
            inner_str, i = _extract_brace_group(s, i)
            bar = OxmlElement("m:bar")
            barPr = OxmlElement("m:barPr")
            pos_e = OxmlElement("m:pos")
            pos_e.set(qn("m:val"), "bot" if is_under else "top")
            barPr.append(pos_e)
            bar.append(barPr)
            be = OxmlElement("m:e")
            _parse_latex_into(be, inner_str, bold=bold, size_pt=size_pt)
            bar.append(be)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [bar], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        if s.startswith(r"\tilde", i) or s.startswith(r"\widetilde", i):
            i += 10 if s.startswith(r"\widetilde", i) else 6
            while i < n and s[i].isspace():
                i += 1
            inner_str, i = _extract_brace_group(s, i)
            acc = OxmlElement("m:acc")
            accPr = OxmlElement("m:accPr")
            chr_e = OxmlElement("m:chr")
            chr_e.set(qn("m:val"), "˜")
            accPr.append(chr_e)
            acc.append(accPr)
            ae = OxmlElement("m:e")
            _parse_latex_into(ae, inner_str, bold=bold, size_pt=size_pt)
            acc.append(ae)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [acc], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 5. 处理 \text{...} 或 \mathrm{...}
        if s.startswith(r"\text", i) or s.startswith(r"\mathrm", i):
            cmd_len = 7 if s.startswith(r"\mathrm", i) else 5
            i += cmd_len
            while i < n and s[i].isspace():
                i += 1
            txt_str, i = _extract_brace_group(s, i)
            temp_nodes = []
            dummy = OxmlElement("m:e")
            _append_math_Runs_from_plain(dummy, txt_str, bold=bold, size_pt=size_pt, force_upright=True)
            temp_nodes = list(dummy)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, temp_nodes, sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 6. 处理 \left( ... \right) 自适应括号
        if s.startswith(r"\left", i):
            i += 5
            while i < n and s[i].isspace():
                i += 1
            beg_c = s[i] if i < n else "("
            i += 1
            # 寻找匹配的 \right
            depth = 1
            j = i
            while j < n:
                if s.startswith(r"\left", j):
                    depth += 1
                    j += 5
                elif s.startswith(r"\right", j):
                    depth -= 1
                    if depth == 0:
                        break
                    j += 6
                else:
                    j += 1
            inner_str = s[i:j]
            end_c = ")"
            if j < n and s.startswith(r"\right", j):
                j += 6
                while j < n and s[j].isspace():
                    j += 1
                if j < n:
                    end_c = s[j]
                    j += 1
            i = j
            d = OxmlElement("m:d")
            dPr = OxmlElement("m:dPr")
            b_el = OxmlElement("m:begChr")
            b_el.set(qn("m:val"), "" if beg_c == "." else beg_c)
            e_el = OxmlElement("m:endChr")
            e_el.set(qn("m:val"), "" if end_c == "." else end_c)
            dPr.append(b_el)
            dPr.append(e_el)
            d.append(dPr)
            de = OxmlElement("m:e")
            _parse_latex_into(de, inner_str, bold=bold, size_pt=size_pt)
            d.append(de)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [d], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 7. 处理普通花括号分组 {...}
        if s[i] == "{":
            grp_str, i = _extract_brace_group(s, i)
            dummy = OxmlElement("m:e")
            _parse_latex_into(dummy, grp_str, bold=bold, size_pt=size_pt)
            base_nodes = list(dummy)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, base_nodes, sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 8. 处理普通圆括号 (...) 且后接上下标如 (x-1)^2
        if s[i] == "(":
            depth = 0
            j = i
            while j < n:
                if s[j] == "(":
                    depth += 1
                elif s[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < n and s[j] == ")":
                inner_str = s[i + 1:j]
                next_i = j + 1
                sub_s, sup_s, after_script = _consume_scripts(s, next_i)
                if sub_s is not None or sup_s is not None:
                    d = OxmlElement("m:d")
                    de = OxmlElement("m:e")
                    _parse_latex_into(de, inner_str, bold=bold, size_pt=size_pt)
                    d.append(de)
                    _attach_sub_sup(container, [d], sub_s, sup_s, bold=bold, size_pt=size_pt)
                    i = after_script
                    continue

        # 9. 处理其他 LaTeX 符号命令（如 \triangle, \angle, \sin, \pm, \le 等）
        if s[i] == "\\":
            matched_cmd = None
            # 优先最长匹配
            for cmd in sorted(LATEX_SYMBOLS.keys(), key=len, reverse=True):
                if s.startswith(cmd, i):
                    # 确保字母型命令不是更长命令的前缀
                    end_pos = i + len(cmd)
                    if cmd[-1].isalpha() and end_pos < n and s[end_pos].isalpha():
                        continue
                    matched_cmd = cmd
                    break
            if matched_cmd:
                sym_char, sym_ital = LATEX_SYMBOLS[matched_cmd]
                i += len(matched_cmd)
                node = _create_m_run(sym_char, italic=sym_ital, bold=bold, size_pt=size_pt)
                sub_s, sup_s, i = _consume_scripts(s, i)
                _attach_sub_sup(container, [node], sub_s, sup_s, bold=bold, size_pt=size_pt)
                continue
            else:
                # 未知反斜杠命令，跳过反斜杠读取单词
                m = re.match(r"\\([A-Za-z]+)", s[i:])
                if m:
                    word = m.group(1)
                    i += m.end()
                    node = _create_m_run(word, italic=False, bold=bold, size_pt=size_pt)
                    sub_s, sup_s, i = _consume_scripts(s, i)
                    _attach_sub_sup(container, [node], sub_s, sup_s, bold=bold, size_pt=size_pt)
                    continue
                else:
                    i += 1
                    continue

        # 10. 处理单个原子 token（如 Rt, sin, cos, tan, 单个字母变量, 数字, 或普通符号）
        m_func = re.match(r"^(Rt|sin|cos|tan|cot|cm|mm|km|kg)\b", s[i:])
        if m_func:
            tok = m_func.group(1)
            i += len(tok)
            node = _create_m_run(tok, italic=False, bold=bold, size_pt=size_pt)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [node], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        m_num = re.match(r"^\d+(?:\.\d+)?", s[i:])
        if m_num:
            tok = m_num.group(0)
            i += len(tok)
            node = _create_m_run(tok, italic=False, bold=bold, size_pt=size_pt)
            sub_s, sup_s, i = _consume_scripts(s, i)
            _attach_sub_sup(container, [node], sub_s, sup_s, bold=bold, size_pt=size_pt)
            continue

        # 单个字符（字母、希腊字母、汉字或运算符）
        ch = s[i]
        i += 1
        is_ital = (ch.isalpha() and ch.isascii()) or (ch in ITALIC_GREEK and ch not in ("π", "Δ"))
        node = _create_m_run(ch, italic=is_ital, bold=bold, size_pt=size_pt)
        sub_s, sup_s, i = _consume_scripts(s, i)
        _attach_sub_sup(container, [node], sub_s, sup_s, bold=bold, size_pt=size_pt)


def latex_to_omath(latex: str, bold=False, size_pt=None):
    """将 LaTeX 数学公式字符串转换为 <m:oMath> XML 元素"""
    oMath = OxmlElement("m:oMath")
    _parse_latex_into(oMath, latex, bold=bold, size_pt=size_pt)
    return oMath


def _has_2d_math_structure(latex: str) -> bool:
    """判断 LaTeX 公式是否包含必须使用 2D OMML 展示的结构（分式、根号、方程组、上下划线、波浪号、求和连乘、自适应大括号、复合上下标）"""
    return bool(re.search(
        r"\\(?:d?frac|sqrt|overline|underline|tilde|widetilde|sum|prod|left)\b"
        r"|\\begin\s*\{cases\}"
        r"|[_^]\s*\{[^}]*[_^\\]"
        r"|_\s*(?:\{[^}]+\}|[A-Za-z0-9])\s*\^",
        latex
    ))


def _render_linear_latex_as_w_runs(p_elem, latex: str, bold=False, size_pt=None, vert_align=None):
    """
    将不含分式/根号的线性 LaTeX 表达式（如 xy-2=0, x^2=(x-1)^2, \\triangle O_1A_1B_1）
    直接渲染为原生 Word <w:r> 节点（使用 w:vertAlign 实现上下标），
    100% 保证使用纯正的 Times New Roman 斜体/正体，且将连续正体字符（如 (-2,0)）合并为单个 run 防止断行！
    """
    s = latex.strip().replace("-", "\u2212")
    i = 0
    n = len(s)
    upright_buf = []

    def _flush_upright():
        if upright_buf:
            add_styled_run(p_elem, "".join(upright_buf), italic=False, bold=bold, size_pt=size_pt, vert_align=vert_align)
            upright_buf.clear()

    while i < n:
        if s[i].isspace():
            i += 1
            continue

        # 检查 _ 或 ^ 上下标
        if s[i] in ("_", "^"):
            _flush_upright()
            va = "subscript" if s[i] == "_" else "superscript"
            grp, i = _extract_brace_group(s, i + 1)
            _render_linear_latex_as_w_runs(p_elem, grp, bold=bold, size_pt=size_pt, vert_align=va)
            continue

        # 检查花括号分组 {...}
        if s[i] == "{":
            _flush_upright()
            grp, i = _extract_brace_group(s, i)
            _render_linear_latex_as_w_runs(p_elem, grp, bold=bold, size_pt=size_pt, vert_align=vert_align)
            continue

        # 检查 \text{...} 或 \mathrm{...} 正体文本
        if s.startswith(r"\text", i) or s.startswith(r"\mathrm", i):
            cmd_len = 7 if s.startswith(r"\mathrm", i) else 5
            i += cmd_len
            while i < n and s[i].isspace():
                i += 1
            txt_str, i = _extract_brace_group(s, i)
            upright_buf.append(txt_str)
            continue

        # 检查反斜杠符号命令（如 \triangle, \angle, \times, \pm 等）
        if s[i] == "\\":
            matched_cmd = None
            for cmd in sorted(LATEX_SYMBOLS.keys(), key=len, reverse=True):
                if s.startswith(cmd, i):
                    end_pos = i + len(cmd)
                    if cmd[-1].isalpha() and end_pos < n and s[end_pos].isalpha():
                        continue
                    matched_cmd = cmd
                    break
            if matched_cmd:
                sym_char, sym_ital = LATEX_SYMBOLS[matched_cmd]
                i += len(matched_cmd)
                if sym_ital:
                    _flush_upright()
                    add_styled_run(p_elem, sym_char, italic=True, bold=bold, size_pt=size_pt, vert_align=vert_align)
                else:
                    upright_buf.append(sym_char)
                continue
            else:
                m = re.match(r"\\([A-Za-z]+)", s[i:])
                if m:
                    word = m.group(1)
                    i += m.end()
                    upright_buf.append(word)
                    continue
                i += 1
                continue

        # 检查正体函数名/缩写
        m_func = re.match(r"^(Rt|sin|cos|tan|cot|cm|mm|km|kg)\b", s[i:])
        if m_func:
            tok = m_func.group(1)
            i += len(tok)
            upright_buf.append(tok)
            continue

        # 检查数字
        m_num = re.match(r"^\d+(?:\.\d+)?", s[i:])
        if m_num:
            tok = m_num.group(0)
            i += len(tok)
            upright_buf.append(tok)
            continue

        # 连续英文字母变量
        m_eng = re.match(r"^[A-Za-z]+", s[i:])
        if m_eng:
            tok = m_eng.group(0)
            i += len(tok)
            if tok in UPRIGHT_WORDS:
                upright_buf.append(tok)
            else:
                _flush_upright()
                add_styled_run(p_elem, tok, italic=True, bold=bold, size_pt=size_pt, vert_align=vert_align)
            continue

        # 其他单字符（运算符、括号、希腊字母）
        ch = s[i]
        i += 1
        if ch == "'":
            ch = "′"
        is_ital = (ch in ITALIC_GREEK and ch not in ("π", "Δ"))
        if is_ital:
            _flush_upright()
            add_styled_run(p_elem, ch, italic=True, bold=bold, size_pt=size_pt, vert_align=vert_align)
        else:
            upright_buf.append(ch)

    _flush_upright()


def append_smart_math(p_elem, latex: str, bold=False, size_pt=None):
    """
    智能混合渲染数学表达式：
    - 若不含 2D 结构（如 $xy-2=0$, $x^2=(x-1)^2$, $\\triangle O_1A_1B_1$），直接转为纯正 Times New Roman 原生 <w:r>；
    - 若含分式/根号/方程组，在顶层将 2D 块单独转为带 <m:nor/> 的 <m:oMath>，
      其余线性部分转为原生 <w:r>，确保分式内外的字母 100% 均为标准 Times New Roman 斜体！
    """
    if not _has_2d_math_structure(latex):
        _render_linear_latex_as_w_runs(p_elem, latex, bold=bold, size_pt=size_pt)
        return

    # 如果包含 \begin{cases}、\left、\overline/\underline/\tilde/\sum/\prod 或复合上下标，整体走带 <m:nor/> 的 <m:oMath>
    if re.search(
        r"\\(?:left|overline|underline|tilde|widetilde|sum|prod)\b"
        r"|\\begin\s*\{cases\}"
        r"|[_^]\s*\{[^}]*[_^\\]"
        r"|_\s*(?:\{[^}]+\}|[A-Za-z0-9])\s*\^",
        latex
    ):
        p_elem.append(latex_to_omath(latex, bold=bold, size_pt=size_pt))
        return

    # 顶层扫描：将 \frac{...}{...} 和 \sqrt[...]{...} 切分出来用 <m:oMath> 渲染，其余线性前缀/后缀用原生 <w:r>
    s = latex.strip().replace("-", "\u2212")
    i = 0
    n = len(s)
    linear_buf = []

    def _flush_linear():
        if linear_buf:
            _render_linear_latex_as_w_runs(p_elem, "".join(linear_buf), bold=bold, size_pt=size_pt)
            linear_buf.clear()

    while i < n:
        if s.startswith(r"\frac", i) or s.startswith(r"\dfrac", i):
            _flush_linear()
            start_i = i
            cmd_len = 6 if s.startswith(r"\dfrac", i) else 5
            i += cmd_len
            while i < n and s[i].isspace():
                i += 1
            _, i = _extract_brace_group(s, i)
            while i < n and s[i].isspace():
                i += 1
            _, i = _extract_brace_group(s, i)
            _, _, i = _consume_scripts(s, i)
            p_elem.append(latex_to_omath(s[start_i:i], bold=bold, size_pt=size_pt))
        elif s.startswith(r"\sqrt", i):
            _flush_linear()
            start_i = i
            i += 5
            while i < n and s[i].isspace():
                i += 1
            if i < n and s[i] == "[":
                close_b = s.find("]", i)
                if close_b != -1:
                    i = close_b + 1
            while i < n and s[i].isspace():
                i += 1
            _, i = _extract_brace_group(s, i)
            _, _, i = _consume_scripts(s, i)
            p_elem.append(latex_to_omath(s[start_i:i], bold=bold, size_pt=size_pt))
        else:
            linear_buf.append(s[i])
            i += 1

    _flush_linear()


# ==============================================================================
# 智能混排文本分词与段落填充器
# ==============================================================================

def _append_plain_AutoTokenized(p_elem, text: str, bold=False, size_pt=None, underline=False, dot_em=False, color_hex=None, after_math=False):
    """
    将一段无特殊标记的混排文本按规范切分为多个 <w:r>：
    - 选项前导如 'A. '、'B. ' -> 正体
    - 数字后紧跟的计量单位（如 4m, 12cm, 1.5s）或公式/右括号后紧跟的单位 -> 正体
    - 特定缩写（Rt, sin, cos, tan, I, II） -> 正体
    - 连续英文字母/几何顶点/变量（AB, CD, E', x, y, α, β） -> 斜体 (<w:i/>)
    - 中文、数字、标点、运算符、几何符号（∠, △, °, ∥, ∽, ⊥） -> 正体
    """
    if not text:
        return

    if after_math:
        m_lead_unit = re.match(r"^(cm|mm|km|dm|kg|mg|mL|m|s|h|g|L)(?![A-Za-z])", text)
        if m_lead_unit:
            u_str = m_lead_unit.group(1)
            add_styled_run(
                p_elem, u_str,
                italic=False, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )
            text = text[len(u_str):]
            if not text:
                return

    # 匹配顺序：
    # 1. 选项标签 (行首或制表符后的 A. / B. / C. / D. )
    # 2. 数字+单位组合 (如 4.5m, 12cm)
    # 3. 英文单词/几何顶点字母 (含撇号如 E' 或 E′)
    # 4. 希腊字母 (α, β, θ)
    # 5. 其他常规正体字符序列
    pattern = re.compile(
        r"(?:^|(?<=\t))([A-F]\.\s?|\([A-F]\)\s?)"
        r"|(\d+(?:\.\d+)?)(cm|mm|km|dm|kg|mg|mL|m|s|h|g|L)(?![A-Za-z])"
        r"|(?<=[\)\）])(cm|mm|km|dm|kg|mg|mL|m|s|h|g|L)(?![A-Za-z])"
        r"|([A-Za-z]+[′']*)"
        r"|([αβγδεζηθικλμνξοπρστυφχψω])"
    )

    last_idx = 0
    for m in pattern.finditer(text):
        start, end = m.span()
        if start > last_idx:
            add_styled_run(
                p_elem, text[last_idx:start],
                italic=False, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )

        opt_label, num_part, unit_part, paren_unit, eng_word, greek_ch = m.groups()
        if opt_label is not None:
            add_styled_run(
                p_elem, opt_label,
                italic=False, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )
        elif num_part is not None and unit_part is not None:
            add_styled_run(
                p_elem, num_part + unit_part,
                italic=False, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )
        elif paren_unit is not None:
            add_styled_run(
                p_elem, paren_unit,
                italic=False, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )
        elif eng_word is not None:
            # 判断是否为 Rt△ABC 这类前缀相连的词
            if eng_word.startswith("Rt") and len(eng_word) > 2:
                add_styled_run(
                    p_elem, "Rt",
                    italic=False, bold=bold, size_pt=size_pt,
                    underline=underline, dot_em=dot_em, color_hex=color_hex
                )
                rest = eng_word[2:]
                add_styled_run(
                    p_elem, rest,
                    italic=(rest not in UPRIGHT_WORDS), bold=bold, size_pt=size_pt,
                    underline=underline, dot_em=dot_em, color_hex=color_hex
                )
            elif eng_word in UPRIGHT_WORDS:
                add_styled_run(
                    p_elem, eng_word,
                    italic=False, bold=bold, size_pt=size_pt,
                    underline=underline, dot_em=dot_em, color_hex=color_hex
                )
            else:
                # 若字母带撇号如 E' 或 E′，将字母设为斜体，撇号紧随其后
                add_styled_run(
                    p_elem, eng_word.replace("'", "′"),
                    italic=True, bold=bold, size_pt=size_pt,
                    underline=underline, dot_em=dot_em, color_hex=color_hex
                )
        elif greek_ch is not None:
            is_ital = (greek_ch != "π")
            add_styled_run(
                p_elem, greek_ch,
                italic=is_ital, bold=bold, size_pt=size_pt,
                underline=underline, dot_em=dot_em, color_hex=color_hex
            )

        last_idx = end

    if last_idx < len(text):
        add_styled_run(
            p_elem, text[last_idx:],
            italic=False, bold=bold, size_pt=size_pt,
            underline=underline, dot_em=dot_em, color_hex=color_hex
        )


def fill_rich_paragraph(p, raw_text: str, bold=False, size_pt=None, auto_clean_spaces=True):
    """
    解析包含内联标记与 $...$ 公式的富文本并写入段落 p：
    支持标记：
    - $...$ : Word 原生 OMML 公式
    - 【dot:不正确】 : 每个字添加着重号 <w:em w:val="dot"/>
    - 【uline:文字】 : 下划线
    - 【bold:文字】 : 加粗
    - 【up:A】 : 强制正体（如课程代号 A、B、C、D、E）
    - __blank__ 或 __blank:12__ 或 连续4个以上下划线 ____ : 标准填空横线（单下划线空格）
    - \t : 插入原生制表符 <w:tab/>
    """
    disable_autospace(p)
    if auto_clean_spaces:
        text = clean_math_spaces(raw_text)
    else:
        text = raw_text

    p_elem = p._p

    # 先按 \t 切分，中间插入 <w:tab/>
    tab_segments = text.split("\t")
    for t_idx, seg in enumerate(tab_segments):
        if t_idx > 0:
            r_tab = OxmlElement("w:r")
            r_tab.append(OxmlElement("w:tab"))
            p_elem.append(r_tab)

        # 识别 $...$, 【dot:...】, 【uline:...】, 【bold:...】, 【up:...】, 【src:...】, __blank(?::\d+)?__, _{4,}
        token_re = re.compile(
            r"(\$[^\$]+\$)"
            r"|【dot:([^】]+)】"
            r"|【uline:([^】]+)】"
            r"|【bold:([^】]+)】"
            r"|【up:([^】]+)】"
            r"|【src:([^】]+)】"
            r"|__blank(?::(\d+))?__"
            r"|(_{4,})"
        )

        pos = 0
        prev_was_math = False
        for m in token_re.finditer(seg):
            s_start, s_end = m.span()
            if s_start > pos:
                _append_plain_AutoTokenized(p_elem, seg[pos:s_start], bold=bold, size_pt=size_pt, after_math=prev_was_math)

            math_blk, dot_txt, uline_txt, bold_txt, up_txt, src_txt, blank_len, raw_underscores = m.groups()
            prev_was_math = (math_blk is not None)
            if math_blk is not None:
                latex_inner = math_blk[1:-1]
                append_smart_math(p_elem, latex_inner, bold=bold, size_pt=size_pt)
            elif dot_txt is not None:
                for ch in dot_txt:
                    _append_plain_AutoTokenized(p_elem, ch, bold=bold, size_pt=size_pt, dot_em=True)
            elif uline_txt is not None:
                _append_plain_AutoTokenized(p_elem, uline_txt, bold=bold, size_pt=size_pt, underline=True)
            elif bold_txt is not None:
                _append_plain_AutoTokenized(p_elem, bold_txt, bold=True, size_pt=size_pt)
            elif up_txt is not None:
                add_styled_run(p_elem, up_txt, italic=False, bold=bold, size_pt=size_pt)
            elif src_txt is not None:
                add_styled_run(p_elem, f"【{src_txt}】", italic=False, bold=True, size_pt=size_pt)
            elif blank_len is not None or m.group(0).startswith("__blank"):
                n_spaces = int(blank_len) if blank_len else 8
                add_styled_run(p_elem, " " * n_spaces, italic=False, bold=bold, size_pt=size_pt, underline=True)
            elif raw_underscores is not None:
                n_spaces = max(8, len(raw_underscores))
                add_styled_run(p_elem, " " * n_spaces, italic=False, bold=bold, size_pt=size_pt, underline=True)

            pos = s_end

        if pos < len(seg):
            _append_plain_AutoTokenized(p_elem, seg[pos:], bold=bold, size_pt=size_pt, after_math=prev_was_math)


def disable_autospace(p):
    """关闭 Word 自动在中西文与数字之间添加隐形空格的行为 (w:autoSpaceDE / w:autoSpaceDN = 0)"""
    if hasattr(p._p, "get_or_add_pPr"):
        pPr = p._p.get_or_add_pPr()
    else:
        pPr = p._p.find(qn("w:pPr"))
        if pPr is None:
            pPr = OxmlElement("w:pPr")
            p._p.insert(0, pPr)
    for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
        old = pPr.find(qn(tag))
        if old is not None:
            pPr.remove(old)
        el = OxmlElement(tag)
        el.set(qn("w:val"), "0")
        pPr.append(el)


def normalize_omml_equations(doc, body_pt: float = 11.5):
    """
    后处理全卷 OMML 公式：
    1. 将 OMML (<m:t>) 内的连字符统一为标准数学减号 U+2212
    2. 按 OOXML 顺序补齐 <w:rPr> 字号，并将分式 (<m:f>) 内部字号放大至 >=15pt (sz=30) 以抵消 0.73x 缩小
    """
    sz_val = str(int(round(body_pt * 2)))
    frac_sz_val = str(int(round(max(15.0, body_pt / 0.73 if body_pt > 11.5 else 15.0) * 2)))
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    m_ns = "http://schemas.openxmlformats.org/officeDocument/2006/math"

    for omath in doc.element.body.findall(f".//{{{m_ns}}}oMath"):
        for mt in omath.findall(f".//{{{m_ns}}}t"):
            if mt.text and "-" in mt.text:
                mt.text = mt.text.replace("-", "\u2212")

        for mr in omath.findall(f".//{{{m_ns}}}r"):
            rPr = mr.find(f"{{{w_ns}}}rPr")
            if rPr is None:
                rPr = OxmlElement("w:rPr")
                mt_el = mr.find(f"{{{m_ns}}}t")
                if mt_el is not None:
                    mt_el.addprevious(rPr)
                else:
                    mr.append(rPr)
            for tag in (f"{{{w_ns}}}sz", f"{{{w_ns}}}szCs"):
                el = rPr.find(tag)
                if el is None:
                    el = OxmlElement("w:sz" if tag.endswith("sz") else "w:szCs")
                    rPr.append(el)
                el.set(qn("w:val"), sz_val)

        for mfrac in omath.findall(f".//{{{m_ns}}}f"):
            for part_tag in (f"{{{m_ns}}}num", f"{{{m_ns}}}den"):
                part = mfrac.find(part_tag)
                if part is not None:
                    for mr in part.findall(f".//{{{m_ns}}}r"):
                        rPr = mr.find(f"{{{w_ns}}}rPr")
                        if rPr is None:
                            rPr = OxmlElement("w:rPr")
                            mt_el = mr.find(f"{{{m_ns}}}t")
                            if mt_el is not None:
                                mt_el.addprevious(rPr)
                            else:
                                mr.append(rPr)
                        for tag in (f"{{{w_ns}}}sz", f"{{{w_ns}}}szCs"):
                            el = rPr.find(tag)
                            if el is None:
                                el = OxmlElement("w:sz" if tag.endswith("sz") else "w:szCs")
                                rPr.append(el)
                            el.set(qn("w:val"), frac_sz_val)


def set_paragraph_spacing(p, before_twips=0, after_twips=120, line_twips=360, align=None, left_indent_twips=None, tab_stops_twips=None):
    """设置段落间距、行距、对齐、左缩进与制表位"""
    disable_autospace(p)
    pPr = p._p.get_or_add_pPr()
    if tab_stops_twips:
        tabs = OxmlElement("w:tabs")
        for pos in tab_stops_twips:
            tb = OxmlElement("w:tab")
            tb.set(qn("w:val"), "left")
            tb.set(qn("w:pos"), str(pos))
            tabs.append(tb)
        pPr.append(tabs)

    if align:
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), align)
        pPr.append(jc)

    spacing = OxmlElement("w:spacing")
    if before_twips:
        spacing.set(qn("w:before"), str(before_twips))
    spacing.set(qn("w:after"), str(after_twips))
    spacing.set(qn("w:line"), str(line_twips))
    spacing.set(qn("w:lineRule"), "auto")
    pPr.append(spacing)

    if left_indent_twips is not None:
        ind = OxmlElement("w:ind")
        ind.set(qn("w:left"), str(left_indent_twips))
        pPr.append(ind)


# ==============================================================================
# 整卷自动排版构建器 (ExamDocumentBuilder)
# ==============================================================================

class ExamDocumentBuilder:
    """
    从结构化字典/JSON 一键生成符合全部排版规范的数学试卷 Word (.docx)
    """

    def __init__(self, margin_cm=2.54):
        self.doc = docx.Document()
        for sec in self.doc.sections:
            sec.top_margin = Cm(margin_cm)
            sec.bottom_margin = Cm(margin_cm)
            sec.left_margin = Cm(margin_cm)
            sec.right_margin = Cm(margin_cm)
        # 在文档 settings.xml 中声明默认数学字体为 Times New Roman
        try:
            settings_el = self.doc.settings.element
            mathPr = settings_el.find(qn("m:mathPr"))
            if mathPr is None:
                mathPr = parse_xml(
                    f'<m:mathPr {nsdecls("m")}>'
                    '<m:mathFont m:val="Times New Roman"/>'
                    '<m:brkBin m:val="before"/>'
                    '<m:brkBinSub m:val="--"/>'
                    '<m:smallFrac m:val="0"/>'
                    '<m:dispDef/>'
                    '<m:lMargin m:val="0"/>'
                    '<m:rMargin m:val="0"/>'
                    '<m:defJc m:val="centerGroup"/>'
                    '<m:wrapIndent m:val="1440"/>'
                    '<m:intLim m:val="subSup"/>'
                    '<m:naryLim m:val="undOvr"/>'
                    '</m:mathPr>'
                )
                settings_el.append(mathPr)
            else:
                mf = mathPr.find(qn("m:mathFont"))
                if mf is None:
                    mf = OxmlElement("m:mathFont")
                    mathPr.insert(0, mf)
                mf.set(qn("m:val"), "Times New Roman")
        except Exception:
            pass

    def add_exam_header(self, title: str, subtitle: str = None, meta: str = None, notes: list = None):
        """添加试卷顶部标题、副标题、命题人信息与考生说明"""
        if title:
            p0 = self.doc.add_paragraph()
            set_paragraph_spacing(p0, after_twips=60, line_twips=360, align="center")
            fill_rich_paragraph(p0, title, bold=True, size_pt=16, auto_clean_spaces=False)

        if subtitle:
            p1 = self.doc.add_paragraph()
            set_paragraph_spacing(p1, after_twips=80, line_twips=360, align="center")
            fill_rich_paragraph(p1, subtitle, bold=True, size_pt=15, auto_clean_spaces=False)

        if meta:
            p2 = self.doc.add_paragraph()
            set_paragraph_spacing(p2, after_twips=100, line_twips=360, align="center")
            fill_rich_paragraph(p2, meta, bold=True, size_pt=10.5, auto_clean_spaces=False)

        if notes:
            for idx, note_line in enumerate(notes):
                pn = self.doc.add_paragraph()
                set_paragraph_spacing(pn, after_twips=60 if idx < len(notes) - 1 else 120, line_twips=360)
                fill_rich_paragraph(pn, note_line, bold=False)

    def add_part_header(self, text: str):
        """添加如 '第I卷（选择题共24分）' 居中加粗大标题"""
        p = self.doc.add_paragraph()
        set_paragraph_spacing(p, before_twips=60, after_twips=100, line_twips=360, align="center")
        fill_rich_paragraph(p, text, bold=True, size_pt=12)

    def add_section_header(self, text: str):
        """添加如 '一、选择题（8小题，每小题3分，共24分）' 大题标题"""
        p = self.doc.add_paragraph()
        set_paragraph_spacing(p, after_twips=120, line_twips=360)
        fill_rich_paragraph(p, text, bold=True)

    def add_centered_image(self, image_path: str, width_cm: float = 6.5, caption: str = None):
        """添加居中高清配图（可选带图注）"""
        if not image_path or not os.path.exists(image_path):
            return
        p = self.doc.add_paragraph()
        set_paragraph_spacing(p, after_twips=60 if caption else 120, line_twips=240, align="center")
        r = p.add_run()
        r.add_picture(image_path, width=Cm(width_cm))
        if caption:
            pc = self.doc.add_paragraph()
            set_paragraph_spacing(pc, after_twips=120, line_twips=300, align="center")
            fill_rich_paragraph(pc, caption, size_pt=9.5)

    def add_image_grid(self, image_items: list):
        """
        多图并排展示（无表格纯段落内联布局，方便教师在 Word 中直接拖拽调整大小与间距！）
        image_items: [{"path": "...", "width_cm": 4.2, "caption": "图(a)"}, ...]
        """
        valid = [it for it in image_items if it.get("path") and os.path.exists(it["path"])]
        if not valid:
            return
        p = self.doc.add_paragraph()
        set_paragraph_spacing(p, after_twips=100, line_twips=240, align="center")
        for c_idx, it in enumerate(valid):
            if c_idx > 0:
                add_styled_run(p._p, "      ", italic=False)
            r = p.add_run()
            r.add_picture(it["path"], width=Cm(it.get("width_cm", 4.5)))

    def add_choices(self, choices: list, cols: int = None):
        """
        添加选择题 A/B/C/D 选项（全程采用标准段落 + Tab 制表位布局，严禁使用表格框死图片或文字）：
        - 支持纯文字/公式选项：自动根据长度选择 4列一行(cols=4)、2列两行(cols=2) 或 1列四行(cols=1)
        - 支持图片选项：若元素为 dict {"label": "A. ", "image": "path", "width_cm": 2.2}，
          同样放入单个带制表位的普通段落中（A. [图] \t B. [图] \t C. [图] \t D. [图]），无任何表格框线！
        """
        if not choices:
            return
        labels = ["A. ", "B. ", "C. ", "D. "]

        # 检查是否为图片选项（采用单段落 + Tab 制表位内联图片，零表格！）
        if isinstance(choices[0], dict) and "image" in choices[0]:
            p = self.doc.add_paragraph()
            set_paragraph_spacing(
                p, after_twips=120, line_twips=240,
                left_indent_twips=420, tab_stops_twips=[2250, 4500, 6750]
            )
            for idx, ch_item in enumerate(choices):
                if idx > 0:
                    r_tab = OxmlElement("w:r")
                    r_tab.append(OxmlElement("w:tab"))
                    p._p.append(r_tab)
                lbl = ch_item.get("label", labels[idx] if idx < 4 else "")
                add_styled_run(p._p, lbl, italic=False)
                if os.path.exists(ch_item["image"]):
                    r = p.add_run()
                    r.add_picture(ch_item["image"], width=Cm(ch_item.get("width_cm", 2.1)))
            return

        # 标准化选项前缀（支持 A..F）
        labels = ["(A) ", "(B) ", "(C) ", "(D) ", "(E) ", "(F) "]
        norm_choices = []
        for idx, c in enumerate(choices):
            c_str = str(c).strip()
            if re.match(r"^\([A-F]\)\s*", c_str):
                c_str = re.sub(r"^\(([A-F])\)\s*", r"(\1) ", c_str)
            elif re.match(r"^[A-F]\.\s*", c_str):
                c_str = re.sub(r"^([A-F])\.\s*", r"\1. ", c_str)
            elif idx < len(labels):
                c_str = labels[idx] + c_str
            norm_choices.append(c_str)

        # 自动推断列数（支持 4选、5选、6选）
        if cols is None:
            max_len = max(len(re.sub(r"\\frac|\\sqrt|\\overline|\\underline|\{|\}|\$", "", s)) for s in norm_choices)
            n_ch = len(norm_choices)
            if n_ch == 5:
                if max_len <= 10:
                    cols = 5
                elif max_len <= 18:
                    cols = 3
                elif max_len <= 28:
                    cols = 2
                else:
                    cols = 1
            elif n_ch >= 6:
                if max_len <= 18:
                    cols = 3
                elif max_len <= 28:
                    cols = 2
                else:
                    cols = 1
            else:
                if max_len <= 11:
                    cols = 4
                elif max_len <= 24:
                    cols = 2
                else:
                    cols = 1

        if cols == 5:
            p = self.doc.add_paragraph()
            set_paragraph_spacing(p, after_twips=120, line_twips=360, left_indent_twips=360, tab_stops_twips=[1950, 3650, 5350, 7050])
            fill_rich_paragraph(p, "\t".join(norm_choices))
        elif cols == 4:
            p = self.doc.add_paragraph()
            set_paragraph_spacing(p, after_twips=120, line_twips=360, left_indent_twips=420, tab_stops_twips=[2100, 4200, 6300])
            fill_rich_paragraph(p, "\t".join(norm_choices))
        elif cols == 3:
            for r_idx in range(0, len(norm_choices), 3):
                row_items = norm_choices[r_idx:r_idx + 3]
                p = self.doc.add_paragraph()
                set_paragraph_spacing(p, after_twips=120 if r_idx + 3 >= len(norm_choices) else 60, line_twips=360, left_indent_twips=360, tab_stops_twips=[3200, 6100])
                fill_rich_paragraph(p, "\t".join(row_items))
        elif cols == 2:
            for r_idx in range(0, len(norm_choices), 2):
                pair = norm_choices[r_idx:r_idx + 2]
                p = self.doc.add_paragraph()
                set_paragraph_spacing(p, after_twips=120 if r_idx + 2 >= len(norm_choices) else 60, line_twips=360, left_indent_twips=420, tab_stops_twips=[4400])
                fill_rich_paragraph(p, "\t".join(pair))
        else:
            for idx, item in enumerate(norm_choices):
                p = self.doc.add_paragraph()
                set_paragraph_spacing(p, after_twips=120 if idx == len(norm_choices) - 1 else 60, line_twips=360, left_indent_twips=420)
                fill_rich_paragraph(p, item)

    def add_data_table(self, rows_data: list, col_widths_cm: list = None):
        """添加带标准细线边框的数学统计/列表表格"""
        if not rows_data:
            return
        n_rows = len(rows_data)
        n_cols = max(len(r) for r in rows_data)
        tbl = self.doc.add_table(rows=n_rows, cols=n_cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

        tblPr = tbl._tbl.tblPr
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '</w:tblBorders>'
        )
        tblPr.append(borders)

        for r_i, row in enumerate(rows_data):
            for c_i, val in enumerate(row):
                cell = tbl.cell(r_i, c_i)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if col_widths_cm and c_i < len(col_widths_cm):
                    cell.width = Cm(col_widths_cm[c_i])
                val_str = str(val)
                cell_align = "left" if len(val_str) > 25 else "center"
                p = cell.paragraphs[0]
                set_paragraph_spacing(p, before_twips=40, after_twips=40, line_twips=300, align=cell_align)
                fill_rich_paragraph(p, val_str)

    def add_question(self, q: dict):
        """
        渲染单道题目（支持选择题、填空题、解答题）：
        q 结构支持：
        - "stem": 字符串 或 字符串列表（多段题干）
        - "image": 图片路径, "image_width_cm": 默认 6.0, "image_position": "before_choices" (默认) 或 "after_subquestions"
        - "images": [{"path": "...", "width_cm": 4.5, "caption": "图(a)"}, ...]
        - "table": 二维数组表格数据
        - "choices": ["A...", "B...", "C...", "D..."], "choice_cols": 4/2/1
        - "subquestions": ["（1）...", "（2）..."]
        - "post_image": 小问之后的配图路径
        """
        stems = q.get("stem", [])
        if isinstance(stems, str):
            stems = [stems]
        for s_line in stems:
            p = self.doc.add_paragraph()
            set_paragraph_spacing(p, after_twips=120, line_twips=360)
            fill_rich_paragraph(p, s_line)

        if q.get("table"):
            self.add_data_table(q["table"], q.get("table_col_widths_cm"))

        img_pos = q.get("image_position", "before_choices")
        if img_pos == "before_choices":
            if q.get("image"):
                self.add_centered_image(q["image"], width_cm=q.get("image_width_cm", 6.0), caption=q.get("image_caption"))
            if q.get("images"):
                self.add_image_grid(q["images"])

        if q.get("choices"):
            self.add_choices(q["choices"], cols=q.get("choice_cols"))

        if q.get("subquestions"):
            for sq in q["subquestions"]:
                psq = self.doc.add_paragraph()
                set_paragraph_spacing(psq, after_twips=120, line_twips=360)
                fill_rich_paragraph(psq, sq)

        if img_pos == "after_subquestions" or q.get("post_image") or q.get("post_images"):
            if img_pos == "after_subquestions":
                if q.get("image"):
                    self.add_centered_image(q["image"], width_cm=q.get("image_width_cm", 6.5), caption=q.get("image_caption"))
                if q.get("images"):
                    self.add_image_grid(q["images"])
            if q.get("post_image"):
                self.add_centered_image(q["post_image"], width_cm=q.get("post_image_width_cm", 6.5))
            if q.get("post_images"):
                self.add_image_grid(q["post_images"])

    def build_from_dict(self, data: dict):
        """从完整 JSON 字典构建整份试卷（含可选的参考答案与解析）"""
        self.add_exam_header(
            title=data.get("title", ""),
            subtitle=data.get("subtitle", ""),
            meta=data.get("meta", ""),
            notes=data.get("notes", [])
        )

        for sec in data.get("sections", []):
            if sec.get("part_header"):
                self.add_part_header(sec["part_header"])
            if sec.get("section_title"):
                self.add_section_header(sec["section_title"])
            for q in sec.get("questions", []):
                self.add_question(q)

        # 如果包含参考答案与解析部分
        solutions = data.get("solutions")
        if solutions:
            if solutions.get("page_break", True):
                self.doc.add_page_break()
            if solutions.get("title"):
                self.add_exam_header(
                    title=solutions["title"],
                    subtitle=solutions.get("subtitle")
                )
            for sol_sec in solutions.get("sections", []):
                if sol_sec.get("section_title"):
                    self.add_section_header(sol_sec["section_title"])
                for item in sol_sec.get("items", []):
                    if isinstance(item, str):
                        for sub_line in item.split("\n"):
                            if not sub_line.strip():
                                continue
                            p = self.doc.add_paragraph()
                            set_paragraph_spacing(p, after_twips=100, line_twips=360)
                            fill_rich_paragraph(p, sub_line)
                    elif isinstance(item, dict):
                        for line in item.get("lines", []):
                            if isinstance(line, str):
                                p = self.doc.add_paragraph()
                                set_paragraph_spacing(p, after_twips=100, line_twips=360)
                                fill_rich_paragraph(p, line)
                            elif isinstance(line, dict) and line.get("image"):
                                self.add_centered_image(line["image"], width_cm=line.get("width_cm", 7.5), caption=line.get("caption"))
                            elif isinstance(line, dict) and line.get("table"):
                                self.add_data_table(line["table"], line.get("col_widths_cm"))

    def save(self, output_path: str):
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        self.doc.save(output_path)
        return output_path


def main():
    if len(sys.argv) < 3:
        print("Usage: python3 docx_exam_builder.py <exam_data.json> <output.docx>")
        sys.exit(1)
    json_path = sys.argv[1]
    out_path = sys.argv[2]
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    builder = ExamDocumentBuilder(margin_cm=data.get("margin_cm", 2.54))
    builder.build_from_dict(data)
    builder.save(out_path)
    print(f"Successfully generated Word document: {out_path}")


if __name__ == "__main__":
    main()
