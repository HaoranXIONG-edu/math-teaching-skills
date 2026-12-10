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

## 没有原版字体的机器（如 Linux 服务器）

也可以把开源替代字体放进来，文件名保持上游原名。它们排在 macOS / Windows 系统原字体之后，只在找不到原版时使用：

| 文件名 | 代替 | 来源（均为 SIL OFL 开源许可） |
|---|---|---|
| `NotoSerifCJKsc-Regular.otf` | 宋体 | [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk/tree/main/Serif/OTF/SimplifiedChinese) |
| `STIXGeneral-Regular.otf` / `-Italic.otf` / `-Bold.otf` | Times New Roman 与希腊字母（优先，含 ∠ △ ≌ ∽ ∥ 等符号） | Debian 包 `fonts-stix` |
| `LiberationSerif-Regular.ttf` / `-Italic.ttf` / `-Bold.ttf` | Times New Roman（STIX 缺失时） | Debian 包 `fonts-liberation` |

不需要 root：`apt-get download fonts-stix fonts-liberation` 下载 `.deb`，`dpkg-deb -x 包.deb 目录` 解开后把字体复制进来即可。替代字体与原版字形略有差别，正式印刷稿仍建议用原版字体出图。

这里没有的字体，会继续到系统里找（macOS、Windows、Linux 常见位置，最后用 `fc-match`）。
也可以用环境变量直接指定，例如 `MATH_FONT_SONGTI=/path/to/font.ttf`。

运行 `python3 _math_shared/drawing/math_fonts.py` 可查看本机实际用到的字体。
