#!/usr/bin/env bash
# 等用户放下手机：距最近一次触摸 ≥ $1 毫秒（默认 180000）且连续两次读到，才输出 IDLE 退出；最长等 $2 秒（默认 1800）。
# 只读 dumpsys，不碰前台。用法：bash qa/lib/waitidle.sh [idle_ms=180000] [max_wait_sec=1800]
# adb 取法：环境变量 ADB（原样使用），否则与驾驭库同一套——直接问 qa/lib/drv.py。
IDLE_MS="${1:-180000}"
MAX="${2:-1800}"
ADB="${ADB:-$(python -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import drv; print(drv.ADB)' "$(dirname "$0")" 2>/dev/null || command -v adb || true)}"
[ -n "$ADB" ] || { echo "找不到 adb：设环境变量 ADB，或安装 Android SDK" >&2; exit 2; }
start=$(date +%s)
hits=0
ms=0
while [ $(( $(date +%s) - start )) -lt "$MAX" ]; do
  ms=$("$ADB" shell "dumpsys power | grep -m1 'lastUserActivityTime='" 2>/dev/null | tr -d '\r' | grep -o '[0-9]* ms ago' | grep -o '[0-9]*')
  if [ -n "$ms" ] && [ "$ms" -ge "$IDLE_MS" ]; then
    hits=$((hits + 1))
  else
    hits=0
  fi
  if [ "$hits" -ge 2 ]; then
    wake=$("$ADB" shell "dumpsys power | grep -m1 'mWakefulness='" 2>/dev/null | tr -d '\r' | grep -o 'mWakefulness=[A-Za-z]*')
    focus=$("$ADB" shell "dumpsys window | grep -m1 mCurrentFocus" 2>/dev/null | tr -d '\r' | cut -c1-110)
    echo "IDLE: user idle ${ms} ms at $(date '+%H:%M:%S'); ${wake}; ${focus}"
    exit 0
  fi
  sleep 5
done
echo "TIMEOUT: user still touching the phone after ${MAX}s ($(date '+%H:%M:%S')); last idle ${ms} ms"
exit 0
