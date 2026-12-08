#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统考 6 页标准版 Word 生成器（完全无限制 + Word 原生题注文本框 + 放大分式版）：
1. 图片标注：使用纯原图 (orig_figures/) + Word 原生无边框透明浮动文本框标注“（第x题图）”
   （固定 9.5pt 宋体，完全不与图片宽度绑定，可独立选中修改）；
2. 分式与公式：OMML 负号统一为 U+2212，分式 (<m:f>) 内部字号设为 15pt (sz=30) 以抵消行内公式 0.73x 缩小，
   坐标逗号统一为中文全角逗号；
3. 零格式限制：全卷零表格网格、零硬分页符、零锁死段前段后距、统一标准 1.5 倍行距，留白全用普通空行，
   教师在 Word/WPS 中可完全自由编辑；
4. 规范三大题型：一、选择题（24分）；二、填空题（15分）；三、解答题（7小题，共61分）。
"""

import os
import sys
import docx
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts"))
from docx_exam_builder import (
    ExamDocumentBuilder,
    fill_rich_paragraph,
    set_paragraph_spacing,
    set_run_font,
    add_styled_run,
)

# 工作目录：命令行第 1 个参数（内含 orig_figures/），默认当前目录；成品 .docx 也写到这里
BASE_DIR = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
FIG_DIR = os.path.join(BASE_DIR, "orig_figures")
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_NEXT_SHAPE_ID = 100


def next_id() -> str:
    global _NEXT_SHAPE_ID
    _NEXT_SHAPE_ID += 1
    return str(_NEXT_SHAPE_ID)


def disable_autospace(p):
    """关闭 Word 自动在中西文与数字之间添加隐形空格的行为"""
    pPr = p._p.get_or_add_pPr()
    for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
        old = pPr.find(qn(tag))
        if old is not None:
            pPr.remove(old)
        el = OxmlElement(tag)
        el.set(qn("w:val"), "0")
        pPr.append(el)


def normalize_omml_equations(doc, body_pt: float = 11.5):
    """
    1. 将全卷数学负号/减号统一为标准 U+2212（保留 DF-5C 型号连字符）
    2. 放大分式 (<m:f>) 内部字号至 15pt (sz=30)，抵消 Word 行内公式默认缩小约 0.73x 的效果
    """
    sz_val = str(int(round(body_pt * 2)))
    frac_sz_val = "30"  # 15pt * 0.73 ≈ 11pt，与正文视觉等大

    for p in doc.paragraphs:
        for r in p._p.findall(f".//{{{W_NS}}}r"):
            t = r.find(f"{{{W_NS}}}t")
            if t is not None and t.text and "-" in t.text and "DF-5C" not in t.text:
                t.text = t.text.replace("-", "\u2212")

    for omath in doc.element.body.findall(f".//{{{M_NS}}}oMath"):
        for mt in omath.findall(f".//{{{M_NS}}}t"):
            if mt.text and "-" in mt.text:
                mt.text = mt.text.replace("-", "\u2212")

        for mr in omath.findall(f".//{{{M_NS}}}r"):
            rPr = mr.find(f"{{{W_NS}}}rPr")
            if rPr is None:
                rPr = OxmlElement("w:rPr")
                mr.append(rPr)
                # 确保 w:rPr 在 m:t 之前、m:rPr 之后
                mt_el = mr.find(f"{{{M_NS}}}t")
                if mt_el is not None:
                    mr.remove(rPr)
                    mt_el.addprevious(rPr)
            for tag in (f"{{{W_NS}}}sz", f"{{{W_NS}}}szCs"):
                el = rPr.find(tag)
                if el is None:
                    el = OxmlElement("w:sz" if tag.endswith("sz") else "w:szCs")
                    rPr.append(el)
                el.set(qn("w:val"), sz_val)

        # 分式内部显式放大为 15pt (sz=30)
        for mfrac in omath.findall(f".//{{{M_NS}}}f"):
            for part_tag in (f"{{{M_NS}}}num", f"{{{M_NS}}}den"):
                part = mfrac.find(part_tag)
                if part is not None:
                    for mr in part.findall(f".//{{{M_NS}}}r"):
                        rPr = mr.find(f"{{{W_NS}}}rPr")
                        if rPr is None:
                            rPr = OxmlElement("w:rPr")
                            mt_el = mr.find(f"{{{M_NS}}}t")
                            if mt_el is not None:
                                mt_el.addprevious(rPr)
                            else:
                                mr.append(rPr)
                        for tag in (f"{{{W_NS}}}sz", f"{{{W_NS}}}szCs"):
                            el = rPr.find(tag)
                            if el is None:
                                el = OxmlElement("w:sz" if tag.endswith("sz") else "w:szCs")
                                rPr.append(el)
                            el.set(qn("w:val"), frac_sz_val)


def add_field(p, field_name: str, size_pt: float = 9.5):
    run = p.add_run()
    rPr = run._r.get_or_add_rPr()
    set_run_font(rPr, italic=False, size_pt=size_pt)

    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = f" {field_name} "
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")

    r = run._r
    r.append(fldChar1)
    r.append(instrText)
    r.append(fldChar2)
    r.append(fldChar3)


def setup_standard_footer(doc, subject_label="九年级数学"):
    for section in doc.sections:
        footer = section.footer
        p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_spacing(p, before_twips=0, after_twips=0, line_twips=240, align="center")
        disable_autospace(p)
        add_styled_run(p._p, f"{subject_label}  第 ", italic=False, size_pt=9.5)
        add_field(p, "PAGE", size_pt=9.5)
        add_styled_run(p._p, " 页（共 ", italic=False, size_pt=9.5)
        add_field(p, "NUMPAGES", size_pt=9.5)
        add_styled_run(p._p, " 页）", italic=False, size_pt=9.5)


def add_caption_textbox(paragraph, caption_text: str, box_width_cm: float, v_offset_emu: int, h_right_offset_cm: float = 0.0):
    """
    添加 Word 原生无边框透明浮动文本框（<mc:AlternateContent> 兼容 Word + WPS），
    用于显示独立字号（9.5pt 宋体）的“（第X题图）”标注，不与图片宽度绑定！
    """
    box_cx = int(round(box_width_cm * 360000))
    box_cy = int(round(0.55 * 360000))  # 高度 0.55cm 足够容纳一行 9.5pt 文字
    # posOffset 从 margin 左起算：页面可用宽 17.4cm，靠右对齐
    pos_x_cm = 17.4 - box_width_cm - h_right_offset_cm
    pos_x_emu = int(round(pos_x_cm * 360000))
    shape_id = next_id()

    run = paragraph.add_run()
    xml_str = f'''
    <w:drawing xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
               xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
               xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
               xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">
      <wp:anchor distT="0" distB="0" distL="0" distR="0"
                 simplePos="0" relativeHeight="251659264" behindDoc="0"
                 locked="0" layoutInCell="1" allowOverlap="1">
        <wp:simplePos x="0" y="0"/>
        <wp:positionH relativeFrom="margin">
          <wp:posOffset>{pos_x_emu}</wp:posOffset>
        </wp:positionH>
        <wp:positionV relativeFrom="paragraph">
          <wp:posOffset>{v_offset_emu}</wp:posOffset>
        </wp:positionV>
        <wp:extent cx="{box_cx}" cy="{box_cy}"/>
        <wp:effectExtent l="0" t="0" r="0" b="0"/>
        <wp:wrapNone/>
        <wp:docPr id="{shape_id}" name="CaptionBox{shape_id}"/>
        <wp:cNvGraphicFramePr/>
        <a:graphic>
          <a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">
            <wps:wsp>
              <wps:cNvSpPr txBox="1"/>
              <wps:spPr>
                <a:xfrm>
                  <a:off x="0" y="0"/>
                  <a:ext cx="{box_cx}" cy="{box_cy}"/>
                </a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
                <a:noFill/>
                <a:ln><a:noFill/></a:ln>
              </wps:spPr>
              <wps:txbx>
                <w:txbxContent>
                  <w:p>
                    <w:pPr>
                      <w:jc w:val="center"/>
                      <w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>
                    </w:pPr>
                    <w:r>
                      <w:rPr>
                        <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体" w:cs="Times New Roman"/>
                        <w:sz w:val="19"/>
                        <w:szCs w:val="19"/>
                      </w:rPr>
                      <w:t>{caption_text}</w:t>
                    </w:r>
                  </w:p>
                </w:txbxContent>
              </wps:txbx>
              <wps:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="t" wrap="square"/>
            </wps:wsp>
          </a:graphicData>
        </a:graphic>
      </wp:anchor>
    </w:drawing>
    '''
    drawing_el = parse_xml(xml_str)
    run._r.append(drawing_el)


def add_right_floating_picture(
    paragraph,
    image_path: str,
    width_cm: float,
    caption: str = None,
    v_offset_cm: float = 0.0,
):
    """
    插入纯原图右浮动对象，若有 caption 则在其正下方附加独立字号（9.5pt 宋体）的透明浮动文本框。
    """
    run = paragraph.add_run()
    run.add_picture(image_path, width=Cm(width_cm))

    drawing = run._r.find(qn("w:drawing"))
    inline = drawing.find(qn("wp:inline"))
    extent = inline.find(qn("wp:extent"))
    docPr = inline.find(qn("wp:docPr"))
    graphic = inline.find(qn("a:graphic"))

    cx = int(extent.get("cx"))
    cy = int(extent.get("cy"))
    doc_id = docPr.get("id", "1")
    doc_name = docPr.get("name", "Picture")

    # 如果图片窄于 2.6cm（例如导弹图 1.55cm），为了让 2.6cm 宽的“（第1题图）”居中在图片正下方，
    # 把图片从右边缘向左微移 (2.6 - width_cm) / 2
    box_w_cm = max(width_cm, 2.6)
    img_right_offset_cm = (box_w_cm - width_cm) / 2.0
    pos_x_emu = int(round((17.4 - width_cm - img_right_offset_cm) * 360000))
    v_offset_emu = int(round(v_offset_cm * 360000))

    anchor_xml = f'''
    <wp:anchor {nsdecls("wp", "a", "pic", "r")}
        distT="0" distB="180000" distL="144000" distR="0"
        simplePos="0" relativeHeight="251658240" behindDoc="0"
        locked="0" layoutInCell="1" allowOverlap="1">
      <wp:simplePos x="0" y="0"/>
      <wp:positionH relativeFrom="margin">
        <wp:posOffset>{pos_x_emu}</wp:posOffset>
      </wp:positionH>
      <wp:positionV relativeFrom="paragraph">
        <wp:posOffset>{v_offset_emu}</wp:posOffset>
      </wp:positionV>
      <wp:extent cx="{cx}" cy="{cy}"/>
      <wp:effectExtent l="0" t="0" r="0" b="0"/>
      <wp:wrapSquare wrapText="left"/>
      <wp:docPr id="{doc_id}" name="{doc_name}"/>
      <wp:cNvGraphicFramePr>
        <a:graphicFrameLocks noChangeAspect="1"/>
      </wp:cNvGraphicFramePr>
    </wp:anchor>
    '''
    anchor = parse_xml(anchor_xml)
    anchor.append(graphic)
    drawing.remove(inline)
    drawing.append(anchor)

    if caption:
        cap_v_emu = v_offset_emu + cy + 36000  # 紧贴图片下方 1mm
        add_caption_textbox(paragraph, caption, box_width_cm=box_w_cm, v_offset_emu=cap_v_emu, h_right_offset_cm=0.0)


class UnrestrictedExamBuilder(ExamDocumentBuilder):
    BODY_PT = 11.5
    LINE_15X = 360  # 标准 1.5 倍行距

    def __init__(self, margin_cm: float = 1.8):
        super().__init__(margin_cm=margin_cm)
        normal = self.doc.styles["Normal"]
        normal.paragraph_format.line_spacing = 1.5
        normal.paragraph_format.space_after = Pt(0)
        normal.paragraph_format.space_before = Pt(0)

    def _p(self, align: str = None):
        p = self.doc.add_paragraph()
        set_paragraph_spacing(p, before_twips=0, after_twips=0, line_twips=self.LINE_15X, align=align)
        disable_autospace(p)
        return p

    def add_blank_lines(self, count: int = 1):
        for _ in range(count):
            self._p()

    def add_header(self, title: str, subtitle: str, note: str):
        p1 = self._p("center")
        add_styled_run(p1._p, title, italic=False, bold=True, size_pt=14.0)
        p2 = self._p("center")
        add_styled_run(p2._p, subtitle, italic=False, bold=True, size_pt=15.0)
        p3 = self._p("center")
        add_styled_run(p3._p, note, italic=False, size_pt=10.5)

    def add_part_banner(self, text: str):
        p = self._p("center")
        add_styled_run(p._p, text, italic=False, bold=True, size_pt=12.5)

    def add_section_banner(self, text: str):
        p = self._p("left")
        add_styled_run(p._p, text, italic=False, bold=True, size_pt=11.5)

    def add_choices(self, choices: list, cols: int = 2, max_width_cm: float = 17.4):
        if cols == 4:
            p = self._p()
            pPr = p._p.get_or_add_pPr()
            tabs = OxmlElement("w:tabs")
            step = max_width_cm / 4.0
            for idx in range(1, 4):
                tab = OxmlElement("w:tab")
                tab.set(qn("w:val"), "left")
                tab.set(qn("w:pos"), str(int(round(idx * step * 567))))
                tabs.append(tab)
            pPr.append(tabs)
            for idx, ch in enumerate(choices):
                if idx > 0:
                    add_styled_run(p._p, "\t", italic=False, size_pt=self.BODY_PT)
                fill_rich_paragraph(p, ch, size_pt=self.BODY_PT)
        elif cols == 2:
            for row_i in range(0, len(choices), 2):
                p = self._p()
                pPr = p._p.get_or_add_pPr()
                tabs = OxmlElement("w:tabs")
                tab = OxmlElement("w:tab")
                tab.set(qn("w:val"), "left")
                tab.set(qn("w:pos"), str(int(round((max_width_cm * 0.50) * 567))))
                tabs.append(tab)
                pPr.append(tabs)
                fill_rich_paragraph(p, choices[row_i], size_pt=self.BODY_PT)
                if row_i + 1 < len(choices):
                    add_styled_run(p._p, "\t", italic=False, size_pt=self.BODY_PT)
                    fill_rich_paragraph(p, choices[row_i + 1], size_pt=self.BODY_PT)
        else:
            for ch in choices:
                p = self._p()
                fill_rich_paragraph(p, ch, size_pt=self.BODY_PT)

    def add_question(
        self,
        stems,
        choices: list = None,
        choice_cols: int = 2,
        subquestions: list = None,
        float_image: str = None,
        float_width_cm: float = 4.5,
        float_caption: str = None,
        v_offset_cm: float = 0.0,
        blank_lines_after: int = 0,
    ):
        if isinstance(stems, str):
            stems = [stems]
        for idx, s_line in enumerate(stems):
            p = self._p()
            if idx == 0 and float_image and os.path.exists(float_image):
                add_right_floating_picture(
                    p, float_image, width_cm=float_width_cm, caption=float_caption, v_offset_cm=v_offset_cm
                )
            fill_rich_paragraph(p, s_line, size_pt=self.BODY_PT)

        avail_w = (17.4 - max(float_width_cm, 2.6) - 0.5) if float_image else 17.4
        if choices:
            self.add_choices(choices, cols=choice_cols, max_width_cm=avail_w)

        if subquestions:
            for sq in subquestions:
                p = self._p()
                fill_rich_paragraph(p, sq, size_pt=self.BODY_PT)

        if blank_lines_after > 0:
            self.add_blank_lines(blank_lines_after)


def main():
    b = UnrestrictedExamBuilder(margin_cm=1.8)
    setup_standard_footer(b.doc, "九年级数学")

    # ======================== 卷头 + 一、选择题 ========================
    b.add_header(
        title="深圳市龙岗区香港中文大学（深圳）附属道远学校",
        subtitle="九年级数学《A+&A层第十四周课堂限时训练》",
        note="说明：全卷共6页，满分100分。请规范作答。",
    )
    b.add_part_banner("第一部分  选择题")
    b.add_section_banner("一、选择题（本大题有8小题，每小题3分，共24分，每小题有四个选项，其中只有一个是正确的）")

    b.add_question(
        stems="1.在纪念中国人民抗日战争暨世界反法西斯战争胜利80周年阅兵式上，【up:DF-5C】液体洲际战略核导弹正式亮相，如图所示为【up:DF-5C】洲际导弹的示意图，下列说法正确的是（    ）。",
        float_image=os.path.join(FIG_DIR, "fig_q1.png"),
        float_width_cm=1.45,
        float_caption="（第1题图）",
        choices=[
            "A. 从左面看与从上面看到的平面图形相同",
            "B. 从前面看与从上面看到的平面图形相同",
            "C. 从前面看与从左面看到的平面图形相同",
            "D. 从三个方向看到的平面图形都不同",
        ],
        choice_cols=1,
        blank_lines_after=1,
    )

    b.add_question(
        stems="2.若$x=1$是方程$x^2+mx+1=0$的一个解，则$m$的值为（    ）。",
        choices=["A. $1$", "B. $2$", "C. $-1$", "D. $-2$"],
        choice_cols=4,
    )

    b.add_question(
        stems="3.据统计，2024年某新能源汽车在深圳销售约为12万辆，预计2026年在深圳的年销量将达到27万辆。设这两年该新能源汽车在深圳的年平均增长率为$x$，则可列方程为（    ）。",
        choices=[
            "A. $12(1+x)^2=27$",
            "B. $12(1+2x)=27$",
            "C. $12+12(1+x)+12(1+x)^2=27$",
            "D. $12(1-x)^2=27$",
        ],
        choice_cols=2,
    )

    b.add_question(
        stems="4.某学习小组测量旗杆高度，并做出示意图：$AB$为旗杆，$BC$为旗杆的影子，$DE$为一位小组成员，$EF$为该成员的影子，在同一时刻测得$DE=1.5$米，$EF=3$米，$BC=24$米，则旗杆的高度为（    ）。",
        float_image=os.path.join(FIG_DIR, "fig_q4.png"),
        float_width_cm=4.5,
        float_caption="（第4题图）",
        choices=["A. 9米", "B. 12米", "C. 15米", "D. 18米"],
        choice_cols=2,
    )

    b.add_question(
        stems="5.将抛物线$y=-2x^2$通过平移得到抛物线$y=-2(x+2)^2-2$，下列平移过程正确的是（    ）。",
        choices=[
            "A. 向左平移2个单位，再向下平移2个单位",
            "B. 向左平移2个单位，再向上平移2个单位",
            "C. 向右平移2个单位，再向下平移2个单位",
            "D. 向右平移2个单位，再向上平移2个单位",
        ],
        choice_cols=2,
    )

    b.add_question(
        stems="6.下列说法正确的是（    ）。",
        choices=[
            "A. 三点确定一个圆",
            "B. 相等的圆心角所对的弧相等",
            "C. 平分弦的直径垂直于弦",
            "D. 垂直于弦且过圆心的直线平分这条弦",
        ],
        choice_cols=2,
        blank_lines_after=1,
    )

    b.add_question(
        stems="7.设$A(-2$，$y_1)$，$B(1$，$y_2)$，$C(2$，$y_3)$是抛物线$y=x^2-2x+c$上的三点，$y_1$，$y_2$，$y_3$的大小关系为（    ）。",
        choices=[
            "A. $y_1>y_2>y_3$",
            "B. $y_1>y_3>y_2$",
            "C. $y_3>y_2>y_1$",
            "D. $y_3>y_1>y_2$",
        ],
        choice_cols=4,
    )

    b.add_question(
        stems="8.如图，在矩形$ABCD$中，$AB=3$，$AD=4$，对角线$AC$与$BD$相交于点$O$，点$H$为$BA$延长线上一点，连接$OH$交$AD$于点$E$，若$AH=1$，则$OH$的长度为（    ）。",
        float_image=os.path.join(FIG_DIR, "fig_q8.png"),
        float_width_cm=4.0,
        float_caption="（第8题图）",
        choices=[
            "A. $\\frac{5}{2}$",
            "B. $\\frac{\\sqrt{26}}{2}$",
            "C. $\\frac{2\\sqrt{7}}{2}$",
            "D. $\\frac{\\sqrt{41}}{2}$",
        ],
        choice_cols=2,
        blank_lines_after=1,
    )

    # ======================== 第二部分 非选择题：二、填空题 ========================
    b.add_part_banner("第二部分  非选择题")
    b.add_section_banner("二、填空题（本大题有5小题，每小题3分，共15分）")

    b.add_question("9.$a$，$b$，$c$，$d$是成比例线段，其中$a=16$，$b=12$，$c=24$，则线段$d$的长度为__blank__。")

    b.add_question(
        stems="10.如图，$AD$，$BE$交于点$C$，$\\angle A=\\angle E$，若$\\frac{AC}{CE}=\\frac{4}{3}$，则$\\frac{S_{\\triangle ABC}}{S_{\\triangle EDC}}=$__blank__。",
        float_image=os.path.join(FIG_DIR, "fig_q10.png"),
        float_width_cm=4.2,
        float_caption="（第10题图）",
        blank_lines_after=3,
    )

    b.add_question("11.已知二次函数$y=x^2-2kx+1-k$（$k$为常数），当$x\\ge 1$时，$y$随$x$的增大而增大，则$k$的取值范围是__blank__。")

    b.add_question(
        stems="12.如图，点$B$为第一象限内一点，过点$B$分别作$x$轴、$y$轴的垂线，垂足为点$A$、$C$，$E$为$BC$边上的中点，函数$y=\\frac{k}{x}$（$x>0$）的图像经过点$E$且交$AB$于$F$，已知四边形$OEBF$的面积为$2$，则$k$的值为__blank__。",
        float_image=os.path.join(FIG_DIR, "fig_q12.png"),
        float_width_cm=4.2,
        float_caption="（第12题图）",
        blank_lines_after=2,
    )

    b.add_question(
        stems="13.如图，菱形$ABCD$的边长为$5$，面积为$20$，$H$为边$AD$上一点，将$\\triangle ABH$沿着$BH$翻折至$\\triangle A'BH$，$A'H$和$A'B$分别交边$CD$于点$E$和$F$，若$A'B\\perp CD$，则$BH=$__blank__。",
        float_image=os.path.join(FIG_DIR, "fig_q13.png"),
        float_width_cm=4.4,
        float_caption="（第13题图）",
        blank_lines_after=3,
    )

    # ======================== 三、解答题（7小题，共61分） ========================
    b.add_section_banner("三、解答题（本大题有7小题，共61分）")

    b.add_question(
        stems="14.（7分）",
        subquestions=[
            "（1）解方程：$x^2-1=3$；",
            "（2）小明用配方法解关于$x$的方程$x^2-6x-7=0$，过程如下：",
            "解：$x^2-6x=7$……第①步        $x^2-6x+9=7+9$……第②步        $(x-3)^2=16$……第③步",
            "$x-3=\\pm 4$……第④步        $x-3=4$，或$x-3=-4$……第⑤步        ∴$x_1=7$，$x_2=-1$……第⑥步",
            "小明第②步的理论依据是__blank:12__。小明的结果是否正确__blank:6__（填“是”或“否”）。",
            "（3）请你用不同于小明的方法解这个方程：$x^2-6x-7=0$。",
        ],
        blank_lines_after=2,
    )

    b.add_question(
        stems="15.（8分）校园内有一面围墙，围墙前方立有公告栏，围墙与公告栏之间设有一盏路灯。如图，$AB$表示围墙，$CD$表示公告栏，点$P$表示路灯底部与地面的交点，图中所有点均在同一竖直平面内，$DE$是公告栏$CD$在路灯光线下形成的影子。",
        float_image=os.path.join(FIG_DIR, "fig_q15.png"),
        float_width_cm=5.2,
        float_caption="（第15题图）",
        subquestions=[
            "（1）请在图中画出代表路灯的线段$PQ$（要求：画出草图，保留痕迹，标明字母）；",
            "（2）小明借助太阳光，利用公告栏$CD$测量路灯的高度，线段$DF$是公告栏$CD$在地面上的影子。测得$CD=1.6$m，$DF=2$m，围墙与路灯底部的距离$BP=3$m，同时太阳光下路灯杆投射在围墙上影子的高度为$0.5$m。请画出太阳光下路灯杆落在围墙上的影子（要求：画出草图，保留痕迹，标明字母），并求出路灯的高度$PQ$。",
        ],
        blank_lines_after=3,
    )

    b.add_question(
        stems="16.（7分）为预防“甲流”传播，学校用某种含氯消毒剂对教室实施了药物喷洒消毒。在教室内，消毒药物在空气中的浓度$y$（mg/m$^3$）随时间$x$（min）变化的函数关系如图所示，药物喷洒阶段$y$与$x$成正比例函数关系；喷洒结束后药物浓度逐渐下降，$y$与$x$成反比例函数关系。",
        float_image=os.path.join(FIG_DIR, "fig_q16.png"),
        float_width_cm=4.8,
        float_caption="（第16题图）",
        subquestions=[
            "（1）当$x\\ge 3$时，求$y$与$x$的函数关系式；",
            "（2）当教室内的药物浓度不低于3mg/m$^3$时，才能有效灭活病毒。则此次消毒过程中，有效杀灭病毒的持续时间是多久？",
        ],
        blank_lines_after=2,
    )

    b.add_question(
        stems="17.（9分）如图，在$\\triangle ABC$中，点$D$为线段$AB$上任意一点。",
        float_image=os.path.join(FIG_DIR, "fig_q17.png"),
        float_width_cm=5.0,
        float_caption="（第17题图）",
        subquestions=[
            "（1）尺规作图：作线段$CD$的垂直平分线，分别交$AC$，$BC$于点$E$，$F$，连接$DE$，$DF$；（不写作法，保留作图痕迹）",
            "（2）在（1）的基础上，线段$CD$与$EF$交于点$G$，已知__blank:6__（请从“①$CD$平分$\\angle ACB$；②$DE\\parallel BC$”这两个条件中选取一个作为已知条件，填序号即可）。求证：四边形$CEDF$是菱形；",
            "（3）在（1）（2）的条件下，若$AC=6$，$BC=8$，求菱形$CEDF$的边长。",
        ],
        blank_lines_after=5,
    )

    b.add_question(
        stems="18.（8分）如图，某养羊户想用29m长的围栏设计一个矩形的养羊圈，其中羊圈一边靠墙$MN$，另外三边用围栏围住，在$BC$边开个门（宽度为1m），$MN$的长度为15m。",
        float_image=os.path.join(FIG_DIR, "fig_q18.png"),
        float_width_cm=5.2,
        float_caption="（第18题图）",
        subquestions=[
            "（1）为了让围成的羊圈（矩形$ABCD$）面积达到112m$^2$，请你帮忙计算一下羊圈的长与宽分别是多少？",
            "（2）请你帮忙计算一下羊圈的长与宽分别是多少时，羊圈的面积达到最大？最大面积是多少？",
        ],
        blank_lines_after=3,
    )

    b.add_question(
        stems=[
            "19.（11分）【问题背景】共享单车是深圳绿色出行的重要方式，早高峰期间，大量市民选择骑行共享单车至地铁站。为解决共享单车占用人行道问题，共享单车公司针对早高峰时段某地铁站口开展共享单车的投放与调度研究。以下为该站口共享单车停放区、骑行区及调度车停靠点的示意图。",
            "【调研条件】",
            "条件1：早高峰从8:30开始，持续30分钟（用$x$表示时间，单位：分钟，$0\\le x\\le 30$，$x=0$对应8:30）。",
            "条件2：地铁站口最多可同时停放224辆单车（超过将阻塞人行道）。",
            "条件3：共享单车停放区可近似看作宽度相等的矩形，单车在此区域均匀摆放，且共享单车停放区②、③、④的长和宽均相等，共享单车停放区①的面积是共享单车停放区②的面积的两倍。",
            "条件4：每辆调度车配备一个调度员，每个调度员大约每分钟可从站口运走6辆单车至调度车（调度车装满后将共享单车运往周边小区，随后下一辆调度车立马补到上一辆调度车的位置）。",
        ],
        float_image=os.path.join(FIG_DIR, "fig_q19_map.png"),
        float_width_cm=6.0,
        float_caption="（站口停放区示意图）",
        v_offset_cm=0.2,
    )

    b.add_question(
        stems="【数据调研】经大数据统计，早高峰期间地铁站口的累计还车数量$y$（辆）与时间$x$（分钟）大致满足二次函数关系，记录的数据如下表："
    )
    b.add_data_table(
        [
            ["$x$（分钟）", "0", "3", "6", "9", "12", "15", "…"],
            ["$y$（辆）", "80", "179", "260", "323", "368", "395", "…"],
        ],
        [2.8, 1.8, 1.8, 1.8, 1.8, 1.8, 1.8, 1.5],
    )
    b.add_question(
        stems="结合上述信息，请完成下述问题：【模型应用】",
        subquestions=[
            "（1）请根据表格中的数据，在平面直角坐标系中画出$y$与$x$的函数图象，并求出$y$与$x$的函数解析式；",
            "（2）当只有一辆调度车，经过$x$分钟，已调度的共享单车数量为__blank:8__；地铁站口共享单车停放区共享单车的数量$w$与$x$的函数关系式为__blank:14__；",
            "（3）在恰好满足条件1、2、4，且不浪费资源的条件下，需要同时安排多少辆调度车？",
        ],
    )
    b.add_centered_image(os.path.join(FIG_DIR, "fig_q19_grid.png"), width_cm=6.8)
    b.add_blank_lines(1)

    b.add_question(
        stems="20.（11分）",
        subquestions=[
            "（1）【教材回顾】如图1，在正方形$ABCD$中，$E$为$CD$边上一点，$F$为$BC$延长线上一点，且$CE=CF$。求证：$BE=DF$，$BE\\perp DF$；",
            "（2）【类比迁移】如图2，在矩形$ABCD$中，$AB=6$，$AD=8$，$E$是$CD$边上一点，将$\\triangle BED$沿$BE$折叠得到$\\triangle BEG$，延长$DG$和$BC$相交于点$F$。若$CE=2DE$，求$FG$的长；",
            "（3）【拓展提升】如图3，在菱形$ABCD$中，$\\angle A=120^\\circ$，$E$是$CD$边上一点且满足$DE=2CE$，点$F$是$BC$延长线上一点，连接$DF$交射线$BE$于点$G$，当线段$DF$与射线$BE$所夹的锐角为$60^\\circ$时，直接写出$\\frac{DG}{DF}$的值。",
        ],
    )
    b.add_centered_image(os.path.join(FIG_DIR, "fig_q20.png"), width_cm=15.0)

    normalize_omml_equations(b.doc, body_pt=b.BODY_PT)

    out_path = os.path.join(BASE_DIR, "A+&A层第十四周课堂限时训练（6页统考标准版）.docx")
    b.save(out_path)
    print("Generated:", out_path)


if __name__ == "__main__":
    main()
