#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨平台数学字体查找 (math_fonts.py)

所有绘图/量算脚本都从这里取字体，不再各自写死 macOS 路径。

    from math_fonts import find_font
    path, index = find_font("songti")                    # PIL：ImageFont.truetype(path, size, index=index)
    path, _ = find_font("songti", single_face=True)      # PyMuPDF：只能读 .ttc 的第 0 个字面

字体种类（kind）：
    songti        中文宋体
    serif         Times New Roman 正体
    serif_italic  Times New Roman 斜体
    serif_bold    Times New Roman 粗体
    greek_italic  希腊字母斜体（STIXGeneral Italic）

查找顺序：
    1. 环境变量 MATH_FONT_<KIND>（如 MATH_FONT_SONGTI=/path/to/font.ttf），取第 0 个字面；
    2. _math_shared/assets/ 下的原版字体（如 SongtiRegular.ttf，不进 Git）；
    3. macOS、Windows 的常见安装位置，然后是 assets/ 里的开源替代字体
       （NotoSerifCJKsc / STIXGeneral / LiberationSerif），再是 Linux 系统字体；
    4. fontconfig 的 fc-match（Linux 上兜底）。
都找不到时抛出 FileNotFoundError，并提示设哪个环境变量。
"""

import os
import shutil
import subprocess
import sys

ASSETS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "assets"
)

_MAC = "/System/Library/Fonts/Supplemental"
_WIN = "C:/Windows/Fonts"

# kind -> [(路径, ttc 字面序号)]；排在前面的优先。
_CANDIDATES = {
    "songti": [
        (os.path.join(ASSETS_DIR, "SongtiRegular.ttf"), 0),
        (f"{_MAC}/Songti.ttc", 0),
        ("/Library/Fonts/Songti.ttc", 0),
        ("/System/Library/Fonts/STHeiti Light.ttc", 0),
        (f"{_WIN}/simsun.ttc", 0),
        # 开源替代字体也可放进 assets/（见 assets/README.md），排在系统原字体之后
        (os.path.join(ASSETS_DIR, "NotoSerifCJKsc-Regular.otf"), 0),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 2),
        ("/usr/share/fonts/noto-cjk/NotoSerifCJK-Regular.ttc", 2),
        ("/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/arphic/uming.ttc", 0),
    ],
    "serif": [
        (os.path.join(ASSETS_DIR, "TimesNewRoman.ttf"), 0),
        (f"{_MAC}/Times New Roman.ttf", 0),
        ("/Library/Fonts/Times New Roman.ttf", 0),
        (f"{_WIN}/times.ttf", 0),
        ("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf", 0),
        # Linux：STIXGeneral 与 Times 同风格且含 ∠ △ ≌ ∽ ∥ ⊥ 等符号，优先于 Liberation Serif
        (os.path.join(ASSETS_DIR, "STIXGeneral-Regular.otf"), 0),
        ("/usr/share/fonts/opentype/stix/STIXGeneral-Regular.otf", 0),
        ("/usr/share/fonts/stix/STIXGeneral-Regular.otf", 0),
        (os.path.join(ASSETS_DIR, "LiberationSerif-Regular.ttf"), 0),
        ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", 0),
        ("/usr/share/fonts/liberation-serif/LiberationSerif-Regular.ttf", 0),
    ],
    "serif_italic": [
        (os.path.join(ASSETS_DIR, "TimesNewRomanItalic.ttf"), 0),
        (f"{_MAC}/Times New Roman Italic.ttf", 0),
        ("/Library/Fonts/Times New Roman Italic.ttf", 0),
        (f"{_WIN}/timesi.ttf", 0),
        ("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Italic.ttf", 0),
        # Linux：STIXGeneral 与 Times 同风格且含 ∠ △ ≌ ∽ ∥ ⊥ 等符号，优先于 Liberation Serif
        (os.path.join(ASSETS_DIR, "STIXGeneral-Italic.otf"), 0),
        ("/usr/share/fonts/opentype/stix/STIXGeneral-Italic.otf", 0),
        ("/usr/share/fonts/stix/STIXGeneral-Italic.otf", 0),
        (os.path.join(ASSETS_DIR, "LiberationSerif-Italic.ttf"), 0),
        ("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf", 0),
        ("/usr/share/fonts/liberation-serif/LiberationSerif-Italic.ttf", 0),
    ],
    "serif_bold": [
        (os.path.join(ASSETS_DIR, "TimesNewRomanBold.ttf"), 0),
        (f"{_MAC}/Times New Roman Bold.ttf", 0),
        ("/Library/Fonts/Times New Roman Bold.ttf", 0),
        (f"{_WIN}/timesbd.ttf", 0),
        ("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold.ttf", 0),
        # Linux：STIXGeneral 与 Times 同风格且含 ∠ △ ≌ ∽ ∥ ⊥ 等符号，优先于 Liberation Serif
        (os.path.join(ASSETS_DIR, "STIXGeneral-Bold.otf"), 0),
        ("/usr/share/fonts/opentype/stix/STIXGeneral-Bold.otf", 0),
        ("/usr/share/fonts/stix/STIXGeneral-Bold.otf", 0),
        (os.path.join(ASSETS_DIR, "LiberationSerif-Bold.ttf"), 0),
        ("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", 0),
        ("/usr/share/fonts/liberation-serif/LiberationSerif-Bold.ttf", 0),
    ],
    "greek_italic": [
        (os.path.join(ASSETS_DIR, "STIXGeneralItalic.otf"), 0),
        (f"{_MAC}/STIXGeneralItalic.otf", 0),
        (os.path.join(ASSETS_DIR, "STIXGeneral-Italic.otf"), 0),
        ("/usr/share/fonts/opentype/stix/STIXGeneral-Italic.otf", 0),
        ("/usr/share/fonts/stix/STIXGeneral-Italic.otf", 0),
    ],
}

# fc-match 兜底用的字体描述。
_FC_PATTERNS = {
    "songti": ["Songti SC", "SimSun", "Noto Serif CJK SC", "AR PL UMing CN"],
    "serif": ["Times New Roman"],
    "serif_italic": ["Times New Roman:italic"],
    "serif_bold": ["Times New Roman:bold"],
    "greek_italic": ["STIXGeneral:italic", "Times New Roman:italic"],
}

_cache = {}


def _fc_match(pattern):
    if not shutil.which("fc-match"):
        return None
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}:%{index}", pattern],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return None
    path, _, index = out.rpartition(":")
    if path and os.path.exists(path):
        return path, int(index or 0)
    return None


def find_font(kind, single_face=False):
    """返回 (字体文件路径, ttc 字面序号)。

    single_face=True 时优先选第 0 个字面就是目标字体的文件，
    给只能读 .ttc 第 0 个字面的 PyMuPDF 用。
    """
    key = (kind, single_face)
    if key in _cache:
        return _cache[key]
    if kind not in _CANDIDATES:
        raise ValueError(f"未知字体种类 {kind!r}，可选：{', '.join(_CANDIDATES)}")

    env_name = f"MATH_FONT_{kind.upper()}"
    env_path = os.environ.get(env_name)
    if env_path:
        if not os.path.exists(env_path):
            raise FileNotFoundError(f"{env_name}={env_path} 指向的文件不存在")
        _cache[key] = (env_path, 0)
        return _cache[key]

    found = [(p, i) for p, i in _CANDIDATES[kind] if os.path.exists(p)]
    if not found:
        for pattern in _FC_PATTERNS[kind]:
            hit = _fc_match(pattern)
            if hit:
                found.append(hit)
                break
    if not found and kind == "greek_italic":
        found.append(find_font("serif_italic", single_face))

    if not found:
        raise FileNotFoundError(
            f"找不到 {kind} 字体。请安装对应字体，或设置环境变量 {env_name}=<字体文件路径>，"
            f"或把字体放进 {ASSETS_DIR}/"
        )
    if single_face:
        found.sort(key=lambda c: c[1] != 0)  # 稳定排序：第 0 字面的文件优先
        if found[0][1] != 0:
            print(
                f"[math_fonts] 警告：{kind} 只找到 {found[0][0]} 的第 {found[0][1]} 个字面，"
                f"PyMuPDF 只能读第 0 个字面，字形可能不对；可设置 {env_name}",
                file=sys.stderr,
            )
    _cache[key] = found[0]
    return found[0]


if __name__ == "__main__":
    for k in _CANDIDATES:
        print(f"{k:13s} PIL: {find_font(k)}  PyMuPDF: {find_font(k, single_face=True)[0]}")
