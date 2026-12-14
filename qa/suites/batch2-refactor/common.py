# -*- coding: utf-8 -*-
"""批次二「当前文档单点归属与存储重构」真机回归脚本（本目录）的共用小件——各脚本都 `from common import *`。

通道事实（2026-12-08，RMX3560／Android 14）：run-as 读不了外部私有目录，但 adb shell 直达可用——
外部文件（主文件、归档件、外部 topics/）一律走 shell；内部 files/ 与 shared_prefs/ 走 run-as。
期望字面从源码取（红线 6）：mc() 按名字读 ui/Microcopy.kt 并代入参数，不凭印象抄。
期望字面从源码取的 mc()／src_pin、两条文件通道、复位、连拍、带位置的脚本外壳都在这里；夜间模式的两步还原在 qa/lib/ev.py。

自检（不碰手机）：python -I qa/suites/batch2-refactor/common.py"""
import json
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
from drv import *  # noqa
from drv import run as adb_run  # ev.run（脚本外壳）会盖掉同名，adb 调用用别名
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entry_boxes, entries_ui, card_center,
                swipe_right_at, mark, share, type_into, hide_ime, field, field_text, clear_field, restore_night,
                entries_of, to_main, run, night_state)  # noqa

SP_MAIN = 'shared_prefs/appendo.xml'
SP_TOPICS = 'shared_prefs/appendo_topics.xml'
MAIN = 'Appendo.md'
CARD_RE = r'^Appendo_(?:.+?_\d{8}_\d{6}|\d{8}_\d{6})(?:_\d+)?$'   # 归档卡标题（不带 .md）：主界面 Appendo_<ts>／主题 Appendo_<主题>_<ts>／同秒后缀 _n


# ---------------- 期望字面：从源码取 ----------------

def src(path_rel):
    return open(SRC_MAIN + path_rel, encoding='utf-8').read()


MC_LINES = src('ui/Microcopy.kt').split('\n')


def _mc_def(name):
    """Microcopy 成员：((参数名…), 右值表达式)。右值行尾有 '+' 时续行。"""
    for i, line in enumerate(MC_LINES):
        if re.match(r'\s*(?:const val|fun)\s+%s\b' % re.escape(name), line):
            check('=' in line, 'Microcopy.%s 不是单表达式定义' % name)
            sig, rhs = line.split('=', 1)
            j = i
            # 右值在下一行起（行尾只有「=」）或行尾「+」续行时接着取
            while (not rhs.strip() or rhs.rstrip().endswith('+')) and j + 1 < len(MC_LINES):
                j += 1
                rhs += MC_LINES[j]
            head = sig.split('(', 1)[0]
            params = re.findall(r'(\w+)\s*:\s*\w+', sig) if re.search(r'\bfun\b', head) else []
            return params, rhs.strip()
    raise Fail('Microcopy 里找不到 %s' % name)


def _ktmpl(s, env):
    """Kotlin 字符串模板求值：只支持 $name／${name}，转义按 Kotlin 规则还原。"""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s):
            out.append({'n': '\n', 't': '\t', '"': '"', "'": "'", '\\': '\\', '$': '$'}.get(s[i + 1], s[i + 1]))
            i += 2
        elif c == '$':
            m = re.match(r'\$\{(\w+)\}|\$(\w+)', s[i:])
            check(m is not None, 'Microcopy 里有不支持的模板表达式：%r' % s)
            v = m.group(1) or m.group(2)
            check(v in env, '模板参数 %s 没给值：%r' % (v, s))
            out.append(str(env[v]))
            i += m.end()
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def _ktok(rhs):
    """Kotlin 字符串表达式 → 记号 [(种类, 值)]：str／id／op(+ ( ) ,)。"""
    out, i = [], 0
    while i < len(rhs):
        c = rhs[i]
        if c.isspace():
            i += 1
        elif c == '"':
            j = i + 1
            while rhs[j] != '"' or rhs[j - 1] == '\\':
                j += 1
            out.append(('str', rhs[i + 1:j]))
            i = j + 1
        elif c == "'":   # 字符字面量（如 '"'）
            j = rhs.index("'", i + 1)
            out.append(('str', rhs[i + 1:j]))
            i = j + 1
        elif c in '+(),':
            out.append(('op', c))
            i += 1
        else:
            m = re.match(r'[A-Za-z_]\w*', rhs[i:])
            check(m is not None, 'Microcopy 表达式解析失败：%r' % rhs)
            out.append(('id', m.group(0)))
            i += len(m.group(0))
    return out


def mc(member, **env):
    """Microcopy 成员的字面（常量、模板函数、＋ 拼接都按源码求值；参数用关键字传）。"""
    params, rhs = _mc_def(member)
    if rhs.startswith('if '):   # 唯一的 if 表达式：dlgEntryDeleteBody(duplicates)
        lit = re.findall(r'"((?:[^"\\]|\\.)*)"', rhs)
        check(len(lit) == 1 and params == ['duplicates'], 'Microcopy.%s 的 if 表达式形态变了' % member)
        return _ktmpl(lit[0], env) if env[params[0]] > 1 else mc('DLG_ENTRY_DELETE_BODY')
    check(set(env) >= set(params), 'Microcopy.%s 缺参数：%r' % (member, sorted(set(params) - set(env))))
    toks = _ktok(rhs)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def term():
        k, v = peek()
        pos[0] += 1
        if k == 'str':
            return _ktmpl(v, env)
        check(k == 'id', 'Microcopy.%s 表达式形态变了：%r' % (member, rhs))
        k2, v2 = peek()
        if k2 == 'op' and v2 == '(':
            pos[0] += 1
            args = []
            while peek() != ('op', ')'):
                args.append(term())
                if peek() == ('op', ','):
                    pos[0] += 1
            pos[0] += 1
            ps, _ = _mc_def(v)
            return mc(v, **dict(zip(ps, args)))
        return str(env[v]) if v in env else mc(v)

    out = term()
    while peek() == ('op', '+'):
        pos[0] += 1
        out += term()
    return out


def src_pin(*pairs):
    """钉住散落在界面源码里的字面（不在 Microcopy 的）：源码里找不到就立刻失败，别让期望值凭印象漂移。"""
    for path_rel, lit in pairs:
        check(lit in src(path_rel), '源码 %s 里找不到字面 %r' % (path_rel, lit))


# ---------------- 配置与文件（只碰 qa 包） ----------------

def sp_xml(name=SP_MAIN):
    return runas('cat ' + name)


def mtime_key():
    """刷新键 file_last_modified 的值（字符串）；键不存在返回 None。"""
    m = re.search(r'<long name="file_last_modified" value="(-?\d+)"', sp_xml())
    return m.group(1) if m else None


QA_APK = os.path.join(REPO_DIR, 'Appendo', 'build', 'outputs', 'apk', 'qa', 'Appendo-qa.apk').replace('\\', '/')   # assembleQa 的产物
B2_SHA16 = 'f7afbe3decaf1835'    # 批次二 qa 包（batch2-refactor，1.6.2-qa/15）装机 APK 的 sha256 前 16 位——只有 Δ2 新旧对照用得到
OLD_SHA16 = '1af71eec9a2d76de'   # 重构前 qa 包（main@befbbea＝v1.6.2 代码）；两版同包同版本号，只凭哈希分辨


