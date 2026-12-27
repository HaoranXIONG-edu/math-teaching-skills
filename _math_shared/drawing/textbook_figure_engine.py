#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
教材标准矢量几何配图引擎 (textbook_figure_engine.py)
基于 PyMuPDF (fitz) 原生矢量路径引擎，严格复刻北师大版/人教版中学数学教材制图规范：
1. 物理印刷尺寸驱动（cm -> pt）：声明 Word 排版宽度后，全卷线粗、字号、直角符号、标注间距 100% 统一；
2. 线宽层级：主图形线 0.85 pt，辅助虚线/角弧/直角符号 0.55 pt；
3. 出版级锐度：真矢量圆弧与尖锐斜接拐角 (miter join)，600 DPI 抗锯齿输出（同时可导出矢量 PDF）；
4. 教材标点铁律：默认交点/顶点/切点不画黑点，仅圆心与孤立点画直径约 2.2x 线宽的精致小圆点；
5. 严格数学字体：拉丁变量 Times New Roman 斜体，希腊字母 STIXGeneral 斜体，数字/单位/函数名正体，中文宋体；
6. 全障碍物智能避让：线段 + 圆周/圆弧离散弦段 + 已放标签框全部参与碰撞检测，杜绝压线与压圆弧。
"""

import math
import os
import sys
import tempfile
import fitz  # PyMuPDF

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from math_fonts import find_font  # noqa: E402

PT_PER_CM = 72.0 / 2.54  # 28.3464567 pt/cm

# PyMuPDF 只能读 .ttc 的第 0 个字面，故 single_face=True。
FONT_TNR_REG = find_font("serif", single_face=True)[0]
FONT_TNR_ITA = find_font("serif_italic", single_face=True)[0]
FONT_STIX_ITA = find_font("greek_italic", single_face=True)[0]
FONT_SONGTI = find_font("songti", single_face=True)[0]

GREEK_CHARS = set("αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ")
UPRIGHT_TOKENS = {
    "Rt", "sin", "cos", "tan", "cot", "cm", "mm", "km", "kg", "mg",
    "min", "Pa", "kPa", "Ω", "SAS", "ASA", "AAS", "SSS", "HL",
}
DIGIT_FOLLOWED_UNITS = {"m", "s", "h", "g", "L", "N", "W", "J", "V", "A", "dm", "mL"}


class TextbookFigure:
    """
    北师大版/人教版教材标准矢量几何配图画布（物理单位：pt）
    """

    def __init__(
        self,
        width_cm: float = 4.2,
        height_cm: float = 4.2,
        main_lw_pt: float = 0.65,
        aux_lw_pt: float = 0.45,
        curve_lw_pt: float = 0.65,
        font_pt: float = 7.5,
    ):
        self.width_pt = width_cm * PT_PER_CM
        self.height_pt = height_cm * PT_PER_CM
        self.main_lw = main_lw_pt
        self.aux_lw = aux_lw_pt
        self.curve_lw = curve_lw_pt
        self.font_pt = font_pt

        self.pad_canvas = 42.0
        self.doc = fitz.open()
        self.page = self.doc.new_page(
            width=self.width_pt + 2 * self.pad_canvas,
            height=self.height_pt + 2 * self.pad_canvas,
        )

        self._font_reg = fitz.Font(fontfile=FONT_TNR_REG)
        self._font_ita = fitz.Font(fontfile=FONT_TNR_ITA)
        self._font_greek = fitz.Font(fontfile=FONT_STIX_ITA)
        self._font_zh = fitz.Font(fontfile=FONT_SONGTI)

        self.page.insert_font(fontname="F_REG", fontfile=FONT_TNR_REG)
        self.page.insert_font(fontname="F_ITA", fontfile=FONT_TNR_ITA)
        self.page.insert_font(fontname="F_GRK", fontfile=FONT_STIX_ITA)
        self.page.insert_font(fontname="F_ZH", fontfile=FONT_SONGTI)

        self.scale = 10.0
        self.offset_x = self.pad_canvas + self.width_pt / 2.0
        self.offset_y = self.pad_canvas + self.height_pt / 2.0

        self.obstacle_segments = []  # [(x1, y1, x2, y2), ...]
        self.placed_boxes = []       # [(x0, y0, x1, y1), ...]
        self.content_bounds = [1e9, 1e9, -1e9, -1e9]

    def _expand_bounds(self, x0, y0, x1, y1):
        self.content_bounds[0] = min(self.content_bounds[0], x0, x1)
        self.content_bounds[1] = min(self.content_bounds[1], y0, y1)
        self.content_bounds[2] = max(self.content_bounds[2], x0, x1)
        self.content_bounds[3] = max(self.content_bounds[3], y0, y1)

    def fit_world(self, points, margin_pt: float = 4.0):
        """将世界坐标等比例映射到目标物理宽高的画布内"""
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max(max_x - min_x, 1e-4)
        span_y = max(max_y - min_y, 1e-4)

        usable_w = max(10.0, self.width_pt - 2 * margin_pt)
        usable_h = max(10.0, self.height_pt - 2 * margin_pt)
        self.scale = min(usable_w / span_x, usable_h / span_y)

        cx = (min_x + max_x) / 2.0
        cy = (min_y + max_y) / 2.0
        self.offset_x = self.pad_canvas + self.width_pt / 2.0 - cx * self.scale
        self.offset_y = self.pad_canvas + self.height_pt / 2.0 + cy * self.scale
        return self

    def to_pt(self, P):
        return (self.offset_x + P[0] * self.scale, self.offset_y - P[1] * self.scale)

    def _reg_seg(self, p1, p2):
        self.obstacle_segments.append((p1[0], p1[1], p2[0], p2[1]))
        self._expand_bounds(p1[0], p1[1], p2[0], p2[1])

    # ------------------------------------------------------------------
    # 矢量图元绘制
    # ------------------------------------------------------------------
    def _draw_arrowhead_pt(self, p1, p2, size_pt: float = 3.8, color=(0, 0, 0)):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L < 1e-4:
            return
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        tip = p2
        left = (tip[0] - ux * size_pt + nx * size_pt * 0.30, tip[1] - uy * size_pt + ny * size_pt * 0.30)
        right = (tip[0] - ux * size_pt - nx * size_pt * 0.30, tip[1] - uy * size_pt - ny * size_pt * 0.30)
        back = (tip[0] - ux * size_pt * 0.86, tip[1] - uy * size_pt * 0.86)
        shape = self.page.new_shape()
        shape.draw_polyline([fitz.Point(*tip), fitz.Point(*left), fitz.Point(*back), fitz.Point(*right)])
        shape.finish(color=None, fill=color, closePath=True)
        shape.commit()
        for pt in (tip, left, right):
            self._expand_bounds(pt[0], pt[1], pt[0], pt[1])

    def draw_segment(
        self, P1, P2,
        width: float = None,
        dashed: bool = False,
        dash_pattern: str = "[2.0 1.5] 0",
        color=(0, 0, 0),
        arrow: bool = False,
        line_cap: int = 0,
    ):
        p1 = self.to_pt(P1)
        p2 = self.to_pt(P2)
        if width is None:
            width = self.aux_lw if dashed else self.main_lw
        self._reg_seg(p1, p2)

        line_end = p2
        arrow_size = min(4.0, max(3.4, width * 6.0))
        if arrow:
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            L = math.hypot(dx, dy)
            pullback = arrow_size * 0.75
            if L > pullback + 1e-4:
                line_end = (p2[0] - dx / L * pullback, p2[1] - dy / L * pullback)

        shape = self.page.new_shape()
        shape.draw_line(fitz.Point(*p1), fitz.Point(*line_end))
        shape.finish(
            color=color,
            width=width,
            dashes=dash_pattern if dashed else None,
            lineCap=line_cap,
            lineJoin=0,
        )
        shape.commit()
        if arrow:
            self._draw_arrowhead_pt(p1, p2, size_pt=arrow_size, color=color)

    def draw_polygon(
        self, points,
        closed: bool = True,
        width: float = None,
        dashed: bool = False,
        dash_pattern: str = "[2.0 1.5] 0",
        color=(0, 0, 0),
        fill=None,
        line_cap: int = 0,
        line_join: int = 1,
    ):
        """使用封闭/连续矢量路径 + 默认 round join，避免锐角顶点斜接外伸刺穿轴线或曲线"""
        pts = [self.to_pt(P) for P in points]
        if width is None:
            width = self.aux_lw if dashed else self.main_lw
        n = len(pts)
        for i in range(n if closed else n - 1):
            self._reg_seg(pts[i], pts[(i + 1) % n])

        shape = self.page.new_shape()
        shape.draw_polyline([fitz.Point(*p) for p in pts])
        shape.finish(
            color=color,
            fill=fill,
            width=width,
            closePath=closed,
            dashes=dash_pattern if dashed else None,
            lineCap=line_cap,
            lineJoin=line_join,
        )
        shape.commit()

    def draw_circle(
        self, center, radius_world: float,
        width: float = None,
        dashed: bool = False,
        dash_pattern: str = "[2.0 1.5] 0",
        color=(0, 0, 0),
        fill=None,
    ):
        """真矢量圆，并将圆周 72 段弦注册进避让障碍物，彻底杜绝字母压圆弧"""
        cx, cy = self.to_pt(center)
        r = radius_world * self.scale
        if width is None:
            width = self.aux_lw if dashed else self.main_lw

        steps = 72
        prev = None
        for i in range(steps + 1):
            ang = 2.0 * math.pi * i / steps
            pt = (cx + r * math.cos(ang), cy + r * math.sin(ang))
            if prev is not None:
                self.obstacle_segments.append((prev[0], prev[1], pt[0], pt[1]))
            prev = pt
        self._expand_bounds(cx - r - width, cy - r - width, cx + r + width, cy + r + width)

        shape = self.page.new_shape()
        shape.draw_circle(fitz.Point(cx, cy), r)
        shape.finish(
            color=color,
            fill=fill,
            width=width,
            dashes=dash_pattern if dashed else None,
        )
        shape.commit()

    def draw_arc(
        self, center, radius_world: float,
        deg_start: float, deg_end: float,
        width: float = None,
        dashed: bool = False,
        dash_pattern: str = "[2.4 1.8] 0",
        color=(0, 0, 0),
    ):
        """按标准数学逆时针度数 (0°正右，90°正上) 绘制平滑圆弧（适用于尺规作图弧或部分圆弧）"""
        cx, cy = self.to_pt(center)
        r = radius_world * self.scale
        if width is None:
            width = self.aux_lw

        span = deg_end - deg_start
        steps = max(16, int(abs(span) / 3.0))
        pts = []
        for i in range(steps + 1):
            rad = math.radians(deg_start + span * i / steps)
            pt = (cx + r * math.cos(rad), cy - r * math.sin(rad))
            pts.append(pt)
            if i > 0:
                self._reg_seg(pts[-2], pts[-1])

        shape = self.page.new_shape()
        shape.draw_polyline([fitz.Point(*p) for p in pts])
        shape.finish(
            color=color,
            width=width,
            closePath=False,
            dashes=dash_pattern if dashed else None,
            lineCap=0,
            lineJoin=1,
        )
        shape.commit()

    def draw_point_dot(self, P, radius_pt: float = 0.95, color=(0, 0, 0)):
        """教材标准小圆点：仅用于圆心或孤立点，默认半径 0.95 pt（直径约 1.9 pt）"""
        x, y = self.to_pt(P)
        self._expand_bounds(x - radius_pt, y - radius_pt, x + radius_pt, y + radius_pt)
        shape = self.page.new_shape()
        shape.draw_circle(fitz.Point(x, y), radius_pt)
        shape.finish(color=None, fill=color)
        shape.commit()

    def draw_right_angle(self, vertex, P1, P2, size_pt: float = 4.2, width: float = None, color=(0, 0, 0)):
        """教材标准小巧直角符号（默认边长 4.5 pt ≈ 1.6 mm，线宽 0.55 pt）"""
        v = self.to_pt(vertex)
        a = self.to_pt(P1)
        b = self.to_pt(P2)
        if width is None:
            width = self.aux_lw

        u1x, u1y = a[0] - v[0], a[1] - v[1]
        u2x, u2y = b[0] - v[0], b[1] - v[1]
        l1 = math.hypot(u1x, u1y)
        l2 = math.hypot(u2x, u2y)
        if l1 < 1e-4 or l2 < 1e-4:
            return
        u1x, u1y = u1x / l1, u1y / l1
        u2x, u2y = u2x / l2, u2y / l2

        c1 = (v[0] + u1x * size_pt, v[1] + u1y * size_pt)
        c2 = (v[0] + u2x * size_pt, v[1] + u2y * size_pt)
        mid = (c1[0] + u2x * size_pt, c1[1] + u2y * size_pt)
        self._reg_seg(c1, mid)
        self._reg_seg(mid, c2)

        shape = self.page.new_shape()
        shape.draw_polyline([fitz.Point(*c1), fitz.Point(*mid), fitz.Point(*c2)])
        shape.finish(color=color, width=width, closePath=False, lineCap=0, lineJoin=0)
        shape.commit()

    def draw_angle_arc(
        self, vertex, P1, P2,
        radius_pt: float = 8.0,
        label: str = None,
        label_offset_pt: float = 4.2,
        double: bool = False,
        width: float = None,
        font_pt: float = None,
        color=(0, 0, 0),
    ):
        """绘制精确劣角圆弧，并沿角平分线居中标注"""
        v = self.to_pt(vertex)
        a = self.to_pt(P1)
        b = self.to_pt(P2)
        if width is None:
            width = self.aux_lw
        if font_pt is None:
            font_pt = self.font_pt * 0.88

        ang1 = math.atan2(a[1] - v[1], a[0] - v[0])
        ang2 = math.atan2(b[1] - v[1], b[0] - v[0])
        diff = (ang2 - ang1) % (2.0 * math.pi)
        if diff > math.pi:
            ang1, ang2 = ang2, ang1
            diff = 2.0 * math.pi - diff

        steps = max(16, int(math.degrees(diff) / 3.0))
        for r_cur in ([radius_pt, radius_pt - 2.0] if double else [radius_pt]):
            arc_pts = []
            for i in range(steps + 1):
                t = ang1 + diff * i / steps
                pt = (v[0] + r_cur * math.cos(t), v[1] + r_cur * math.sin(t))
                arc_pts.append(pt)
                if i > 0:
                    self._reg_seg(arc_pts[-2], arc_pts[-1])
            shape = self.page.new_shape()
            shape.draw_polyline([fitz.Point(*p) for p in arc_pts])
            shape.finish(color=color, width=width, closePath=False, lineCap=0, lineJoin=1)
            shape.commit()

        if label:
            mid_ang = ang1 + diff / 2.0
            r_lbl = radius_pt + label_offset_pt
            lx = v[0] + r_lbl * math.cos(mid_ang)
            ly = v[1] + r_lbl * math.sin(mid_ang)
            self.draw_math_label_pt((lx, ly), label, font_pt=font_pt, color=color)

    def draw_tick_marks(self, P1, P2, count: int = 1, length_pt: float = 4.0, spacing_pt: float = 1.8, width: float = None, color=(0, 0, 0)):
        """在线段中点绘制等长短杠"""
        p1 = self.to_pt(P1)
        p2 = self.to_pt(P2)
        if width is None:
            width = self.aux_lw
        mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L < 1e-4:
            return
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        start_off = -(count - 1) * spacing_pt / 2.0
        for i in range(count):
            off = start_off + i * spacing_pt
            cx, cy = mx + ux * off, my + uy * off
            a = (cx + nx * length_pt / 2.0, cy + ny * length_pt / 2.0)
            b = (cx - nx * length_pt / 2.0, cy - ny * length_pt / 2.0)
            shape = self.page.new_shape()
            shape.draw_line(fitz.Point(*a), fitz.Point(*b))
            shape.finish(color=color, width=width)
            shape.commit()

    def draw_work_box(self, P_min, P_max, color=(0.65, 0.65, 0.65), width: float = 0.55, dash_pattern: str = "[3.0 2.2] 0"):
        """孤立点作图探究区的浅灰虚线边界框"""
        x1, y1 = P_min
        x2, y2 = P_max
        self.draw_polygon([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], closed=True, width=width, dashed=True, dash_pattern=dash_pattern, color=color)

    def draw_axes(self, x_range, y_range, origin_label: str = "O", x_label: str = "x", y_label: str = "y", width: float = None, font_pt: float = None):
        """标准教材平面直角坐标系"""
        if width is None:
            width = self.aux_lw
        if font_pt is None:
            font_pt = self.font_pt
        xmin, xmax = x_range
        ymin, ymax = y_range
        self.draw_segment((xmin, 0), (xmax, 0), width=width, arrow=True)
        self.draw_segment((0, ymin), (0, ymax), width=width, arrow=True)
        self.draw_math_label_world((xmax, 0), x_label, offset_pt=(-1.8, 5.5), font_pt=font_pt)
        self.draw_math_label_world((0, ymax), y_label, offset_pt=(-5.5, 2.0), font_pt=font_pt)
        if origin_label:
            self.draw_math_label_world((0, 0), origin_label, offset_pt=(-4.8, 5.5), font_pt=font_pt)

    def draw_function_curve(
        self,
        fn,
        x_range,
        y_clip=None,
        samples: int = 160,
        width: float = None,
        dashed: bool = False,
        dash_pattern: str = "[2.0 1.5] 0",
        color=(0, 0, 0),
        register_step: int = 4,
    ):
        """
        绘制通用函数曲线：自动处理间断/渐近线跳变，支持 y_clip 齐平裁剪与圆头收口。
        """
        if width is None:
            width = self.aux_lw if dashed else self.curve_lw
        xmin, xmax = x_range
        if samples < 2 or xmax <= xmin:
            return

        y_min_clip, y_max_clip = y_clip if y_clip is not None else (-1e18, 1e18)
        y_span = (y_max_clip - y_min_clip) if y_clip is not None else None

        def _eval_y(x):
            try:
                y = fn(x)
            except Exception:
                return None
            if y is None or not math.isfinite(y):
                return None
            return y

        def _clip_crossing(p_in, p_out):
            x1, y1 = p_in
            x2, y2 = p_out
            dy = y2 - y1
            if abs(dy) < 1e-12:
                return p_in
            if y2 > y_max_clip:
                t = (y_max_clip - y1) / dy
                return (x1 + t * (x2 - x1), y_max_clip)
            if y2 < y_min_clip:
                t = (y_min_clip - y1) / dy
                return (x1 + t * (x2 - x1), y_min_clip)
            return p_out

        def _flush_branch(pts):
            if len(pts) < 2:
                return
            pt_list = [self.to_pt(p) for p in pts]
            for idx in range(0, len(pt_list) - 1, max(1, register_step)):
                nxt = min(len(pt_list) - 1, idx + max(1, register_step))
                self._reg_seg(pt_list[idx], pt_list[nxt])
            for pt in pt_list:
                self._expand_bounds(pt[0], pt[1], pt[0], pt[1])
            shape = self.page.new_shape()
            shape.draw_polyline([fitz.Point(*p) for p in pt_list])
            shape.finish(
                color=color,
                width=width,
                closePath=False,
                dashes=dash_pattern if dashed else None,
                lineCap=1,
                lineJoin=1,
            )
            shape.commit()

        branch = []
        prev_pt = None
        prev_in = False
        for i in range(samples):
            x = xmin + (xmax - xmin) * i / (samples - 1)
            y = _eval_y(x)
            if y is None:
                _flush_branch(branch)
                branch = []
                prev_pt = None
                prev_in = False
                continue

            cur_in = (y_min_clip <= y <= y_max_clip)
            if prev_pt is not None:
                jump_limit = (y_span * 1.15) if y_span is not None else 1e6
                if abs(y - prev_pt[1]) > jump_limit:
                    _flush_branch(branch)
                    branch = []
                    prev_in = False

            if cur_in:
                if not prev_in and prev_pt is not None and not branch:
                    branch.append(_clip_crossing((x, y), prev_pt))
                branch.append((x, y))
            else:
                if prev_in and prev_pt is not None:
                    branch.append(_clip_crossing(prev_pt, (x, y)))
                    _flush_branch(branch)
                    branch = []
                elif branch:
                    _flush_branch(branch)
                    branch = []

            prev_pt = (x, y)
            prev_in = cur_in

        _flush_branch(branch)

    def draw_hyperbola(
        self,
        k: float,
        x_range,
        y_clip=None,
        samples: int = 160,
        width: float = None,
        dashed: bool = False,
        color=(0, 0, 0),
    ):
        """绘制反比例函数 y=k/x，自动按 x=0 拆正负两支并齐平裁剪"""
        xmin, xmax = x_range
        eps = max(1e-4, (xmax - xmin) * 1e-4)
        branches = []
        if xmin < -eps:
            branches.append((xmin, min(xmax, -eps)))
        if xmax > eps:
            branches.append((max(xmin, eps), xmax))
        for bx0, bx1 in branches:
            if bx1 > bx0:
                self.draw_function_curve(
                    lambda x, _k=k: _k / x,
                    (bx0, bx1),
                    y_clip=y_clip,
                    samples=samples,
                    width=width,
                    dashed=dashed,
                    color=color,
                )

    def draw_shaded_polygon(
        self,
        points,
        mode: str = "gray",
        gray_level: float = 0.88,
        hatch_spacing_pt: float = 3.2,
        hatch_lw: float = 0.35,
        color=(0, 0, 0),
    ):
        """绘制浅灰填充或 45° 细斜线剖面阴影（适配黑白印刷/油印）"""
        if len(points) < 3:
            return
        pts = [self.to_pt(P) for P in points]
        for pt in pts:
            self._expand_bounds(pt[0], pt[1], pt[0], pt[1])

        if mode == "gray":
            shape = self.page.new_shape()
            shape.draw_polyline([fitz.Point(*p) for p in pts])
            shape.finish(color=None, fill=(gray_level, gray_level, gray_level), closePath=True)
            shape.commit()
            return

        if mode == "hatch":
            # 45° 细斜线：在点坐标系满足 x + y = c
            cs = [p[0] + p[1] for p in pts]
            c_min, c_max = min(cs), max(cs)
            step = hatch_spacing_pt * math.sqrt(2.0)
            n = len(pts)
            c = c_min + step * 0.5
            shape = self.page.new_shape()
            while c < c_max:
                inters = []
                for i in range(n):
                    x1, y1 = pts[i]
                    x2, y2 = pts[(i + 1) % n]
                    f1 = x1 + y1 - c
                    f2 = x2 + y2 - c
                    if (f1 <= 0 < f2) or (f2 <= 0 < f1):
                        t = -f1 / (f2 - f1)
                        inters.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
                inters.sort(key=lambda p: p[0])
                for j in range(0, len(inters) - 1, 2):
                    shape.draw_line(fitz.Point(*inters[j]), fitz.Point(*inters[j + 1]))
                c += step
            shape.finish(color=color, width=hatch_lw, lineCap=0)
            shape.commit()

    # ------------------------------------------------------------------
    # 数学文字分词与智能避让标注
    # ------------------------------------------------------------------
    def _tokenize(self, text: str):
        tokens = []
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if "\u4e00" <= ch <= "\u9fff" or ch in "，。；：（）“”‘’、！《》":
                tokens.append((ch, "F_ZH"))
                i += 1
            elif ch in GREEK_CHARS:
                tokens.append((ch, "F_GRK"))
                i += 1
            elif ch.isalpha():
                j = i + 1
                while j < n and text[j].isalpha():
                    j += 1
                word = text[i:j]
                if word in UPRIGHT_TOKENS or (word in DIGIT_FOLLOWED_UNITS and i > 0 and text[i - 1].isdigit()):
                    tokens.append((word, "F_REG"))
                else:
                    tokens.append((word, "F_ITA"))
                i = j
            else:
                tokens.append((ch, "F_REG"))
                i += 1
        return tokens

    def _font_obj(self, key: str):
        return {
            "F_REG": self._font_reg,
            "F_ITA": self._font_ita,
            "F_GRK": self._font_greek,
            "F_ZH": self._font_zh,
        }[key]

    def _measure_math_text(self, text: str, font_pt: float):
        toks = self._tokenize(text)
        total_w = 0.0
        for tok, key in toks:
            total_w += self._font_obj(key).text_length(tok, fontsize=font_pt)
        h = font_pt * 0.72
        return total_w, h, toks

    def draw_math_label_pt(self, center_pt, text: str, font_pt: float = None, color=(0, 0, 0)):
        if font_pt is None:
            font_pt = self.font_pt
        w, h, toks = self._measure_math_text(text, font_pt)
        x0 = center_pt[0] - w / 2.0
        baseline_y = center_pt[1] + h / 2.0
        cur_x = x0
        for tok, key in toks:
            self.page.insert_text(
                fitz.Point(cur_x, baseline_y),
                tok,
                fontname=key,
                fontsize=font_pt,
                color=color,
            )
            cur_x += self._font_obj(key).text_length(tok, fontsize=font_pt)

        box = (x0 - 0.8, center_pt[1] - h / 2.0 - 0.8, x0 + w + 0.8, center_pt[1] + h / 2.0 + 0.8)
        self.placed_boxes.append(box)
        self._expand_bounds(*box)
        return box

    def draw_math_label_world(self, P, text: str, offset_pt=(0.0, 0.0), font_pt: float = None, color=(0, 0, 0)):
        px, py = self.to_pt(P)
        return self.draw_math_label_pt((px + offset_pt[0], py + offset_pt[1]), text, font_pt=font_pt, color=color)

    @staticmethod
    def _pt_to_seg_dist(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

    def _box_min_dist_to_obstacles(self, box):
        x0, y0, x1, y1 = box
        mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        samples = [
            (x0, y0), (mx, y0), (x1, y0),
            (x0, my), (mx, my), (x1, my),
            (x0, y1), (mx, y1), (x1, y1),
        ]
        min_d = 1e9
        for sx, sy in samples:
            for seg in self.obstacle_segments:
                d = self._pt_to_seg_dist(sx, sy, *seg)
                if d < min_d:
                    min_d = d
        for bx0, by0, bx1, by1 in self.placed_boxes:
            if not (x1 < bx0 or x0 > bx1 or y1 < by0 or y0 > by1):
                return -10.0
        return min_d

    def smart_label_point(
        self,
        P,
        text: str,
        dist_pt: float = 3.5,
        preferred_deg: float = None,
        font_pt: float = None,
        color=(0, 0, 0),
    ):
        """教材标准紧致智能避让标注（preferred_deg 为标准数学角：0°正右，90°正上）"""
        if font_pt is None:
            font_pt = self.font_pt
        px, py = self.to_pt(P)
        w, h, _ = self._measure_math_text(text, font_pt)

        if preferred_deg is None:
            ray_angles = []
            for x1, y1, x2, y2 in self.obstacle_segments:
                d1 = math.hypot(px - x1, py - y1)
                d2 = math.hypot(px - x2, py - y2)
                d_line = self._pt_to_seg_dist(px, py, x1, y1, x2, y2)
                if d1 < 3.0:
                    ray_angles.append(math.degrees(math.atan2(-(y2 - y1), x2 - x1)) % 360.0)
                elif d2 < 3.0:
                    ray_angles.append(math.degrees(math.atan2(-(y1 - y2), x1 - x2)) % 360.0)
                elif d_line < 3.0:
                    a1 = math.degrees(math.atan2(-(y2 - y1), x2 - x1)) % 360.0
                    ray_angles.extend([a1, (a1 + 180.0) % 360.0])
            if len(ray_angles) >= 2:
                ray_angles.sort()
                max_gap, best_mid = -1.0, 90.0
                for idx_a, a in enumerate(ray_angles):
                    b = ray_angles[idx_a + 1] if idx_a + 1 < len(ray_angles) else ray_angles[0] + 360.0
                    gap = b - a
                    if gap > max_gap:
                        max_gap, best_mid = gap, (a + gap / 2.0) % 360.0
                preferred_deg = best_mid
            elif len(ray_angles) == 1:
                preferred_deg = (ray_angles[0] + 180.0) % 360.0

        if preferred_deg is not None:
            angles = [preferred_deg] + [preferred_deg + s * d for d in range(10, 181, 10) for s in (1, -1)]
        else:
            angles = list(range(0, 360, 10))

        best_score = -1e9
        best_center = (px, py - dist_pt)
        for mult in (1.0, 1.25):
            r = dist_pt * mult
            for deg in angles:
                rad = math.radians(deg)
                ux, uy = math.cos(rad), -math.sin(rad)
                cx = px + ux * (r + w * 0.28)
                cy = py + uy * (r + h * 0.28)
                box = (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)
                min_d = self._box_min_dist_to_obstacles(box)

                ang_pen = 0.0
                if preferred_deg is not None:
                    diff = abs(((deg - preferred_deg + 180.0) % 360.0) - 180.0)
                    ang_pen = diff * 0.045

                clearance_score = min(min_d, 3.5) * 4.0
                if min_d < 1.2:
                    clearance_score -= (1.2 - min_d) * 30.0
                score = clearance_score - ang_pen - (mult - 1.0) * 6.0

                if score > best_score:
                    best_score = score
                    best_center = (cx, cy)
            if best_score > 6.0:
                break

        return self.draw_math_label_pt(best_center, text, font_pt=font_pt, color=color)

    def smart_label_polygon(self, points, labels, dist_pt: float = 3.5, font_pt: float = None, color=(0, 0, 0)):
        """自动沿多边形各顶点的外角平分线方向标注字母"""
        n = len(points)
        for i, (P, lbl) in enumerate(zip(points, labels)):
            prev_p = points[(i - 1) % n]
            next_p = points[(i + 1) % n]
            v1 = (prev_p[0] - P[0], prev_p[1] - P[1])
            v2 = (next_p[0] - P[0], next_p[1] - P[1])
            l1 = math.hypot(*v1) or 1.0
            l2 = math.hypot(*v2) or 1.0
            bx = -(v1[0] / l1 + v2[0] / l2)
            by = -(v1[1] / l1 + v2[1] / l2)
            pref_deg = math.degrees(math.atan2(by, bx))
            self.smart_label_point(P, lbl, dist_pt=dist_pt, preferred_deg=pref_deg, font_pt=font_pt, color=color)

    # ------------------------------------------------------------------
    # 导出与多子图横拼
    # ------------------------------------------------------------------
    def _get_clip(self, pad_pt: float = 2.5):
        x0, y0, x1, y1 = self.content_bounds
        return fitz.Rect(x0 - pad_pt, y0 - pad_pt, x1 + pad_pt, y1 + pad_pt)

    def save(self, png_path: str, dpi: int = 600, pad_pt: float = 2.5, pdf_path: str = None):
        clip = self._get_clip(pad_pt=pad_pt)
        pix = self.page.get_pixmap(dpi=dpi, clip=clip, alpha=False)
        pix.save(png_path)
        if pdf_path:
            self.page.set_cropbox(clip)
            self.doc.save(pdf_path)
        self.doc.close()
        return png_path, pix.width, pix.height

    @staticmethod
    def combine_horizontal(
        sub_figs,
        captions=None,
        output_path: str = "combined.png",
        gap_cm: float = 0.65,
        caption_font_pt: float = 8.0,
        dpi: int = 600,
        pad_pt: float = 3.0,
    ):
        """
        将多个 TextbookFigure 子图以真矢量方式横向拼合，并在各子图正下方居中排印宋体图注，
        最后以 600 DPI 导出统一高清 PNG。
        """
        gap_pt = gap_cm * PT_PER_CM
        clips = [sf._get_clip(pad_pt=2.0) for sf in sub_figs]
        heights = [c.height for c in clips]
        max_h = max(heights)

        has_cap = captions is not None and any(captions)
        cap_h = (caption_font_pt + 8.0) if has_cap else 0.0

        font_zh = fitz.Font(fontfile=FONT_SONGTI)
        font_reg = fitz.Font(fontfile=FONT_TNR_REG)
        font_ita = fitz.Font(fontfile=FONT_TNR_ITA)

        def _parse_cap(cap_text):
            toks = []
            for ch in cap_text:
                if "\u4e00" <= ch <= "\u9fff" or ch in "，。；：（）“”‘’、！《》":
                    toks.append((ch, "F_ZH", font_zh))
                elif ch.isalpha():
                    toks.append((ch, "F_ITA", font_ita))
                else:
                    toks.append((ch, "F_REG", font_reg))
            tw = sum(f.text_length(ch, fontsize=caption_font_pt) for ch, _, f in toks)
            return toks, tw

        cap_parsed = []
        col_widths = []
        for idx, clip in enumerate(clips):
            if has_cap and idx < len(captions) and captions[idx]:
                toks, tw = _parse_cap(captions[idx])
                cap_parsed.append((toks, tw))
                col_widths.append(max(clip.width, tw + 6.0))
            else:
                cap_parsed.append(([], 0.0))
                col_widths.append(clip.width)

        total_w = sum(col_widths) + gap_pt * (len(sub_figs) - 1) + 2 * pad_pt
        total_h = max_h + cap_h + 2 * pad_pt

        out_doc = fitz.open()
        out_page = out_doc.new_page(width=total_w, height=total_h)
        out_page.insert_font(fontname="F_ZH", fontfile=FONT_SONGTI)
        out_page.insert_font(fontname="F_REG", fontfile=FONT_TNR_REG)
        out_page.insert_font(fontname="F_ITA", fontfile=FONT_TNR_ITA)

        cur_x = pad_pt
        for idx, (sf, clip, col_w) in enumerate(zip(sub_figs, clips, col_widths)):
            sf.page.set_cropbox(clip)
            x_fig = cur_x + (col_w - clip.width) / 2.0
            y_off = pad_pt + (max_h - clip.height) / 2.0
            dest_rect = fitz.Rect(x_fig, y_off, x_fig + clip.width, y_off + clip.height)
            out_page.show_pdf_page(dest_rect, sf.doc, 0)

            toks, tw = cap_parsed[idx]
            if toks:
                tx = cur_x + (col_w - tw) / 2.0
                ty = pad_pt + max_h + caption_font_pt + 2.5
                for ch, fk, f in toks:
                    out_page.insert_text(fitz.Point(tx, ty), ch, fontname=fk, fontsize=caption_font_pt, color=(0, 0, 0))
                    tx += f.text_length(ch, fontsize=caption_font_pt)

            cur_x += col_w + gap_pt

        pix = out_page.get_pixmap(dpi=dpi, alpha=False)
        pix.save(output_path)
        out_doc.close()
        for sf in sub_figs:
            sf.doc.close()
        return output_path, pix.width, pix.height
