# -*- coding: utf-8 -*-
"""
Polya 4-Step Problem-Solving Panorama Diagram Renderer (2600 x 2160 px, 300 DPI)
Upgraded with:
1. Mini Graphical Legend Bar (real dashed lines, angle arcs, shaded triangles, tick marks)
2. Target Highlight (outward dimension bracket + capsule badge `AB = ?`)
3. Adaptive Narrow-Angle (<25°) Sector Fill + Leader Line annotation (e.g. ∠4)
4. White Halo Stroke (`draw_halo_text`) + Outward Normal / Bisector Auto-Avoidance (`smart_vertex_pos`)
"""
import shutil
import math
from PIL import Image, ImageDraw, ImageFont

FONT_ITALIC_PATH = "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"
FONT_REGULAR_PATH = "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
FONT_SONGTI_PATH = "/System/Library/Fonts/Supplemental/Songti.ttc"

_FONT_CACHE = {}

def get_font(kind="italic", size=40):
    key = (kind, int(size))
    if key not in _FONT_CACHE:
        if kind == "italic":
            _FONT_CACHE[key] = ImageFont.truetype(FONT_ITALIC_PATH, int(size))
        elif kind == "regular":
            _FONT_CACHE[key] = ImageFont.truetype(FONT_REGULAR_PATH, int(size))
        else:
            _FONT_CACHE[key] = ImageFont.truetype(FONT_SONGTI_PATH, int(size))
    return _FONT_CACHE[key]


ROMAN_WORDS = {"Rt", "tan", "sin", "cos"}

def tokenize_str_runs(s):
    runs = []
    i = 0
    n = len(s)
    while i < n:
        matched_word = None
        for w in ROMAN_WORDS:
            if s.startswith(w, i):
                end_i = i + len(w)
                if w == "Rt" or end_i == n or not s[end_i].isalpha():
                    matched_word = w
                    break
        if matched_word:
            runs.append((matched_word, "regular"))
            i += len(matched_word)
            continue

        ch = s[i]
        if ch.isascii() and ch.isalpha():
            j = i + 1
            while j < n and s[j].isascii() and s[j].isalpha():
                if any(s.startswith(w, j) for w in ROMAN_WORDS):
                    break
                j += 1
            runs.append((s[i:j], "italic"))
            i = j
        elif ch.isascii() and (ch.isdigit() or ch in "+=-():.,?"):
            j = i + 1
            while j < n and s[j].isascii() and (s[j].isdigit() or s[j] in "+=-():.,?"):
                j += 1
            runs.append((s[i:j], "regular"))
            i = j
        elif ch in "°·•":
            runs.append((ch, "regular"))
            i += 1
        else:
            j = i + 1
            while (
                j < n
                and not (s[j].isascii() and (s[j].isalpha() or s[j].isdigit() or s[j] in "+=-():.,?"))
                and s[j] not in "°·•"
            ):
                j += 1
            runs.append((s[i:j], "songti"))
            i = j
    return runs


def measure_nodes(draw, nodes, base_size=40):
    if isinstance(nodes, str):
        nodes = [("str", nodes)]
    items = []
    total_w = 0.0
    max_top = base_size * 0.55
    max_bot = base_size * 0.55

    for node in nodes:
        kind = node[0]
        if kind == "str":
            runs = tokenize_str_runs(node[1])
            for txt, fkind in runs:
                fnt = get_font(fkind, base_size)
                bb = draw.textbbox((0, 0), txt, font=fnt, anchor="lm")
                w = bb[2] - bb[0]
                items.append(("run", txt, fnt, w, None, False))
                total_w += w
        elif kind == "cstr":
            runs = tokenize_str_runs(node[1])
            col = node[2]
            uline = node[3] if len(node) > 3 else False
            for txt, fkind in runs:
                fnt = get_font(fkind, base_size)
                bb = draw.textbbox((0, 0), txt, font=fnt, anchor="lm")
                w = bb[2] - bb[0]
                items.append(("run", txt, fnt, w, col, uline))
                total_w += w
        elif kind == "arrow":
            w = base_size * 0.85
            col = node[1] if len(node) > 1 else None
            items.append(("arrow", w, base_size, col))
            total_w += w
        elif kind == "space":
            w = node[1]
            items.append(("space", w))
            total_w += w
        elif kind == "sup":
            sup_size = max(int(base_size * 0.65), 20)
            w, _, _, sub_items = measure_nodes(draw, node[1], base_size=sup_size)
            dy = -base_size * 0.34
            items.append(("offset", w, dy, sup_size, sub_items))
            total_w += w + 2
            max_top = max(max_top, base_size * 0.34 + sup_size * 0.55)
        elif kind == "sub":
            sub_size = max(int(base_size * 0.62), 20)
            w, _, _, sub_items = measure_nodes(draw, node[1], base_size=sub_size)
            dy = base_size * 0.28
            items.append(("offset", w, dy, sub_size, sub_items))
            total_w += w + 2
            max_bot = max(max_bot, base_size * 0.28 + sub_size * 0.55)
        elif kind == "frac":
            frac_size = max(int(base_size * 0.88), 24)
            nw, ntop, nbot, n_items = measure_nodes(draw, node[1], base_size=frac_size)
            dw, dtop, dbot, d_items = measure_nodes(draw, node[2], base_size=frac_size)
            pad_x = 8
            fw = max(nw, dw) + pad_x * 2
            items.append(("frac", fw, nw, dw, frac_size, n_items, d_items, ntop, nbot, dtop, dbot))
            total_w += fw + 6
            max_top = max(max_top, ntop + nbot + 8)
            max_bot = max(max_bot, dtop + dbot + 8)
        elif kind == "sqrt":
            iw, itop, ibot, i_items = measure_nodes(draw, node[1], base_size=base_size)
            hook_w = base_size * 0.52
            pad_r = 6
            sw = hook_w + iw + pad_r
            items.append(("sqrt", sw, hook_w, iw, itop, ibot, base_size, i_items))
            total_w += sw + 4
            max_top = max(max_top, itop + 12)
            max_bot = max(max_bot, ibot + 6)

    return total_w, max_top, max_bot, items


def render_measured_items(draw, x, y_mid, items, fill, halo=False, halo_width=4):
    cx = x
    for it in items:
        ikind = it[0]
        if ikind == "run":
            _, txt, fnt, w, col, uline = it
            c_use = col or fill
            if halo:
                draw.text(
                    (cx, y_mid), txt, font=fnt, fill=c_use, anchor="lm",
                    stroke_width=halo_width, stroke_fill=(255, 255, 255)
                )
            else:
                draw.text((cx, y_mid), txt, font=fnt, fill=c_use, anchor="lm")
            if uline:
                uy = y_mid + 20
                draw_line_round(draw, (cx, uy), (cx + w, uy), width=3, fill=c_use)
            cx += w
        elif ikind == "arrow":
            _, w, bsize, col = it
            c_use = col or fill
            x1 = cx + w * 0.12
            x2 = cx + w * 0.88
            draw_line_round(draw, (x1, y_mid), (x2, y_mid), width=3, fill=c_use)
            draw_line_round(draw, (x2 - 10, y_mid - 7), (x2, y_mid), width=3, fill=c_use)
            draw_line_round(draw, (x2 - 10, y_mid + 7), (x2, y_mid), width=3, fill=c_use)
            cx += w
        elif ikind == "space":
            cx += it[1]
        elif ikind == "offset":
            _, w, dy, _, sub_items = it
            render_measured_items(draw, cx, y_mid + dy, sub_items, fill, halo=halo, halo_width=halo_width)
            cx += w + 2
        elif ikind == "frac":
            _, fw, nw, dw, frac_size, n_items, d_items, ntop, nbot, dtop, dbot = it
            cx += 3
            bar_y = y_mid
            draw_line_round(draw, (cx, bar_y), (cx + fw, bar_y), width=3, fill=fill)
            ny_mid = bar_y - nbot - 5
            nx = cx + (fw - nw) / 2.0
            render_measured_items(draw, nx, ny_mid, n_items, fill, halo=halo, halo_width=halo_width)
            dy_mid = bar_y + dtop + 7
            dx = cx + (fw - dw) / 2.0
            render_measured_items(draw, dx, dy_mid, d_items, fill, halo=halo, halo_width=halo_width)
            cx += fw + 3
        elif ikind == "sqrt":
            _, sw, hook_w, iw, itop, ibot, base_size, i_items = it
            cx += 2
            top_y = y_mid - itop - 6
            bot_y = y_mid + ibot - 2
            mid_y = y_mid + 2
            p0 = (cx, mid_y)
            p1 = (cx + hook_w * 0.38, bot_y)
            p2 = (cx + hook_w, top_y)
            p3 = (cx + hook_w + iw + 4, top_y)
            draw_line_round(draw, p0, p1, width=3, fill=fill)
            draw_line_round(draw, p1, p2, width=3, fill=fill)
            draw_line_round(draw, p2, p3, width=3, fill=fill)
            render_measured_items(draw, cx + hook_w + 2, y_mid, i_items, fill, halo=halo, halo_width=halo_width)
            cx += sw + 2


