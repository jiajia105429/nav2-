#!/usr/bin/env bash
# =============================================================
# 打包 chapt8 源码（学生复现版）
#   只保留 chapt8_ws/src 与 learn_pluginlib/src，
#   丢掉 build/ install/ log/ 等编译产物。
#
# 用法：
#   bash 打包源码.sh              # 默认用 ~/chapt8，没有就克隆
#   bash 打包源码.sh /path/to/chapt8
#
# 产物：~/chapt8_deliver/chapt8_src_<日期>_<commit>.zip
# =============================================================
set -euo pipefail

REPO_URL="https://github.com/JKL-3484/chapt8.git"
REPO_DIR="${1:-$HOME/chapt8}"
PKG_NAME="chapt8_src"
WORK="$HOME/.cache/chapt8_pack"
OUT_DIR="$HOME/chapt8_deliver"
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

say() { printf '\n\033[1;36m[%s/6]\033[0m %s\n' "$1" "$2"; }
die() { printf '\033[1;31m[错误]\033[0m %s\n' "$1" >&2; exit 1; }

command -v git >/dev/null 2>&1 || die "没装 git：sudo apt install -y git"
command -v zip >/dev/null 2>&1 || die "没装 zip：sudo apt install -y zip"

say 1 "准备仓库：$REPO_DIR"
if [ -d "$REPO_DIR/.git" ]; then
  echo "  已有克隆，直接使用"
else
  echo "  未找到，开始克隆（--depth 1，不含历史）"
  git clone --depth 1 "$REPO_URL" "$REPO_DIR" || die "克隆失败：检查网络，或先手动 git clone"
fi
COMMIT="$(git -C "$REPO_DIR" rev-parse --short HEAD)"
echo "  commit: $COMMIT"

say 2 "清理工作区"
rm -rf "$WORK"
mkdir -p "$WORK/$PKG_NAME"

say 3 "复制源码（排除 build / install / log）"
[ -d "$REPO_DIR/chapt8_ws/src" ] || die "找不到 $REPO_DIR/chapt8_ws/src，仓库结构不对？"
cp -a "$REPO_DIR/chapt8_ws/src" "$WORK/$PKG_NAME/"
if [ -d "$REPO_DIR/learn_pluginlib/src" ]; then
  mkdir -p "$WORK/$PKG_NAME/learn_pluginlib"
  cp -a "$REPO_DIR/learn_pluginlib/src" "$WORK/$PKG_NAME/learn_pluginlib/"
fi
find "$WORK/$PKG_NAME" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
find "$WORK/$PKG_NAME" -type f \( -name '*.pyc' -o -name '*.o' -o -name '*.a' \) -delete 2>/dev/null || true

say 4 "加入巡检脚本"
mkdir -p "$WORK/$PKG_NAME/chapt8_ops"
if [ -f "$SELF_DIR/chapt8_ops/health_check.py" ]; then
  cp "$SELF_DIR/chapt8_ops/health_check.py" "$WORK/$PKG_NAME/chapt8_ops/"
  echo "  health_check.py 已放入 chapt8_ops/"
else
  echo "  （跳过：本目录下没有 chapt8_ops/health_check.py）"
fi

say 5 "写 MANIFEST 与 VERSION"
{
  echo "repo: $REPO_URL"
  echo "commit: $COMMIT"
  echo "date: $(date -Iseconds)"
  echo "host: $(hostname)"
  echo "ros: ${ROS_DISTRO:-unknown}"
  echo "files: $(find "$WORK/$PKG_NAME" -type f | wc -l)"
  echo
  echo "== 文件清单 =="
  ( cd "$WORK/$PKG_NAME" && find . -type f | sort )
} > "$WORK/$PKG_NAME/MANIFEST.txt"

say 6 "压缩"
mkdir -p "$OUT_DIR"
ZIP="$OUT_DIR/${PKG_NAME}_$(date +%Y%m%d)_${COMMIT}.zip"
( cd "$WORK" && zip -qr "$ZIP" "$PKG_NAME" -x '*/__pycache__/*' )
SHA="$(sha256sum "$ZIP" | cut -d' ' -f1)"
SIZE="$(du -h "$ZIP" | cut -f1)"

printf '\n\033[1;32m完成\033[0m\n'
echo "  文件: $ZIP"
echo "  大小: $SIZE"
echo "  sha256: $SHA"
printf '\n下一步：\n'
echo "  1) scp \"$ZIP\" 学生机器:~"
echo "  2) 学生执行: unzip ${PKG_NAME}_*.zip -d ~/chapt8"
echo "  3) 按 docs/复现RUNBOOK.md 启动"
