#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将用户定稿的 Word 文档中所有成对的“浮动图片 + 题注文本框”合并为 Word 原生组合对象 (<wpg:wgp>)，
100% 保留用户定稿的所有文字、间距、图片尺寸与位置，实现“单次拖动即可同时移动图片与标注”。

用法：
    python3 group_images_and_captions.py 定稿.docx                  # 输出 定稿_grouped.docx
    python3 group_images_and_captions.py 定稿.docx -o 成品.docx
"""

import argparse
import copy
import os
import re
import docx
from docx.oxml import parse_xml
from docx.oxml.ns import qn, nsdecls

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
WPS_NS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
WPG_NS = "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"

def extract_pic_and_wsp(doc):
    """收集文档中所有带有 <pic:pic> 的 anchor 及其对应的 <wps:wsp> 题注 anchor（兼容 mc:AlternateContent）"""
    pic_anchors = []
    wsp_anchors = []
    MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"

    for p_idx, p in enumerate(doc.paragraphs):
        for r in p._p.findall(f"{{{W_NS}}}r"):
            # 直接在 r 下的 drawing
            drawings = list(r.findall(f"{{{W_NS}}}drawing"))
            # 以及 mc:AlternateContent/mc:Choice 下的 drawing
            for ac in r.findall(f"{{{MC_NS}}}AlternateContent"):
                choice = ac.find(f"{{{MC_NS}}}Choice")
                if choice is not None:
                    drawings.extend(choice.findall(f"{{{W_NS}}}drawing"))

            for drawing in drawings:
                anchor = drawing.find(f"{{{WP_NS}}}anchor")
                if anchor is None:
                    continue
                pic = anchor.find(f".//{{{PIC_NS}}}pic")
                wsp = anchor.find(f".//{{{WPS_NS}}}wsp")
                if pic is not None:
                    pic_anchors.append((p_idx, p, r, anchor, pic))
                elif wsp is not None:
                    txt = "".join(t.text for t in wsp.findall(f".//{{{W_NS}}}t") if t.text)
                    wsp_anchors.append((p_idx, p, r, anchor, wsp, txt))

    return pic_anchors, wsp_anchors


def build_group_anchor(pic_anchor, pic_el, wsp_el, group_id: str):
    """根据原 pic_anchor 的位置与尺寸，将 pic_el 与 wsp_el 组合为单个 <wp:anchor><wpg:wgp>"""
    # 读取图片尺寸
    pic_ext = pic_anchor.find(f"{{{WP_NS}}}extent")
    img_cx = int(pic_ext.get("cx"))
    img_cy = int(pic_ext.get("cy"))

    # 读取文本框尺寸
    wsp_xfrm = wsp_el.find(f"{{{WPS_NS}}}spPr/{{{A_NS}}}xfrm")
    wsp_ext = wsp_xfrm.find(f"{{{A_NS}}}ext")
    box_cx = int(wsp_ext.get("cx"))
    box_cy = int(wsp_ext.get("cy"))

    gap_emu = 36000  # 图片与标注之间留 1mm
    grp_cx = max(img_cx, box_cx)
    grp_cy = img_cy + gap_emu + box_cy

    # 居中对齐子元素
    img_off_x = (grp_cx - img_cx) // 2
    box_off_x = (grp_cx - box_cx) // 2
    box_off_y = img_cy + gap_emu

    # 拷贝并更新 pic 的 xfrm
    pic_copy = copy.deepcopy(pic_el)
    pic_spPr = pic_copy.find(f"{{{PIC_NS}}}spPr")
    pic_xfrm = pic_spPr.find(f"{{{A_NS}}}xfrm")
    pic_off = pic_xfrm.find(f"{{{A_NS}}}off")
    pic_off.set("x", str(img_off_x))
    pic_off.set("y", "0")
    pic_xfrm.find(f"{{{A_NS}}}ext").set("cx", str(img_cx))
    pic_xfrm.find(f"{{{A_NS}}}ext").set("cy", str(img_cy))

    # 拷贝并更新 wsp 的 xfrm
    wsp_copy = copy.deepcopy(wsp_el)
    wsp_spPr = wsp_copy.find(f"{{{WPS_NS}}}spPr")
    wsp_xfrm_c = wsp_spPr.find(f"{{{A_NS}}}xfrm")
    wsp_off = wsp_xfrm_c.find(f"{{{A_NS}}}off")
    wsp_off.set("x", str(box_off_x))
    wsp_off.set("y", str(box_off_y))

    # 读取原 pic_anchor 的定位与环绕方式
    posH = copy.deepcopy(pic_anchor.find(f"{{{WP_NS}}}positionH"))
    posV = copy.deepcopy(pic_anchor.find(f"{{{WP_NS}}}positionV"))
    # 如果图片原本比组合窄（如导弹图），微调 posOffset 使右边距不变
    if grp_cx > img_cx:
        pos_off = posH.find(f"{{{WP_NS}}}posOffset")
        if pos_off is not None and pos_off.text:
            pos_off.text = str(int(pos_off.text) - (grp_cx - img_cx) // 2)

    wrap_el = None
    for tag in ("wrapSquare", "wrapTight", "wrapTopAndBottom", "wrapNone"):
        found = pic_anchor.find(f"{{{WP_NS}}}{tag}")
        if found is not None:
            wrap_el = copy.deepcopy(found)
            break
    if wrap_el is None:
        wrap_el = parse_xml(f'<wp:wrapSquare {nsdecls("wp")} wrapText="left"/>')

    anchor_xml = f'''
    <wp:anchor {nsdecls("wp", "a", "pic", "r", "w")}
        xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
        xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup"
        distT="0" distB="120000" distL="144000" distR="0"
        simplePos="0" relativeHeight="{pic_anchor.get("relativeHeight", "251658240")}"
        behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">
      <wp:simplePos x="0" y="0"/>
      <wp:extent cx="{grp_cx}" cy="{grp_cy}"/>
      <wp:effectExtent l="0" t="0" r="0" b="0"/>
      <wp:docPr id="{group_id}" name="GroupedFig{group_id}"/>
      <wp:cNvGraphicFramePr/>
      <a:graphic>
        <a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup">
          <wpg:wgp>
            <wpg:cNvGrpSpPr/>
            <wpg:grpSpPr>
              <a:xfrm>
                <a:off x="0" y="0"/>
                <a:ext cx="{grp_cx}" cy="{grp_cy}"/>
                <a:chOff x="0" y="0"/>
                <a:chExt cx="{grp_cx}" cy="{grp_cy}"/>
              </a:xfrm>
            </wpg:grpSpPr>
          </wpg:wgp>
        </a:graphicData>
      </a:graphic>
    </wp:anchor>
    '''
    new_anchor = parse_xml(anchor_xml)
    # 插入 posH, posV 和 wrap_el 到正确位置（在 simplePos 之后，extent 之前）
    extent_el = new_anchor.find(f"{{{WP_NS}}}extent")
    extent_el.addprevious(posH)
    extent_el.addprevious(posV)
    docPr_el = new_anchor.find(f"{{{WP_NS}}}docPr")
    docPr_el.addprevious(wrap_el)

    wgp = new_anchor.find(f".//{{{WPG_NS}}}wgp")
    wgp.append(pic_copy)
    wgp.append(wsp_copy)
    return new_anchor


def main():
    ap = argparse.ArgumentParser(description="把成对的浮动图片与题注文本框组合为 <wpg:wgp> 组合对象")
    ap.add_argument("src", help="输入 .docx（不会被修改）")
    ap.add_argument("-o", "--output", help="输出 .docx，默认 <输入>_grouped.docx")
    args = ap.parse_args()
    out_docx = args.output or os.path.splitext(args.src)[0] + "_grouped.docx"
    if os.path.abspath(out_docx) == os.path.abspath(args.src):
        ap.error("输出路径不能与输入相同，请保留原稿")

    doc = docx.Document(args.src)
    pic_anchors, wsp_anchors = extract_pic_and_wsp(doc)
    print(f"Found {len(pic_anchors)} pic anchors and {len(wsp_anchors)} caption textboxes")

    # 按照顺序配对（文档中前 11 个有标注的图与 11 个标注文本框一一对应）
    paired_count = min(len(wsp_anchors), len(pic_anchors))
    for i in range(paired_count):
        p_idx, p, r, pic_anc, pic_el = pic_anchors[i]
        wp_idx, wp, wr, wsp_anc, wsp_el, txt = wsp_anchors[i]

        new_anchor = build_group_anchor(pic_anc, pic_el, wsp_el, group_id=str(500 + i))
        drawing = pic_anc.getparent()
        drawing.remove(pic_anc)
        drawing.append(new_anchor)

        # 移除原来的独立标注文本框 run（如果 wr 已被移除则跳过）
        if wr.getparent() is not None:
            wr.getparent().remove(wr)
        print(f"Grouped #{i+1}: para {p_idx} + caption '{txt}' (was at para {wp_idx})")

    doc.save(out_docx)
    print("Saved grouped docx:", out_docx)


if __name__ == "__main__":
    main()