def draw_math_line(draw, xy, nodes, base_size=40, fill=(0, 0, 0), align="center", halo=False, halo_width=4):
    w, _, _, items = measure_nodes(draw, nodes, base_size=base_size)
    if align == "center":
        x0 = xy[0] - w / 2.0
    elif align == "left":
        x0 = xy[0]
    else:
        x0 = xy[0] - w
    y0 = xy[1]
    render_measured_items(draw, x0, y0, items, fill, halo=halo, halo_width=halo_width)
    return w


# =============================================================================
# Upgraded Geometric Primitives & Smart Annotations (Items 2, 3, 4, 5)
# =============================================================================

def draw_halo_text(draw, xy, text, font, fill=(0, 0, 0), anchor="mm", halo_col=(255, 255, 255), halo_width=5):
    """
    Item 4A: Draw geometric letters/numbers with a crisp white halo stroke so
    they never blur or clash with dashed lines or shaded triangles.
    """
    draw.text(
        xy, text, font=font, fill=fill, anchor=anchor,
        stroke_width=halo_width, stroke_fill=halo_col
    )


def smart_vertex_pos(vertex, neighbors, dist=42, angle_bias_deg=0.0):
    """
    Item 4B: Automatically compute the outward label position along the bisector
    of the largest external angular gap around `vertex`.
    """
    vx, vy = vertex
    angles = []
    for nb in neighbors:
        ang = math.degrees(math.atan2(nb[1] - vy, nb[0] - vx)) % 360.0
        angles.append(ang)
    angles.sort()
    if not angles:
        return (vx, vy - dist)
    best_gap = -1.0
    best_mid = 0.0
    m = len(angles)
    for i in range(m):
        a1 = angles[i]
        a2 = angles[(i + 1) % m]
        gap = (a2 - a1) % 360.0
        if gap > best_gap:
            best_gap = gap
            best_mid = (a1 + gap / 2.0) % 360.0
    rad = math.radians(best_mid + angle_bias_deg)
    return (vx + dist * math.cos(rad), vy + dist * math.sin(rad))


def draw_line_round(draw, p1, p2, width=7, fill=(0, 0, 0)):
    draw.line([p1, p2], fill=fill, width=width)
    r = width / 2.0
    for px, py in (p1, p2):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=fill)


def draw_down_arrow(draw, x, y1, y2, width=4, fill=(60, 90, 140)):
    draw_line_round(draw, (x, y1), (x, y2), width=width, fill=fill)
    draw_line_round(draw, (x - 9, y2 - 11), (x, y2), width=width, fill=fill)
    draw_line_round(draw, (x + 9, y2 - 11), (x, y2), width=width, fill=fill)


def draw_dashed(draw, p1, p2, dash=20, gap=14, width=6, fill=(0, 0, 0)):
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        end = min(pos + dash, dist)
        sx, sy = x1 + ux * pos, y1 + uy * pos
        ex, ey = x1 + ux * end, y1 + uy * end
        draw_line_round(draw, (sx, sy), (ex, ey), width=width, fill=fill)
        pos += dash + gap


def draw_tick_marks(draw, p1, p2, count=2, length=20, spacing=9, width=4, fill=(28, 62, 115)):
    mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux
    for i in range(count):
        offset = (i - (count - 1) / 2.0) * spacing
        cx, cy = mx + ux * offset, my + uy * offset
        q1 = (cx - nx * length / 2.0, cy - ny * length / 2.0)
        q2 = (cx + nx * length / 2.0, cy + ny * length / 2.0)
        draw_line_round(draw, q1, q2, width=width, fill=fill)


def draw_right_angle(draw, vertex, p1, p2, size=24, width=5, fill=(0, 0, 0)):
    vx, vy = vertex
    dx1, dy1 = p1[0] - vx, p1[1] - vy
    d1 = math.hypot(dx1, dy1)
    dx2, dy2 = p2[0] - vx, p2[1] - vy
    d2 = math.hypot(dx2, dy2)
    if d1 == 0 or d2 == 0:
        return
    u1x, u1y = dx1 / d1 * size, dy1 / d1 * size
    u2x, u2y = dx2 / d2 * size, dy2 / d2 * size
    q1 = (vx + u1x, vy + u1y)
    q2 = (vx + u1x + u2x, vy + u1y + u2y)
    q3 = (vx + u2x, vy + u2y)
    draw_line_round(draw, q1, q2, width=width, fill=fill)
    draw_line_round(draw, q2, q3, width=width, fill=fill)


def _get_angle_sweep(vertex, p1, p2):
    vx, vy = vertex
    a1 = math.degrees(math.atan2(p1[1] - vy, p1[0] - vx))
    a2 = math.degrees(math.atan2(p2[1] - vy, p2[0] - vx))
    if a1 > a2:
        a1, a2 = a2, a1
    if a2 - a1 > 180:
        a1, a2 = a2, a1 + 360
    return a1, a2


def draw_angle_sector(d_ov, vertex, p1, p2, radius=56, fill_rgba=(18, 108, 196, 48)):
    """
    Draws a semi-transparent colored sector on the RGBA overlay layer (`d_ov`).
    """
    vx, vy = vertex
    a1, a2 = _get_angle_sweep(vertex, p1, p2)
    pts = [(vx, vy)] + [
        (vx + radius * math.cos(math.radians(a1 + (a2 - a1) * i / 28)),
         vy + radius * math.sin(math.radians(a1 + (a2 - a1) * i / 28)))
        for i in range(29)
    ]
    d_ov.polygon(pts, fill=fill_rgba)


def draw_angle_arc(draw, vertex, p1, p2, radius=56, width=5, fill=(0, 0, 0)):
    vx, vy = vertex
    a1, a2 = _get_angle_sweep(vertex, p1, p2)
    pts = [
        (vx + radius * math.cos(math.radians(a1 + (a2 - a1) * i / 32)),
         vy + radius * math.sin(math.radians(a1 + (a2 - a1) * i / 32)))
        for i in range(33)
    ]
    for i in range(32):
        draw_line_round(draw, pts[i], pts[i + 1], width=width, fill=fill)


def draw_angle_label(
    draw, vertex, p1, p2, text, dist=82, fill=(0, 0, 0), size=36,
    angle_offset_deg=0.0, leader_vec=None
):
    """
    Item 3 & Item 4:
    - Renders numbered angle label (`1, 2, 3, 4`) with white halo (`draw_halo_text`).
    - If interior angle < 25° (narrow angle, e.g. ∠4 ≈ 19.1°) or `leader_vec` is given,
      draws a neat 2-segment leader line from the arc midpoint to an open exterior space!
    """
    vx, vy = vertex
    a1, a2 = _get_angle_sweep(vertex, p1, p2)
    span = abs(a2 - a1)
    amid = math.radians((a1 + a2) / 2.0 + angle_offset_deg)
    # Chord opening at label distance: 2 * dist * sin(span/2)
    chord_px = 2.0 * dist * math.sin(math.radians(span / 2.0))

    if chord_px < 30.0 or leader_vec is not None:
        # Start leader line near the arc midpoint
        r_start = dist - 14
        sx = vx + r_start * math.cos(amid)
        sy = vy + r_start * math.sin(amid)
        if leader_vec is None:
            dx1, dy1, dx2 = 22, -42, 24
        else:
            dx1, dy1, dx2 = leader_vec
        kx, ky = sx + dx1, sy + dy1
        ex, ey = kx + dx2, ky
        # White halo under leader line
        draw_line_round(draw, (sx, sy), (kx, ky), width=6, fill=(255, 255, 255))
        draw_line_round(draw, (kx, ky), (ex, ey), width=6, fill=(255, 255, 255))
        draw_line_round(draw, (sx, sy), (kx, ky), width=3, fill=fill)
        draw_line_round(draw, (kx, ky), (ex, ey), width=3, fill=fill)
        draw.ellipse([sx - 4, sy - 4, sx + 4, sy + 4], fill=fill)
        tx = ex + (16 if dx2 >= 0 else -16)
        ty = ey
        draw_halo_text(draw, (tx, ty), text, font=get_font("regular", size), fill=fill, anchor="mm", halo_width=5)
    else:
        lx = vx + dist * math.cos(amid)
        ly = vy + dist * math.sin(amid)
        draw_halo_text(draw, (lx, ly), text, font=get_font("regular", size), fill=fill, anchor="mm", halo_width=5)


