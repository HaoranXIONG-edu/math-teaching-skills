#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""学案装配器：一份 JSON spec → 符合 Stage 3.5 全部硬约束的 .docx。

这是 pipeline 的唯一整装入口。此前每做一课时都要把 300 行装配代码重写一遍
（如 3.1.5 的 build_docx_v2.py），每重写一次就重犯一次同样的版式错误。
本文件把这些装配动作固化为块类型，内容只写在 spec 里。

用法：
    python3 build_worksheet.py spec.json                 # 生成 spec.output 指定的文件
    python3 build_worksheet.py spec.json -o 输出.docx    # 覆盖输出路径
    python3 build_worksheet.py spec.json --no-strict     # 门禁不过不退出（调试用）

spec 结构（字段全部可选，除 title / blocks）：
{
  "title": "3.1.5圆周角定理的推论",
  "chapter": "第三章",                  # 页眉章号，默认"第三章"
  "chapter_name": "圆",                 # 页眉章名，默认"圆"
  "template": "路径/模板.docx",         # 默认技能内置 assets/worksheet_template.docx
  "fig_dir": "figs",                    # 相对 spec 所在目录
  "output": "输出.docx",                # 相对 spec 所在目录
  "footer": true,                       # 是否生成"第 X 页 共 X 页"
  "objectives": ["1. ……（重点）", "2. ……（难点）"],
  "assets": {                           # 可选，Stage 0 归档的教材原生生活情境/原型图；登记后须在 blocks 中实际使用
    "pavilion": "../assets/3.4/pavilion_intro.jpg",
    "beehive": {"path": "../assets/3.4/beehive.png", "worksheet": "fig9_beehive.png"}
  },
  "blocks": [ …… 见下方 BLOCK 说明 …… ]
}

BLOCK 类型：
  {"type":"banner","index":1}                        # 一~四大板块矢量横幅（文本来自模板）
  {"type":"p","text":"…","after":60,"indent":0}      # 正文段，支持【bold:】【src:】【up:】等内联标记
  {"type":"opts","items":["A. …","B. …"]}            # 选项行，左缩进 340
  {"type":"img","name":"fig1.png","height_cm":3.2,"caption":"图1","align":"right","asset_key":"pavilion"}
                                                     # 独立图，align 省缺 center，可取 right；asset_key 可选，关联 spec.assets
  {"type":"blank","n":5}                             # 作答留白（固定行高 26 pt）
  {"type":"qfig","lines":["题干…","（1）…"],"name":"fig2.png","height_cm":3.2,"blanks":2}
                                                     # 题干 + 右浮动图，全段落右缩进、高度不足自动补偿
  {"type":"brain","text":"追问1：…","name":"fig.png","height_cm":2.9,"blanks":2}
                                                     # 前置大脑思考图标的追问块（name 可选）
  {"type":"subtitle","text":"圆周角定理的推论2"}      # 归纳小标题（黑体 10.5、段后 40、keepNext）
  {"type":"table","rows":[{"word":"…","fig":"a.png","sym":["∵…","∴…"]}],"fig_h":2.6,"cols":[6.1,5.4,6.96]}
                                                     # 文字 | 图形 | 符号 三栏对照表，逐行 cantSplit
  {"type":"box","lines":["与三角形三边都相切的圆…"]}  # 满版心 0.5 pt 黑框单格归纳卡片（1.5 倍行距、cantSplit）
  {"type":"spacer","cm":1.2}                         # 精确高度空白段