def installed_sha16():
    """装机 APK（base.apk）的 sha256 前 16 位。"""
    p = sh('pm path %s' % PKG).replace('package:', '').strip()
    check(p.startswith('/data/app/') and '\n' not in p, 'pm path 拿不到唯一的装机路径：%r' % p)
    return sh('sha256sum %s' % q(p)).split()[0][:16]


def file_sha16(path):
    """本机文件的 sha256 前 16 位。"""
    return sha(open(path, 'rb').read())


def expect_default_mode():
    """默认模式脚本的开头核对：存储配置确实是默认文件模式（S 组若中途中止，应用会停在自定义目录）。"""
    from pk import cfg
    c = cfg()
    check(c == (False, None), '起点不是默认模式（配置＝%r）——先让应用回默认模式（s1 的起点归位或 S 组收尾）' % (c,))
    return c


def expect_build(sha16=None, what=None):
    """门禁脚本开头核对装的确实是预期构建。
    缺省＝与本机刚构建的 qa 包（`./gradlew :Appendo:assembleQa` 的产物）哈希相同——回归时装机就该是刚构建的那份，换批次不用改脚本；
    显式传 sha16 时按给定值核对（Δ2 新旧对照：两版同包同版本号，`dumpsys package` 分不出，只凭哈希分辨）。"""
    if not sha16:
        check(os.path.exists(QA_APK), '本机没有 qa 包构建产物（%s）——先跑 ./gradlew :Appendo:assembleQa' % QA_APK)
        sha16 = file_sha16(QA_APK)
        what = what or '本机构建的 qa 包（%s）' % QA_APK
    got = installed_sha16()
    check(got == sha16, '装机的不是%s：装机 APK sha256 前 16 位 %s，期望 %s' % (what, got, sha16))
    return got


def ext(rel=''):
    return EXT + ('/' + rel if rel else '')


def ext_cat(rel):
    """外部私有目录里文件的字节（adb shell cat——这台 ROM 上 run-as 读不了外部私有目录）。"""
    return execout('cat ' + q(ext(rel)))


def ext_exists(rel):
    return sh('if [ -e %s ]; then echo yes; fi' % q(ext(rel))).strip() == 'yes'


def ext_ls(rel=''):
    o = sh('if [ -d %s ]; then ls -1 %s; fi' % (q(ext(rel)), q(ext(rel))))
    return [x.strip() for x in o.split('\n') if x.strip()]


def ext_rm(*rels):
    for r in rels:
        sh('rm -rf ' + q(ext(r)))


def ext_put(rel, data):
    """整体改写外部私有目录里的文件：adb push 临时件 → 覆盖目标内容，回读核对。
    目标已存在时就地覆写（保留应用建的那份文件的属主与 SELinux 标签）；不存在时由 shell 建（属主是 shell）。"""
    if isinstance(data, str):
        data = data.encode('utf-8')
    local = OUT + '/_b2_put.tmp'
    with open(local, 'wb') as f:
        f.write(data)
    rtmp, tgt = ext('_b2_put.tmp'), ext(rel)
    r = adb_run(['push', local, rtmp], None, 60)
    check(r.returncode == 0, '推送失败：%s' % r.stderr.decode('utf-8', 'replace').strip()[-160:])
    if ext_exists(rel):
        sh('cat %s > %s; rm -f %s' % (q(rtmp), q(tgt), q(rtmp)))
    else:
        sh('mv %s %s' % (q(rtmp), q(tgt)))
    back = ext_cat(rel)
    check(back == data, '写回读不一致：%s（%d/%d 字节）' % (rel, len(back), len(data)))
    return sha(data)


def int_cat(rel):
    return rd('files/' + rel)


def int_ls(rel=''):
    o = runas('sh -c %s' % q('if [ -d files/%s ]; then ls -1 files/%s; fi' % (rel, rel)))
    return [x.strip() for x in o.split('\n') if x.strip()]


def int_put(rel, data):
    """整体改写内部 files/<rel>（run-as；父目录自动建），回读核对。"""
    if '/' in rel:
        runas('mkdir -p ' + q('files/' + rel.rsplit('/', 1)[0]))
    return put('files/' + rel, data)


def int_rm(*rels):
    for r in rels:
        runas('rm -rf ' + q('files/' + r))


def java_hash(s):
    """Java String.hashCode()（有符号 32 位）——旧名 SAF 恢复件前缀用的就是它。"""
    h = 0
    for ch in s:
        h = (31 * h + ord(ch)) & 0xFFFFFFFF
    return h - (1 << 32) if h >= (1 << 31) else h


def ents(data):
    """文件字节 → [(完整时间戳, 内容)]，自上而下（即文件顺序）。
    块正则口径：只认「内容＋尾分隔」的标准块。应用删过靠后条目会留下双 --- 尾（既有观察项，TD-002），
    之后再追加时上一条的内容会被多算进一个 ---——要比对「应用改写过的文件」用 app_entries()。"""
    return [(t, c) for t, c, _ in entries_of(data)[1]]


APP_TS_LINE = re.compile(r'^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d{1,3})?$')   # 同 EntryParser.TIMESTAMP_LINE_REGEX


def app_entries(data):
    """文件字节 → [(完整时间戳, 内容)]，口径同应用解析器 EntryParser.scanEntriesWithSpans：时间戳行起一条、
    到下一条时间戳行前一行止；`---` 与 `# Appendo` 开头的行不算内容；内容首尾空白裁掉。
    （不带 ZWSP 还原——批次二的种子都是纯 ASCII。）"""
    out, ts, buf = [], None, []

    def flush():
        body = '\n'.join(buf).strip()
        if ts is not None and body:
            out.append((ts, body))
    for line in data.decode('utf-8').split('\n'):
        if APP_TS_LINE.match(line):
            flush()
            ts, buf = line[3:].strip(), []
        elif ts is not None and line != '---' and not line.startswith('# Appendo'):
            buf.append(line)
    flush()
    return out


def seed_main(rows_, header=HEADER):
    """主文件／主题文档／归档件的字节：文件头＋条目块。rows_=[(完整时间戳, 内容)]。"""
    return (header + ''.join(entry(ts, c) for ts, c in rows_)).encode('utf-8')


def appended(data, *rows_):
    """文件字节＋接在末尾的条目块（追加写／移入移出事务落盘的形态：现有内容＋EntryParser.format 的拼接串）。
    文件字节是 bytes、entry() 给的是 str——别直接相加（2026-12-09 两个脚本都栽在 bytes + str 上）。"""
    return data + ''.join(entry(ts, c) for ts, c in rows_).encode('utf-8')


# ---------------- 界面小件 ----------------

def back(reason=''):
    """分享／系统操作后回 qa 前台；前台漂移则等用户空闲再拉回（ensure_app 内置护栏，不抢前台）。
    实测 2026-12-08：连续第 6 次 am start 分享后 realme 会清主任务，前台落回桌面——系统性行为，须自愈。"""
    f = focus()
    if PKG not in f and '弹出式窗口' not in f:
        if reason:
            ev('⚠ %s：前台漂移（%s），等空闲后拉回 qa 包' % (reason, f.strip()[:60]))
        ensure_app()
    return snap()


def rows(ns):
    """界面文字自上而下。"""
    return [x['text'] for x in sorted((x for x in ns if x['text']), key=lambda x: x['box'][1])]


