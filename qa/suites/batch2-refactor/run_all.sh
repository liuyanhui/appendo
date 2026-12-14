#!/usr/bin/env bash
# 批次二回归套件的一键跑法：按顺序跑本目录的脚本，每份之前先等用户放下手机。
# 护栏中止（用户在用手机）自动重试，最多 3 次——重试时脚本自己从断点续跑（已过的腿不重跑，见 common.Legs）；
# 判据不通过或脚本异常不重试，照常往下跑下一份。
# 手机随时可能被拿走：adb 里没有设备就立刻停（退出码 3）——接回后重跑同一条命令，各脚本从各自的断点续跑。
# 会话租约（可选）：环境变量 B2_SESSION_HB 指向 Claude Code 会话转录的路径——它 40 分钟没动过（额度用完、会话停摆），
# 就不再起新的一份（退出码 4）；脚本自己也会在下一个腿边界停下。没设这个变量＝手工单跑，不查。
# 断点续跑的时间线落 qa/out/b2-status.log（每份起跑、结束，腿与步的打点由脚本自己写），一行现状落 qa/out/b2-status.txt。
# 用法：bash qa/suites/batch2-refactor/run_all.sh [脚本名 …]     缺省＝全套；只跑几份就把名字列出来（.py 可省）
#       例：bash qa/suites/batch2-refactor/run_all.sh tw_topics.py cfg_recreate
# S 组放最后：它把应用切到自定义目录，跑完收尾才回默认模式。全套约 80 分钟。
# 退出码：全部通过 0；有没过的 1；手机不在 3；会话租约过期 4。每份的输出落 qa/out/run-<脚本名>.log；证据行照常追加到 qa/out/evidence-log.md。
set -u
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
lib="$repo/qa/lib"
ADB="${ADB:-$(python -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import drv; print(drv.ADB)' "$lib" 2>/dev/null || command -v adb || true)}"
[ -n "$ADB" ] || { echo "找不到 adb：设环境变量 ADB，或装 Android SDK 后在仓库根建 local.properties" >&2; exit 2; }
out="$(python -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import drv; print(drv.OUT)' "$lib")" || exit 2
mkdir -p "$out"

present() { "$ADB" get-state 2>/dev/null | tr -d '\r' | grep -qx 'device'; }
gone() { echo "== $(date '+%H:%M:%S') 手机不在（adb 里没有设备）——停在这里；接回后重跑同一条命令，各脚本从断点续跑"; exit 3; }
lease() { (cd "$repo" && python -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import common; sys.exit(0 if common.lease_ok() else 1)' "$here"); }
note() {   # note <时间线文字> [<一行现状>]——与脚本写的是同两个文件
  local stamp; stamp="$(date '+%Y-%m-%d %H:%M:%S')"
  printf '%s 一键跑法｜%s\n' "$stamp" "$1" >> "$out/b2-status.log"
  [ "$#" -lt 2 ] || printf '%s %s\n' "$stamp" "$2" > "$out/b2-status.txt"
}
wait_idle() {   # 等用户放下手机；等的过程中手机被拔走就别干等一个小时
  bash qa/lib/waitidle.sh 120000 3600 &
  local w=$!
  while kill -0 "$w" 2>/dev/null; do
    present || { kill "$w" 2>/dev/null; wait "$w" 2>/dev/null; return 3; }
    sleep 5
  done
  wait "$w" 2>/dev/null
}

if [ "$#" -gt 0 ]; then
  list=("$@")
else
  list=(a_basic_share.py m1_archive.py m2_topic_archive.py tw_topics.py cfg_recreate.py s1_saf_invalid.py s2_saf_recover.py)
fi
result=()
for s in "${list[@]}"; do
  [ "${s##*.}" = "py" ] || s="$s.py"
  name="${s%.py}"
  rc=3
  for try in 1 2 3; do
    present || gone
    (cd "$repo" && wait_idle) || gone
    lease || {
      note "会话租约过期——不再起新的一份（$name）" "没在跑：会话租约过期，停在 $name 之前"
      echo "== $(date '+%H:%M:%S') 会话租约过期（会话 40 分钟没动静）——停在这里；会话回来后重跑同一条命令，各脚本从断点续跑"
      note "汇总：${result[*]:-（一份都没跑）}"
      exit 4
    }
    echo "== $(date '+%H:%M:%S') start $name (try $try)"
    note "$name 起跑（第 $try 次）" "$name｜起跑"
    if [ "$name" = "s2_saf_recover" ]; then
      (cd "$repo" && python -u -I "qa/suites/batch2-refactor/$s" all) < /dev/null > "$out/run-$name.log" 2>&1
    else
      (cd "$repo" && python -u -I "qa/suites/batch2-refactor/$s") < /dev/null > "$out/run-$name.log" 2>&1
    fi
    rc=$?
    present || gone
    why="$(grep -a '❌ 中止' "$out/run-$name.log" | tail -1 | cut -c1-220)"
    [ "$rc" -eq 0 ] && why=""
    note "$name 结束 rc=$rc${why:+｜$why}" "没在跑：$name 结束 rc=$rc"
    if [ "$rc" -eq 0 ]; then break; fi
    if grep -qE "前台不是 qa 包|手机一直有人在操作|qa 包拉不到前台" "$out/run-$name.log"; then
      echo "   （护栏中止：用户在用手机——稍后重试，脚本从断点续跑）"
      continue
    fi
    break
  done
  echo "== $(date '+%H:%M:%S') $name rc=$rc"
  result+=("$name=$rc")
done
echo "汇总：${result[*]}"
note "汇总：${result[*]}" "没在跑：汇总 ${result[*]}"
bad=0
for r in "${result[@]}"; do [ "${r##*=}" = "0" ] || bad=1; done
exit "$bad"