def draw_target_highlight(draw, d_ov, p1, p2, offset=66, col=(20, 135, 65)):
    """
    Item 2: Prominent Target Highlight along target edge `AB` (`AB = ?`).
    Draws an outward dimension bracket/dashed bow with end ticks and a green capsule badge `AB = ?`
    so the student immediately sees "what is given -> what is set -> what is asked".
    """
    x1, y1 = p1
    x2, y2 = p2
    mx = (x1 + x2) / 2.0
    by = max(y1, y2) + offset

    # Capsule box for `AB = ?`
    cap_w, cap_h = 156, 46
    cap_box = [mx - cap_w / 2, by - cap_h / 2, mx + cap_w / 2, by + cap_h / 2]
    if d_ov is not None:
        d_ov.rounded_rectangle(
            cap_box, radius=12,
            fill=(232, 248, 238, 255),
            outline=(20, 135, 65, 255),
            width=3
        )

    # End drop ticks + dashed dimension lines on `draw`
    if draw is not None:
        # Left & right vertical ticks near p1 and p2
        draw_line_round(draw, (x1, y1 + 16), (x1, by), width=3, fill=col)
        draw_line_round(draw, (x2, y2 + 16), (x2, by), width=3, fill=col)
        # Left & right inward arrows/dashed segments to the capsule
        draw_dashed(draw, (x1, by), (mx - cap_w / 2 - 8, by), dash=14, gap=9, width=4, fill=col)
        draw_dashed(draw, (mx + cap_w / 2 + 8, by), (x2, by), dash=14, gap=9, width=4, fill=col)
        # Outward arrowheads at x1 and x2
        draw_line_round(draw, (x1, by), (x1 + 12, by - 7), width=3, fill=col)
        draw_line_round(draw, (x1, by), (x1 + 12, by + 7), width=3, fill=col)
        draw_line_round(draw, (x2, by), (x2 - 12, by - 7), width=3, fill=col)
        draw_line_round(draw, (x2, by), (x2 - 12, by + 7), width=3, fill=col)
        # Text inside capsule: `AB=?`
        draw_math_line(
            draw, (mx, by),
            [("cstr", "求AB=?", col)],
            base_size=32, fill=col, align="center"
        )


def draw_graphical_legend(draw, items, center_x=1927, y_mid=255):
    """
    Item 5: Graphical Miniature Legend Bar inside `[1365, 228, 2490, 282]`.
    Each item in `items` is a tuple: `(icon_type, icon_col, label_nodes)`
    where `icon_type` is one of:
    - `"arc1"`: single angle arc + subtle sector
    - `"arc2"`: double angle arc
    - `"dash"`: colored dashed line segment `╌╌╌`
    - `"tri"`: miniature shaded right triangle with colored outline
    - `"tick"`: segment with midpoint double tick marks `//`
    """
    icon_w = 36
    gap_icon_text = 6
    gap_between_items = 18
    base_size = 23

    measured = []
    total_w = 0.0
    for idx, (itype, icol, lnodes) in enumerate(items):
        tw, _, _, titems = measure_nodes(draw, lnodes, base_size=base_size)
        item_w = icon_w + gap_icon_text + tw
        measured.append((itype, icol, item_w, tw, titems))
        total_w += item_w
        if idx < len(items) - 1:
            total_w += gap_between_items

    cx = center_x - total_w / 2.0
    for itype, icol, item_w, tw, titems in measured:
        # Draw miniature graphical icon in `[cx, cx + icon_w]` centered at `y_mid`
        ix0 = cx + 2
        ix1 = cx + icon_w - 2
        imx = (ix0 + ix1) / 2.0
        if itype == "arc1":
            vx, vy = ix0 + 4, y_mid + 10
            p_top = (ix1 - 2, y_mid - 11)
            p_bot = (ix1, y_mid + 10)
            draw_line_round(draw, (vx, vy), p_top, width=3, fill=(90, 90, 90))
            draw_line_round(draw, (vx, vy), p_bot, width=3, fill=(90, 90, 90))
            draw_angle_arc(draw, (vx, vy), p_top, p_bot, radius=20, width=4, fill=icol)
        elif itype == "arc2":
            vx, vy = ix0 + 4, y_mid + 10
            p_top = (ix1 - 2, y_mid - 11)
            p_bot = (ix1, y_mid + 10)
            draw_line_round(draw, (vx, vy), p_top, width=3, fill=(90, 90, 90))
            draw_line_round(draw, (vx, vy), p_bot, width=3, fill=(90, 90, 90))
            draw_angle_arc(draw, (vx, vy), p_top, p_bot, radius=17, width=3, fill=icol)
            draw_angle_arc(draw, (vx, vy), p_top, p_bot, radius=23, width=3, fill=icol)
        elif itype == "dash":
            draw_dashed(draw, (ix0, y_mid), (ix1, y_mid), dash=9, gap=6, width=5, fill=icol)
        elif itype == "tri":
            t_pts = [(ix0 + 4, y_mid + 11), (ix1 - 4, y_mid + 11), (ix1 - 4, y_mid - 11)]
            fill_rgb = (
                int(icol[0] * 0.25 + 255 * 0.75),
                int(icol[1] * 0.25 + 255 * 0.75),
                int(icol[2] * 0.25 + 255 * 0.75),
            )
            draw.polygon(t_pts, fill=fill_rgb)
            draw_line_round(draw, t_pts[0], t_pts[1], width=3, fill=icol)
            draw_line_round(draw, t_pts[1], t_pts[2], width=3, fill=icol)
            draw_line_round(draw, t_pts[2], t_pts[0], width=3, fill=icol)
        elif itype == "tick":
            draw_line_round(draw, (ix0, y_mid), (ix1, y_mid), width=3, fill=(60, 60, 60))
            draw_tick_marks(draw, (ix0, y_mid), (ix1, y_mid), count=2, length=14, spacing=7, width=3, fill=icol)

        # Render label text
        render_measured_items(draw, cx + icon_w + gap_icon_text, y_mid, titems, fill=(20, 20, 20))
        cx += item_w + gap_between_items


def draw_dot(draw, p, r=8, fill=(0, 0, 0)):
    x, y = p
    draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


COL_BLACK = (20, 20, 20)
COL_RED = (205, 38, 38)
COL_BLUE = (18, 108, 196)
COL_GREEN = (20, 135, 65)
COL_ORANGE = (195, 85, 15)
COL_NAVY = (28, 62, 115)
COL_PURPLE = (102, 45, 145)