def where(e):
    """异常落在脚本里的位置：最靠内的、位于入口脚本所在目录（含本共用件）的那一帧 → '文件名:行号 函数()'。
    只给文件名，不带主机路径；判据不通过（Fail）多由驾驭库抛出，这样也能指回调用它的那一行脚本。"""
    try:
        import traceback
        here = os.path.dirname(os.path.abspath(sys.argv[0]))
        for fr in traceback.extract_tb(e.__traceback__)[::-1]:
            if os.path.dirname(os.path.abspath(fr.filename)) == here:
                return '%s:%d %s()' % (os.path.basename(fr.filename), fr.lineno, fr.name)
    except Exception:  # noqa
        pass
    return '？'


def _fail_scene():
    """失败现场：前台是 qa 包才取（护栏同 ev.run——用户在用别的界面时不截图、不读界面树）。"""
    try:
        f = focus()
        print('focus:', f)
        if PKG in f or '弹出式窗口' in f:
            print('fail shot:', shot('fail-%s' % time.strftime('%H%M%S')))
            show(snap(settle=False))
        else:
            print('前台不是 qa 包（%s），不截图也不读界面树' % f.strip()[:60])
    except Exception as e:  # noqa
        print('失败后取现场也失败：%r' % e)


def run_b2(main, night=False):
    """脚本外壳：判据不通过（Fail）与其它异常都接住——不留 traceback 冒出来的命令行与路径，
    证据日志里留一行带位置的中止点（ev.run 只兜 Fail 且不带位置；2026-12-09 三段各空跑一轮后才定位到两处脚本笔误）。"""
    try:
        lease_check('开头（还没碰手机）')
        main()
    except SystemExit:
        raise
    except Fail as ex:
        _aborted('❌ 中止：%s｜位置 %s%s' % (ex, where(ex), _cur_tail()), str(ex))
        _fail_scene()
        if night:
            restore_night()
        sys.exit(3)
    except Exception as e:  # noqa
        _aborted('❌ 中止（脚本异常 %s）：%s｜位置 %s%s' % (type(e).__name__, str(e)[:300], where(e), _cur_tail()), str(e))
        _fail_scene()
        if night:
            restore_night()
        sys.exit(3)


# ---------------- 断点续跑：进度逐腿落盘 ----------------
# 长脚本拆成一串「腿」。每过一腿立刻把进度写进 qa/out/b2-progress.json（证据行本来就逐条追加进证据日志）。
# 手机随时可能被拿走：护栏中止、拔线、进程被杀，都只丢「正在跑的那一腿」——下次跑同一份脚本，从第一腿没过的接着跑。

PROGRESS = os.path.join(OUT, 'b2-progress.json').replace('\\', '/')   # qa/out/，不入库
STATUS_LOG = os.path.join(OUT, 'b2-status.log').replace('\\', '/')    # 断点续跑时间线（人读，一行一事；不入库）
STATUS_NOW = os.path.join(OUT, 'b2-status.txt').replace('\\', '/')    # 现在跑到哪（一行，覆盖写；不入库）
HB_PATH = os.environ.get('B2_SESSION_HB', '')   # 会话心跳文件——跑链时由启动器传入（Claude Code 会话转录的路径）；不传＝手工单跑，不查租约
LEASE_SEC = 40 * 60                              # 会话最后活动过了这么久还没动静，就认定「会话不在了」（额度用完、停摆）
_CUR = None                                      # 当前这份脚本的 Legs：at() 与中止行用
_AT_LINE = re.compile(r"^\s*at\(.*\)\s*(?:#.*)?\r?$")   # 腿内进度打点行：整行只是一个 at('步名'…) 调用


def status(text, now=None):
    """断点续跑时间线：往 qa/out/b2-status.log 追加一行；now 非空时另把「现在跑到哪」写进 b2-status.txt（原子覆盖）。
    会话不在时（额度用完、机器待机）脚本可能还在跑——回来的人看这两个文件，就知道跑到哪、停在哪、为什么。"""
    try:
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        with open(STATUS_LOG, 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (stamp, text))
        if now is not None:
            tmp = STATUS_NOW + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write('%s %s\n' % (stamp, now))
            os.replace(tmp, STATUS_NOW)
    except OSError:
        pass


def lease_ok():
    """会话租约还在不在：没传心跳文件（环境变量 B2_SESSION_HB）＝手工单跑，不管；传了就看那个文件多久没动过。"""
    if not HB_PATH or not os.path.isfile(HB_PATH):
        return True
    return time.time() - os.path.getmtime(HB_PATH) <= LEASE_SEC


def lease_check(where_):
    """会话不在了（额度用完、停摆）脚本就不再往下跑：停在这里，进度与原因都已经在盘上——会话回来后重跑同一命令，从断点续跑。"""
    if lease_ok():
        return
    t = os.path.getmtime(HB_PATH)
    msg = '会话租约过期——会话最后一次活动是 %s（%.0f 分钟前，上限 %d 分钟）；停在这里：%s。会话回来后重跑同一命令，从断点续跑' % (
        time.strftime('%H:%M:%S', time.localtime(t)), (time.time() - t) / 60.0, LEASE_SEC // 60, where_)
    status('⏸ 停：%s' % msg, now='没在跑：%s' % msg)
    raise Fail(msg)


def at(step):
    """腿内进度打点：这一腿现在跑到哪一步。只记录，不改变续跑的粒度（续跑仍从这一腿的起点重来——腿内的界面局面没法可靠地重摆）。
    写三处：进度文件 qa/out/b2-progress.json 的 'cur'、时间线 qa/out/b2-status.log、一行现状 qa/out/b2-status.txt；
    中止行与下一次的续跑行也会带上它。打点行不计入腿的源码哈希——加它、改它的文字，都不作废已过的腿。"""
    if _CUR is not None:
        _CUR.at(step)


def _no_at(src):
    """去掉腿内进度打点行：它们只写记录，不算腿的代码。
    块式的腿文本是 '\n'.join(带换行的源码行)——每个源码行后面跟着一个空串；去掉打点行时要把它后面那个空串一并去掉，
    剩下的才与没加打点时逐字相同（函数式的腿文本是一串带换行的行，没有这种空串）。"""
    parts = src.split('\n')
    out = []
    i = 0
    while i < len(parts):
        if _AT_LINE.match(parts[i]):
            if i + 1 < len(parts) and parts[i + 1] == '' and (i == 0 or parts[i - 1] == ''):
                i += 1
            i += 1
            continue
        out.append(parts[i])
        i += 1
    return '\n'.join(out)


def _cur_tail():
    """中止行尾巴：停在第几腿的哪一步（没有 Legs 在跑就空）。"""
    if _CUR is None or not 0 <= _CUR.i < len(_CUR.names) or _CUR.step is None:
        return ''
    return '｜停在 第 %d/%d 腿「%s」·「%s」' % (_CUR.i + 1, len(_CUR.names), _CUR.names[_CUR.i], _CUR.step)


def _aborted(text, why):
    """中止：证据日志与时间线各留一行，现状改成「没在跑：上一份中止」。"""
    ev(text)
    status(text, now='没在跑：上一份中止——%s' % why[:90])


def _prog_load():
    try:
        with open(PROGRESS, encoding='utf-8') as f:
            d = json.load(f)
    except FileNotFoundError:
        return {}
    except Exception:  # noqa  写一半断电留下的半截文件：挪到旁边留着，从头记
        try:
            os.replace(PROGRESS, PROGRESS + '.corrupt-%s' % time.strftime('%H%M%S'))
        except OSError:
            pass
        return {}
    return d if isinstance(d, dict) else {}


def _prog_save(d):
    """先写临时件再原子替换——写一半被打断也不会留下半截进度文件。"""
    tmp = PROGRESS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, PROGRESS)


