#!/usr/bin/env bash
# 造数脚本（可重放）：往 qa 包内部的 files/topics/ 注入「N 个主题 × M 条」的主题文档。
# 用途：TC-080／TC-081 性能门槛的前置（≥10 主题×数十条），以及 TC-041／TC-047 这类「主题须在内部目录」的前置。
#
# 来历：原名 scripts/t27-seed-topics.sh（v1.6.1 工期 T-27 落库）；2026-12-03 随测试子项目迁入 qa/lib/ 并改名。
# 自那一次起默认只注入 qa 包（com.yiyue31.android.appendo.qa）——验收不碰日常包（TD-069）。
#
# 为什么走内部目录：realme RMX3560 的 FUSE 拒绝 run-as 访问 /storage/emulated/0/Android/data/<pkg>/
# （外部应用目录），「run-as 直写 topics/」在本机不可达。TopicRepository 的候选目录是内外两处合并扫描
# （外部优先＋同名去重），内部 files/topics 里的主题照样会被列出。
# 注入的文件没有 created_* SP 键——首见时以 file.lastModified() 回写一次（排序稳定不漂移）。
#
# 用法：
#   bash qa/lib/seed-topics.sh seed [主题数=10] [每主题条数=30]
#   bash qa/lib/seed-topics.sh clean
# 环境变量：ADB（adb 可执行文件，原样使用；缺省与驾驭库同一套取法——直接问 qa/lib/drv.py）、
#           DEVICE（多设备时的序列号）、PKG（包名，缺省 qa 包）。
# 日常包（不带 .qa）默认拒绝——那会把「性能造数主题」混进真实数据；确实需要时加 ALLOW_DAILY=1。
set -euo pipefail

# adb 必须与驾驭库用同一只：两边各找各的会落到不同的 SDK，版本一旦不同，后启动的会重启 adb server，打断并行的脚本
ADB="${ADB:-$(python -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import drv; print(drv.ADB)' "$(dirname "$0")" 2>/dev/null || command -v adb || true)}"
[ -n "$ADB" ] || { echo "找不到 adb：设环境变量 ADB，或安装 Android SDK" >&2; exit 2; }
DEVICE="${DEVICE:-}"            # 多设备时指定 -s 序列号
PKG="${PKG:-com.yiyue31.android.appendo.qa}"
DAILY=com.yiyue31.android.appendo
TMP=/data/local/tmp/appendo-seed

if [ "$PKG" = "$DAILY" ] && [ "${ALLOW_DAILY:-}" != "1" ]; then
  echo "refused: PKG 是日常包（$DAILY）。验收只碰 qa 包（TD-069）；确有需要请加 ALLOW_DAILY=1。" >&2
  exit 2
fi

adb_cmd() { if [ -n "$DEVICE" ]; then "$ADB" -s "$DEVICE" "$@"; else "$ADB" "$@"; fi; }

case "${1:-seed}" in
  clean)
    adb_cmd shell "rm -rf $TMP"
    adb_cmd shell "run-as $PKG rm -rf files/topics-seed-marker files/topics" || true
    echo "cleaned（内部 files/topics 整目录移除——若外部目录有同名主题不受影响）"
    exit 0
    ;;
  seed) ;;
  *) echo "usage: $0 [seed|clean] [topics=10] [entries=30]"; exit 1 ;;
esac

TOPICS="${2:-10}"; PER="${3:-30}"
# 个数必须是正整数。不校验的话，`seq 1 abc` 的失败不会触发 set -e（for 列表里命令替换的退出码被丢弃），
# 循环空转之后照样建目录、照样报「seeded」。
posint() { case "$2" in ''|*[!0-9]*) return 1 ;; esac; [ "$((10#$2))" -ge 1 ]; }
if ! { posint TOPICS "$TOPICS" && posint PER "$PER"; }; then
  echo "usage: $0 seed [topics=10] [entries=30]——两个数都须是正整数，收到「$TOPICS」「$PER」" >&2
  exit 1
fi

# 1) 本地生成主题文件（FILE_HEADER＋条目块，同 §5.1 格式；ts 秒级旧格式合法——宽松正则兼容）
# Windows Git Bash：mktemp 的 /tmp 形态对 adb.exe 不可读——转 Windows 绝对路径
WORK="$(mktemp -d)"
WORK="$(cygpath -w "$WORK" 2>/dev/null || echo "$WORK")"
trap 'rm -rf "$WORK"' EXIT
for t in $(seq 1 "$TOPICS"); do
  f="$WORK/seed$t.md"
  printf '# Appendo\n' > "$f"
  for e in $(seq 1 "$PER"); do
    ts=$(printf '2026-01-%02d %02d:00:00' "$t" "$e")
    printf -- '\n---\n\n## %s\n\n性能造数主题 %d 条目 %d（内部目录注入）\n\n---\n' "$ts" "$t" "$e" >> "$f"
  done
done

# 2) 推到设备中转目录（world-readable），再经 run-as 收进内部 files/topics
adb_cmd shell "rm -rf $TMP && mkdir -p $TMP"
for t in $(seq 1 "$TOPICS"); do
  adb_cmd push "$WORK/seed$t.md" "$TMP/seed$t.md" > /dev/null
  adb_cmd shell "chmod 644 $TMP/seed$t.md"
done
adb_cmd shell "run-as $PKG sh -c 'mkdir -p files/topics'"
for t in $(seq 1 "$TOPICS"); do
  adb_cmd shell "run-as $PKG sh -c 'cp $TMP/seed$t.md files/topics/seed$t.md'"
done
adb_cmd shell "rm -rf $TMP"

echo "seeded: $TOPICS topics × $PER entries → run-as $PKG files/topics/（内部候选目录）"
echo "验证：adb shell run-as $PKG ls files/topics | wc -l"
