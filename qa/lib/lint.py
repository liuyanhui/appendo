# -*- coding: utf-8 -*-
"""脚本预检，三项：① 用了却没定义的名字（省得跑一半才 NameError）；② `from 模块 import 名字` 里的名字在该模块里
并不存在（跑到那行才是 ImportError）；③ 开头的 bootstrap 真的指向 qa/lib——脚本自己找得到驾驭库。
用法: python -I qa/lib/lint.py <脚本.py> [...]

`from x import *` 会去读 x 的顶层名字（递归）：x 先在目标脚本所在目录找，再在本文件所在的 qa/lib 找。
②③ 只为了回答「上真机之前能不能导入」。③ 是 2026-12-03 补的：qa/release/ 的三份脚本一度写成向上两级找 lib
（那是给 qa/suites/<批次>/ 用的），而 ② 在这里会替它去 qa/lib 找到模块，于是没人发现脚本自己导不进来。
预检只拦导入期错误，不保证逻辑。全部通过退出码 0，否则 1。
"""
import ast
import builtins
import os
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))   # <仓库>
# 模块级名字不在 builtins 里，但任何脚本都能用
MODULE_DUNDERS = {'__name__', '__doc__', '__package__', '__loader__', '__spec__', '__file__', '__builtins__'}


def args_names(a):
    names = [x.arg for x in a.args + a.kwonlyargs + a.posonlyargs]
    if a.vararg:
        names.append(a.vararg.arg)
    if a.kwarg:
        names.append(a.kwarg.arg)
    return names


def module_names(modname, bases, seen=()):
    """模块顶层绑定的名字（含它自己的星号导入）。找不到模块返回空集。"""
    path = None
    for base in bases:
        candidate = os.path.join(base, modname + '.py')
        if os.path.exists(candidate):
            path = candidate
            break
    if path is None or modname in seen:
        return set()
    tree = ast.parse(open(path, encoding='utf-8').read(), path)
    names = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            names.add(n.name)
        elif isinstance(n, ast.Import):
            for al in n.names:
                names.add((al.asname or al.name).split('.')[0])
        elif isinstance(n, ast.ImportFrom):
            for al in n.names:
                if al.name == '*':
                    names |= module_names(n.module, bases, seen + (modname,))
                else:
                    names.add(al.asname or al.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name):
                        names.add(x.id)
        elif isinstance(n, (ast.If, ast.Try, ast.For, ast.While, ast.With)):
            for x in ast.walk(n):
                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                    names.add(x.id)
                elif isinstance(x, (ast.FunctionDef, ast.ClassDef)):
                    names.add(x.name)
    names.discard('__name__')
    return names


SELF_DIR = ast.dump(ast.parse('os.path.dirname(os.path.abspath(__file__))', mode='eval').body)
LIB_MODULES = ('drv', 'ev', 'pk', 'abk', 'oplus')


def bootstrap_dirs(tree, script_dir):
    """脚本开头那两行 `sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))`
    按「以脚本所在目录为起点」算出来的目录。只认这个固定的写法；别的写法不算。"""
    out = []
    for n in tree.body:
        if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)):
            continue
        c = n.value
        join = c.args[1] if len(c.args) > 1 else None
        if getattr(c.func, 'attr', '') != 'insert' or not isinstance(join, ast.Call):
            continue
        if getattr(join.func, 'attr', '') != 'join' or len(join.args) < 2 or ast.dump(join.args[0]) != SELF_DIR:
            continue
        parts = join.args[1:]
        if all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in parts):
            out.append(os.path.normpath(os.path.join(script_dir, *[a.value for a in parts])))
    return out


ok = True
if len(sys.argv) < 2:
    print(__doc__)
    sys.exit(0)
for path in sys.argv[1:]:
    tree = ast.parse(open(path, encoding='utf-8').read(), path)
    script_dir = os.path.dirname(os.path.abspath(path))
    bases = [script_dir, HERE]
    defined = set(dir(builtins)) | MODULE_DUNDERS
    missing_import = []   # `from 模块 import 名字` 里的名字在该模块里并不存在（上真机跑到那行才是 ImportError）
    needs_lib = any(isinstance(n, ast.ImportFrom) and n.module in LIB_MODULES for n in ast.walk(tree))
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            defined.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defined.add(n.name)
            defined.update(args_names(n.args))
        elif isinstance(n, ast.ClassDef):
            defined.add(n.name)
        elif isinstance(n, ast.Lambda):
            defined.update(args_names(n.args))
        elif isinstance(n, ast.Import):
            for al in n.names:
                defined.add((al.asname or al.name).split('.')[0])
        elif isinstance(n, ast.ImportFrom):
            exported = module_names(n.module, bases)
            for al in n.names:
                if al.name == '*':
                    defined |= exported
                else:
                    # 找得到模块文件才核对（找不到的不报：那不是本预检能判断的）
                    if exported and al.name not in exported:
                        missing_import.append('%s.%s@%d' % (n.module, al.name, n.lineno))
                    defined.add((al.asname or al.name).split('.')[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            defined.update(node_name for node_name in n.names)
    used = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            used.setdefault(n.id, n.lineno)
    miss = sorted((ln, nm) for nm, ln in used.items() if nm not in defined)
    bad_boot = []
    if needs_lib and HERE in bases:
        # 用了驾驭库的脚本，自己的 bootstrap 必须落到有 drv.py 的目录；在 qa/lib 里面的文件靠同目录导入，不查
        boot = bootstrap_dirs(tree, script_dir)
        if os.path.normcase(script_dir) != os.path.normcase(HERE) and not any(os.path.isfile(os.path.join(d, 'drv.py')) for d in boot):
            bad_boot = boot
    if miss or missing_import or bad_boot:
        ok = False
        if miss:
            print('%s: 未定义名字 %s' % (path, ', '.join('%s@%d' % (nm, ln) for ln, nm in miss)))
        if missing_import:
            print('%s: 导入的名字在目标模块里不存在 %s' % (path, ', '.join(sorted(set(missing_import)))))
        if bad_boot:
            shown = ', '.join(os.path.relpath(d, REPO).replace('\\', '/') + '/' for d in bad_boot) or '（没有 bootstrap）'
            print('%s: 脚本自己找不到 qa/lib——bootstrap 指向 %s，里面没有 drv.py' % (path, shown))
    else:
        print('%s: ok' % path)
sys.exit(0 if ok else 1)