def _fn_src(fn):
    import inspect
    if fn is None:
        return ''
    try:
        return inspect.getsource(fn)
    except Exception:  # noqa
        return getattr(fn, '__name__', '')


def argv_args(argv=None):
    """命令行里 -- 开头的选项之外的部分（子命令、秒数、次数）。"""
    return [a for a in (sys.argv[1:] if argv is None else argv) if not a.startswith('--')]


def argv_opt(argv, name):
    """--name 之后的那个值（没有这个选项、或它后面没有值，返回 None）。"""
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


class Legs:
    """一份脚本的执行进度（断点续跑的核心）。每过一腿立刻落盘，下次再跑只跑还没过的那一段。

    进度文件 qa/out/b2-progress.json：{脚本名: {'build': 装机 APK 哈希,
                                  'legs': {'腿名@源码哈希': {'at': 过的时刻, 'run': 那次运行的标识}}}}。
    有效进度只认「前缀」——从第一腿起连着过的那一段，以装机构建与每腿源码为准：换了构建、改过某一腿的代码（哈希变了）、
    或它后面缺记录，这一腿和它后面的腿都重跑。腿以外的小件改过了（前面已过的腿也用到）进度看不出，要人判断：
    --from <腿名>＝从这一腿起重来，--fresh＝整份重来。
    命令行选项取自 argv（缺省 sys.argv[1:]）：--restore-only＝只演练各腿的恢复函数（先强停应用再恢复、核对起点），不记进度
    ——续跑路径平时跑不到，靠它验证。全部腿都过了之后再跑：腿都跳过，不碰手机（跑链可以放心重跑）。

    用法一（函数式——腿是现成的函数）：run_legs('脚本名', [(腿名, 跑这一腿, 续跑时恢复起点的函数或 None), …])
    用法二（块式——腿是 main() 里一段一段的代码，各段共用 main 的局部变量）：
        L = Legs('脚本名', [('起点', None), ('腿二', 回到腿二起点的函数), …])
        （每项第三项可选：rebind＝续跑时交回 {变量名: 值}，把前面被跳过的腿留在 main 里的局部变量补回来，见 _rebind）
        if L.drill:
            L.run_drill()                # --restore-only：只演练恢复函数
            return
        if L.need('起点'):
            …起点这一腿…
            L.passed('起点')
        if L.need('腿二'):                # 已过（上次运行里）→ 整块跳过；续跑的第一腿先调它的恢复函数
            …腿二…
            L.passed('腿二')
        L.finish()
    块式的「每腿源码」＝need 那一行与 passed 那一行之间的源码行（at('步名') 打点行不算——加打点不作废已过的腿）。

    记录的粒度（2026-12-11 用户要求「记得细一些」——会话常被打断：手机被拿走、来电、额度用完）：
      腿起跑、腿内每一步（at）、腿过、续跑恢复、中止（带「停在第几腿的哪一步」）都当场落三处——
      证据日志 qa/out/evidence-log.md、时间线 qa/out/b2-status.log、一行现状 qa/out/b2-status.txt，外加进度文件里的 'cur'。
    会话不在了就不往下跑：启动器用环境变量 B2_SESSION_HB 传入会话转录的路径，那个文件 40 分钟没动过（LEASE_SEC），
    脚本在下一个腿边界停下（开头、每腿之前、演练每个恢复点之前各查一次）；没传这个变量＝手工单跑，不查。
    """

    def __init__(self, script, plan, argv=None, srcs=None):
        global _CUR
        self.script = script
        self.plan = [(p[0], p[1] if len(p) > 1 else None, p[2] if len(p) > 2 else None) for p in plan]
        self.names = [n for n, _, _ in self.plan]
        check(len(set(self.names)) == len(self.names), '腿名重复：%r' % self.names)
        self.argv = list(sys.argv[1:] if argv is None else argv)
        self.build = installed_sha16()      # expect_build() 已核过装机＝预期构建；这里取哈希给进度上锁
        self.drill = '--restore-only' in self.argv
        self.kept = 0
        self.i = -1
        if srcs is None:                    # 块式：从调用方（main）的源码里取每腿那一段
            import inspect
            fr = inspect.currentframe().f_back
            while fr is not None:
                try:
                    lines = inspect.getsourcelines(fr.f_code)[0]
                except Exception:  # noqa
                    lines = []
                if any(re.search(r'\.need\(%s\)' % re.escape(repr(self.names[0])), x) for x in lines):
                    break
                fr = fr.f_back
            check(fr is not None, '块式：在调用方的源码里找不到 need(%r)' % self.names[0])
            srcs = self.block_srcs(lines, self.names)
        self.keys = ['%s@%s' % (n, sha(_no_at(s).encode('utf-8'))) for (n, _, _), s in zip(self.plan, srcs)]   # 打点行不计入
        prog = _prog_load()
        old = prog.get(script)
        redo_from = argv_opt(self.argv, '--from')
        check(redo_from is None or redo_from in self.names, '--from 的腿名不对：%r（这份脚本的腿：%r）' % (redo_from, self.names))
        same_build = isinstance(old, dict) and old.get('build') == self.build and isinstance(old.get('legs'), dict)
        had = old['legs'] if same_build and '--fresh' not in self.argv else {}
        while self.kept < len(self.keys) and isinstance(had.get(self.keys[self.kept]), dict):
            self.kept += 1
        if redo_from is not None:
            self.kept = min(self.kept, self.names.index(redo_from))
        self.done = dict((self.keys[i], had[self.keys[i]]) for i in range(self.kept))     # 有效进度（前缀）
        self.rec = {'build': self.build, 'legs': self.done, 'cur': None}
        self.step = None
        stop = old.get('cur') if isinstance(old, dict) else None     # 上一趟停在腿内的哪一步
        _CUR = self
        self.run_at = '%s#%s' % (time.strftime('%Y-%m-%d %H:%M:%S'), os.urandom(2).hex())   # 这次运行的标识：同一秒里起跑两次也分得开
        self.complete = self.kept == len(self.keys)
        was = len(old['legs']) if same_build else 0
        if self.drill:
            return   # 演练只恢复起点、不接着跑：「续跑」「重来」行不写（run_drill() 开头另写一行）
        if self.kept and not self.complete:
            line = '（续跑）%s：已过 %d/%d 腿——%s；从「%s」接着跑%s' % (
                script, self.kept, len(self.keys),
                '、'.join('%s（%s）' % (self.names[i], str(had[self.keys[i]].get('at', '?'))[5:16]) for i in range(self.kept)),
                self.names[self.kept], self._stopped(stop))
            ev(line)
            status(line, now='%s｜续跑：从第 %d/%d 腿「%s」接着跑' % (script, self.kept + 1, len(self.keys), self.names[self.kept]))
        elif was and not self.complete:
            why = ('--from %s' % redo_from if redo_from is not None else '--fresh' if '--fresh' in self.argv
                   else '构建变了' if not same_build else '第一腿的代码改了')
            ev('（重来）%s：%s——盘上的进度（%d 腿）不作数，整份从头跑' % (script, why, was))
            status('（重来）%s：%s——整份从头跑' % (script, why))

    def _stopped(self, stop):
        """上一趟停在腿内的哪一步（进度文件里的 'cur'）：续跑行与时间线里带上。"""
        if not isinstance(stop, dict) or stop.get('leg') != self.names[self.kept]:
            return ''
        return '；上一趟 %s 起跑，停在「%s」·「%s」（%s 最后打点）' % (
            str(stop.get('since', '?'))[11:16], stop.get('leg'), stop.get('step'), str(stop.get('at', '?'))[11:16])

    @staticmethod
    def _line(lines, pattern, name, start=0):
        hit = [i for i in range(start, len(lines)) if re.search(pattern, lines[i])]
        check(len(hit) >= 1, '块式腿「%s」在 main 里找不到这一行：%s' % (name, pattern))
        return hit[0]

    @classmethod
    def block_srcs(cls, lines, names):
        """块式：每腿的源码＝need 那一行与 passed 那一行之间的源码行（原样，含缩进）。lines＝main 的源码行列表。"""
        out = []
        for n in names:
            a = cls._line(lines, r'\.need\(%s\)' % re.escape(repr(n)), n)
            b = cls._line(lines, r'\.passed\(%s\)' % re.escape(repr(n)), n, a + 1)
            check(b > a + 1, '块式腿「%s」是空的（need 与 passed 挨着）' % n)
            out.append('\n'.join(lines[a + 1:b]))
        return out

    def need(self, name):
        """这一腿要不要跑。要跑 → True（续跑的第一腿带恢复函数时，先把状态恢复到它的起点）；
        已过（上次运行里）→ False，调用方整块跳过。调用次序必须与 plan 一致。"""
        self.i += 1
        check(self.i < len(self.names) and self.names[self.i] == name,
              '腿的次序不对：第 %d 个应是「%s」，来的是「%s」' % (
                  self.i + 1, self.names[self.i] if self.i < len(self.names) else '—', name))
        if self.i < self.kept:
            return False
        lease_check('第 %d/%d 腿「%s」之前' % (self.i + 1, len(self.names), name))
        if self.i == self.kept and self.kept:
            self._restore(self.i)
            self._rebind(self.i)
        self._begin()
        return True

    def _rebind(self, i):
        """续跑时前面的腿整块跳过，它们原本留在 main 里的局部变量（归档件名、文件快照、界面快照…）在这里补上：
        腿的 rebind() 回调交回 {变量名: 值}（通常从盘上现状重新取），写进调用方（main）那一帧的局部变量
        （PEP 667：挂起中的函数，f_locals 是直写视图——本机 Python 3.14 实测，尚未绑定的局部变量也能写进去）。"""
        rb = self.plan[i][2]
        if rb is None:
            return
        import inspect
        vals = rb()
        fr = inspect.currentframe().f_back.f_back          # _rebind → need → main
        for k, v in vals.items():
            check(k in fr.f_code.co_varnames, '续跑：rebind 想给 %r 赋值，可它不是调用方（%s）的局部变量' % (k, fr.f_code.co_name))
            fr.f_locals[k] = v
        ev('（续跑）%s：「%s」用到的上一腿留下的变量已按盘上现状补回：%s' % (self.script, self.names[i], sorted(vals)))

    def _cur_save(self):
        """把「这一腿跑到哪一步」立刻落盘（进度文件的 'cur'）：会话不在时看进度文件，也知道停在哪。"""
        c = self.rec.get('cur')
        same = isinstance(c, dict) and c.get('leg') == self._leg() and c.get('run') == self.run_at
        since = c['since'] if same else time.strftime('%Y-%m-%d %H:%M:%S')
        self.rec['cur'] = {'leg': self._leg(), 'step': self.step, 'run': self.run_at, 'since': since,
                           'at': time.strftime('%Y-%m-%d %H:%M:%S')}
        prog = _prog_load()
        prog[self.script] = self.rec
        _prog_save(prog)

    def _leg(self):
        """当前腿名（演练时没有「当前腿」，记成「演练」）。"""
        return self.names[self.i] if 0 <= self.i < len(self.names) else '演练'

    def _begin(self):
        self.step = '起跑'
        self._cur_save()
        n, name = len(self.names), self.names[self.i]
        status('%s｜第 %d/%d 腿「%s」起跑%s' % (self.script, self.i + 1, n, name, '（这一趟之前已过 %d 腿）' % self.kept if self.kept else ''),
               now='%s｜第 %d/%d 腿「%s」· 起跑' % (self.script, self.i + 1, n, name))

    def at(self, step):
        self.step = step
        self._cur_save()
        where_ = '演练' if self.i < 0 else '第 %d/%d 腿「%s」' % (self.i + 1, len(self.names), self.names[self.i])
        status('%s｜%s· %s' % (self.script, where_, step), now='%s｜%s· %s' % (self.script, where_, step))

    def passed(self, name):
        """这一腿的判据全过：立刻落盘。"""
        check(0 <= self.i < len(self.names) and self.names[self.i] == name and self.i == len(self.done),
              'passed 与 need 对不上：「%s」' % name)
        self.done[self.keys[self.i]] = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'run': self.run_at}
        self.rec['cur'] = None
        self.step = None
        prog = _prog_load()
        prog[self.script] = self.rec
        _prog_save(prog)
        status('%s｜第 %d/%d 腿「%s」过（累计 %d/%d）' % (self.script, self.i + 1, len(self.names), name, len(self.done), len(self.names)),
               now='%s｜已过 %d/%d 腿' % (self.script, len(self.done), len(self.names)))

    def _restore(self, i):
        t0 = time.time()
        self.plan[i][1]()
        ev('（续跑）%s：「%s」的起点已恢复并核对（%.0f 秒）' % (self.script, self.names[i], time.time() - t0))
        status('（续跑）%s：「%s」的起点已恢复并核对（%.0f 秒）' % (self.script, self.names[i], time.time() - t0))

    def run_drill(self):
        """--restore-only：逐腿演练恢复函数——先强停应用（模拟「上一腿是上次运行里过的」，应用里的状态全丢），再恢复。不记进度。"""
        ev('（演练）%s：--restore-only——逐腿演练续跑起点（先强停应用再恢复、核对），不记进度；共 %d 腿，其中 %d 腿带恢复函数' % (
            self.script, len(self.plan), sum(1 for p in self.plan if p[1] is not None)))
        status('（演练）%s：开始，%d 腿带恢复函数' % (self.script, sum(1 for p in self.plan if p[1] is not None)),
               now='%s｜演练开始' % self.script)
        for i, (n, restore, _rb) in enumerate(self.plan):
            if restore is None:
                continue
            lease_check('演练「%s」的起点之前' % n)
            t0 = time.time()
            stop()
            restore()
            ev('（续跑演练）%s：强停应用后恢复到「%s」的起点，核对通过（%.0f 秒）' % (self.script, n, time.time() - t0))
            status('（续跑演练）%s：「%s」的起点核对通过（%.0f 秒）' % (self.script, n, time.time() - t0))
        status('（演练）%s：结束' % self.script, now='%s｜没在跑（演练结束）' % self.script)

    def finish(self):
        if self.complete:
            print('%s：%d 腿此前已全过（构建 %s；要整份重来加 --fresh）——这次不碰手机' % (self.script, len(self.names), self.build))
            status('%s｜没在跑：%d 腿此前已全过' % (self.script, len(self.names)),
                   now='%s｜没在跑（%d 腿此前已全过）' % (self.script, len(self.names)))
            return
        check(self.i == len(self.names) - 1, '腿没走完：走到第 %d 腿「%s」，共 %d 腿' % (
            self.i + 1, self.names[self.i] if 0 <= self.i < len(self.names) else '—', len(self.names)))
        runs = sorted(set(str(v.get('run', '')) for v in self.done.values()))
        line = ('（完成）%s：%d 腿全过；证据由 %d 次运行拼成——%s' % (
            self.script, len(self.names), len(runs),
            '；'.join('%s 起：%s' % (x[5:16], '、'.join(n for k, n in zip(self.keys, self.names)
                                                   if k in self.done and self.done[k].get('run', '') == x)) for x in runs)))
        ev(line)
        status(line, now='%s｜完成：%d 腿全过' % (self.script, len(self.names)))