"""
import argparse
import copy
import json
import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import docx_exam_builder as deb          # noqa: E402
import worksheet_builder as wb           # noqa: E402
from math_fonts import find_font         # noqa: E402

from PIL import Image, ImageFont         # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement        # noqa: E402
from docx.oxml.ns import qn              # noqa: E402
from docx.shared import Cm, Pt           # noqa: E402
from docx.text.paragraph import Paragraph  # noqa: E402

VML = "urn:schemas-microsoft-com:vml"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

BLANK_LINE_TWIPS = 520          # 作答空行固定行高 26 pt（TL-11 关网格后必须固定）
BLANK_CM = BLANK_LINE_TWIPS / 567.0
FIG_RIGHT_PAD_CM = 0.4          # 浮动图右侧留白（TL-5）

_SONG_PATH, _SONG_INDEX = find_font("songti")
_SONG = ImageFont.truetype(_SONG_PATH, 1000, index=_SONG_INDEX)
_TIMES = ImageFont.truetype(find_font("serif")[0], 1000)


# ---------------------------------------------------------------- 文本量算
def text_width_cm(s, size_pt=10.5):
    total = 0.0
    for ch in s:
        f = _SONG if ord(ch) > 0x2E80 else _TIMES
        total += f.getlength(ch) / 1000.0
    return total * size_pt / 72.0 * 2.54


def para_h_cm(s, avail_cm, size_pt=10.5, after_tw=60):
    lines = max(1, math.ceil(text_width_cm(s, size_pt) / max(avail_cm, 1.0) - 1e-9))
    return lines * 16.8 / 72.0 * 2.54 + after_tw / 567.0


class WorksheetBuilder:
    def __init__(self, spec, base_dir=".", strict=True):
        self.spec = spec
        self.base_dir = os.path.abspath(base_dir)
        self.strict = strict
        self.chapter = spec.get("chapter", "第三章")
        self.chapter_name = spec.get("chapter_name", "圆")
        self.fig_dir = self._path(spec.get("fig_dir", "figs"))
        tpl = spec.get("template")
        tpl_path = self._path(tpl) if tpl else None
        if tpl_path:
            self.doc, self.tpl, self.printable_cm = wb.init_from_template(tpl_path)
        else:
            self.doc, self.tpl, self.printable_cm = wb.init_from_template()
        self.printable_emu = int(round(self.printable_cm * 360000))
        self._compensations = []

    # ------------------------------------------------------------ 路径
    def _path(self, p):
        if not p:
            return p
        return p if os.path.isabs(p) else os.path.join(self.base_dir, p)

    def _fig(self, name):
        if os.path.isabs(name):
            return name
        cand = os.path.join(self.fig_dir, name)
        if os.path.exists(cand):
            return cand
        alt = self._path(name)
        if os.path.exists(alt):
            return alt
        return cand

    def audit_assets(self):
        """校验 spec.assets 归档的生活情境/原型图是否真实存在且已在学案 blocks 中落地使用。"""
        assets = self.spec.get("assets")
        if not assets:
            return []
        if not isinstance(assets, dict):
            return ["spec.assets 格式错误：应为 dict（例如 {\"key\": \"../assets/.../img.png\"}）"]

        used_paths = set()
        used_basenames = set()
        declared_keys = set()

        def _record_fig(fig_name):
            if not fig_name or not isinstance(fig_name, str):
                return
            used_basenames.add(os.path.basename(fig_name))
            used_paths.add(os.path.normpath(os.path.abspath(self._fig(fig_name))))

        for blk in self.spec.get("blocks", []):
            if not isinstance(blk, dict):
                continue
            for field in ("asset_key", "asset"):
                val = blk.get(field)
                if isinstance(val, str) and val.strip():
                    declared_keys.add(val.strip())
            ak_list = blk.get("asset_keys")
            if isinstance(ak_list, list):
                for val in ak_list:
                    if isinstance(val, str) and val.strip():
                        declared_keys.add(val.strip())
            btype = blk.get("type")
            if btype in ("img", "qfig", "brain"):
                _record_fig(blk.get("name"))
            elif btype == "table":
                for row in blk.get("rows", []):
                    if isinstance(row, dict):
                        _record_fig(row.get("fig"))

        issues = []
        for key, entry in assets.items():
            if isinstance(entry, str):
                raw_path = entry
                ws_fig = None
            elif isinstance(entry, dict):
                raw_path = entry.get("path") or entry.get("src") or entry.get("file") or ""
                ws_fig = entry.get("worksheet") or entry.get("print_fig")
            else:
                issues.append(f"资产 '{key}' 配置无效：应为路径字符串或包含 path 的对象")
                continue

            if not raw_path:
                issues.append(f"资产 '{key}' 缺少文件路径")
                continue

            resolved = os.path.normpath(os.path.abspath(self._path(raw_path)))
            if not os.path.isfile(resolved):
                issues.append(f"资产 '{key}' 文件不存在: {resolved}")
                continue

            base_name = os.path.basename(resolved)
            used = (
                resolved in used_paths
                or base_name in used_basenames
                or key in declared_keys
            )
            if not used and isinstance(ws_fig, str) and ws_fig.strip():
                ws_resolved = os.path.normpath(os.path.abspath(self._fig(ws_fig.strip())))
                used = (
                    ws_resolved in used_paths
                    or os.path.basename(ws_fig.strip()) in used_basenames
                )

            if not used:
                issues.append(
                    f"资产 '{key}' ({raw_path}) 仅在 spec.assets 中归档，未在学案 blocks 中实际使用"
                    f"（请直接插入该图，或在对应配图块标注 \"asset_key\": \"{key}\" 关联打印友好版配图）"
                )
        return issues

    def _fig_ratio(self, name):
        with Image.open(self._fig(name)) as im:
            w, h = im.size
        return w / h

    def _fig_w(self, name, height_cm):
        return height_cm * self._fig_ratio(name)

    # ------------------------------------------------------------ 页面级
    def apply_page_setup(self):
        """TL-11 关行网格（default 才是合法值）→ 移除编辑/格式保护 → TL-2 页眉章名 → TL-3 页脚。"""
        settings_el = self.doc.settings.element
        for tag in ("w:documentProtection", "w:writeProtection"):
            for node in list(settings_el.findall(qn(tag))):
                settings_el.remove(node)

        sectPr = self.doc.sections[0]._sectPr
        grid = sectPr.find(qn("w:docGrid"))
        if grid is not None:
            grid.set(qn("w:type"), "default")

        hdr = self.doc.sections[0].header
        patched = False
        for p in hdr.paragraphs:
            full_txt = "".join(t.text or "" for t in p._p.iter() if t.tag == qn("w:t"))
            if "第二章" in full_txt or "反比例函数" in full_txt:
                p_el = p._p
                pPr = p_el.find(qn("w:pPr"))
                keep_runs = []
                text_rPr = None
                for child in list(p_el):
                    if child.tag == qn("w:r"):
                        has_draw = child.find(qn("w:drawing")) is not None or child.find(qn("w:pict")) is not None
                        if has_draw:
                            keep_runs.append(child)
                        elif text_rPr is None:
                            rPr = child.find(qn("w:rPr"))
                            if rPr is not None:
                                text_rPr = copy.deepcopy(rPr)
                for child in list(p_el):
                    p_el.remove(child)
                if pPr is not None:
                    p_el.append(pPr)
                for kr in keep_runs:
                    p_el.append(kr)
                lead = min(40, max(32, 36 + (9 - len(self.chapter_name))))
                new_r = OxmlElement("w:r")
                if text_rPr is not None:
                    new_r.append(text_rPr)
                new_t = OxmlElement("w:t")
                new_t.set(qn("xml:space"), "preserve")
                new_t.text = f"{' ' * lead}北师大版九年级下册      {self.chapter} {self.chapter_name}           主备人：熊浩然"
                new_r.append(new_t)
                p_el.append(new_r)
                patched = True
        if not patched:
            print("[警告] 页眉未检测到章名占位（第二章 / 反比例函数），请人工确认模板页眉")
        # 页眉不塞课题：模板若已带课题，这里不做追加（TL-2）

        if self.spec.get("footer", True):
            self._build_footer()
            self._touch_update_fields()

    def _fld(self, paragraph, instr, cached="1", size_pt=9):
        def wrap(child):
            r = OxmlElement("w:r")
            rPr = OxmlElement("w:rPr")
            fonts = OxmlElement("w:rFonts")
            fonts.set(qn("w:ascii"), "Times New Roman")
            fonts.set(qn("w:hAnsi"), "Times New Roman")
            fonts.set(qn("w:eastAsia"), "宋体")
            rPr.append(fonts)
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), str(int(size_pt * 2)))
            rPr.append(sz)
            r.append(rPr)
            r.append(child)
            return r

        begin = OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"), "begin")
        instr_el = OxmlElement("w:instrText")
        instr_el.set(qn("xml:space"), "preserve"); instr_el.text = f" {instr} "
        sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate")
        t = OxmlElement("w:t"); t.text = cached
        end = OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"), "end")
        target = paragraph._p
        for child in (begin, instr_el, sep, t, end):
            target.append(wrap(child))

    def _build_footer(self):
        section = self.doc.sections[0]
        section.footer.is_linked_to_previous = False
        p = section.footer.paragraphs[0]
        for r in list(p.runs):
            r._r.getparent().remove(r._r)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)

        r = p.add_run("第 ")
        r.font.name = "Times New Roman"; r.font.size = Pt(9)
        r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
        self._fld(p, "PAGE")
        r2 = p.add_run(" 页  共 ")
        r2.font.name = "Times New Roman"; r2.font.size = Pt(9)
        r2._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
        self._fld(p, "NUMPAGES", cached="1")
        r3 = p.add_run(" 页")
        r3.font.name = "Times New Roman"; r3.font.size = Pt(9)
        r3._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")

    def _touch_update_fields(self):
        settings = self.doc.settings.element
        if settings.find(qn("w:updateFields")) is None:
            uf = OxmlElement("w:updateFields")
            uf.set(qn("w:val"), "true")
            compat = settings.find(qn("w:compat"))
            if compat is not None:
                compat.addprevious(uf)
            else:
                settings.append(uf)

    # ------------------------------------------------------------ 基础段落
    def keep_next(self, paragraph):
        # 自由排版模式：默认不写入 <w:keepNext/>，避免手动分页或拖动时整段连环跳页
        return

    def p(self, text, after=60, indent=None):
        return wb.add_para(self.doc, text, size_pt=10.5, after_twips=after, left_indent_twips=indent)

    def opts(self, items, after=40, indent=340):
        import re as _re
        avail_cm = self.printable_cm - (indent / 567.0)
        def _vis_w(s):
            vis = _re.sub(r"\\[a-zA-Z]+", "X", s.replace("$", ""))
            return text_width_cm(vis, 10.5)
        max_w = max((_vis_w(it) for it in items), default=0.0)
        if len(items) == 4 and max_w <= (avail_cm / 4.0) - 0.5:
            cols = 4
        elif len(items) == 4 and max_w <= (avail_cm / 2.0) - 0.5:
            cols = 2
        else:
            cols = 1

        if cols == 1:
            for it in items:
                wb.add_para(self.doc, it, size_pt=10.5, after_twips=after, left_indent_twips=indent)
            return

        step_tw = int(round((avail_cm / cols) * 567))
        for start in range(0, len(items), cols):
            row_items = items[start:start + cols]
            p = self.doc.add_paragraph()
            deb.set_paragraph_spacing(p, before_twips=0, after_twips=after, line_twips=320, left_indent_twips=indent)
            pPr = p._p.get_or_add_pPr()
            tabs = OxmlElement("w:tabs")
            for k in range(1, cols):
                tab = OxmlElement("w:tab")
                tab.set(qn("w:val"), "left")
                tab.set(qn("w:pos"), str(indent + k * step_tw))
                tabs.append(tab)
            pPr.append(tabs)
            deb.fill_rich_paragraph(p, "\t".join(row_items), size_pt=10.5)

    def blank(self, n=3, keep=False):
        """作答留白。keep=True 时除最后一段外逐段 keepNext，使"题干+图+留白"整组不拆页。"""
        for i in range(n):
            p = self.doc.add_paragraph()
            pPr = p._p.get_or_add_pPr()
            sp = OxmlElement("w:spacing")
            sp.set(qn("w:before"), "0")
            sp.set(qn("w:after"), "0")
            sp.set(qn("w:line"), "360")
            sp.set(qn("w:lineRule"), "auto")
            pPr.append(sp)
            if keep and i < n - 1:
                self.keep_next(p)

    def spacer_cm(self, height_cm):
        p = self.doc.add_paragraph()
        pPr = p._p.get_or_add_pPr()
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:before"), "0")
        sp.set(qn("w:after"), "0")
        sp.set(qn("w:line"), str(int(round(height_cm * 567))))
        sp.set(qn("w:lineRule"), "exact")
        pPr.append(sp)

    # ------------------------------------------------------------ 横幅
    def fix_banner_width(self, p_elem):
        """TL-1：横幅虚线宽度改写为版心宽，横向偏移归零。"""
        touched = 0
        for ext in p_elem.iter(qn("wp:extent")):
            if int(ext.get("cy") or 0) < 10000:
                ext.set("cx", str(self.printable_emu)); touched += 1
        for ext in p_elem.iter(f"{{{A_NS}}}ext"):
            if int(ext.get("cy") or 0) < 10000:
                ext.set("cx", str(self.printable_emu))
        for posH in p_elem.iter(qn("wp:positionH")):
            off = posH.find(qn("wp:posOffset"))
            if off is not None:
                off.text = "0"
        for line in p_elem.iter(f"{{{VML}}}line"):
            style = line.get("style") or ""
            pt = (self.printable_cm / 2.54) * 72
            import re as _re
            style = _re.sub(r"width:[\d.]+pt", f"width:{pt:.1f}pt", style)
            style = style.replace("margin-left:0.1pt", "margin-left:0pt")
            line.set("style", style)
        if not touched:
            raise SystemExit("横幅段落中未找到线段 extent：模板结构可能已变")

    def banner(self, index, text=None):
        key = f"banner{index}"
        if key not in self.tpl:
            raise SystemExit(f"模板中不存在板块横幅 {key}")
        p_elem = wb.clone_para_into_body(self.doc, self.tpl[key])
        if text is not None:
            text_runs = []
            for r in p_elem.findall(qn("w:r")):
                if (r.find(qn("w:drawing")) is not None
                        or r.find(qn("w:pict")) is not None
                        or r.find("{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent") is not None):
                    continue
                t_els = r.findall(qn("w:t"))
                if t_els:
                    text_runs.extend(t_els)
            if text_runs:
                text_runs[0].text = text
                for t_el in text_runs[1:]:
                    t_el.text = ""
        self.fix_banner_width(p_elem)
        pPr = p_elem.find(qn("w:pPr"))
        sp = pPr.find(qn("w:spacing"))
        if sp is None:
            sp = OxmlElement("w:spacing"); pPr.append(sp)
        # 虚线锚定在段顶下方 0.771 cm，行距须撑到约 1.0 cm
        sp.set(qn("w:line"), "480")
        sp.set(qn("w:lineRule"), "auto")
        self.keep_next(Paragraph(p_elem, self.doc._body))

    # ------------------------------------------------------------ 图
    def img(self, name, height_cm, caption=None, after=60, align="center", keep=False):
        """独立成行的插图。align 取 center / right：right 用于图像贴右边界、左侧留白的版式。"""
        p = self.doc.add_paragraph()
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=0 if caption else after,
                                  line_twips=280, align=align)
        wb.add_picture_exact(p, self._fig(name), self._fig_w(name, height_cm))
        if caption:
            self.keep_next(p)   # 图与图注不分页
            cap = self.doc.add_paragraph()
            deb.set_paragraph_spacing(cap, before_twips=0, after_twips=after,
                                      line_twips=240, align=align)
            deb.fill_rich_paragraph(cap, caption, size_pt=9)
        if keep:
            self.keep_next(p if caption is None else self.doc.paragraphs[-1])
        return p

    def qfig(self, lines, name, height_cm, blanks=3, placement="auto"):
        """题干 + 智能三模式配图（beside 短题干并排 / below_right 长题干右下留白区 / below_center 超宽图居中）。"""
        width_cm = self._fig_w(name, height_cm)
        avail_cm = self.printable_cm - (width_cm + FIG_RIGHT_PAD_CM)

        mode = placement
        if mode == "auto":
            if width_cm > 5.8:
                mode = "below_center"
            elif width_cm <= 4.0 and len(lines) >= 2 and all(para_h_cm(ln, avail_cm) <= 1.25 for ln in lines):
                mode = "beside"
            else:
                mode = "below_right"

        if mode == "below_center":
            for idx, line in enumerate(lines):
                p = self.doc.add_paragraph()
                deb.set_paragraph_spacing(p, before_twips=0, after_twips=60, line_twips=320)
                self.keep_next(p)
                deb.fill_rich_paragraph(p, line, size_pt=10.5)
            self.img(name, height_cm, align="center", after=60, keep=False)
            if blanks > 0:
                self.blank(blanks, keep=False)
            return

        if mode == "beside":
            text_h = 0.0
            for idx, line in enumerate(lines):
                p = self.doc.add_paragraph()
                deb.set_paragraph_spacing(p, before_twips=0, after_twips=60, line_twips=320)
                if idx == 0:
                    wb.add_right_floating_picture(p, self._fig(name), width_cm, printable_cm=self.printable_cm, v_offset_cm=0.15)
                if idx < len(lines) - 1:
                    self.keep_next(p)
                deb.fill_rich_paragraph(p, line, size_pt=10.5)
                text_h += para_h_cm(line, avail_cm)
            min_blanks = math.ceil(max(0.0, height_cm + 0.2 - text_h) / BLANK_CM)
            actual_blanks = max(blanks, min_blanks)
            if actual_blanks > 0:
                self.blank(actual_blanks, keep=False)
            return

        # below_right: 全宽排完题干，图右置于下方作答留白区
        for idx, line in enumerate(lines):
            p = self.doc.add_paragraph()
            deb.set_paragraph_spacing(p, before_twips=0, after_twips=60, line_twips=320)
            self.keep_next(p)
            deb.fill_rich_paragraph(p, line, size_pt=10.5)
        min_blanks = math.ceil((height_cm + 0.25) / BLANK_CM)
        actual_blanks = max(1, blanks, min_blanks)
        self.blank(actual_blanks, keep=False)
        first_blank = self.doc.paragraphs[-actual_blanks]
        wb.add_right_floating_picture(first_blank, self._fig(name), width_cm, printable_cm=self.printable_cm, v_offset_cm=0.05)

    def brain(self, text, name=None, height_cm=2.9, blanks=2):
        """前置大脑思考图标的追问块（若有配图，先全宽排完追问文字，再右置于下方留白区）。"""
        icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "brain_icon.png")
        p = self.doc.add_paragraph()
        deb.set_paragraph_spacing(p, before_twips=0, after_twips=60, line_twips=320)
        if os.path.exists(icon_path):
            r = p.add_run()
            r.add_picture(icon_path, width=Cm(0.55), height=Cm(0.55))
            p.add_run(" ")
        deb.fill_rich_paragraph(p, text, size_pt=10.5)
        if name:
            self.keep_next(p)
            width_cm = self._fig_w(name, height_cm)
            min_blanks = math.ceil((height_cm + 0.25) / BLANK_CM)
            actual_blanks = max(1, blanks, min_blanks)
            self.blank(actual_blanks, keep=False)
            first_blank = self.doc.paragraphs[-actual_blanks]
            wb.add_right_floating_picture(first_blank, self._fig(name), width_cm, printable_cm=self.printable_cm, v_offset_cm=0.05)
        elif blanks > 0:
            self.blank(blanks, keep=False)
        return p

    # ------------------------------------------------------------ 三栏表
    def _row_cant_split(self, tr):
        # 自由排版模式：不锁死 <w:cantSplit/>，允许教师在 Word/WPS 中自由调整表格分页
        return

    def conclusion_table(self, rows, fig_h=2.6, cols=None):
        n = len(rows) + 1
        tbl = self.doc.add_table(rows=n, cols=3)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        if cols:
            # TL-12：图形语言列宽取图宽 + 2.0 cm；调用方给 cm，按版心归一
            tot = sum(float(c) for c in cols)
            col_w = [round(float(c) * self.printable_cm / tot, 2) for c in cols]
            col_w[-1] = round(self.printable_cm - sum(col_w[:-1]), 2)
        else:
            w0 = round(self.printable_cm * 0.34, 2)
            w1 = round(self.printable_cm * 0.23, 2)
            w2 = round(self.printable_cm - w0 - w1, 2)
            col_w = [w0, w1, w2]

        grid_el = tbl._tbl.find(qn("w:tblGrid"))
        for gc, wcm in zip(grid_el.findall(qn("w:gridCol")), col_w):
            gc.set(qn("w:w"), str(int(round(wcm * 567))))
        tblPr = tbl._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.insert_element_before(
            layout, "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription", "w:tblPrChange"
        )

        for j, h in enumerate(["文字语言", "图形语言", "符号语言"]):
            cell = tbl.cell(0, j)
            cell.width = Cm(col_w[j])
            wb.set_cell_shading(cell, "D9E6F2")
            wb.set_cell_borders(cell, top=("single", 8, "2B5B84"), bottom=("single", 6, "2B5B84"),
                                left=("single", 4, "8EAADB"), right=("single", 4, "8EAADB"))
            wb.set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
            p = cell.paragraphs[0]
            deb.set_paragraph_spacing(p, before_twips=0, after_twips=0, line_twips=260, align="center")
            deb.fill_rich_paragraph(p, f"【bold:{h}】", size_pt=10.5)

        for i, row in enumerate(rows, start=1):
            cells = [tbl.cell(i, j) for j in range(3)]
            for j, c in enumerate(cells):
                c.width = Cm(col_w[j])
                c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                wb.set_cell_borders(c, top=("single", 6, "2B5B84"), bottom=("single", 8, "2B5B84"),
                                    left=("single", 4, "8EAADB"), right=("single", 4, "8EAADB"))
                wb.set_cell_margins(c, top=90, bottom=90, left=80, right=80)

            p0 = cells[0].paragraphs[0]
            deb.set_paragraph_spacing(p0, before_twips=0, after_twips=0, line_twips=340)
            deb.fill_rich_paragraph(p0, row["word"], size_pt=10)

            p1 = cells[1].paragraphs[0]
            deb.set_paragraph_spacing(p1, before_twips=0, after_twips=0, line_twips=240, align="center")
            wb.add_picture_exact(p1, self._fig(row["fig"]), self._fig_w(row["fig"], fig_h))

            for k, sl in enumerate(row["sym"]):
                p = cells[2].paragraphs[0] if k == 0 else cells[2].add_paragraph()
                deb.set_paragraph_spacing(p, before_twips=0, after_twips=30, line_twips=300)
                deb.fill_rich_paragraph(p, sl, size_pt=10)

        for tr in tbl.rows:
            self._row_cant_split(tr._tr)
        wb.add_para(self.doc, "", after_twips=60)

    def summary_box(self, lines, line_twips=360):
        """纯文字概念/性质归纳：满版心 0.5 pt 黑色细框 1×1 单格卡片（不飘移、无双份 XML）。"""
        if isinstance(lines, str):
            lines = [lines]
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        wcm = round(self.printable_cm, 2)
        grid_el = tbl._tbl.find(qn("w:tblGrid"))
        for gc in grid_el.findall(qn("w:gridCol")):
            gc.set(qn("w:w"), str(int(round(wcm * 567))))
        cell = tbl.cell(0, 0)
        cell.width = Cm(wcm)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        wb.set_cell_borders(cell, top=("single", 4, "000000"), bottom=("single", 4, "000000"),
                            left=("single", 4, "000000"), right=("single", 4, "000000"))
        wb.set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
        for k, text in enumerate(lines):
            p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
            deb.set_paragraph_spacing(p, before_twips=0, after_twips=40 if k < len(lines) - 1 else 0,
                                      line_twips=line_twips)
            deb.fill_rich_paragraph(p, text, size_pt=10.5)
        self._row_cant_split(tbl.rows[0]._tr)
        wb.add_para(self.doc, "", after_twips=60)

    def data_table(self, rows, col_widths=None):
        """数学数据表格：居中、固定列宽、0.5pt黑框、逐行cantSplit、支持OMML公式。"""
        if not rows or not rows[0]:
            return
        nrows = len(rows)
        ncols = len(rows[0])
        tbl = self.doc.add_table(rows=nrows, cols=ncols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        if col_widths and len(col_widths) == ncols:
            col_w = [round(float(w), 2) for w in col_widths]
        else:
            default_w = min(2.2, round(self.printable_cm / ncols, 2))
            col_w = [default_w] * ncols
        tot_w = sum(col_w)
        if tot_w > self.printable_cm:
            scale = self.printable_cm / tot_w
            col_w = [round(w * scale, 2) for w in col_w]

        grid_el = tbl._tbl.find(qn("w:tblGrid"))
        for gc, wcm in zip(grid_el.findall(qn("w:gridCol")), col_w):
            gc.set(qn("w:w"), str(int(round(wcm * 567))))

        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                c = tbl.cell(i, j)
                c.width = Cm(col_w[j])
                c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                wb.set_cell_borders(c, top=("single", 4, "000000"), bottom=("single", 4, "000000"),
                                    left=("single", 4, "000000"), right=("single", 4, "000000"))
                wb.set_cell_margins(c, top=45, bottom=45, left=60, right=60)
                p = c.paragraphs[0]
                deb.set_paragraph_spacing(p, before_twips=0, after_twips=0, line_twips=260, align="center")
                deb.fill_rich_paragraph(p, str(val), size_pt=10)

        for tr in tbl.rows:
            self._row_cant_split(tr._tr)
        self.spacer_cm(0.15)

    # ------------------------------------------------------------ 装配
    @staticmethod
    def _strip_char_indent(p_elem):
        """模板段落自带 leftChars/hangingChars 字符型缩进，与 twips 并存会互相干扰。"""
        pPr = p_elem.find(qn("w:pPr"))
        if pPr is None:
            return
        ind = pPr.find(qn("w:ind"))
        if ind is None:
            return
        for k in ("leftChars", "hangingChars", "firstLineChars"):
            if ind.get(qn(f"w:{k}")) is not None:
                del ind.attrib[qn(f"w:{k}")]

    def _clone(self, key, text=None):
        p_elem = wb.clone_para_into_body(self.doc, self.tpl[key], text)
        self._strip_char_indent(p_elem)
        return p_elem

    def _clone_spacer_clean(self):
        p_elem = self._clone("spacer", "")
        pPr = p_elem.find(qn("w:pPr"))
        if pPr is not None:
            ind = pPr.find(qn("w:ind"))
            if ind is not None:
                pPr.remove(ind)
        return p_elem

    def build_front_matter(self):
        spec = self.spec
        self._clone("title", spec.get("title", ""))
        self._clone_spacer_clean()
        objectives = spec.get("objectives") or []
        if objectives:
            first = objectives[0]
            if not first.startswith("学习目标"):
                first = "学习目标：" + first
            self._clone("obj1", first)
        if len(objectives) > 1:
            obj2 = Paragraph(self._clone("obj2", objectives[1]), self.doc._body)
            # TL-4：第 2 条首行须落在 2.12 cm，正对第 1 条的"1."，不得沿用悬挂
            pPr = obj2._p.find(qn("w:pPr"))
            ind = pPr.find(qn("w:ind"))
            if ind is None:
                ind = OxmlElement("w:ind"); pPr.append(ind)
            ind.attrib.clear()
            ind.set(qn("w:left"), "1200")
            ind.set(qn("w:firstLine"), "0")
        self._clone_spacer_clean()

    def build_blocks(self):
        for i, blk in enumerate(self.spec.get("blocks", []), 1):
            t = blk.get("type")
            if t == "banner":
                self.banner(int(blk.get("index", 1)), text=blk.get("text"))
            elif t == "p":
                p = self.p(blk["text"], after=blk.get("after", 60), indent=blk.get("indent"))
                if blk.get("keep"):
                    self.keep_next(p)     # 整题不拆页：题干各段逐段 keepNext
            elif t == "opts":
                self.opts(blk["items"], after=blk.get("after", 40), indent=blk.get("indent", 340))
            elif t == "img":
                self.img(blk["name"], blk.get("height_cm", 3.2), blk.get("caption"),
                         align=blk.get("align", "center"), keep=blk.get("keep", False))
            elif t == "blank":
                self.blank(blk.get("n", 3), keep=blk.get("keep", False))
            elif t == "spacer":
                self.spacer_cm(blk["cm"])
            elif t == "qfig":
                self.qfig(blk["lines"], blk["name"], blk.get("height_cm", 3.2), blk.get("blanks", 3),
                          placement=blk.get("placement", "auto"))
            elif t == "brain":
                self.brain(blk["text"], blk.get("name"), blk.get("height_cm", 2.9), blk.get("blanks", 2))
            elif t == "subtitle":
                tp = self.p(blk["text"], after=blk.get("after", 40))
                self.keep_next(tp)
            elif t == "table":
                self.conclusion_table(blk["rows"], fig_h=blk.get("fig_h", 2.6),
                                      cols=blk.get("cols"))
            elif t == "box":
                self.summary_box(blk.get("lines") or blk.get("text"),
                                 line_twips=blk.get("line_twips", 360))
            elif t == "data_table":
                self.data_table(blk["rows"], col_widths=blk.get("col_widths"))
            else:
                raise SystemExit(f"第 {i} 个 block 类型未知：{t}")

    def finalize(self):
        """自由排版收尾：清除 settings.xml 中残留的文档保护，不批量写入 widowControl / keepNext。"""
        settings_el = getattr(self.doc.settings, "element", None)
        if settings_el is not None:
            for tag_name in ("documentProtection", "writeProtection"):
                for el in list(settings_el.findall(qn(f"w:{tag_name}"))):
                    settings_el.remove(el)

    def build(self, out_path):
        self.apply_page_setup()
        self.build_front_matter()
        self.build_blocks()
        self.finalize()
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        self.doc.save(out_path)
        print(f"[生成] {out_path}")
        if self._compensations:
            for name, h, t, d in self._compensations:
                print(f"   [图高补偿] {name} 图高 {h} cm / 文字块 {t} cm / 补 {d} cm")
        audit = wb.run_preprint_audit(out_path)
        asset_issues = self.audit_assets()
        if asset_issues:
            audit["issues"].extend(asset_issues)
            audit["ok"] = (len(audit["issues"]) == 0)
        print(f"[门禁] ok={audit['ok']} 阻断={len(audit['issues'])} 警告={len(audit['warnings'])} "
              f"最大畸变={audit['max_distortion_pct']}%")
        for it in audit["issues"]:
            print("   [阻断]", it)
        for it in audit["warnings"]:
            print("   [警告]", it)
        if self.strict and not audit["ok"]:
            raise SystemExit("[门禁未通过] 阻断项须清零后才能交付")
        return audit


def main():
    ap = argparse.ArgumentParser(description="学案装配器：JSON spec → docx")
    ap.add_argument("spec", help="spec JSON 路径")
    ap.add_argument("-o", "--output", help="覆盖 spec 中的 output")
    ap.add_argument("--no-strict", action="store_true", help="门禁不通过也不退出")
    args = ap.parse_args()

    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)
    base = os.path.dirname(os.path.abspath(args.spec))
    out = args.output or spec.get("output")
    if not out:
        raise SystemExit("spec 未指定 output，且命令行未给 -o")
    out = out if os.path.isabs(out) else os.path.join(base, out)

    builder = WorksheetBuilder(spec, base_dir=base, strict=not args.no_strict)
    builder.build(out)


if __name__ == "__main__":
    main()