def make_common_layout(d_ov, pill1_x=(310, 1050), pill2_x=(225, 1135)):
    # Top-Left Card
    d_ov.rounded_rectangle([70, 140, 1290, 1020], radius=28, fill=(246, 249, 254, 255), outline=(185, 205, 232, 255), width=4)
    # Step 1 Box
    d_ov.rounded_rectangle([100, 165, 1260, 365], radius=18, fill=(255, 250, 240, 255), outline=(225, 145, 65, 255), width=3)
    d_ov.rounded_rectangle([120, 180, 415, 228], radius=12, fill=(220, 105, 20, 255))
    # Transition Pill 1
    d_ov.rounded_rectangle([pill1_x[0], 383, pill1_x[1], 425], radius=14, fill=(235, 242, 252, 255), outline=(140, 175, 220, 255), width=2)
    # Step 2 Box
    d_ov.rounded_rectangle([100, 445, 1260, 995], radius=18, fill=(255, 255, 255, 255), outline=(160, 188, 225, 255), width=3)
    d_ov.rounded_rectangle([120, 460, 415, 508], radius=12, fill=(28, 82, 158, 255))
    # Sub-box 2A
    d_ov.rounded_rectangle([125, 524, 1235, 606], radius=14, fill=(255, 244, 244, 255), outline=(215, 75, 75, 255), width=2)
    # Transition Pill 2
    d_ov.rounded_rectangle([pill2_x[0], 626, pill2_x[1], 668], radius=14, fill=(254, 232, 232, 255), outline=(205, 38, 38, 255), width=2)
    # Sub-boxes 2B-Left & 2B-Right
    d_ov.rounded_rectangle([125, 710, 662, 972], radius=16, fill=(232, 244, 254, 255), outline=(18, 108, 196, 255), width=3)
    d_ov.rounded_rectangle([175, 725, 610, 771], radius=10, fill=(18, 108, 196, 255))
    d_ov.rounded_rectangle([698, 710, 1235, 972], radius=16, fill=(254, 238, 224, 255), outline=(205, 95, 20, 255), width=3)
    d_ov.rounded_rectangle([745, 725, 1190, 771], radius=10, fill=(205, 95, 20, 255))

    # Top-Right Figure Box & Legend Pill
    d_ov.rounded_rectangle([1325, 140, 2530, 1020], radius=28, fill=(255, 255, 255, 255), outline=(220, 226, 234, 255), width=3)
    d_ov.rounded_rectangle([1345, 226, 2510, 282], radius=14, fill=(246, 248, 252, 255), outline=(215, 222, 232, 255), width=2)

    # Step 3 Box
    d_ov.rounded_rectangle([70, 1045, 2530, 1765], radius=26, fill=(250, 251, 253, 255), outline=(205, 215, 228, 255), width=3)
    d_ov.rounded_rectangle([105, 1068, 425, 1124], radius=14, fill=(42, 65, 98, 255))
    d_ov.rounded_rectangle([110, 1258, 232, 1310], radius=10, fill=(254, 230, 230, 255), outline=COL_RED, width=2)
    d_ov.rounded_rectangle([110, 1414, 232, 1466], radius=10, fill=(225, 240, 254, 255), outline=COL_BLUE, width=2)
    d_ov.rounded_rectangle([110, 1614, 232, 1666], radius=10, fill=(254, 235, 218, 255), outline=COL_ORANGE, width=2)

    # Step 4 Box
    d_ov.rounded_rectangle([70, 1795, 2530, 2115], radius=26, fill=(248, 245, 254, 255), outline=(185, 165, 220, 255), width=3)
    d_ov.rounded_rectangle([105, 1817, 425, 1871], radius=14, fill=(102, 45, 145, 255))


def get_fig_points():
    # Shifted oy slightly up to 895 so `求AB=?` target highlight sits comfortably inside [1325, 140, 2530, 1020]
    ox, oy = 1445.0, 895.0
    scale = 138.0
    s3 = math.sqrt(3.0)
    s23 = math.sqrt(2.0 / 3.0)
    def pt(x, y):
        return (ox + x * scale, oy - y * scale)
    pA = pt(0.0, 0.0)
    pB = pt(4.0 * s3, 0.0)
    pC = pt(4.0 / s3, 4.0 * s23)
    pD = pt(8.0 / s3, 2.0 * s23)
    pE = pt(3.0 / s3, 3.0 * s23)
    return pt, pA, pB, pC, pD, pE


def draw_common_headers_and_step1(draw):
    draw_math_line(draw, (267, 204), [("str", "第一步：理解题意")], base_size=31, fill=(255, 255, 255), align="center")
    draw_math_line(
        draw, (118, 268),
        [
            ("cstr", "•题干圈画：", COL_ORANGE),
            ("str", "Rt△ABC中，∠C=90°，"),
            ("cstr", "中线AD（CD=BD）", COL_BLUE, True),
            ("str", "，"),
            ("cstr", "∠1=∠2", COL_BLUE, True),
            ("str", "，AE=3，CE=1，求AB。"),
        ],
        base_size=28, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (118, 332),
        [
            ("cstr", "•思维痛点：", COL_RED),
            ("str", "∠2在Rt△ABC中，但"),
            ("cstr", "∠1所在的△ADE无直角", COL_RED),
            ("arrow", COL_RED),
            ("str", "缺直角载体，无法直接相似！"),
        ],
        base_size=28, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (267, 484), [("str", "第二步：拟订计划")], base_size=31, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (1927, 184), [("str", "【解题图示】")], base_size=36, fill=COL_NAVY, align="center")
    draw_math_line(draw, (265, 1096), [("str", "第三步：实施计划")], base_size=31, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (265, 1844), [("str", "第四步：回顾反思")], base_size=31, fill=(255, 255, 255), align="center")