def run_legs(script, legs, argv=None):
    """函数式入口（说明与选项见 Legs）：legs＝[(腿名, 跑这一腿的函数, 续跑时先把状态恢复到这一腿起点的函数或 None), …]，
    按顺序执行；上一腿刚在本进程里跑完时状态是现成的，不调恢复函数——与拆腿之前逐步相同。返回 False＝只做了演练。"""
    L = Legs(script, [(n, s) for n, r, s in legs], argv, srcs=[_fn_src(r) for n, r, s in legs])
    if L.drill:
        L.run_drill()
        return False
    for n, r, s in legs:
        if L.need(n):
            r()
            L.passed(n)
    L.finish()
    return True


def _resume_selftest():
    """断点续跑的进度逻辑（不碰手机）：假腿＋临时进度文件，函数式与块式各走一遍
    中断 → 续跑 → 完成 → 重跑跳过；再走 改码 → --from → --fresh → 演练 → 换构建 → 文件写坏。
    去手机的路（装机哈希、强停、证据日志）与进度文件位置都换成假的，跑完还原。返回 [(对不对, 说明)]。"""
    import shutil
    import tempfile
    global PROGRESS, installed_sha16, _fn_src, stop, ev, STATUS_LOG, STATUS_NOW, HB_PATH, _CUR, _fail_scene  # noqa  只在自检期间换成假的
    keep = (installed_sha16, _fn_src, stop, ev, PROGRESS, STATUS_LOG, STATUS_NOW, HB_PATH, _CUR, _fail_scene)
    tmp = tempfile.mkdtemp(prefix='b2-prog-')
    PROGRESS = os.path.join(tmp, 'b2-progress.json').replace('\\', '/')  # noqa
    STATUS_LOG = os.path.join(tmp, 'b2-status.log').replace('\\', '/')  # noqa
    STATUS_NOW = os.path.join(tmp, 'b2-status.txt').replace('\\', '/')  # noqa
    HB_PATH, _CUR = '', None  # noqa
    _fail_scene = lambda: None  # noqa
    build = {'v': 'aaaa'}
    installed_sha16 = lambda: build['v']  # noqa
    _fn_src = lambda fn: getattr(fn, 'tag', '')  # noqa
    lines, calls, fail, blk = [], [], {'at': None}, {'argv': [], 'fail': None}
    stop = lambda: calls.append('强停')  # noqa
    ev = lambda text: lines.append(text)  # noqa
    res = []

    def leg(name, with_restore):
        def run():
            at('前段')
            calls.append('跑 ' + name)
            if fail['at'] == name:
                at('出事前')
                raise Fail('假失败 ' + name)

        def restore():
            calls.append('恢复 ' + name)
        run.tag, restore.tag = 'src-' + name, 'src-' + name
        return (name, run, restore if with_restore else None)

    legs = [leg('一', False), leg('二', True), leg('三', True)]

    def block_main(order):
        # 第三项 rebind：续跑时「一」那一块被跳过，它留下的局部变量 x 由 rebind 补回
        L = Legs('块脚本', [('一', None), ('二', legs[1][2], lambda: {'x': '补的'}), ('三', legs[2][2])], argv=blk['argv'])
        if L.drill:
            L.run_drill()
            return '演练'
        if L.need('一'):
            order.append('跑 一')
            x = '一给的'
            if blk['fail'] == '一':
                raise Fail('假失败 一')
            L.passed('一')
        if L.need('二'):
            order.append('跑 二')
            order.append('x=' + x)
            if blk['fail'] == '二':
                raise Fail('假失败 二')
            L.passed('二')
        if L.need('三'):
            order.append('跑 三')
            L.passed('三')
        L.finish()
        return True

    def step(argv, fail_at, want_calls, want_ret, what, block=False):
        if block:                      # 块式第二腿多记一行它看到的 x：连着跑是第一腿给的，续跑是 rebind 补的
            fill = 'x=补的' if '恢复 二' in want_calls else 'x=一给的'
            want_calls = [z for c in want_calls for z in (c, fill if c == '跑 二' else None) if z is not None]
        del calls[:]
        fail['at'] = blk['fail'] = fail_at
        blk['argv'] = argv
        try:
            got = block_main(calls) if block else run_legs('假脚本', legs, argv)
        except Fail:
            got = 'Fail'
        res.append((calls == want_calls and got == want_ret, what, calls, got))

    def stored(script):
        d = _prog_load().get(script) or {}
        return sorted((k.split('@')[0] for k in (d.get('legs') or {})), key=lambda x: '一二三'.index(x))

    try:
        for style in (False, True):
            what = '块式：' if style else '函数式：'
            name = '块脚本' if style else '假脚本'
            step([], '二', ['跑 一', '跑 二'], 'Fail', what + '第二腿失败，第一腿已记', style)
            res.append((stored(name) == ['一'], what + '失败后盘上只有第一腿'))
            cur = ((_prog_load().get(name) or {}).get('cur') or {})
            want_step = '起跑' if style else '出事前'
            res.append((cur.get('leg') == '二' and cur.get('step') == want_step, what + '失败后进度文件记着停在第几腿的哪一步'))
            n0 = len(lines)
            step(['--restore-only'], '二', ['强停', '恢复 二', '强停', '恢复 三'], '演练' if style else False,
                 what + '进度走到一半时演练：只演练恢复函数', style)
            said = ''.join(lines[n0:])
            res.append((said.startswith('（演练）' + name) and '（续跑演练）' in said
                        and '（续跑）' not in said and '（重来）' not in said,
                        what + '演练只写「演练」「续跑演练」行——不写「续跑」「重来」'))
            step([], None, ['恢复 二', '跑 二', '跑 三'], True, what + '续跑：第一腿不重跑，第二腿先恢复起点', style)
            res.append((stored(name) == ['一', '二', '三'], what + '续跑后三腿齐'))
            res.append((any('停在「二」·「%s」' % want_step in x for x in lines), what + '续跑行写明上一趟停在哪一步'))
            step([], None, [], True, what + '全过之后再跑：不碰手机，直接返回', style)
        step(['--fresh'], None, ['跑 一', '跑 二', '跑 三'], True, '--fresh：整份重来')
        legs[1][1].tag = 'src-二-改'
        step([], None, ['恢复 二', '跑 二', '跑 三'], True, '改了第二腿的代码：它和它后面的腿重跑，第一腿保留')
        legs[0][1].tag = 'src-一-改'
        step([], None, ['跑 一', '跑 二', '跑 三'], True, '改了第一腿的代码：整份重跑')
        step(['--from', '三'], None, ['恢复 三', '跑 三'], True, '--from 三：从第三腿起重来')
        before = open(PROGRESS, encoding='utf-8').read()
        step(['--restore-only'], None, ['强停', '恢复 二', '强停', '恢复 三'], False, '--restore-only：只演练恢复函数')
        res.append((open(PROGRESS, encoding='utf-8').read() == before, '演练不动进度文件'))
        build['v'] = 'bbbb'
        step([], None, ['跑 一', '跑 二', '跑 三'], True, '换了构建：整份重跑')
        with open(PROGRESS, 'w', encoding='utf-8') as f:
            f.write('{半截')
        res.append((_prog_load() == {}, '进度文件写坏了：当空处理'))
        left = [x for x in sorted(os.listdir(tmp)) if x.startswith('b2-progress.json')]   # 临时目录里另有时间线、现状、心跳文件
        res.append((len(left) == 1 and '.corrupt-' in left[0], '写坏的文件挪到旁边留着'))
        res.append(('证据由 2 次运行拼成' in ''.join(lines), '完成行写明证据由几次运行拼成'))
        stat = open(STATUS_LOG, encoding='utf-8').read()
        res.append(('（完成）假脚本' in stat and '（完成）块脚本' in stat and os.path.exists(STATUS_NOW), '时间线与一行现状都写了'))
        res.append((_no_at("a\n        at('x')\nb\n  at('y')  # 注\n") == 'a\nb\n', '打点行不计入腿的源码'))
        res.append((_no_at("a\n\n        at('x')\n\nb\n\n") == 'a\n\nb\n\n' and _no_at("a\n\nb\n\n") == 'a\n\nb\n\n',
                   '块式腿文本（行后带空串）去掉打点行后与没加时逐字相同'))
        res.append((_no_at("a\n    at('第 %d 次' % (i + 1))\nb\n") == 'a\nb\n', '带格式参数的打点行也不计入'))
        HB_PATH = os.path.join(tmp, 'hb').replace('\\', '/')  # noqa
        open(HB_PATH, 'wb').write(b'')
        res.append((lease_ok(), '会话租约：心跳是新的'))
        os.utime(HB_PATH, (time.time() - 7200, time.time() - 7200))
        res.append((not lease_ok(), '会话租约：心跳超过 40 分钟＝会话不在'))
        try:
            lease_check('自检')
            said = ''
        except Fail as ex:
            said = str(ex)
        res.append(('会话租约过期' in said and '停在这里：自检' in said, '会话不在：带着原因停下'))
        HB_PATH = ''  # noqa
        res.append((lease_ok(), '没传心跳文件＝手工单跑，不查租约'))
        fail['at'] = '一'
        n0, code = len(lines), None
        try:
            run_b2(lambda: run_legs('壳脚本', [leg('一', False)], []))
        except SystemExit as ex:
            code = ex.code
        res.append((code == 3 and any('停在 第 1/1 腿「一」·「出事前」' in x for x in lines[n0:]), '中止行带「停在第几腿的哪一步」'))
    finally:
        installed_sha16, _fn_src, stop, ev, PROGRESS, STATUS_LOG, STATUS_NOW, HB_PATH, _CUR, _fail_scene = keep
        shutil.rmtree(tmp, ignore_errors=True)
    return [(ok, what) for ok, what, *_ in res]



