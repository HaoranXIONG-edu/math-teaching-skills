#!/bin/bash
# =============================================================================
# LibreOffice 无头(headless)转 PDF 的中文字体环境配置 —— macOS
#
# 【背景 / 排查结论】
#   - 本机无 fontconfig（fc-list / fc-cache 不存在），不能走 fontconfig 路线。
#   - LO 在本机未枚举到 ~/Library/Fonts 下的 CJK 字体，headless 转 PDF 时
#     所有汉字渲染成方框；根因是 LO 字体列表里没有任何 CJK 轮廓字体，
#     不是字体名匹配问题。
#   - 验证可行方案：把中文字体放进 LO profile 下的 user/fonts 目录，
#     LO 启动时自动加载；该目录位于用户 profile，持久且不随 LO 升级被清掉。
#
# 【用法】
#   bash setup_lo_cjk_fonts.sh
#   之后正常无头转换：
#     soffice --headless --convert-to pdf <file.docx> --outdir <dir>
#
# 【已验证可命中的字体名（docx 里 eastAsia 可写这些）】
#   宋体 / SimSun，黑体 / SimHei，楷体 / Kaiti，仿宋 / FangSong，
#   Noto Sans CJK SC，Songti SC，STSong。中文名找不到精确命中时会回退到
#   同族 CJK 字体，版式校验不受影响。
# =============================================================================
set -euo pipefail

SRC="$HOME/Library/Fonts"
UF="$HOME/Library/Application Support/LibreOffice/4/user/fonts"
mkdir -p "$UF"

# 源字体文件名（与 ~/Library/Fonts 下保持一致）
FONTS=(
  Simsun.ttc
  SimHei.ttf
  Kaiti.ttf
  Fangsong.ttf
  NotoSansCJKsc-Regular.otf
)

installed=0
for f in "${FONTS[@]}"; do
  if [ -f "$SRC/$f" ]; then
    cp -f "$SRC/$f" "$UF/"
    echo "已安装: $f"
    installed=1
  else
    echo "跳过(源缺失): $f"
  fi
done

# 清理 LO 字体枚举缓存，强制下次启动重扫
rm -rf "$HOME/Library/Application Support/LibreOffice/4/cache"

if [ "$installed" -eq 1 ]; then
  echo "完成。字体位于: $UF"
else
  echo "警告: 未找到任何源字体，请先确认 ~/Library/Fonts 下有 CJK 字体。"
  exit 1
fi
