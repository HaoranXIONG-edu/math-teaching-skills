#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数学试卷高清原题配图与解题附图极速引擎 (exam_figure_engine.py)
严格遵循《数学试题转 Word（.docx）排版与配图规范》：
1. 白底、高分辨率（默认宽度 2400 px，300 DPI）；
2. 真实欧氏几何坐标自动映射（World -> Pixel 1:1 等比例缩放，自动预留边距防裁剪）；
3. 智能避让标注算法（Smart Auto-Avoidance Labeler）：自动计算远离所有线段/圆弧的最佳方向放置斜体顶点字母；
4. 严格字体分离：中文 -> 宋体正体；顶点/变量(A, B, x, y, E') -> Times New Roman 斜体；
   数字/单位/函数名(0-9, m, cm, °, Rt, sin, cos, tan) -> Times New Roman 正体；
5. 内置 2D 上下叠置分式与带顶线根号渲染，严禁斜杠 / 或无顶线 √。
"""

import math
import os
import re
from PIL import Image, ImageDraw, ImageFont

FONT_SONGTI_PATHS = [
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/Library/Fonts/Songti.ttc",
]
FONT_TNR_REGULAR_PATHS = [
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/Library/Fonts/Times New Roman.ttf",
]
FONT_TNR_ITALIC_PATHS = [
    "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf",
    "/Library/Fonts/Times New Roman Italic.ttf",
]
FONT_TNR_BOLD_PATHS = [
    "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
    "/Library/Fonts/Times New Roman Bold.ttf",
]


def _load_font(paths, size: int, index: int = 0):
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size, index=index)
            except Exception:
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


class MathFontSet:
    """缓存并提供指定字号的中西文字体（宋体、Times New Roman 正体/斜体/粗体）"""
    def __init__(self):
        self._cache = {}

    def get(self, kind: str, size: int):
        size = max(12, int(round(size)))
        key = (kind, size)
        if key not in self._cache:
            if kind == "zh":
                self._cache[key] = _load_font(FONT_SONGTI_PATHS, size, index=6)
            elif kind == "italic":
                self._cache[key] = _load_font(FONT_TNR_ITALIC_PATHS, size)
            elif kind == "bold":
                self._cache[key] = _load_font(FONT_TNR_BOLD_PATHS, size)
            else:
                self._cache[key] = _load_font(FONT_TNR_REGULAR_PATHS, size)
        return self._cache[key]


FONTS = MathFontSet()
# 仅放不会与几何顶点大写字母冲突的多字符单位与正体函数名；单字符单位仅在紧跟 `/` 或数字后才设为正体
UPRIGHT_TOKENS = {
    "Rt", "sin", "cos", "tan", "cot", "cm", "mm", "km", "kg", "mg",
    "min", "Pa", "kPa", "Ω",
}


class ExamFigure:
    """
    2400px+ (300 DPI) 高清数学几何/函数配图画布
    支持真实数学坐标 (x, y) 自动等比例映射到像素坐标 (px, py)
    """

    def __init__(self, width_px: int = 2400, height_px: int = 1600, bg_color=(255, 255, 255)):
        self.width = max(2400, int(width_px))
        self.height = int(height_px)
        self.img = Image.new("RGB", (self.width, self.height), bg_color)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

        # 坐标变换参数: px = offset_x + x * scale_x, py = offset_y - y * scale_y
        self.scale_x = 100.0
        self.scale_y = 100.0
        self.offset_x = self.width / 2.0
        self.offset_y = self.height / 2.0

        # 记录已绘制的像素级几何线段 [(x1, y1, x2, y2), ...] 供智能标签避让使用
        self.obstacles_segments = []
        self.placed_label_boxes = []
        self.labeled_points = set()

    # ------------------------------------------------------------------
    # 1. 真实数学坐标 <-> 像素坐标映射
    # ------------------------------------------------------------------
    def fit_world(self, points, padding_ratio: float = 0.18, equal_aspect: bool = True, x_stretch: float = 1.0):
        """
        根据给定的数学点集 [(x, y), ...] 自动计算最佳缩放比例与居中偏移，
        确保几何图形居于画布中央且四周预留充足空间放置顶点字母或辅助延长线。
        """
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        span_x = max(max_x - min_x, 1e-4)
        span_y = max(max_y - min_y, 1e-4)

        usable_w = self.width * (1.0 - 2.0 * padding_ratio)
        usable_h = self.height * (1.0 - 2.0 * padding_ratio)

        sx = usable_w / span_x
        sy = usable_h / span_y
        if equal_aspect:
            s = min(sx, sy)
            self.scale_x = s * x_stretch
            self.scale_y = s
        else:
            self.scale_x = sx * x_stretch
            self.scale_y = sy

        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0
        self.offset_x = self.width / 2.0 - cx * self.scale_x
        self.offset_y = self.height / 2.0 + cy * self.scale_y
        return self

    def to_px(self, pt):
        """数学坐标 (x, y) -> 像素坐标 (px, py)"""
        return (
            self.offset_x + pt[0] * self.scale_x,
            self.offset_y - pt[1] * self.scale_y,
        )

    def register_segment_px(self, p1_px, p2_px):
        self.obstacles_segments.append((p1_px[0], p1_px[1], p2_px[0], p2_px[1]))

    # ------------------------------------------------------------------
    # 2. 基础几何图元绘制（线段、虚线、多边形、阴影、直角、角弧、等长短杠、圆与尺规作图弧）
    # ------------------------------------------------------------------
    def draw_segment(self, P1, P2, color=(0, 0, 0), width: int = 6, dashed: bool = False, dash_len: int = 24, gap_len: int = 16, arrow: bool = False):
        """在数学坐标 P1, P2 之间绘制实线或虚线（可选终点箭头）"""
        p1 = self.to_px(P1)
        p2 = self.to_px(P2)
        self.draw_segment_px(p1, p2, color=color, width=width, dashed=dashed, dash_len=dash_len, gap_len=gap_len, arrow=arrow)

    def draw_segment_px(self, p1, p2, color=(0, 0, 0), width: int = 6, dashed: bool = False, dash_len: int = 24, gap_len: int = 16, arrow: bool = False):
        self.register_segment_px(p1, p2)
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            return
        if not dashed:
            self.draw.line([p1, p2], fill=color, width=width)
        else:
            ux, uy = dx / dist, dy / dist
            pos = 0.0
            while pos < dist:
                end_pos = min(pos + dash_len, dist)
                s_pt = (p1[0] + ux * pos, p1[1] + uy * pos)
                e_pt = (p1[0] + ux * end_pos, p1[1] + uy * end_pos)
                self.draw.line([s_pt, e_pt], fill=color, width=width)
                pos += dash_len + gap_len

        if arrow:
            self._draw_arrowhead_px(p1, p2, color=color, size=max(26, width * 4.5))

    def _draw_arrowhead_px(self, p1, p2, color=(0, 0, 0), size: float = 28.0):
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L < 1e-3:
            return
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        tip = p2
        left = (tip[0] - ux * size + nx * (size * 0.36), tip[1] - uy * size + ny * (size * 0.36))
        right = (tip[0] - ux * size - nx * (size * 0.36), tip[1] - uy * size - ny * (size * 0.36))
        back = (tip[0] - ux * (size * 0.75), tip[1] - uy * (size * 0.75))
        self.draw.polygon([tip, left, back, right], fill=color)

    def draw_polygon(self, points, closed: bool = True, outline=(0, 0, 0), fill=None, width: int = 6, dashed: bool = False):
        """绘制多边形（支持半透明阴影填充与实/虚线轮廓）"""
        px_pts = [self.to_px(p) for p in points]
        if fill is not None and len(px_pts) >= 3:
            self.draw.polygon(px_pts, fill=fill)
        n = len(px_pts)
        limit = n if closed else n - 1
        for i in range(limit):
            p1 = px_pts[i]
            p2 = px_pts[(i + 1) % n]
            self.draw_segment_px(p1, p2, color=outline, width=width, dashed=dashed)

    def draw_point_dot(self, P, radius_px: int = 8, color=(0, 0, 0)):
        """在顶点处绘制实心圆点"""
        px, py = self.to_px(P)
        self.draw.ellipse([px - radius_px, py - radius_px, px + radius_px, py + radius_px], fill=color)

    def draw_right_angle(self, vertex, P1, P2, size_px: int = 38, color=(0, 0, 0), width: int = 4):
        """在 vertex 处绘制指向 P1, P2 的标准直角符号 ∟"""
        v = self.to_px(vertex)
        a = self.to_px(P1)
        b = self.to_px(P2)
        u1x, u1y = a[0] - v[0], a[1] - v[1]
        u2x, u2y = b[0] - v[0], b[1] - v[1]
        l1 = math.hypot(u1x, u1y)
        l2 = math.hypot(u2x, u2y)
        if l1 < 1e-3 or l2 < 1e-3:
            return
        u1x, u1y = u1x / l1, u1y / l1
        u2x, u2y = u2x / l2, u2y / l2

        c1 = (v[0] + u1x * size_px, v[1] + u1y * size_px)
        c2 = (v[0] + u2x * size_px, v[1] + u2y * size_px)
        mid = (c1[0] + u2x * size_px, c1[1] + u2y * size_px)
        self.draw_segment_px(c1, mid, color=color, width=width)
        self.draw_segment_px(mid, c2, color=color, width=width)

    def draw_angle_arc(self, vertex, P1, P2, label: str = None, radius_px: int = 58, double: bool = False, color=(0, 0, 0), width: int = 4, label_offset_px: int = 34, font_size: int = 48):
        """
        在 vertex 处绘制夹在射线 VP1 与 VP2 之间的劣角圆弧，
        并自动沿角平分线方向居中标注角度值（如 '30°'）或数字角（如 '1', '2'）。
        """
        v = self.to_px(vertex)
        a = self.to_px(P1)
        b = self.to_px(P2)
        ang1 = math.degrees(math.atan2(a[1] - v[1], a[0] - v[0]))
        ang2 = math.degrees(math.atan2(b[1] - v[1], b[0] - v[0]))

        diff = (ang2 - ang1) % 360.0
        if diff > 180.0:
            ang1, ang2 = ang2, ang1
            diff = 360.0 - diff

        end_ang = ang1 + diff
        bbox = [v[0] - radius_px, v[1] - radius_px, v[0] + radius_px, v[1] + radius_px]
        self.draw.arc(bbox, start=ang1, end=end_ang, fill=color, width=width)
        if double:
            r2 = radius_px - 10
            bbox2 = [v[0] - r2, v[1] - r2, v[0] + r2, v[1] + r2]
            self.draw.arc(bbox2, start=ang1, end=end_ang, fill=color, width=width)

        if label:
            mid_rad = math.radians(ang1 + diff / 2.0)
            r_lbl = radius_px + label_offset_px
            lx = v[0] + math.cos(mid_rad) * r_lbl
            ly = v[1] + math.sin(mid_rad) * r_lbl
            self.draw_math_label_px((lx, ly), label, font_size=font_size, color=color, anchor="center")

    def draw_tick_marks(self, P1, P2, count: int = 2, length_px: int = 24, spacing_px: int = 10, color=(0, 0, 0), width: int = 4):
        """在线段 P1-P2 中点处绘制等长标记短杠（如 / 或 //）"""
        p1 = self.to_px(P1)
        p2 = self.to_px(P2)
        mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L < 1e-3:
            return
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux

        start_offset = -(count - 1) * spacing_px / 2.0
        for i in range(count):
            off = start_offset + i * spacing_px
            cx = mx + ux * off
            cy = my + uy * off
            a = (cx + nx * (length_px / 2.0), cy + ny * (length_px / 2.0))
            b = (cx - nx * (length_px / 2.0), cy - ny * (length_px / 2.0))
            self.draw.line([a, b], fill=color, width=width)

    def draw_circle(self, center, radius_world: float, outline=(0, 0, 0), width: int = 5, dashed: bool = False):
        """在数学坐标 center 处绘制半径为 radius_world 的圆"""
        cx, cy = self.to_px(center)
        rx = radius_world * self.scale_x
        ry = radius_world * self.scale_y
        if not dashed:
            self.draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=outline, width=width)
        else:
            steps = 72
            for i in range(0, steps, 2):
                a1 = i * 360.0 / steps
                a2 = (i + 1) * 360.0 / steps
                self.draw.arc([cx - rx, cy - ry, cx + rx, cy + ry], start=a1, end=a2, fill=outline, width=width)

    def draw_compass_arc(self, center, radius_world: float, math_deg_start: float, math_deg_end: float, color=(60, 60, 60), width: int = 4):
        """
        绘制尺规作图痕迹圆弧（角度按标准数学逆时针度数，0°为正右方，90°为正上方）
        """
        cx, cy = self.to_px(center)
        rx = radius_world * self.scale_x
        ry = radius_world * self.scale_y
        # PIL arc 的角度是顺时针（y向下），因此 math_deg 对应 PIL 的 -math_deg
        pil_start = -math_deg_end
        pil_end = -math_deg_start
        self.draw.arc([cx - rx, cy - ry, cx + rx, cy + ry], start=pil_start, end=pil_end, fill=color, width=width)

    # ------------------------------------------------------------------
    # 3. 平面直角坐标系与函数曲线绘制器
    # ------------------------------------------------------------------
    def draw_axes(self, x_range, y_range, origin_label: str = "O", origin_offset=(-34, 34), x_label: str = "x", y_label: str = "y", width: int = 5, color=(0, 0, 0), font_size: int = 54):
        """
        绘制带标准箭头与斜体 x, y, O 标注的平面直角坐标系。
        支持自定义 origin_offset (如当直线穿过一、三象限时传入 (-34, -34) 将 O 放在第二象限防压线)。
        """
        xmin, xmax = x_range
        ymin, ymax = y_range
        self.draw_segment((xmin, 0), (xmax, 0), color=color, width=width, arrow=True)
        self.draw_segment((0, ymin), (0, ymax), color=color, width=width, arrow=True)

        px_xmax, py_x = self.to_px((xmax, 0))
        self.draw_math_label_px((px_xmax - 10, py_x + 42), x_label, font_size=font_size, color=color, anchor="right")

        px_y, py_ymax = self.to_px((0, ymax))
        self.draw_math_label_px((px_y + 24, py_ymax + 18), y_label, font_size=font_size, color=color, anchor="left")

        if origin_label:
            ox, oy = self.to_px((0, 0))
            self.draw_math_label_px((ox + origin_offset[0], oy + origin_offset[1]), origin_label, font_size=font_size, color=color, anchor="center")
            self.labeled_points.add(origin_label.strip())

    def plot_curve(self, func, x_min: float, x_max: float, samples: int = 400, color=(0, 0, 0), width: int = 6, dashed: bool = False):
        """在数学坐标系中绘制平滑函数曲线 y = func(x)"""
        pts_px = []
        for i in range(samples + 1):
            x = x_min + (x_max - x_min) * (i / float(samples))
            try:
                y = func(x)
                if y is not None and math.isfinite(y):
                    pts_px.append(self.to_px((x, y)))
            except Exception:
                continue
        for i in range(len(pts_px) - 1):
            self.draw_segment_px(pts_px[i], pts_px[i + 1], color=color, width=width, dashed=dashed)

    def draw_stacked_equation_px(self, center_px, lhs_str: str, sign_str: str, num_str: str, den_str: str, font_size: int = 54, color=(0, 0, 0)):
        """
        在像素坐标 center_px 处绘制形如 y = num/den 或 y = -num/den 的标准二维上下叠置分式方程
        支持 num_str 含下标如 'k_1', 'k_2' 或普通字母/数字 'k', '1', '6'，严禁斜杠 /。
        """
        cx, cy = center_px
        lhs_w, lhs_h = self.measure_math_label(lhs_str, font_size=font_size)
        sign_w, sign_h = self.measure_math_label(sign_str, font_size=font_size) if sign_str else (0, 0)
        frac_font = int(round(font_size * 0.90))
        num_w, num_h = self.measure_math_label(num_str, font_size=frac_font)
        den_w, den_h = self.measure_math_label(den_str, font_size=frac_font)

        bar_w = max(num_w, den_w) + 20
        gap_x = 8
        total_w = lhs_w + gap_x + (sign_w + gap_x if sign_str else 0) + bar_w

        cur_x = cx - total_w / 2.0
        self.draw_math_label_px((cur_x + lhs_w / 2.0, cy), lhs_str, font_size=font_size, color=color, anchor="center")
        cur_x += lhs_w + gap_x

        if sign_str:
            self.draw_math_label_px((cur_x + sign_w / 2.0, cy), sign_str, font_size=font_size, color=color, anchor="center")
            cur_x += sign_w + gap_x

        bar_cx = cur_x + bar_w / 2.0
        self.draw.line([(cur_x, cy), (cur_x + bar_w, cy)], fill=color, width=max(4, font_size // 13))
        self.draw_math_label_px((bar_cx, cy - num_h * 0.62 - 9), num_str, font_size=frac_font, color=color, anchor="center")
        self.draw_math_label_px((bar_cx, cy + den_h * 0.62 + 9), den_str, font_size=frac_font, color=color, anchor="center")

        box = (cx - total_w / 2.0 - 6, cy - num_h - 16, cx + total_w / 2.0 + 6, cy + den_h + 16)
        self.placed_label_boxes.append(box)
        return box

    def draw_stacked_equation(self, world_pt, lhs_str: str, sign_str: str, num_str: str, den_str: str, font_size: int = 54, color=(0, 0, 0)):
        """在数学坐标 world_pt 处绘制二维上下叠置分式方程"""
        return self.draw_stacked_equation_px(self.to_px(world_pt), lhs_str, sign_str, num_str, den_str, font_size=font_size, color=color)

    def draw_circled_title_px(self, center_px, num_int: int, text_after: str, font_size: int = 40, color=(0, 0, 0)):
        """绘制带标准圆圈数字 ①②③④ 的标题（避免字库缺失 ① 变成方框）"""
        cx, cy = center_px
        r = int(round(font_size * 0.48))
        w_txt, h_txt = self.measure_math_label(text_after, font_size=font_size) if text_after else (0, 0)
        gap = 12 if text_after else 0
        total_w = 2 * r + gap + w_txt
        start_x = cx - total_w / 2.0

        c_x = start_x + r
        self.draw.ellipse([c_x - r, cy - r, c_x + r, cy + r], outline=color, width=3)
        self.draw_math_label_px((c_x, cy), str(num_int), font_size=int(round(font_size * 0.72)), color=color, anchor="center")
        if text_after:
            self.draw_math_label_px((start_x + 2 * r + gap + w_txt / 2.0, cy), text_after, font_size=font_size, color=color, anchor="center")

    # ------------------------------------------------------------------
    # 4. 严格遵循字体规范的数学文本/公式渲染与智能避让标注
    # ------------------------------------------------------------------
    def _tokenize_label(self, text: str):
        """
        将标签字符串解析为渲染 token 列表：
        - 识别下标如 P_1, E_2 -> ("sub", "1")
        - 识别上标如 x^2 -> ("sup", "2")
        - 识别中文 -> ("zh", txt)
        - 识别英文变量/顶点 (含撇号 E' / E′) -> ("italic", txt)
        - 识别数字/符号/特定正体缩写 -> ("regular", txt)
        """
        # 自动清理多余空格
        text = re.sub(r"([\u4e00-\u9fff])\s+([A-Za-z0-9])", r"\1\2", text)
        text = re.sub(r"([A-Za-z0-9])\s+([\u4e00-\u9fff])", r"\1\2", text)
        text = re.sub(r"(\d)\s+(cm|mm|m|s|°)\b", r"\1\2", text)

        tokens = []
        i = 0
        n = len(text)
        while i < n:
            if text[i] in ("_", "^") and i + 1 < n:
                kind = "sub" if text[i] == "_" else "sup"
                i += 1
                if text[i] == "{":
                    end_b = text.find("}", i)
                    if end_b == -1:
                        end_b = n
                    sub_txt = text[i + 1:end_b]
                    i = end_b + 1
                else:
                    sub_txt = text[i]
                    i += 1
                tokens.append((kind, sub_txt))
                continue

            # 检查特定正体词如 Rt, sin, cos, tan, cm, m
            m_up = re.match(r"^(Rt|sin|cos|tan|cot|cm|mm|km|kg|mg|mL|ml|kΩ|mA|kPa|Pa|min)\b", text[i:])
            if m_up:
                w = m_up.group(1)
                tokens.append(("regular", w))
                i += len(w)
                continue

            # 检查数字或斜杠 `/` 后接单位 (如 4m, /m, /s, /A, /N, /h, °C)
            if text[i] == "/" and i + 1 < n:
                m_slash_unit = re.match(r"^/(cm|mm|km|kg|mg|mL|ml|min|kPa|Pa|kΩ|mA|m|s|h|g|t|N|A|V|W|Ω|度)\b", text[i:])
                if m_slash_unit:
                    tokens.append(("regular", "/"))
                    u_str = m_slash_unit.group(1)
                    tokens.append(("zh" if u_str == "度" else "regular", u_str))
                    i += 1 + len(u_str)
                    continue
            if text[i:].startswith("°C"):
                tokens.append(("regular", "°C"))
                i += 2
                continue

            # 检查数字后接单位 m, s
            m_num_unit = re.match(r"^(\d+(?:\.\d+)?)(cm|mm|km|kg|mg|mL|ml|min|kPa|Pa|kΩ|mA|m|s|h|g|t|N|A|°C|°)?", text[i:])
            if m_num_unit:
                full = m_num_unit.group(0)
                tokens.append(("regular", full))
                i += len(full)
                continue

            ch = text[i]
            if "\u4e00" <= ch <= "\u9fff" or ch in "（），。、：；“”‘’【】":
                j = i + 1
                while j < n and ("\u4e00" <= text[j] <= "\u9fff" or text[j] in "（），。、：；“”‘’【】"):
                    j += 1
                tokens.append(("zh", text[i:j]))
                i = j
            elif ch.isalpha() and ch.isascii():
                j = i + 1
                while j < n and (text[j].isalpha() and text[j].isascii()):
                    j += 1
                word = text[i:j]
                tokens.append(("regular" if word in UPRIGHT_TOKENS else "italic", word))
                # 检查撇号 ' 或 ′
                while j < n and text[j] in ("'", "′"):
                    tokens.append(("regular", "′"))
                    j += 1
                i = j
            else:
                tokens.append(("regular", "′" if ch == "'" else ch))
                i += 1
        return tokens

    def measure_math_label(self, text: str, font_size: int = 54):
        """测量标签渲染后的真实墨迹宽高 (ink_w, ink_h)"""
        tokens = self._tokenize_label(text)
        total_w = 0
        max_ink_h = int(font_size * 0.85)
        for kind, val in tokens:
            f_sz = int(font_size * 0.68) if kind in ("sub", "sup") else font_size
            f_kind = "zh" if kind == "zh" else ("italic" if (kind == "italic" or (kind in ("sub", "sup") and val.isalpha())) else "regular")
            font = FONTS.get(f_kind, f_sz)
            bbox = font.getbbox(val)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            if h > max_ink_h:
                max_ink_h = h
            total_w += w + (2 if kind == "italic" else 0)
        return total_w, max_ink_h

    def draw_math_label_px(self, pos_px, text: str, font_size: int = 54, color=(0, 0, 0), anchor: str = "center"):
        """在像素坐标 pos_px 处按严格字体规范绘制标签（基于真实墨迹中心对齐）"""
        w, h = self.measure_math_label(text, font_size=font_size)
        cx, cy = pos_px
        if anchor == "center":
            left_x = cx - w / 2.0
            top_ink_y = cy - h / 2.0
        elif anchor == "left":
            left_x = cx
            top_ink_y = cy - h / 2.0
        elif anchor == "right":
            left_x = cx - w
            top_ink_y = cy - h / 2.0
        else:
            left_x, top_ink_y = cx, cy

        tokens = self._tokenize_label(text)
        cur_x = left_x
        for kind, val in tokens:
            if kind in ("sub", "sup"):
                f_sz = int(font_size * 0.68)
                f_kind = "italic" if (val.isalpha() and val.isascii()) else "regular"
                font = FONTS.get(f_kind, f_sz)
                bbox = font.getbbox(val)
                dy = int(h * 0.48) if kind == "sub" else -int(h * 0.18)
                draw_y = top_ink_y - bbox[1] + dy
                self.draw.text((cur_x - bbox[0], draw_y), val, font=font, fill=color)
                cur_x += (bbox[2] - bbox[0]) + 1
            else:
                font = FONTS.get(kind, font_size)
                bbox = font.getbbox(val)
                ink_h = bbox[3] - bbox[1]
                # 垂直居中对齐于行高 h
                draw_y = top_ink_y + (h - ink_h) / 2.0 - bbox[1]
                self.draw.text((cur_x - bbox[0], draw_y), val, font=font, fill=color)
                cur_x += (bbox[2] - bbox[0]) + (2 if kind == "italic" else 0)

        box = (left_x, top_ink_y, left_x + w, top_ink_y + h)
        self.placed_label_boxes.append(box)
        return box

    def _dist_point_to_segment(self, px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-6:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        return math.hypot(px - proj_x, py - proj_y)

    def smart_label_point(self, P, label: str, dist_px: float = 52.0, font_size: int = 54, color=(0, 0, 0), preferred_deg: float = None):
        """
        智能避让标注：在点 P 周围搜索 36 个候选角度 × 2 档距离，
        计算标签真实墨迹包围盒（8个边界采样点+中心）与所有已绘制线段的最小距离，
        自动选取绝对不压线的最佳位置！
        """
        vx, vy = self.to_px(P)
        w, h = self.measure_math_label(label, font_size=font_size)
        hw, hh = w / 2.0 + 6.0, h / 2.0 + 6.0

        best_score = -1e9
        best_pos = (vx + dist_px, vy - dist_px)

        for r_try in (dist_px, dist_px + 16.0):
            for i in range(36):
                math_deg = i * 10.0
                rad = math.radians(math_deg)
                cx = vx + math.cos(rad) * r_try
                cy = vy - math.sin(rad) * r_try

                sample_pts = [
                    (cx, cy),
                    (cx - hw, cy - hh),
                    (cx + hw, cy - hh),
                    (cx - hw, cy + hh),
                    (cx + hw, cy + hh),
                    (cx, cy - hh),
                    (cx, cy + hh),
                    (cx - hw, cy),
                    (cx + hw, cy),
                ]
                min_seg_dist = 9999.0
                for sx, sy in sample_pts:
                    for x1, y1, x2, y2 in self.obstacles_segments:
                        d = self._dist_point_to_segment(sx, sy, x1, y1, x2, y2)
                        if d < min_seg_dist:
                            min_seg_dist = d

                # 如果离任何线段小于 12px（压线风险），施加强惩罚
                line_collision_penalty = 0.0
                if min_seg_dist < 12.0:
                    line_collision_penalty = (12.0 - min_seg_dist) * 120.0

                overlap_penalty = 0.0
                box = (cx - hw, cy - hh, cx + hw, cy + hh)
                for ox1, oy1, ox2, oy2 in self.placed_label_boxes:
                    if not (box[2] < ox1 or box[0] > ox2 or box[3] < oy1 or box[1] > oy2):
                        overlap_penalty += 800.0

                pref_bonus = 0.0
                if preferred_deg is not None:
                    ang_diff = abs(((math_deg - preferred_deg + 180) % 360) - 180)
                    pref_bonus = -ang_diff * 0.22

                # 优先选择距离较近但完全不压线的档位
                dist_penalty = (r_try - dist_px) * 0.35
                score = min_seg_dist * 1.5 + pref_bonus - line_collision_penalty - overlap_penalty - dist_penalty
                if score > best_score:
                    best_score = score
                    best_pos = (cx, cy)

        self.draw_math_label_px(best_pos, label, font_size=font_size, color=color, anchor="center")
        if label:
            self.labeled_points.add(label.strip())

    def assert_labels_match_stem(self, expected_polygons_or_points, figure_name: str = "Figure"):
        """
        防复现硬门禁：校验题干中点名出现的几何图形顶点（如 ['△ABC', '四边形ACBD'] 或 ['A','B','C']）
        是否 100% 存在于当前画布已标注的顶点集合 self.labeled_points 中。
        若存在未标注的幽灵字母（如图中标了 AFBE 而题干写 ABCD），立即抛出 ValueError 拦截！
        """
        if isinstance(expected_polygons_or_points, str):
            expected_polygons_or_points = [expected_polygons_or_points]
        required = set()
        for item in expected_polygons_or_points:
            for m in re.findall(r"[A-Z](?:_\d+|\d+|['′])?", item):
                required.add(m)
        missing = required - self.labeled_points
        if missing:
            raise ValueError(
                f"[GEOMETRY LABEL MISMATCH in {figure_name}] Stem requires point(s) {sorted(missing)}, "
                f"but figure only labeled {sorted(self.labeled_points)}! "
                f"Never ask for a polygon whose vertices are not labeled on the figure."
            )
        return True

    def smart_label_polygon(self, points, labels, dist_px: float = 48.0, font_size: int = 54, color=(0, 0, 0)):
        """
        根据多边形顶点自动计算外角平分线方向并调用 smart_label_point 进行防重叠标注
        """
        n = len(points)
        cx = sum(p[0] for p in points) / n
        cy = sum(p[1] for p in points) / n
        for pt, lbl in zip(points, labels):
            if not lbl:
                continue
            pref_deg = math.degrees(math.atan2(pt[1] - cy, pt[0] - cx))
            self.smart_label_point(pt, lbl, dist_px=dist_px, font_size=font_size, color=color, preferred_deg=pref_deg)

    def save(self, output_path: str, auto_crop: bool = True, pad_px: int = 80, min_width_px: int = 2400):
        """
        保存高清配图（300 DPI，宽度 ≥ 2400 px）。
        若启用 auto_crop，则自动检测内容包围盒并等比例放大铺满 2400 px 宽度，杜绝多余白边！
        """
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        out_img = self.img
        if auto_crop:
            # 查找非纯白像素包围盒
            gray = out_img.convert("L")
            inv = gray.point(lambda x: 0 if x > 250 else 255)
            bbox = inv.getbbox()
            if bbox:
                x1 = max(0, bbox[0] - pad_px)
                y1 = max(0, bbox[1] - pad_px)
                x2 = min(out_img.width, bbox[2] + pad_px)
                y2 = min(out_img.height, bbox[3] + pad_px)
                cropped = out_img.crop((x1, y1, x2, y2))
                if cropped.width < min_width_px:
                    scale = min_width_px / float(cropped.width)
                    new_h = int(round(cropped.height * scale))
                    out_img = cropped.resize((min_width_px, new_h), Image.Resampling.LANCZOS)
                else:
                    out_img = cropped

        out_img.save(output_path, dpi=(300, 300))
        return output_path

    @staticmethod
    def combine_horizontal(subfigures: list, captions: list = None, output_path: str = None, min_width_px: int = 2400, gap_px: int = 90):
        """
        将多个 ExamFigure 或图片横向拼接为一张 ≥ 2400px 的高清组合图（如 图(a)  图(b)  图(c)）
        """
        imgs = []
        for sf in subfigures:
            im = sf.img if isinstance(sf, ExamFigure) else Image.open(sf)
            gray = im.convert("L")
            inv = gray.point(lambda x: 0 if x > 250 else 255)
            bbox = inv.getbbox()
            if bbox:
                im = im.crop((
                    max(0, bbox[0] - 40),
                    max(0, bbox[1] - 40),
                    min(im.width, bbox[2] + 40),
                    min(im.height, bbox[3] + 40),
                ))
            imgs.append(im)

        max_h = max(im.height for im in imgs)
        cap_h = 110 if captions else 0
        total_w = sum(im.width for im in imgs) + gap_px * (len(imgs) - 1) + 120
        total_h = max_h + cap_h + 100

        canvas = ExamFigure(width_px=max(min_width_px, total_w), height_px=total_h)
        cur_x = (canvas.width - (total_w - 120)) // 2
        for idx, im in enumerate(imgs):
            y_top = 50 + (max_h - im.height) // 2
            canvas.img.paste(im, (cur_x, y_top))
            if captions and idx < len(captions) and captions[idx]:
                cx = cur_x + im.width / 2.0
                cy = 50 + max_h + 55
                canvas.draw_math_label_px((cx, cy), captions[idx], font_size=50, anchor="center")
            cur_x += im.width + gap_px

        if output_path:
            canvas.save(output_path, auto_crop=True, min_width_px=min_width_px)
        return canvas


class SubFigure(ExamFigure):
    """允许任意像素宽高的子图画布（如 800x800），用于拼接进 >= 2400px 的多子图总画布"""
    def __init__(self, width_px: int = 800, height_px: int = 800, bg_color=(255, 255, 255)):
        self.width = int(width_px)
        self.height = int(height_px)
        self.img = Image.new("RGB", (self.width, self.height), bg_color)
        self.draw = ImageDraw.Draw(self.img, "RGBA")
        self.scale_x = 100.0
        self.scale_y = 100.0
        self.offset_x = self.width / 2.0
        self.offset_y = self.height / 2.0
        self.obstacles_segments = []
        self.placed_label_boxes = []
        self.labeled_points = set()