def texts(ns):
    return [n['text'] for n in ns if n['text']]


def dismiss_guide(ns=None):
    """首启引导在屏上就点「暂不设置」（主文件不存在或只有文件头时每次冷启都会弹）。"""
    ns = snap() if ns is None else ns
    if has(ns, '暂不设置'):
        ns = tap('暂不设置')
    return ns


def ensure_main():
    """qa 包到前台 → 关首启引导 → 回主界面浏览态（失效态下＝面板）。"""
    ensure_app()
    dismiss_guide()
    return to_main()


def wait_idle():
    """用户刚碰过手机就等（连续 60 秒无触摸才接管，最多 30 分钟）。"""
    return wait_user_idle(60.0, 1800.0)


def home():
    key(3)


def kill_app():
    """进程死亡（这台 ROM 拒 am kill，同 uid 的 kill -9 可行）。杀之前先让 Activity 停下（HOME）——系统只在停下时存状态。"""
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：%r' % pid)
    runas('kill -9 %s' % pid)
    time.sleep(1.5)
    check(sh('pidof %s' % PKG) == '', '进程没被杀掉')


def cold_start(wait=3.0):
    ns, o = launch(wait=wait)
    in_app()
    return ns, o


def ws_count(ns):
    """工作区标题行的「N 条」。"""
    for n in ns:
        m = re.match(r'^(\d+) 条$', n['text'])
        if m:
            return int(m.group(1))
    return None


