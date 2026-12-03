# -*- coding: utf-8 -*-
"""用例目录工具（qa/tools/tc_index.py）：校验 qa/test-cases.md、按条件列用例、给批次生成门禁清单。只读，不连设备。

用法：
  python -I qa/tools/tc_index.py check                  校验：ID 唯一、表列对齐、全仓库引用的 TC-ID 都有定义；并列出级别无法判定的用例
  python -I qa/tools/tc_index.py list [--level P0] [--class 数据安全] [--channel 真机]
  python -I qa/tools/tc_index.py show TC-110 TC-111
  python -I qa/tools/tc_index.py gate TC-001 TC-056 …    生成批次门禁清单（贴进批次计划，逐条填「执行状态」与「证据」）

级别怎么判（test-cases.md 的表有三种列数，级别写法不统一）：
  ① 表里有「级」列 → 用它；② 否则看「方式」格里括号里的 P0／P1／P2（记作「行内」）；
  ③ 否则用所在小节或分组标题里的级别——标题里只写了一个级别才用，写「P0/P1」这种不猜，记作「?」。
`check` 不把「?」当错误，只列出来待人确认。
"""
import os
import re
import sys
from collections import Counter, OrderedDict

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

QA_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_DIR = os.path.dirname(QA_DIR)
CATALOG = os.path.join(QA_DIR, 'test-cases.md')
ID_RE = re.compile(r'TC-\d{3}(?:[a-z](?:-\d)?)?')
ROW_RE = re.compile(r'^\|\s*`?(TC-\d{3}(?:[a-z](?:-\d)?)?)`?\s*\|')
LEVEL_RE = re.compile(r'P[012]')
INLINE_LEVEL_RE = re.compile(r'[（(]\s*(P[012])')
SKIP_DIRS = {'.git', 'build', '.gradle', '.kotlin', '.idea', 'out', 'node_modules', '__pycache__'}
SKIP_FILES = {'selftest.py'}   # 自检里有造出来的假 TC-ID
TEXT_EXT = ('.md', '.kt', '.kts', '.py', '.sh', '.txt', '.yaml', '.yml', '.xml', '.json', '.properties', '.toml')
ZERO_TOLERANCE = ('数据安全', '出口干净')   # test-cases.md §0.3.1-3：这两类不适用抽查


class Case(object):
    def __init__(self, cid, cells, header, section, group, line):
        def cell(name, prefix=False):
            for i, h in enumerate(header):
                if (h.startswith(name) if prefix else h == name):
                    return cells[i] if i < len(cells) else ''
            return ''
        self.id = cid
        self.title = cell('用例')
        self.steps = cell('前置/步骤') or cell('判据', prefix=True)
        self.expected = cell('预期') or cell('判据', prefix=True)
        self.cls = cell('类')
        self.way = cell('方式')
        self.section = section
        self.group = group
        self.line = line
        self.level, self.level_src = self._level(cell('级'), section, group)
        self.retired = self.level == '退役'
        self.channel = self._channel(self.way)

    @staticmethod
    def _levels(text):
        return sorted(set(LEVEL_RE.findall(text or '')))

    def _level(self, level_cell, section, group):
        if level_cell:
            found = self._levels(level_cell)
            if len(found) == 1:
                return found[0], '级列'
            return ('退役' if '退役' in level_cell else level_cell[:12]), '级列'
        found = self._levels(INLINE_LEVEL_RE.search(self.way).group(1) if INLINE_LEVEL_RE.search(self.way) else '')
        if found:
            return found[0], '行内'
        for text, src in ((group, '分组'), (section, '小节')):
            found = self._levels(text)
            if len(found) == 1:
                return found[0], src
        return '?', '?'

    @staticmethod
    def _channel(way):
        w = (way or '').replace(' ', '')
        if w.startswith('JVM'):
            return 'JVM'
        if w.startswith('真机'):
            return '真机'
        if w.lower().startswith('adb'):
            return 'adb 注入'
        if w.startswith('构建'):
            return '构建'
        return w[:8] if w else '—'

    def where(self):
        return '%s（%s）' % (self.section, self.group) if self.group else self.section