def draw_method1():
    """
    方法一：过点D作DH⊥AB于点H（外角导角+双直角三角形相似）
    Demonstrates all 4 geometric diagram upgrades:
    - Item 2: Target Highlight (`求AB=?`) below AB
    - Item 3: Narrow-Angle (<25°) Sector Fill + Leader Line for ∠4 (∠EDC ≈ 19.1°)
    - Item 4: White Halo Stroke (`draw_halo_text`) + Auto-Avoidance Vertex Placement (`smart_vertex_pos`)
    - Item 5: Graphical Miniature Legend Bar (`arc1`, `arc2`, `dash`, `tri`)
    """
    W, H = 2600, 2160
    base = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_ov = ImageDraw.Draw(ov)

    make_common_layout(d_ov, pill1_x=(330, 1030), pill2_x=(225, 1135))

    pt, pA, pB, pC, pD, pE = get_fig_points()
    pH = (pD[0], pA[1])

    # Shaded similar right triangles
    d_ov.polygon([pA, pD, pH], fill=(254, 228, 208, 170))
    d_ov.polygon([pD, pC, pE], fill=(254, 228, 208, 170))
    d_ov.polygon([pB, pD, pH], fill=(215, 236, 252, 160))

    # Colored semi-transparent angle sectors (especially helpful for narrow ∠4!)
    draw_angle_sector(d_ov, pD, pE, pA, radius=56, fill_rgba=(18, 108, 196, 42))
    draw_angle_sector(d_ov, pB, pC, pA, radius=56, fill_rgba=(18, 108, 196, 42))
    draw_angle_sector(d_ov, pA, pD, pB, radius=82, fill_rgba=(205, 38, 38, 38))
    draw_angle_sector(d_ov, pD, pC, pE, radius=74, fill_rgba=(205, 38, 38, 65))

    # Target Highlight capsule on overlay
    draw_target_highlight(None, d_ov, pA, pB, offset=72, col=COL_GREEN)

    img = Image.alpha_composite(base, ov).convert("RGB")
    draw = ImageDraw.Draw(img)

    draw_math_line(
        draw, (W // 2, 72),
        [("str", "方法一：过点D作DH⊥AB于点H（外角导角+双直角三角形相似）")],
        base_size=50, fill=COL_BLACK, align="center"
    )
    draw_common_headers_and_step1(draw)

    cx_card = 680
    draw_line_round(draw, (cx_card, 365), (cx_card, 383), width=4, fill=COL_NAVY)
    draw_down_arrow(draw, cx_card, 425, 445, width=4, fill=COL_NAVY)
    draw_math_line(
        draw, (cx_card, 404),
        [("str", "突破口：盯住含∠1的△ABD外角∠ADC转移等角")],
        base_size=29, fill=COL_NAVY, align="center"
    )

    # Step 2 Content
    draw_math_line(
        draw, (680, 565),
        [
            ("cstr", "【1.导角】", COL_RED),
            ("str", "利用△ABD外角∠ADC消去"),
            ("cstr", "∠1、∠2", COL_BLUE),
            ("arrow", COL_RED),
            ("cstr", "转移得新等角∠3=∠4（红双弧）", COL_RED),
        ],
        base_size=31, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 606), (cx_card, 626), width=4, fill=COL_RED)
    draw_math_line(
        draw, (cx_card, 647),
        [
            ("cstr", "【2.作高】", COL_RED),
            ("str", "给∠3补直角并利用中点D"),
            ("arrow", COL_RED),
            ("cstr", "过点D作DH⊥AB于点H", COL_RED),
        ],
        base_size=29, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 668), (cx_card, 688), width=4, fill=COL_RED)
    draw_line_round(draw, (393, 688), (967, 688), width=4, fill=COL_RED)
    draw_down_arrow(draw, 393, 688, 710, width=4, fill=COL_BLUE)
    draw_down_arrow(draw, 967, 688, 710, width=4, fill=COL_ORANGE)

    # Left Branch
    draw_math_line(draw, (393, 748), [("str", "计划一：蓝区母子A字相似")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (393, 815), [("str", "模型："), ("cstr", "中点D+公共角∠2+双直角", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 875), [("str", "目的：消去垂足H带来的未知线段")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 935), [("str", "策略：设CD=BD=x，"), ("cstr", "表出BH、DH", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")

    # Right Branch
    draw_math_line(draw, (967, 748), [("str", "计划二：橙区异侧双直角相似")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (967, 815), [("str", "模型："), ("cstr", "新等角∠3=∠4+双直角", COL_ORANGE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 875), [("str", "目的：把已知边CE=1与参数x挂钩")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 935), [("str", "策略：列直角边比例式"), ("arrow", COL_GREEN), ("cstr", "求x得AB", COL_GREEN)], base_size=30, fill=COL_BLACK, align="center")

    draw_line_round(draw, (662, 845), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 837), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 853), (698, 845), width=4, fill=COL_GREEN)

    # Item 5: Graphical Miniature Legend Bar
    draw_graphical_legend(
        draw,
        [
            ("arc1", COL_BLUE, [("cstr", "∠1=∠2：", COL_BLUE), ("str", "已知等角")]),
            ("arc2", COL_RED, [("cstr", "∠3=∠4：", COL_RED), ("str", "外角导出角")]),
            ("dash", COL_RED, [("cstr", "DH⊥AB：", COL_RED), ("str", "辅助高线")]),
            ("tri", COL_ORANGE, [("cstr", "橙/蓝区：", COL_ORANGE), ("str", "相似Rt△")]),
        ],
        center_x=1927, y_mid=254
    )

    # Geometric Figure Edges
    draw_line_round(draw, pA, pB, width=7, fill=COL_BLACK)
    draw_line_round(draw, pB, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pD, width=6, fill=COL_BLACK)
    draw_line_round(draw, pD, pE, width=6, fill=COL_BLACK)
    draw_right_angle(draw, pC, pE, pD, size=24, width=5, fill=COL_BLACK)

    draw_tick_marks(draw, pC, pD, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)
    draw_tick_marks(draw, pD, pB, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)

    draw_dashed(draw, pD, pH, dash=18, gap=12, width=6, fill=COL_RED)
    draw_right_angle(draw, pH, pD, pA, size=24, width=5, fill=COL_RED)

    # Numbered Angles (with narrow-angle leader line on ∠4!)
    draw_angle_arc(draw, pD, pE, pA, radius=56, width=5, fill=COL_BLUE)
    draw_angle_label(draw, pD, pE, pA, "1", dist=82, fill=COL_BLUE, size=36)
    draw_angle_arc(draw, pB, pC, pA, radius=56, width=5, fill=COL_BLUE)
    draw_angle_label(draw, pB, pC, pA, "2", dist=82, fill=COL_BLUE, size=36)

    draw_angle_arc(draw, pA, pD, pB, radius=76, width=4, fill=COL_RED)
    draw_angle_arc(draw, pA, pD, pB, radius=85, width=4, fill=COL_RED)
    draw_angle_label(draw, pA, pD, pB, "3", dist=112, fill=COL_RED, size=36)

    draw_angle_arc(draw, pD, pC, pE, radius=66, width=4, fill=COL_RED)
    draw_angle_arc(draw, pD, pC, pE, radius=75, width=4, fill=COL_RED)
    # ∠4 is ~19.1° (<25°), so `draw_angle_label` uses a leader line into upper-right open space!
    draw_angle_label(draw, pD, pC, pE, "4", dist=70, fill=COL_RED, size=36, leader_vec=(22, -48, 24))

    # Item 2: Target Highlight on AB
    draw_target_highlight(draw, None, pA, pB, offset=72, col=COL_GREEN)

    for p in [pA, pB, pC, pD, pE]:
        draw_dot(draw, p, r=8, fill=COL_BLACK)
    draw_dot(draw, pH, r=8, fill=COL_RED)

    # Item 4: Vertex & Edge Labels with White Halo Stroke + Auto-Avoidance
    f_lbl = get_font("italic", 52)
    f_num = get_font("regular", 40)
    f_var = get_font("italic", 42)

    draw_halo_text(draw, smart_vertex_pos(pA, [pC, pD, pB], dist=42), "A", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pB, [pC, pA], dist=42), "B", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pC, [pA, pB], dist=44), "C", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pD, [pC, pE, pA, pH, pB], dist=44), "D", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pE, [pC, pD, pA], dist=42), "E", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, (pH[0], pH[1] + 35), "H", font=f_lbl, fill=COL_RED)

    draw_halo_text(draw, ((pA[0] + pE[0]) / 2 - 34, (pA[1] + pE[1]) / 2 - 12), "3", font=f_num, fill=COL_BLACK)
    draw_halo_text(draw, ((pE[0] + pC[0]) / 2 - 30, (pE[1] + pC[1]) / 2 - 12), "1", font=f_num, fill=COL_RED)
    draw_halo_text(draw, ((pC[0] + pD[0]) / 2 + 36, (pC[1] + pD[1]) / 2 - 22), "x", font=f_var, fill=COL_RED)
    draw_halo_text(draw, ((pD[0] + pB[0]) / 2 + 36, (pD[1] + pB[1]) / 2 - 22), "x", font=f_var, fill=COL_BLUE)

    # Step 3 Content
    draw_math_line(
        draw, (115, 1182),
        [
            ("str", "解：过点D作DH⊥AB于点H，设CD=BD=x，则AC=4，BC=2x，AB="),
            ("sqrt", [("str", "16+4x"), ("sup", "2")]),
            ("str", "。"),
        ],
        base_size=45, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1284), [("str", "导角")], base_size=32, fill=COL_RED, align="center")
    draw_math_line(
        draw, (252, 1284),
        [
            ("str", "①∵∠ADC=∠2+∠3=∠1+∠4，且∠1=∠2  ∴"),
            ("cstr", "∠3=∠4", COL_RED),
            ("str", "。"),
        ],
        base_size=45, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1440), [("str", "表边")], base_size=32, fill=COL_BLUE, align="center")
    draw_math_line(
        draw, (252, 1440),
        [
            ("str", "②∵DH⊥AB，∠C=90°  ∴"),
            ("cstr", "Rt△BDH∽Rt△BAC", COL_BLUE),
            ("str", "  ∴"),
            ("frac", [("str", "BH")], [("str", "BC")]),
            ("str", "="),
            ("frac", [("str", "DH")], [("str", "AC")]),
            ("str", "="),
            ("frac", [("str", "BD")], [("str", "AB")]),
            ("str", "，得BH="),
            ("frac", [("str", "2x"), ("sup", "2")], [("str", "AB")]),
            ("str", "，DH="),
            ("frac", [("str", "4x")], [("str", "AB")]),
            ("str", "，AH=AB-BH="),
            ("frac", [("str", "16+2x"), ("sup", "2")], [("str", "AB")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1640), [("str", "列式")], base_size=32, fill=COL_ORANGE, align="center")
    draw_math_line(
        draw, (252, 1640),
        [
            ("str", "③∵∠AHD=∠C=90°，∠3=∠4  ∴"),
            ("cstr", "Rt△ADH∽Rt△DCE", COL_ORANGE),
            ("str", "  ∴"),
            ("frac", [("str", "AH")], [("str", "DH")]),
            ("str", "="),
            ("frac", [("str", "CD")], [("str", "CE")]),
            ("str", "，即"),
            ("frac", [("str", "16+2x"), ("sup", "2")], [("str", "4x")]),
            ("str", "="),
            ("frac", [("str", "x")], [("str", "1")]),
            ("str", "，解得x"),
            ("sup", "2"),
            ("str", "=8  ∴"),
            ("cstr", "AB=", COL_GREEN),
            ("sqrt", [("str", "16+32")]),
            ("cstr", "=4", COL_GREEN),
            ("sqrt", [("str", "3")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )

    # Step 4 Content
    draw_math_line(
        draw, (115, 1920),
        [
            ("cstr", "•解题套路", COL_PURPLE),
            ("str", "：遇斜三角形孤立等角"),
            ("arrow", COL_PURPLE),
            ("cstr", "①借外角转移等角", COL_RED),
            ("arrow", COL_PURPLE),
            ("cstr", "②作垂线补直角", COL_BLUE),
            ("arrow", COL_PURPLE),
            ("cstr", "③设中点参数x列双相似方程", COL_GREEN),
            ("str", "。"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 1988),
        [
            ("cstr", "•方法迁移", COL_PURPLE),
            ("str", "：①"),
            ("cstr", "一线三等角（K字相似）", COL_RED),
            ("str", "（外角导角的共线特例）；②"),
            ("cstr", "矩形折叠、圆周角导角求线段长", COL_ORANGE),
            ("str", "；"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 2055),
        [
            ("str", "  ③"),
            ("cstr", "变通思路", COL_BLUE),
            ("str", "：若不转移∠1，可直接过点E作EF⊥AD构造含∠1的Rt△EFD求解（见方法二、三）。"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )

    out_path1 = "/Users/xionghaoran/Desktop/test/第6题_方法一_波利亚四步法样图.png"
    out_path2 = "/Users/xionghaoran/Desktop/test/第6题_方法一_作DH垂直AB双相似法.png"
    img.save(out_path1, dpi=(300, 300))
    shutil.copyfile(out_path1, out_path2)
    print("Saved:", out_path1, "and", out_path2)


def draw_method2():
    """
    方法二：过点E作EF⊥AD于点F（等面积法+勾股定理+直角三角形相似）
    """
    W, H = 2600, 2160
    base = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_ov = ImageDraw.Draw(ov)

    make_common_layout(d_ov, pill1_x=(285, 1075), pill2_x=(235, 1125))

    pt, pA, pB, pC, pD, pE = get_fig_points()
    dx_ad, dy_ad = pD[0] - pA[0], pD[1] - pA[1]
    L2_ad = dx_ad**2 + dy_ad**2
    tF = ((pE[0] - pA[0]) * dx_ad + (pE[1] - pA[1]) * dy_ad) / L2_ad
    pF = (pA[0] + tF * dx_ad, pA[1] + tF * dy_ad)

    # Shade △ADE (Blue area) and Rt△EFD (Orange right triangle)
    d_ov.polygon([pA, pF, pE], fill=(215, 236, 252, 145))
    d_ov.polygon([pE, pF, pD], fill=(254, 228, 208, 185))
    draw_angle_sector(d_ov, pD, pE, pA, radius=56, fill_rgba=(18, 108, 196, 42))
    draw_angle_sector(d_ov, pB, pC, pA, radius=56, fill_rgba=(18, 108, 196, 42))
    draw_target_highlight(None, d_ov, pA, pB, offset=65, col=COL_GREEN)

    img = Image.alpha_composite(base, ov).convert("RGB")
    draw = ImageDraw.Draw(img)

    draw_math_line(
        draw, (W // 2, 72),
        [("str", "方法二：过点E作EF⊥AD于点F（等面积法+勾股定理+直角三角形相似）")],
        base_size=50, fill=COL_BLACK, align="center"
    )
    draw_common_headers_and_step1(draw)

    cx_card = 680
    draw_line_round(draw, (cx_card, 365), (cx_card, 383), width=4, fill=COL_NAVY)
    draw_down_arrow(draw, cx_card, 425, 445, width=4, fill=COL_NAVY)
    draw_math_line(
        draw, (cx_card, 404),
        [("str", "突破口：不转移∠1，直接作垂线把∠1放进直角三角形中")],
        base_size=29, fill=COL_NAVY, align="center"
    )

    # Step 2 Content
    draw_math_line(
        draw, (680, 565),
        [
            ("cstr", "【1.造直角】", COL_RED),
            ("str", "既然∠1缺直角载体"),
            ("arrow", COL_RED),
            ("cstr", "过点E作EF⊥AD于点F，构造含∠1的Rt△EFD", COL_RED),
        ],
        base_size=30, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 606), (cx_card, 626), width=4, fill=COL_RED)
    draw_math_line(
        draw, (cx_card, 647),
        [
            ("cstr", "【2.求高与直角边】", COL_RED),
            ("str", "设CD=BD=x，先求Rt△EFD的两条直角边"),
            ("cstr", "EF与DF", COL_BLUE),
        ],
        base_size=29, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 668), (cx_card, 688), width=4, fill=COL_RED)
    draw_line_round(draw, (393, 688), (967, 688), width=4, fill=COL_RED)
    draw_down_arrow(draw, 393, 688, 710, width=4, fill=COL_BLUE)
    draw_down_arrow(draw, 967, 688, 710, width=4, fill=COL_ORANGE)

    # Left Branch
    draw_math_line(draw, (393, 748), [("str", "计划一：等面积法求高EF")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (393, 815), [("str", "模型："), ("cstr", "△ADE的双底双高面积模型", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 875), [("str", "目的：求新构造的斜边高EF")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 935), [("str", "策略：以AE为底、CD为高"), ("arrow", COL_BLUE), ("cstr", "表出EF", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")

    # Right Branch
    draw_math_line(draw, (967, 748), [("str", "计划二：橙区Rt△EFD相似")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (967, 815), [("str", "模型："), ("cstr", "已知等角∠1=∠2+双直角", COL_ORANGE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 875), [("str", "目的：由勾股定理用x表出DF")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 935), [("str", "策略：Rt△EFD∽Rt△ACB"), ("arrow", COL_GREEN), ("cstr", "求x得AB", COL_GREEN)], base_size=30, fill=COL_BLACK, align="center")

    draw_line_round(draw, (662, 845), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 837), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 853), (698, 845), width=4, fill=COL_GREEN)

    # Item 5: Graphical Legend Bar
    draw_graphical_legend(
        draw,
        [
            ("arc1", COL_BLUE, [("cstr", "∠1=∠2：", COL_BLUE), ("str", "已知等角")]),
            ("dash", COL_RED, [("cstr", "EF⊥AD：", COL_RED), ("str", "构造高线")]),
            ("tri", COL_ORANGE, [("cstr", "橙区Rt△EFD：", COL_ORANGE), ("str", "含∠1的Rt△")]),
            ("tick", COL_NAVY, [("cstr", "CD=BD：", COL_NAVY), ("str", "中点等长")]),
        ],
        center_x=1927, y_mid=254
    )

    draw_line_round(draw, pA, pB, width=7, fill=COL_BLACK)
    draw_line_round(draw, pB, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pD, width=6, fill=COL_BLACK)
    draw_line_round(draw, pD, pE, width=6, fill=COL_BLACK)
    draw_right_angle(draw, pC, pE, pD, size=24, width=5, fill=COL_BLACK)
    draw_tick_marks(draw, pC, pD, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)
    draw_tick_marks(draw, pD, pB, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)

    draw_dashed(draw, pE, pF, dash=18, gap=12, width=6, fill=COL_RED)
    draw_right_angle(draw, pF, pE, pD, size=24, width=5, fill=COL_RED)

    draw_angle_arc(draw, pD, pE, pA, radius=56, width=5, fill=COL_BLUE)
    draw_angle_label(draw, pD, pE, pA, "1", dist=82, fill=COL_BLUE, size=36)
    draw_angle_arc(draw, pB, pC, pA, radius=56, width=5, fill=COL_BLUE)
    draw_angle_label(draw, pB, pC, pA, "2", dist=82, fill=COL_BLUE, size=36)

    draw_target_highlight(draw, None, pA, pB, offset=65, col=COL_GREEN)

    for p in [pA, pB, pC, pD, pE]:
        draw_dot(draw, p, r=8, fill=COL_BLACK)
    draw_dot(draw, pF, r=8, fill=COL_RED)

    f_lbl = get_font("italic", 52)
    f_num = get_font("regular", 40)
    f_var = get_font("italic", 42)
    draw_halo_text(draw, smart_vertex_pos(pA, [pC, pD, pB], dist=42), "A", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pB, [pC, pA], dist=42), "B", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pC, [pA, pB], dist=44), "C", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pD, [pC, pE, pA, pB], dist=44), "D", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pE, [pC, pD, pF, pA], dist=42), "E", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, (pF[0] + 12, pF[1] + 42), "F", font=f_lbl, fill=COL_RED)

    draw_halo_text(draw, ((pA[0] + pE[0]) / 2 - 34, (pA[1] + pE[1]) / 2 - 12), "3", font=f_num, fill=COL_BLUE)
    draw_halo_text(draw, ((pE[0] + pC[0]) / 2 - 30, (pE[1] + pC[1]) / 2 - 12), "1", font=f_num, fill=COL_BLUE)
    draw_halo_text(draw, ((pC[0] + pD[0]) / 2 + 36, (pC[1] + pD[1]) / 2 - 22), "x", font=f_var, fill=COL_BLUE)
    draw_halo_text(draw, ((pD[0] + pB[0]) / 2 + 36, (pD[1] + pB[1]) / 2 - 22), "x", font=f_var, fill=COL_BLUE)

    # Step 3 Content
    draw_math_line(
        draw, (115, 1182),
        [
            ("str", "解：过点E作EF⊥AD于点F，设CD=BD=x，则AC=4，BC=2x，AD="),
            ("sqrt", [("str", "16+x"), ("sup", "2")]),
            ("str", "，ED="),
            ("sqrt", [("str", "1+x"), ("sup", "2")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1284), [("str", "求高")], base_size=32, fill=COL_RED, align="center")
    draw_math_line(
        draw, (252, 1284),
        [
            ("str", "①由等面积法得S"),
            ("sub", "△ADE"),
            ("str", "="),
            ("frac", [("str", "1")], [("str", "2")]),
            ("str", "AE·CD="),
            ("frac", [("str", "1")], [("str", "2")]),
            ("str", "AD·EF  ∴"),
            ("cstr", "EF=", COL_RED),
            ("frac", [("str", "3x")], [("sqrt", [("str", "16+x"), ("sup", "2")])]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1440), [("str", "勾股")], base_size=32, fill=COL_BLUE, align="center")
    draw_math_line(
        draw, (252, 1440),
        [
            ("str", "②在Rt△EFD中，由勾股定理得"),
            ("cstr", "DF=", COL_BLUE),
            ("sqrt", [("str", "ED"), ("sup", "2"), ("str", "-EF"), ("sup", "2")]),
            ("str", "="),
            ("sqrt", [("str", "(1+x"), ("sup", "2"), ("str", ")-"), ("frac", [("str", "9x"), ("sup", "2")], [("str", "16+x"), ("sup", "2")])]),
            ("str", "="),
            ("frac", [("str", "4+x"), ("sup", "2")], [("sqrt", [("str", "16+x"), ("sup", "2")])]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1640), [("str", "相似")], base_size=32, fill=COL_ORANGE, align="center")
    draw_math_line(
        draw, (252, 1640),
        [
            ("str", "③∵∠EFD=∠C=90°，∠1=∠2  ∴"),
            ("cstr", "Rt△EFD∽Rt△ACB", COL_ORANGE),
            ("str", "  ∴"),
            ("frac", [("str", "EF")], [("str", "DF")]),
            ("str", "="),
            ("frac", [("str", "AC")], [("str", "BC")]),
            ("str", "，即"),
            ("frac", [("str", "3x")], [("str", "4+x"), ("sup", "2")]),
            ("str", "="),
            ("frac", [("str", "4")], [("str", "2x")]),
            ("str", "，得x"),
            ("sup", "2"),
            ("str", "=8  ∴"),
            ("cstr", "AB=4", COL_GREEN),
            ("sqrt", [("str", "3")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )

    # Step 4 Content
    draw_math_line(
        draw, (115, 1920),
        [
            ("cstr", "•解题套路", COL_PURPLE),
            ("str", "：遇斜三角形已知角∠1缺直角"),
            ("arrow", COL_PURPLE),
            ("cstr", "①直接作垂线造Rt△", COL_RED),
            ("arrow", COL_PURPLE),
            ("cstr", "②等面积法求高+勾股求邻边", COL_BLUE),
            ("arrow", COL_PURPLE),
            ("cstr", "③相似（或正切）列方程", COL_GREEN),
            ("str", "。"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 1988),
        [
            ("cstr", "•方法迁移", COL_PURPLE),
            ("str", "：①"),
            ("cstr", "求斜三角形内角的三角函数值", COL_RED),
            ("str", "（如网格作高求tan/sin）；②"),
            ("cstr", "已知三边或面积求内角关系", COL_ORANGE),
            ("str", "；"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 2055),
        [
            ("str", "  ③"),
            ("cstr", "计算优化", COL_BLUE),
            ("str", "：注意到分母"),
            ("sqrt", [("str", "16+x"), ("sup", "2")]),
            ("str", "（即AD）在比值中必然约掉，若用射影定理+平行分线段成比例可免去开根号（见方法三）！"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )

    out_path = "/Users/xionghaoran/Desktop/test/第6题_方法二_等面积勾股相似法.png"
    img.save(out_path, dpi=(300, 300))
    print("Saved:", out_path)


def draw_method3():
    """
    方法三：作CG⊥AD、EF⊥AD（射影定理+平行线分线段成比例+正切法）
    """
    W, H = 2600, 2160
    base = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_ov = ImageDraw.Draw(ov)

    make_common_layout(d_ov, pill1_x=(255, 1105), pill2_x=(165, 1195))

    pt, pA, pB, pC, pD, pE = get_fig_points()
    dx_ad, dy_ad = pD[0] - pA[0], pD[1] - pA[1]
    L2_ad = dx_ad**2 + dy_ad**2
    tF = ((pE[0] - pA[0]) * dx_ad + (pE[1] - pA[1]) * dy_ad) / L2_ad
    pF = (pA[0] + tF * dx_ad, pA[1] + tF * dy_ad)
    tG = ((pC[0] - pA[0]) * dx_ad + (pC[1] - pA[1]) * dy_ad) / L2_ad
    pG = (pA[0] + tG * dx_ad, pA[1] + tG * dy_ad)

    d_ov.polygon([pA, pC, pG], fill=(215, 236, 252, 145))
    d_ov.polygon([pE, pF, pD], fill=(254, 228, 208, 185))
    draw_angle_sector(d_ov, pD, pE, pA, radius=56, fill_rgba=(20, 135, 65, 42))
    draw_angle_sector(d_ov, pB, pC, pA, radius=56, fill_rgba=(20, 135, 65, 42))
    draw_target_highlight(None, d_ov, pA, pB, offset=65, col=COL_GREEN)

    img = Image.alpha_composite(base, ov).convert("RGB")
    draw = ImageDraw.Draw(img)

    draw_math_line(
        draw, (W // 2, 72),
        [("str", "方法三：作CG⊥AD、EF⊥AD（射影定理+平行成比例+正切法）")],
        base_size=50, fill=COL_BLACK, align="center"
    )
    draw_common_headers_and_step1(draw)

    cx_card = 680
    draw_line_round(draw, (cx_card, 365), (cx_card, 383), width=4, fill=COL_NAVY)
    draw_down_arrow(draw, cx_card, 425, 445, width=4, fill=COL_NAVY)
    draw_math_line(
        draw, (cx_card, 404),
        [("str", "突破口：利用分点比AE:EC=3:1，作双垂线构造平行+射影模型")],
        base_size=29, fill=COL_NAVY, align="center"
    )

    # Step 2 Content
    draw_math_line(
        draw, (680, 565),
        [
            ("cstr", "【1.造双垂平行】", COL_RED),
            ("str", "过C、E分别作"),
            ("cstr", "CG⊥AD、EF⊥AD", COL_RED),
            ("arrow", COL_RED),
            ("cstr", "得EF∥CG（A字型平行线）", COL_RED),
        ],
        base_size=30, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 606), (cx_card, 626), width=4, fill=COL_RED)
    draw_math_line(
        draw, (cx_card, 647),
        [
            ("cstr", "【2.免开根号策略】", COL_RED),
            ("str", "整体保留分母AD（最后求tan∠1时分子分母的AD自动约掉！）"),
        ],
        base_size=29, fill=COL_BLACK, align="center"
    )
    draw_line_round(draw, (cx_card, 668), (cx_card, 688), width=4, fill=COL_RED)
    draw_line_round(draw, (393, 688), (967, 688), width=4, fill=COL_RED)
    draw_down_arrow(draw, 393, 688, 710, width=4, fill=COL_BLUE)
    draw_down_arrow(draw, 967, 688, 710, width=4, fill=COL_ORANGE)

    # Left Branch
    draw_math_line(draw, (393, 748), [("str", "计划一：Rt△ACD射影定理")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (393, 815), [("str", "模型："), ("cstr", "直角三角形斜边高（子母相似）", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 875), [("str", "目的：快速表出AD上的射影段与高")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (393, 935), [("str", "策略：以AD为分母"), ("arrow", COL_BLUE), ("cstr", "表出AG、DG、CG", COL_BLUE)], base_size=30, fill=COL_BLACK, align="center")

    # Right Branch
    draw_math_line(draw, (967, 748), [("str", "计划二：平行成比例+正切相等")], base_size=29, fill=(255, 255, 255), align="center")
    draw_math_line(draw, (967, 815), [("str", "模型："), ("cstr", "AE:EC=3:1平行分线段成比例", COL_ORANGE)], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 875), [("str", "目的：按比例快速求出EF、FG与DF")], base_size=30, fill=COL_BLACK, align="center")
    draw_math_line(draw, (967, 935), [("str", "策略：由tan∠1=tan∠2"), ("arrow", COL_GREEN), ("cstr", "快速求出x与AB", COL_GREEN)], base_size=30, fill=COL_BLACK, align="center")

    draw_line_round(draw, (662, 845), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 837), (698, 845), width=4, fill=COL_GREEN)
    draw_line_round(draw, (688, 853), (698, 845), width=4, fill=COL_GREEN)

    # Item 5: Graphical Legend Bar
    draw_graphical_legend(
        draw,
        [
            ("arc1", COL_GREEN, [("cstr", "∠1=∠2：", COL_GREEN), ("str", "已知等角")]),
            ("dash", COL_BLUE, [("cstr", "CG⊥AD：", COL_BLUE), ("str", "射影高线")]),
            ("dash", COL_RED, [("cstr", "EF⊥AD：", COL_RED), ("str", "分点平行高")]),
            ("tri", COL_ORANGE, [("cstr", "橙/蓝区：", COL_ORANGE), ("str", "射影与正切Rt△")]),
        ],
        center_x=1927, y_mid=254
    )

    draw_line_round(draw, pA, pB, width=7, fill=COL_BLACK)
    draw_line_round(draw, pB, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pC, width=7, fill=COL_BLACK)
    draw_line_round(draw, pA, pD, width=6, fill=COL_BLACK)
    draw_line_round(draw, pD, pE, width=6, fill=COL_BLACK)
    draw_right_angle(draw, pC, pE, pD, size=24, width=5, fill=COL_BLACK)
    draw_tick_marks(draw, pC, pD, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)
    draw_tick_marks(draw, pD, pB, count=2, length=20, spacing=9, width=4, fill=COL_NAVY)

    draw_dashed(draw, pC, pG, dash=18, gap=12, width=6, fill=COL_BLUE)
    draw_right_angle(draw, pG, pC, pD, size=22, width=5, fill=COL_BLUE)
    draw_dashed(draw, pE, pF, dash=18, gap=12, width=6, fill=COL_RED)
    draw_right_angle(draw, pF, pE, pA, size=22, width=5, fill=COL_RED)

    draw_angle_arc(draw, pD, pE, pA, radius=56, width=5, fill=COL_GREEN)
    draw_angle_label(draw, pD, pE, pA, "1", dist=82, fill=COL_GREEN, size=36)
    draw_angle_arc(draw, pB, pC, pA, radius=56, width=5, fill=COL_GREEN)
    draw_angle_label(draw, pB, pC, pA, "2", dist=82, fill=COL_GREEN, size=36)

    draw_target_highlight(draw, None, pA, pB, offset=65, col=COL_GREEN)

    for p in [pA, pB, pC, pD, pE]:
        draw_dot(draw, p, r=8, fill=COL_BLACK)
    draw_dot(draw, pF, r=8, fill=COL_RED)
    draw_dot(draw, pG, r=8, fill=COL_BLUE)

    f_lbl = get_font("italic", 52)
    f_num = get_font("regular", 40)
    f_var = get_font("italic", 42)
    draw_halo_text(draw, smart_vertex_pos(pA, [pC, pD, pB], dist=42), "A", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pB, [pC, pA], dist=42), "B", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pC, [pA, pG, pB], dist=44), "C", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pD, [pC, pE, pA, pB], dist=44), "D", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, smart_vertex_pos(pE, [pC, pD, pF, pA], dist=42), "E", font=f_lbl, fill=COL_BLACK)
    draw_halo_text(draw, (pF[0] - 10, pF[1] + 42), "F", font=f_lbl, fill=COL_RED)
    draw_halo_text(draw, (pG[0] + 15, pG[1] + 42), "G", font=f_lbl, fill=COL_BLUE)

    draw_halo_text(draw, ((pA[0] + pE[0]) / 2 - 34, (pA[1] + pE[1]) / 2 - 12), "3", font=f_num, fill=COL_BLACK)
    draw_halo_text(draw, ((pE[0] + pC[0]) / 2 - 30, (pE[1] + pC[1]) / 2 - 12), "1", font=f_num, fill=COL_BLACK)
    draw_halo_text(draw, ((pC[0] + pD[0]) / 2 + 36, (pC[1] + pD[1]) / 2 - 22), "x", font=f_var, fill=COL_BLUE)
    draw_halo_text(draw, ((pD[0] + pB[0]) / 2 + 36, (pD[1] + pB[1]) / 2 - 22), "x", font=f_var, fill=COL_BLUE)

    # Step 3 Content
    draw_math_line(
        draw, (115, 1182),
        [
            ("str", "解：过点C作CG⊥AD于点G，过点E作EF⊥AD于点F，设CD=BD=x，则AC=4，BC=2x。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1284), [("str", "射影")], base_size=32, fill=COL_RED, align="center")
    draw_math_line(
        draw, (252, 1284),
        [
            ("str", "①在Rt△ACD中，由射影定理及面积法得："),
            ("cstr", "AG=", COL_BLUE),
            ("frac", [("str", "16")], [("str", "AD")]),
            ("str", "，"),
            ("cstr", "DG=", COL_BLUE),
            ("frac", [("str", "x"), ("sup", "2")], [("str", "AD")]),
            ("str", "，"),
            ("cstr", "CG=", COL_BLUE),
            ("frac", [("str", "4x")], [("str", "AD")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1440), [("str", "平行")], base_size=32, fill=COL_BLUE, align="center")
    draw_math_line(
        draw, (252, 1440),
        [
            ("str", "②∵EF∥CG，AE:EC=3:1  ∴"),
            ("cstr", "EF=", COL_RED),
            ("frac", [("str", "3")], [("str", "4")]),
            ("str", "CG="),
            ("frac", [("str", "3x")], [("str", "AD")]),
            ("str", "，FG="),
            ("frac", [("str", "1")], [("str", "4")]),
            ("str", "AG="),
            ("frac", [("str", "4")], [("str", "AD")]),
            ("str", "  ∴"),
            ("cstr", "DF=", COL_ORANGE),
            ("str", "FG+DG="),
            ("frac", [("str", "4+x"), ("sup", "2")], [("str", "AD")]),
            ("str", "。"),
        ],
        base_size=43, fill=COL_BLACK, align="left"
    )
    draw_math_line(draw, (171, 1640), [("str", "正切")], base_size=32, fill=COL_ORANGE, align="center")
    draw_math_line(
        draw, (252, 1640),
        [
            ("str", "③∵∠1=∠2  ∴"),
            ("cstr", "tan∠1=tan∠2", COL_ORANGE),
            ("str", "，即"),
            ("frac", [("str", "EF")], [("str", "DF")]),
            ("str", "="),
            ("frac", [("str", "AC")], [("str", "BC")]),
            ("str", "  ∴"),
            ("frac", [("str", "3x")], [("str", "4+x"), ("sup", "2")]),
            ("str", "="),
            ("frac", [("str", "4")], [("str", "2x")]),
            ("str", "，解得x"),
            ("sup", "2"),
            ("str", "=8  ∴"),
            ("cstr", "AB=", COL_GREEN),
            ("sqrt", [("str", "16+32")]),
            ("cstr", "=4", COL_GREEN),
            ("sqrt", [("str", "3")]),
            ("str", "。"),
        ],
        base_size=44, fill=COL_BLACK, align="left"
    )

    # Step 4 Content
    draw_math_line(
        draw, (115, 1920),
        [
            ("cstr", "•解题套路", COL_PURPLE),
            ("str", "：直角边上有定比分点（AE:EC=3:1）"),
            ("arrow", COL_PURPLE),
            ("cstr", "①过直角顶点与分点向斜线作双垂线", COL_BLUE),
            ("arrow", COL_PURPLE),
            ("cstr", "②用射影定理+平行分线段快速表出边长", COL_RED),
            ("str", "。"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 1988),
        [
            ("cstr", "•算术技巧（设而不求）", COL_PURPLE),
            ("str", "：全程保留分母AD不代入"),
            ("sqrt", [("str", "16+x"), ("sup", "2")]),
            ("str", "，在求tan∠1="),
            ("frac", [("str", "EF")], [("str", "DF")]),
            ("str", "时分母AD整体约消，实现"),
            ("cstr", "免开根号快速求解", COL_GREEN),
            ("str", "！"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )
    draw_math_line(
        draw, (115, 2055),
        [
            ("cstr", "•方法迁移", COL_PURPLE),
            ("str", "：凡涉及"),
            ("cstr", "Rt△斜边高+分点平行线、相似比或三角函数比值", COL_ORANGE),
            ("str", "的填空压轴题，均可利用“射影定理+整体约分”提速。"),
        ],
        base_size=34, fill=COL_BLACK, align="left"
    )

    out_path = "/Users/xionghaoran/Desktop/test/第6题_方法三_射影平行正切法.png"
    img.save(out_path, dpi=(300, 300))
    print("Saved:", out_path)


if __name__ == "__main__":
    draw_method1()
    draw_method2()
    draw_method3()