def to_workspace(name):
    """主界面 → 主题页 → 点卡片 → 工作区快照。"""
    ns = tap('主题')
    ns = tap(name)
    in_app()
    ns = snap()
    guard_ui(ns, name)
    return ns


def ws_to_main():
    """工作区（浏览态）→ 主题页 → 主界面。"""
    tap('返回')
    ns = snap()
    guard_ui(ns, '主题', '返回')
    ns = tap('返回')
    in_app()
    return ns


def select(ns, content, which=0):
    """多选态点一条（按内容精确匹配，同名取第 which 条）。"""
    x, y = card_center(ns, content, which)
    return tap(xy=(x, y))


def open_archive_list():
    ns = tap('菜单')
    guard_ui(ns, '归档管理')
    ns = tap('归档管理')
    time.sleep(1.0)
    return snap()


def archive_cards(ns, pattern=CARD_RE):
    return [n['text'] for n in find(ns, pattern, 'regex')]


def swipe_left_card(ns, name):
    """左滑一张卡（归档卡→恢复框；主题卡→改名）。标题与确认钮同字时别用返回值找钮。"""
    x, y = center(guard_one(ns, name)['box'])
    fg_ok()
    swipe(930, y, 150, y, 250, wait=1.2)
    return snap()


def tap_lowest(label):
    """同名字面出现多次时点最靠下的那个（标题与确认钮同名）。"""
    ns = snap()
    c = sorted(find(ns, label), key=lambda n: n['box'][1])
    check(len(c) >= 2, '%r 不足两个：%d' % (label, len(c)))
    x, y = center(c[-1]['box'])
    return tap(xy=(x, y))


def night(mode, wait=2.0):
    """切系统深浅模式（＝uiMode 配置变更 → Activity 重建）。结束用 restore_night() 还原。"""
    o = sh('cmd uimode night ' + mode)
    time.sleep(wait)
    return o




def center_of(ns, label, lowest=False):
    """按文字／描述取点按坐标（不点）。lowest＝同名多处时取最靠下的（标题与确认钮同名）。"""
    c = find(ns, label)
    if lowest:
        c = sorted(c, key=lambda n: n['box'][1])[-1:]
    check(len(c) == 1, '点按目标 %r 应唯一，实际 %d 个' % (label, len(find(ns, label))))
    return center(c[0]['box'])


def tap_xy(xy, wait=0.7):
    """按坐标点按，不先取界面快照（连拍／计时场景用——snap 要一两秒，会把动作推出观察窗口）。"""
    fg_ok()
    sh('input tap %d %d' % xy)
    time.sleep(wait)


# ---------------- 复位（可重跑；不卸载重装） ----------------