def split_cells(line):
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|'):
        line = line[:-1]
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line)]


def parse_catalog(path=CATALOG):
    """返回 (用例有序列表, 表列不齐的行号列表)。"""
    with open(path, encoding='utf-8') as f:
        lines = f.read().replace('\r\n', '\n').split('\n')
    cases, ragged = [], []
    section, group, header = '', '', []
    for no, line in enumerate(lines, 1):
        if line.startswith('## ') or line.startswith('### '):
            section, group, header = line.lstrip('#').strip(), '', []
            continue
        # 分组标题：段内以粗体起头的段落，如「**主题归档组（P0——数据安全）**：」——只有粗体里写了级别的才算分组级别；
        # 其余粗体段落（段义、门槛注…）只负责结束上一组
        m = re.match(r'^\*\*(.+?)\*\*', line.strip())
        if m:
            group, header = (m.group(1).strip() if LEVEL_RE.search(m.group(1)) else ''), []
            continue
        if re.match(r'^\|\s*ID\s*\|', line):
            header = split_cells(line)
            continue
        m = ROW_RE.match(line)
        if m and header:
            cells = split_cells(line)
            if len(cells) != len(header):
                ragged.append(no)
            cases.append(Case(m.group(1), cells, header, section, group, no))
    return cases, ragged


def scan_references(root=REPO_DIR):
    """全仓库文本文件里出现过的 TC-ID → 出现次数。"""
    count = Counter()
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if not name.endswith(TEXT_EXT) or name in SKIP_FILES:
                continue
            p = os.path.join(base, name)
            try:
                if os.path.samefile(p, CATALOG):
                    continue    # 用例文件自己不算「被引用」——否则每条用例都至少出现一次，这项检查等于没做
                if os.path.getsize(p) > 2 * 1024 * 1024:
                    continue
                with open(p, encoding='utf-8', errors='replace') as f:
                    count.update(ID_RE.findall(f.read()))
            except OSError:
                pass
    return count


def load():
    if not os.path.isfile(CATALOG):
        raise SystemExit('找不到用例文件：%s' % CATALOG)
    cases, ragged = parse_catalog()
    return cases, ragged


def cmd_check(args):
    cases, ragged = load()
    bad = False
    ids = [c.id for c in cases]
    dup = sorted(i for i, n in Counter(ids).items() if n > 1)
    print('用例文件：%s' % os.path.relpath(CATALOG, REPO_DIR).replace('\\', '/'))
    print('用例表行 %d 条（ID 去重后 %d）；退役 %d 条' % (len(ids), len(set(ids)), sum(c.retired for c in cases)))
    print('按级别：' + '、'.join('%s %d' % kv for kv in sorted(Counter(c.level for c in cases).items())))
    print('按类别：' + '、'.join('%s %d' % kv for kv in sorted(Counter(c.cls for c in cases).items())))
    if dup:
        bad = True
        print('✗ ID 重复：%s' % '、'.join(dup))
    if ragged:
        bad = True
        print('✗ 表列数与表头不一致的行：%s' % ragged)
    unknown = [c.id for c in cases if c.level == '?']
    if unknown:
        print('? 级别无法判定（标题写了多个级别、行内也没标），待人确认：%s' % '、'.join(unknown))
    refs = scan_references()
    dangling = sorted(i for i in refs if i not in set(ids))
    if dangling:
        bad = True
        print('✗ 仓库里引用了但用例文件里没有定义的 TC-ID：%s' % '、'.join(dangling))
    never = sorted(i for i in set(ids) if refs[i] == 0 and not i.startswith('TC-0'))
    print('全仓库引用扫描：被引用的 TC-ID %d 个；定义了却从未被引用的 %d 个%s' % (
        len(refs), len(never), ('（%s）' % '、'.join(never[:12]) + ('…' if len(never) > 12 else '')) if never else ''))
    print('✓ 校验通过' if not bad else '✗ 校验未通过')
    return 1 if bad else 0


