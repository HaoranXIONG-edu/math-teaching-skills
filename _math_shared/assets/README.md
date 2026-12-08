# 本地字体目录

这里放本机专用的字体文件，不进 Git（字体有版权，且体积大）。

`_math_shared/drawing/math_fonts.py` 会优先使用这里的字体，文件名固定：

| 文件名 | 用途 |
|---|---|
| `SongtiRegular.ttf` | 中文宋体（单字面，PyMuPDF 可直接使用） |
| `TimesNewRoman.ttf` | Times New Roman 正体 |
| `TimesNewRomanItalic.ttf` | Times New Roman 斜体 |
| `TimesNewRomanBold.ttf` | Times New Roman 粗体 |
| `STIXGeneralItalic.otf` | 希腊字母斜体 |

这里没有的字体，会继续到系统里找（macOS、Windows、Linux 常见位置，最后用 `fc-match`）。
也可以用环境变量直接指定，例如 `MATH_FONT_SONGTI=/path/to/font.ttf`。

运行 `python3 _math_shared/drawing/math_fonts.py` 可查看本机实际用到的字体。