def reset_default(main_rows=None, archives=True, topics=True, topic_meta=True):
    """默认模式复位：强停 → 删主文件／归档件／内外两处 topics/／主题元数据 SP → 冷启建文件；
    main_rows 非空时再把主文件就地写成这些条目并重新冷启。返回主界面快照。"""
    stop()
    ext_rm(MAIN)
    if archives:
        ext_rm(*[f for f in ext_ls() if re.match(r'^Appendo_.*\.md$', f)])
    if topics:
        ext_rm('topics')
        runas('sh -c %s' % q('[ ! -d files/topics ] || chmod 700 files/topics'))   # T/W 组的打断腿若被中断，内部主题目录会留在 500——不先放回可写，下一条删不掉里面的主题
        int_rm('topics')
    if topic_meta:
        runas('rm -f ' + SP_TOPICS)   # created_* 与「首次移入指路」旗标：让首次指路后缀每轮都测得到
    restore_night()
    ensure_app()
    for _ in range(12):   # 等应用把主文件建出来（refreshEntryCount 在 IO 线程里 initHeader）
        if ext_exists(MAIN):
            break
        time.sleep(0.5)
    check(ext_exists(MAIN), '冷启后主文件没被建出来')
    if main_rows:
        stop()
        ext_put(MAIN, seed_main(main_rows))
        ensure_app()
    ns = dismiss_guide()
    in_app()
    return ns


# ---------------- 帧与刷新的观察小件 ----------------

def gfx_reset():
    sh('dumpsys gfxinfo %s reset' % PKG)


def gfx_frames():
    """自上次 gfx_reset() 以来应用渲染的帧数（dumpsys gfxinfo）。"""
    m = re.search(r'Total frames rendered: (\d+)', sh('dumpsys gfxinfo %s' % PKG))
    return int(m.group(1)) if m else None


def burst(tag, seconds=5.0):
    """后台连拍（screencap 约 2 帧/秒）：返回 (线程, 帧文件列表)。做动作之前启动；动作用 tap_xy（先取好坐标）——
    tap() 会先取一遍界面快照（一两秒），动作就被推出观察窗口（2026-12-08 踩过：12 帧全是动作前的画面）。"""
    for f in os.listdir(OUT):
        if f.startswith(tag + '-') and f.endswith('.png'):
            os.remove(OUT + '/' + f)
    frames = []

    def body():
        end = time.time() + seconds
        i = 0
        while time.time() < end:
            p = '%s/%s-%02d.png' % (OUT, tag, i)
            try:
                with open(p, 'wb') as f:
                    f.write(execout('screencap -p'))
                frames.append(p)
            except Exception as e:  # noqa
                ev('⚠ 连拍第 %d 帧失败：%r' % (i, e))
                return
            i += 1

    th = threading.Thread(target=body, daemon=True)
    th.start()
    return th, frames


def burst_report(frames, y0=300, y1=1850):
    """连拍结论（dict）：n 帧数；seq 内容区变化序列 [(帧号, 变化像素%, 变化的 y 范围)]（只列有变化的帧）；
    aba 画面是否回跳（A→B→A）；covered 是否覆盖到过渡（首末帧内容区不同——False 时这份连拍不能当证据）。
    本机有 opencv 时按内容区（y0~y1，避开状态栏与 toast）像素比；没有时只按整帧 PNG 字节判（同一画面字节相同）。"""
    res = {'n': len(frames), 'seq': [], 'aba': False, 'covered': None}
    hs = [sha(open(p, 'rb').read()) for p in frames]
    try:
        import cv2
        import numpy as np
    except Exception:  # noqa
        states = [hs[0]]
        for i in range(1, len(hs)):
            if hs[i] != hs[i - 1]:
                res['seq'].append((i, -1.0, None))
                states.append(hs[i])
        res['aba'] = any(states[i] == states[j] and any(states[k] != states[i] for k in range(i + 1, j))
                         for i in range(len(states)) for j in range(i + 1, len(states)))
        return res
    crops = []
    for p in frames:
        crops.append(cv2.cvtColor(cv2.imread(p)[y0:y1], cv2.COLOR_BGR2GRAY).astype('int16'))
    res['covered'] = bool((abs(crops[-1] - crops[0]) > 24).any())
    states = [crops[0].tobytes()]
    for i in range(1, len(crops)):
        m = abs(crops[i] - crops[i - 1]) > 24
        if m.any():
            ys = np.nonzero(m.any(axis=1))[0]
            res['seq'].append((i, round(float(m.mean()) * 100.0, 2), (int(ys.min()) + y0, int(ys.max()) + y0)))
            states.append(crops[i].tobytes())
    res['aba'] = any(states[i] == states[j] and any(states[k] != states[i] for k in range(i + 1, j))
                     for i in range(len(states)) for j in range(i + 1, len(states)))
    return res


def _selftest():
    """不碰手机的自检：源码取字面的求值器对不对；断点续跑的进度逻辑（_resume_selftest）。"""
    sys.stdout.reconfigure(encoding='utf-8')
    ok = [
        (mc('TOAST_RECEIVED'), 'Appendo已收到'),
        (mc('toastAppendedCountSkipped', added=0, skipped=6), '已追加 0 条（跳过 6 条已存在）'),
        (mc('toastMovedOutAllExisting', m=2), '2 条已在主列表中，已从主题移除'),
        (mc('toastArchivedAndCleared', name='Appendo_x.md'), '已归档到 Appendo_x.md，已清空'),
        (mc('dlgRestoreBody', sourceLabel='归档', sourceName='X.md', entryCount=3),
         '确定要将归档 "X.md" 中的 3 条内容追加到当前文档吗？'),
        (mc('toastReceivedWithDuplicates', count=1), 'Appendo已收到（已有相同内容 1 条）'),
        (mc('dlgEntryDeleteBody', duplicates=2), '有 2 条相同内容，将全部删除。此操作无法撤销。'),
        (mc('dlgEntryDeleteBody', duplicates=1), '确定要删除这条内容吗？此操作无法撤销。'),
        (mc('dlgTransferConfirmBody', n=2, target='X', source='Y'), '将 2 条移入「X」，并从「Y」移除。'),
        (appended(HEADER.encode('utf-8'), ('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')),
         seed_main([('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')])),
        (appended(seed_main([('2026-01-01 00:00:00.000', 'A')]), ('2026-01-01 00:00:01.000', 'B')),
         seed_main([('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')])),
        (app_entries(seed_main([('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')])),
         [('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')]),
        # 应用删掉末尾一条 B（留下它的前导 ---）后再追加一条：两条之间三条分隔线——块正则会把多出的 --- 算进上一条的内容，应用口径不会
        (ents((HEADER + entry('2026-01-01 00:00:00.000', 'A') + '\n---\n\n' + entry('2026-01-01 00:00:01.000', 'B')).encode('utf-8')),
         [('2026-01-01 00:00:00.000', 'A\n\n---'), ('2026-01-01 00:00:01.000', 'B')]),
        (app_entries((HEADER + entry('2026-01-01 00:00:00.000', 'A') + '\n---\n\n' + entry('2026-01-01 00:00:01.000', 'B')).encode('utf-8')),
         [('2026-01-01 00:00:00.000', 'A'), ('2026-01-01 00:00:01.000', 'B')]),
        (file_sha16(os.path.abspath(__file__)), sha(open(os.path.abspath(__file__), 'rb').read())),
        (java_hash('hello'), 99162322),
        (java_hash(''), 0),
    ]
    bad = [(g, w) for g, w in ok if g != w]
    for g, w in ok:
        print('%s %r' % ('✓' if g == w else '✗ got %r want' % (g,), w))
    extra = _resume_selftest()
    for good, what in extra:
        print('%s %s' % ('✓' if good else '✗', what))
    n_bad = len(bad) + sum(1 for good, _ in extra if not good)
    print('自检：%d 项，%s' % (len(ok) + len(extra), '全过' if not n_bad else '%d 项不符' % n_bad))
    return 1 if n_bad else 0


if __name__ == '__main__':
    sys.exit(_selftest())