def cmd_list(args):
    cases, _ = load()
    rows = [c for c in cases
            if (not args.level or c.level.rstrip('*') == args.level)
            and (not args.cls or args.cls in c.cls)
            and (not args.channel or args.channel in c.channel)
            and not (args.hide_retired and c.retired)]
    for c in rows:
        print('%-10s %-4s %-6s %-8s %s%s' % (c.id, c.level, c.cls, c.channel, c.title[:44],
                                             '  [退役]' if c.retired else ''))
    print('共 %d 条' % len(rows))
    return 0


def cmd_show(args):
    cases, _ = load()
    index = OrderedDict((c.id, c) for c in cases)
    bad = False
    for cid in args.ids:
        c = index.get(cid)
        if c is None:
            bad = True
            print('%s：没有这条用例' % cid)
            continue
        print('%s｜%s｜%s｜%s｜主通道 %s（级别依据：%s）｜第 %d 行' % (
            c.id, c.level, c.cls, c.title, c.channel, c.level_src, c.line))
        print('  所在：%s' % c.where())
        if c.steps and c.steps != c.expected:
            print('  步骤：%s' % c.steps)
            print('  预期：%s' % c.expected)
        else:
            print('  判据：%s' % c.expected)
        print('  方式：%s' % c.way)
    return 1 if bad else 0


def cmd_gate(args):
    cases, _ = load()
    index = OrderedDict((c.id, c) for c in cases)
    picked, bad = [], False
    for cid in args.ids:
        if cid in index:
            picked.append(index[cid])
        else:
            bad = True
            print('✗ %s：没有这条用例' % cid)
    if bad:
        return 1
    levels = Counter(c.level.rstrip('*') for c in picked)
    strict = [c for c in picked if c.cls in ZERO_TOLERANCE and c.level.rstrip('*') in ('P0', 'P1')]
    print('| TC | 级 | 类 | 主通道 | 用例 | 执行状态 | 证据 |')
    print('|---|---|---|---|---|---|---|')
    for c in picked:
        print('| %s | %s | %s | %s | %s | 待执行 | — |' % (c.id, c.level, c.cls, c.channel, c.title.replace('|', '/')))
    print()
    print('共 %d 例：%s；其中数据安全／出口干净类 %d 例（§0.3.1-3：零容忍，不适用抽查）。' % (
        len(picked), '、'.join('%s %d' % kv for kv in sorted(levels.items())), len(strict)))
    unknown = [c.id for c in picked if c.level == '?']
    if unknown:
        print('⚠ 级别无法判定，先到 test-cases.md 确认：%s' % '、'.join(unknown))
    if any(c.retired for c in picked):
        print('⚠ 清单里有已退役的用例：%s' % '、'.join(c.id for c in picked if c.retired))
    print('用法：贴进批次计划的门禁表，逐条把「待执行」改成结论并填证据位置（test-cases.md §0.3.1-1、TD-068）。')
    return 0


def main(argv):
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[1], argv[2:]
    if cmd == 'check':
        return cmd_check(rest)
    if cmd == 'gate':
        if not rest:
            print('用法：tc_index.py gate TC-001 TC-056 …')
            return 2
        ns = type('NS', (), {})()
        ns.ids = [a for a in rest if a.startswith('TC-')]
        return cmd_gate(ns)
    # 可选过滤参数 + 位置参数
    ns = type('NS', (), {'level': None, 'cls': None, 'channel': None, 'hide_retired': False, 'ids': []})()
    it = iter(rest)
    for a in it:
        if a in ('--level', '--class', '--channel'):
            setattr(ns, {'--level': 'level', '--class': 'cls', '--channel': 'channel'}[a], next(it, ''))
        elif a == '--hide-retired':
            ns.hide_retired = True
        else:
            ns.ids.append(a)
    return cmd_list(ns) if cmd == 'list' else cmd_show(ns) if cmd == 'show' else (print(__doc__) or 2)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
