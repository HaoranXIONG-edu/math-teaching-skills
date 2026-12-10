#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 Word 排版规则近似推算学案分页位置（本机无法导 PDF 时的自查替代）。

只做高度累加，不做真实断行渲染；用于发现：页数异常、末页几乎空白、图与题干分页。

用法：python3 estimate_layout.py 学案.docx
"""
import os
import sys
import zipfile
import xml.etree.ElementTree as ET
from PIL import ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from math_fonts import find_font  # noqa: E402

if len(sys.argv) < 2:
    sys.exit("用法：python3 estimate_layout.py 学案.docx")
DOCX = sys.argv[1]

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"

# 字体由 math_fonts 跨平台查找；Linux 替代字体与宋体/Times 字宽略有差别，推算结果会有少量偏差
_song_path, _song_idx = find_font("songti")
_times_path, _times_idx = find_font("serif")
SONG = ImageFont.truetype(_song_path, 1000, index=_song_idx)
TIMES = ImageFont.truetype(_times_path, 1000, index=_times_idx)


def ch_w(ch):
    """字符宽度（em）"""
    f = SONG if ord(ch) > 0x2E80 else TIMES
    return f.getlength(ch) / 1000.0


def text_em(s):
    return sum(ch_w(c) for c in s)


with zipfile.ZipFile(DOCX) as z:
    xml = z.read("word/document.xml").decode("utf-8")
    media = {n: z.read(n) for n in z.namelist() if n.startswith("word/media/")}

root = ET.fromstring(xml)
body = root.find(W + "body")

sect = root.find(".//" + W + "sectPr")
pgsz, pmar = sect.find(W + "pgSz"), sect.find(W + "pgMar")
pg_h = int(pgsz.get(W + "h"))
margin = int(pmar.get(W + "top")) + int(pmar.get(W + "bottom"))
printable = (int(pgsz.get(W + "w")) - int(pmar.get(W + "left")) - int(pmar.get(W + "right"))) * 635
CAPACITY = pg_h - margin  # twips

print(f"页高 {pg_h} twips，四边 {pmar.get(W + 'top')}，可用高度 {CAPACITY} twips = {CAPACITY/567:.2f} cm")


def para_h(p):
    pPr = p.find(W + "pPr")
    before = after = 0
    line = 240
    rule = "auto"
    left = right = 0
    if pPr is not None:
        sp = pPr.find(W + "spacing")
        if sp is not None:
            before = int(sp.get(W + "before") or 0)
            after = int(sp.get(W + "after") or 0)
            line = int(sp.get(W + "line") or 240)
            rule = sp.get(W + "lineRule") or "auto"
        ind = pPr.find(W + "ind")
        if ind is not None:
            left = int(ind.get(W + "left") or 0)
            right = int(ind.get(W + "right") or 0)

    # 字号取首个 run 的 sz，缺省 10.5pt
    sz_pt = 10.5
    r = p.find(W + "r")
    if r is not None:
        rPr = r.find(W + "rPr")
        if rPr is not None and rPr.find(W + "sz") is not None:
            sz_pt = int(rPr.find(W + "sz").get(W + "val")) / 2

    txt = "".join(t.text or "" for t in p.iter(W + "t"))
    avail_twips = printable / 635 - left - right
    if txt:
        width_twips = text_em(txt) * sz_pt * 20
        lines = max(1, int(width_twips // avail_twips) + (1 if width_twips % avail_twips else 0))
    else:
        lines = 1

    if rule == "exact":
        lh = line
    else:
        lh = line / 240.0 * 1.2 * sz_pt * 20

    # 段落内含图（居中插图）时按图高计
    h_draw = 0
    for ext in p.iter(WP + "extent"):
        cy = int(ext.get("cy")) / 635
        h_draw = max(h_draw, cy)

    return before + max(lines * lh, h_draw) + after, txt


def table_h(tbl):
    grid = tbl.find(W + "tblGrid")
    cols = [int(g.get(W + "w")) for g in grid.findall(W + "gridCol")]
    total = 0
    for tr in tbl.findall(W + "tr"):
        row_h = 0
        for idx, tc in enumerate(tr.findall(W + "tc")):
            # 行高 = max(文字块高, 图高) + 上下单元格边距，不能相加
            text_h = 0
            for p in tc.findall(W + "p"):
                ph, txt = para_h(p)
                text_h += ph
            img_h = 0
            for ext in tc.iter(WP + "extent"):
                img_h += int(ext.get("cy")) / 635
            h = max(text_h, img_h) + 180  # 上下单元格边距
            row_h = max(row_h, h)
        total += row_h
    return total


items = []
for ch in body:
    if ch.tag == W + "sectPr":
        continue
    if ch.tag == W + "p":
        h, txt = para_h(ch)
        label = ("图" if ch.find(".//" + W + "drawing") is not None else "") + txt[:26]
        pPr = ch.find(W + "pPr")
        keep = pPr is not None and pPr.find(W + "keepNext") is not None
        brk = pPr is not None and pPr.find(W + "pageBreakBefore") is not None
    elif ch.tag == W + "tbl":
        h = table_h(ch)
        label = "[表格]"
        keep = False
        brk = False
    else:
        continue
    items.append((round(h), label, keep, brk))

pages = []
cur = 0.0
cur_items = []
i = 0
while i < len(items):
    h, label, keep, brk = items[i]
    # 计算以本项开头的“不可拆组”高度
    grp = h
    j = i
    while items[j][2] and j + 1 < len(items):
        j += 1
        grp += items[j][0]
    if (brk and cur > 1) or (cur + grp > CAPACITY and cur > 1):
        pages.append((cur, cur_items))
        cur, cur_items = 0.0, []
    cur += h
    cur_items.append((h, label))
    i += 1
pages.append((cur, cur_items))

for i, (used, items) in enumerate(pages, 1):
    print(f"\n第 {i} 页：占用 {used/567:.1f} / {CAPACITY/567:.1f} cm  余 {round((CAPACITY-used)/567,1)} cm")
    for h, lab in items:
        print(f"   {h:>5} tw  {lab}")
print(f"\n合计 {len(pages)} 页")
