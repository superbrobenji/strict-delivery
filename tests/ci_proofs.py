"""Task CImut T1: the proof records of planted bugs (mutants): which ids were proven, on which commit, by which tests.

    python -m tests.ci_proofs record --head SHA --log FILE

THE PROOF FILE. A table ``.strict-delivery/mutants/<name>.py`` (TABLE_DIR) has at most one proof file with the same file name
under PROOF_DIR (``.strict-delivery/mutant-proofs``), written only by ``record``. It holds exactly one literal assignment
(parsed with ``ast``, never executed; comments are allowed, a file larger than 1 MiB is refused)::

    PROOF = {"<id>": ("<sha>", "<fingerprint>", ("tests.test_a.C.test_m", ...))}

``sha`` is 40 or 64 lowercase hex (the commit the proof run checked out); ``fingerprint`` is 16 lowercase hex (see
``fingerprint``); the tests are 0 to MAX_TESTS exact str, sorted and unique, each ``tests.test<x>.<Class>.<method>`` (ASCII)
in a module of the id's KILL tuple (an empty tuple: the killing tests are unknown, so the whole KILL modules run). An id that
is not in the table is a stale proof and an error. Errors are finished lines ``ERROR proof <path>[ id <id>]: <reason>``.

An id is PROVEN at a head (``stale_reason`` is ""), else STALE with a one-line reason, when all of these hold, checked in this
order (the first that fails is the reason): a proof exists; its fingerprint is the row's current one; its sha is a commit and an
ancestor of (or is) the head; the dependencies are known (below); ``git rev-parse HEAD`` is the head (the head is checked out:
the files are read from the work tree); the tree is clean (``git status --porcelain --untracked-files=all`` is empty); and
none of the dependencies changed between the sha and the head (``git diff --name-only --no-renames <sha> <head>`` names none
of them). The dependencies are: the target path; every repository module the target imports, transitively (``import x``,
``from x import y``, relative forms, ``import_module("lit")``, ``__import__("lit")`` and the literal ``fromlist`` of
``__import__``; a name that is no tracked repository file, such as a standard module, is not followed, but a file that name
could be is listed, so a deleted or newly shadowing file shows in the diff); the packages' ``__init__.py`` files above each
of them; the file of every KILL module and every ``tests`` module those import; every path under ``tests/fixtures``,
``tests/__init__.py``, ``tests/ci_mutants.py`` and ``tests/ci_proofs.py``.

Dynamic imports (owner ruling 1 of batch CImut, 2026-12-05): any use of ``import_module``, ``__import__`` or ``importlib``
other than a call with a literal module name that the closure follows (an alias, ``import importlib as il``, a variable or
``getattr`` holding it, a name that is no literal, a relative or keyword name, a ``fromlist`` or level that is no literal, a
string equal to one of the three names, ``importlib.util`` and the rest of the module) makes every tracked ``.py`` file of
the repository a dependency; a name that is no literal but starts with a literal ``pkg.`` (``"tests." + x``, an f-string,
``"pkg.%s" % x``) makes every tracked ``.py`` file under ``pkg/`` a dependency instead (each followed as a module). A star
form loads the submodules a package's ``__all__`` names, so ``from pkg import *`` (absolute or relative: ``from . import *``,
``from .sub import *``) and ``__import__("pkg", fromlist=[..., "*"])`` (any literal list or tuple holding ``"*"``) make every
tracked ``.py`` file under the directory of that package a dependency (the set of a literal ``pkg.`` prefix; a name that is no
ASCII identifier path makes every file one). The ids are then PROVEN only when none of those files changed: a change to a file that is no ``.py`` file does not make them STALE.
A table or a proof file under ``.strict-delivery`` is data, not code: it is no ``.py`` file of that set. A module that cannot
be read or parsed (also under such a prefix) makes the id STALE (dependency unknown).

Many rows of one command: ``stale_reason(..., cache=PlanCache())`` gives the answer it gives without a cache and reads
less. A ``PlanCache`` holds, for one root and head (``stale_reason`` binds it at its first call and refuses another), the
tracked set, the tree problem and ``git rev-parse HEAD`` once each, each file's import list once and each closure once per
(roots tuple, only_tests); a refusal (unreadable, oversized or unparsable file) is kept as an answer too, so every row that
reaches the file sees it. It lives for one command and is never written to disk; ``cache=None`` reads all again per row.

To drop a stale proof a person deletes its line from the proof file (or the file): a deleted line only means no proof, so the
id is STALE ("no proof recorded") and runs again; ``record`` refuses a proof file that names an id which is not in the table.
An id outside the id grammar (``[A-Za-z0-9][A-Za-z0-9._-]{0,63}``) in a proof file, a table (M or KILL) or a log line is refused.

``record`` reads the PROOF lines ``PROOF <table file name> <id> <sha> <fingerprint> <tests>`` (tests ``-`` or comma-joined;
an optional GitHub timestamp ``YYYY-MM-DDTHH:MM:SS[.fraction]Z `` before ``PROOF`` is stripped; any other line is ignored; a
line that starts with ``PROOF`` must parse) of a saved CI log and rewrites the proof files of the tables they name, keeping
the other ids' proofs. Before anything is written: --head is a commit and an ancestor of HEAD, the tree is clean, every line
names the head, a tracked table of this tree, an id of it, the row's current fingerprint and tests of its KILL modules, one
line per id (identical repeats are one), at least one line, no existing proof file of a touched table has an error, the log
is no proof file. Every file is opened below its parent directories one component at a time with O_NOFOLLOW (nothing is
followed, nothing blocks) and must be a regular file with one hard link; a proof file is written to a temporary file of the
proof directory (``.<name>.<pid>.tmp``, O_CREAT|O_EXCL|O_NOFOLLOW) and renamed over the target, so an interruption never
leaves a truncated proof; the proof directory is made when absent. The output is byte-exact: a header comment, ``PROOF = {``, one ``    "<id>": (...),`` line per
id in sorted order, ``}``.

Exit 0: written. Exit 1: refused input (``ERROR <where>: <reason>``; nothing written by a refusal before the write phase).
Exit 2: refused arguments (``ci_proofs: refused: ...`` on stderr, before anything is read). POSIX only.
"""
import ast
import errno
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

TABLE_DIR = ".strict-delivery/mutants"
PROOF_DIR = ".strict-delivery/mutant-proofs"
MAX_TESTS = 8
MAX_FILE_BYTES = 1 << 20
MAX_MODULE_BYTES = 8 << 20
MAX_LOG_BYTES = 64 << 20
FIXED_DEPS = ("tests/fixtures", "tests/__init__.py", "tests/ci_mutants.py", "tests/ci_proofs.py")

SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
FP = re.compile(r"[0-9a-f]{16}")
ID_RULE = "[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
ID = re.compile(ID_RULE)
PACKAGE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*\.")
PART = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TABLE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.py")
MODULE = re.compile(r"tests\.test[A-Za-z0-9_]*")
TEST_ID = re.compile(r"(tests\.test[A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)")
PATH_CHARS = re.compile(r"[A-Za-z0-9_./+@=,-]+")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,9})?Z ")
SEPARATOR, UNDERLINE = "=" * 70, "-" * 70
DYNAMIC = ("import_module", "__import__", "importlib")
FAILURE = re.compile(r"(FAIL|ERROR): ([A-Za-z_][A-Za-z0-9_]*) \(([A-Za-z0-9_.]+)\)( [\[(].*)?")
USAGE = "usage: python -m tests.ci_proofs record --head SHA --log FILE"
DIRECTORY = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
FILE_FLAGS = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)


class _Refused(ValueError):
    """An argument the function refuses (exact types only: an exact type is accepted, a subclass is refused)."""


class _Unsafe(Exception):
    """A path or a dependency that cannot be used; the message is the finished reason."""


class _Stop(Exception):
    """A refusal that ends ``record``: ``lines`` are the finished ``ERROR ...`` lines, exit 1."""

    def __init__(self, lines):
        Exception.__init__(self, "\n".join(lines))
        self.lines = lines


def _clean(text, limit=200):
    """Untrusted text as one printable ASCII line: escapes, bounded."""
    text = text if len(text) <= limit else text[:limit] + "..."
    return re.sub(r"[^ -~]", lambda m: "\\x%02x" % ord(m.group()), text.encode("ascii", "backslashreplace").decode("ascii"))


def _exact(name, value, kind, items=None):
    """Raise _Refused unless ``value`` is exactly ``kind`` (and, when ``items`` is given, every item exactly ``items``)."""
    if type(value) is not kind or (items is not None and any(type(x) is not items for x in value)):
        raise _Refused("%s must be an exact %s%s (a subclass or another type is refused), got type %s" % (
            name, kind.__name__, "" if items is None else " of exact " + items.__name__, _clean(type(value).__name__, 40)))


def _table_name(table_rel):
    """The file name of a table path ``TABLE_DIR/<name>.py``; _Refused for any other path."""
    _exact("table_rel", table_rel, str)
    name = table_rel[len(TABLE_DIR) + 1:]
    if not table_rel.startswith(TABLE_DIR + "/") or TABLE_NAME.fullmatch(name) is None:
        raise _Refused("table path must be %s/<name>.py, got %s" % (TABLE_DIR, _clean(table_rel, 80)))
    return name


def fingerprint(path, old, new, modules):
    """16 lowercase hex: the first 16 hex digits of the sha256 of ``json.dumps([path, old, new, list(modules)],
    ensure_ascii=True, separators=(",", ":"))`` as ASCII (the same on every interpreter, unlike repr). Exact types:
    ``path``, ``old`` and ``new`` str, ``modules`` a tuple of str."""
    for name, value in (("path", path), ("old", old), ("new", new)):
        _exact(name, value, str)
    _exact("modules", modules, tuple, str)
    text = json.dumps([path, old, new, list(modules)], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()[:16]


def _between(stage):
    """The seam of the tests: called with ``log`` before the log is opened, ``write`` before a proof file is written and
    ``rename`` after its temporary file is written, before it is renamed over the target."""


# ---- killing tests ------------------------------------------------------------------------------------------------------
def killing_tests(text):
    """The sorted unique test ids ``tests.test<x>.<Class>.<method>`` named by the failure headers of one unittest run's
    output: a ``FAIL:`` or ``ERROR:`` line directly after a line of exactly 70 ``=`` and followed by a line of exactly 70
    ``-`` (``FAIL: m (tests.test_x.C)`` before Python 3.11, ``FAIL: m (tests.test_x.C.m)`` from 3.11, each with an optional
    subTest suffix ``(k=1)`` or ``[msg]``; unittest puts the test's docstring line, if any, between the two, so the line
    of dashes is the next line or the one after). A test that prints its own separator and header, without the dashed line
    after it, is not a header. Other lines are ignored. None when there is no header or one cannot be placed in that grammar (setUpClass, an import
    error, a module-level error, a doctest, a nested class). ``text`` is an exact str."""
    _exact("text", text, str)
    lines, found = text.split("\n"), set()
    for i in range(1, len(lines)):
        if lines[i - 1] == SEPARATOR and lines[i].startswith(("FAIL: ", "ERROR: ")) and UNDERLINE in lines[i + 1:i + 3]:
            ident = _test_id(lines[i])
            if ident is None:
                return None
            found.add(ident)
    return tuple(sorted(found)) if found else None


def _test_id(header):
    """The test id a failure header names, or None when the grammar cannot place it."""
    m = FAILURE.fullmatch(header)
    if m is None:
        return None
    method, dotted = m.group(2), m.group(3).split(".")
    if len(dotted) == 4 and dotted[3] == method:  # the Python 3.11 form names the method again
        dotted = dotted[:3]
    ident = ".".join(dotted + [method])
    return ident if method.startswith("test") and TEST_ID.fullmatch(ident) else None


# ---- files --------------------------------------------------------------------------------------------------------------
def _why(err):
    return {errno.ELOOP: "a symbolic link", errno.ENOTDIR: "not a directory or a symbolic link"}.get(
        err.errno, err.strerror or type(err).__name__)


def _open_dir(start, parts, make=False):
    """The descriptor of the directory ``start/parts`` (each component opened with O_NOFOLLOW, one step at a time), or None
    when a component is absent (the last one is made when ``make``); _Unsafe for a link, a file or another error."""
    try:
        dfd = os.open(start, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    except OSError as err:
        raise _Unsafe("cannot open %s (%s)" % (_clean(start, 80), _why(err)))
    done, part = False, ""
    try:
        for i, part in enumerate(parts):
            try:
                nfd = os.open(part, DIRECTORY, dir_fd=dfd)
            except FileNotFoundError:
                if not (make and i == len(parts) - 1):
                    return None
                try:
                    os.mkdir(part, 0o755, dir_fd=dfd)
                except FileExistsError:
                    pass
                nfd = os.open(part, DIRECTORY, dir_fd=dfd)
            os.close(dfd)
            dfd = nfd
        done = True
        return dfd
    except OSError as err:
        raise _Unsafe("%s is %s" % (_clean(part or start, 80), _why(err)))
    finally:
        if not done:
            os.close(dfd)


def _checked(fd):
    """The fstat of the open ``fd``, which must be a regular file with one hard link; else it is closed and _Unsafe."""
    st = os.fstat(fd)
    problem = ("is not a regular file (a directory or special file)" if not stat.S_ISREG(st.st_mode)
               else "has more than one hard link" if st.st_nlink != 1 else "")
    if problem:
        os.close(fd)
        raise _Unsafe(problem)
    return st


def _read_file(start, parts, limit):
    """(bytes, fstat) of the regular file ``start/parts`` with one hard link, or None when it is absent; nothing is followed
    or blocks on; _Unsafe when it is no such file or larger than ``limit``."""
    dfd = _open_dir(start, parts[:-1])
    if dfd is None:
        return None
    try:
        fd = os.open(parts[-1], os.O_RDONLY | FILE_FLAGS, dir_fd=dfd)
    except FileNotFoundError:
        return None
    except OSError as err:
        raise _Unsafe("is %s" % _why(err))
    finally:
        os.close(dfd)
    st = _checked(fd)
    with os.fdopen(fd, "rb") as fh:
        data = fh.read(limit + 1)
    if len(data) > limit:
        raise _Unsafe("is larger than %d bytes" % limit)
    return data, st


def _write_file(root, rel, data):
    """Replace the file ``rel`` below ``root`` by ``data`` so that no reader and no interruption sees a partial file: the
    data goes to a temporary file of the same directory (created with O_EXCL, never followed; a leftover of that name is a
    refusal) that is renamed over the target. An existing target must be a regular file with one hard link; the proof
    directory is made when absent. _Unsafe otherwise; the temporary file is removed on any failure."""
    _between("write")
    parts = rel.split("/")
    dfd = _open_dir(root, parts[:-1], True)
    if dfd is None:
        raise _Unsafe("a parent directory is absent")
    tmp = ".%s.%d.tmp" % (parts[-1], os.getpid())
    try:
        try:
            fd = os.open(parts[-1], os.O_WRONLY | FILE_FLAGS, dir_fd=dfd)
            _checked(fd)
            os.close(fd)
        except FileNotFoundError:
            pass
        except OSError as err:
            raise _Unsafe("cannot be opened for writing (%s)" % _why(err))
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | FILE_FLAGS, 0o644, dir_fd=dfd)
        except OSError as err:
            raise _Unsafe("cannot create its temporary file (%s)" % _why(err))
        try:
            with os.fdopen(fd, "wb") as fh:
                try:
                    fh.write(data)
                    fh.flush()
                except OSError as err:
                    raise _Unsafe("cannot be written (%s)" % _why(err))
            _between("rename")
            try:
                os.rename(tmp, parts[-1], src_dir_fd=dfd, dst_dir_fd=dfd)
            except OSError as err:
                raise _Unsafe("cannot be replaced (%s)" % _why(err))
        except BaseException:
            try:
                os.unlink(tmp, dir_fd=dfd)
            except OSError:
                pass
            raise
    finally:
        os.close(dfd)


# ---- reading proofs -----------------------------------------------------------------------------------------------------
def _assignments(data, allowed):
    """({name: value node}, problem): ``data`` is UTF-8 module text holding assignments of ``allowed`` names, each once."""
    try:
        tree = ast.parse(data.decode("utf-8"))
    except UnicodeDecodeError:
        return None, "is not valid UTF-8"
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None, "cannot be parsed (a syntax error, a NUL byte or nesting too deep)"
    found = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in allowed):
            return None, "only the literal assignment of %s is allowed (found %s)" % (", ".join(allowed), type(node).__name__)
        if node.targets[0].id in found:
            return None, "%s is assigned twice" % node.targets[0].id
        found[node.targets[0].id] = node.value
    return found, None


def _literal(node, name):
    """(value, problem): the literal of ``node``; a dict with a repeated key is a problem."""
    try:
        value = ast.literal_eval(node)
        keys = [ast.literal_eval(k) for k in node.keys] if isinstance(node, ast.Dict) else []
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None, "%s is not a literal" % name
    if len(set(keys)) != len(keys):
        return None, "duplicate key in %s" % name
    return value, None


def _tests_problem(tests, modules):
    """Why ``tests`` is no valid tests tuple (the ids of the grammar, sorted, unique, at most MAX_TESTS, each in one of
    ``modules`` when that is given), or ''."""
    if not all(type(t) is str for t in tests):
        return "tests must be strings"
    if len(tests) > MAX_TESTS:
        return "tests has more than %d items" % MAX_TESTS
    for test in tests:
        m = TEST_ID.fullmatch(test)
        if m is None:
            return "test %s is not tests.test<x>.<Class>.<method>" % _clean(repr(test), 60)
        if modules is not None and m.group(1) not in modules:
            return "test %s is not in a killing module of the id" % _clean(test, 60)
    return "" if list(tests) == sorted(set(tests)) else "tests must be sorted and unique"


def _entry_problem(ident, entry, kill, rel):
    if ident not in kill:
        return "not in the table (a stale proof: delete its line from %s, or the whole file)" % rel
    if ID.fullmatch(ident) is None:
        return "the id is outside the id grammar (%s)" % ID_RULE
    if not (type(entry) is tuple and len(entry) == 3 and type(entry[0]) is str and type(entry[1]) is str
            and type(entry[2]) is tuple):
        return "entry must be a 3-tuple (sha, fingerprint, tests tuple)"
    if SHA.fullmatch(entry[0]) is None:
        return "sha must be 40 or 64 lowercase hex digits"
    if FP.fullmatch(entry[1]) is None:
        return "fingerprint must be 16 lowercase hex digits"
    return _tests_problem(entry[2], kill[ident])


def load_proofs(root, table_rel, kill):
    """({id: (sha, fingerprint, tests)}, error lines) of the proof file of the table ``table_rel``. No file: ({}, []). A
    file that is no literal assignment ``PROOF = {...}``, or is not read safely, is one error and no proofs; an invalid entry
    or an id that is not in ``kill`` is one error for that id. ``kill`` is the table's dict {id: tuple of module names}."""
    _exact("root", root, str)
    _exact("kill", kill, dict)
    if not all(type(k) is str and type(v) is tuple and all(type(m) is str for m in v) for k, v in kill.items()):
        raise _Refused("kill must be an exact dict of exact str to exact tuples of exact str")
    rel, errors = "%s/%s" % (PROOF_DIR, _table_name(table_rel)), []

    def err(message, ident=None):
        errors.append("ERROR proof %s%s: %s" % (rel, "" if ident is None else " id " + _clean(ident if type(ident) is str else repr(ident), 80), message))
    try:
        got = _read_file(root, rel.split("/"), MAX_FILE_BYTES)
    except _Unsafe as unsafe:
        err(str(unsafe))
        return {}, errors
    if got is None:
        return {}, []
    nodes, problem = _assignments(got[0], ("PROOF",))
    value = None
    if problem is None and "PROOF" not in nodes:
        problem = "PROOF is missing"
    if problem is None:
        value, problem = _literal(nodes["PROOF"], "PROOF")
    if problem is None and type(value) is not dict:
        problem = "PROOF must be a dict"
    if problem is not None:
        err(problem)
        return {}, errors
    proofs = {}
    for ident, entry in value.items():
        why = _entry_problem(ident, entry, kill, rel)
        if why:
            err(why, ident)
        else:
            proofs[ident] = entry
    return proofs, errors


def _git(root, *args):
    try:
        p = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        return -1, b""
    return p.returncode, p.stdout


def _code(path):
    """Whether ``path`` is a Python file of the code (a table or a proof file under .strict-delivery is data)."""
    return path.endswith(".py") and not path.startswith((TABLE_DIR + "/", PROOF_DIR + "/"))


def _tree_problem(root):
    """Why the tree of ``root`` is not clean ('' when it is): git's porcelain status, untracked files included."""
    code, out = _git(root, "status", "--porcelain", "--untracked-files=all")
    if code != 0:
        return "git status failed"
    if not out.strip():
        return ""
    return "the tree is not clean (%d entries, first: %s)" % (
        len(out.strip().splitlines()), _clean(out.decode("utf-8", "replace").strip().splitlines()[0], 80))


def _tracked(root):
    """The set of tracked paths (``git ls-files``); _Unsafe when git fails."""
    code, out = _git(root, "ls-files", "-z")
    if code != 0:
        raise _Unsafe("git ls-files failed")
    return {os.fsdecode(name) for name in out.split(b"\0") if name}


def orphans(root, table_rels):
    """Error lines for every tracked or present entry directly or deeper under PROOF_DIR that is not ``<name>.py`` of a
    table of ``table_rels`` (exact list of exact str, each ``TABLE_DIR/<name>.py``)."""
    _exact("root", root, str)
    _exact("table_rels", table_rels, list, str)
    names, errors, found = {_table_name(rel) for rel in table_rels}, [], set()
    code, out = _git(root, "ls-files", "-z", "--", PROOF_DIR)
    if code != 0:
        errors.append("ERROR proof %s: git ls-files failed" % PROOF_DIR)
    found.update(os.fsdecode(n)[len(PROOF_DIR) + 1:] for n in out.split(b"\0") if n)
    try:
        dfd = _open_dir(root, PROOF_DIR.split("/"))
    except _Unsafe as unsafe:
        return errors + ["ERROR proof %s: %s" % (PROOF_DIR, unsafe)]
    if dfd is not None:
        try:
            found.update(os.listdir(dfd))
        finally:
            os.close(dfd)
    return errors + ["ERROR proof %s/%s: no table of that name (an orphan)" % (PROOF_DIR, _clean(name))
                     for name in sorted(found) if name not in names]


# ---- staleness ----------------------------------------------------------------------------------------------------------
def _prefix(node):
    """The literal text a str expression starts with (``"a." + x``, ``f"a.{x}"``, ``"a.%s" % x``), or None."""
    if isinstance(node, ast.Constant) and type(node.value) is str:
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _prefix(node.left)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        text = _prefix(node.left) if isinstance(node.left, ast.Constant) else None
        return None if text is None else text.split("%")[0]
    if isinstance(node, ast.JoinedStr) and node.values:
        return _prefix(node.values[0]) if isinstance(node.values[0], ast.Constant) else None
    return None


def _spread(name):
    """The path prefix of the repository files a dynamic import by the name expression ``name`` may load: ``pkg/`` for a
    literal ``"pkg."`` prefix, "" (every file) for any other expression."""
    text = None if name is None else _prefix(name)
    return text.replace(".", "/") if text is not None and PACKAGE.fullmatch(text) else ""


def _directory(parts):
    """The path prefix ``a/b/`` of every file under the package ``a.b`` (the module name split at its dots), "" (every file)
    when a part is no ASCII identifier (the directory cannot be read from it) or there is none."""
    return "/".join(parts) + "/" if parts and all(PART.fullmatch(p) for p in parts) else ""


def _literal_list(node):
    """The list of str of a literal list or tuple of str, else None."""
    if isinstance(node, (ast.List, ast.Tuple)) and all(isinstance(e, ast.Constant) and type(e.value) is str for e in node.elts):
        return [e.value for e in node.elts]
    return None


def _dynamic_call(node, names, wide):
    """Read one call of ``import_module`` or ``__import__``: a literal module name (and the literal ``fromlist`` and level 0
    of ``__import__``) is followed, any other form makes ``wide`` a prefix of the files it may load."""
    arg = node.args[0] if node.args else None
    if not (isinstance(arg, ast.Constant) and type(arg.value) is str and not arg.value.startswith(".")):
        wide.add(_spread(arg))
        return
    names.append(arg.value)
    if (getattr(node.func, "attr", None) or getattr(node.func, "id", None)) != "__import__":
        return
    keywords = {k.arg: k.value for k in node.keywords}
    if None in keywords or any(isinstance(a, ast.Starred) for a in node.args):
        wide.add("")
        return
    fromlist = node.args[3] if len(node.args) > 3 else keywords.get("fromlist")
    level = node.args[4] if len(node.args) > 4 else keywords.get("level")
    items = [] if fromlist is None or (isinstance(fromlist, ast.Constant) and fromlist.value is None) else _literal_list(fromlist)
    if items is None or not (level is None or (isinstance(level, ast.Constant) and level.value == 0 and type(level.value) is int)):
        wide.add("")
        return
    names.extend("%s.%s" % (arg.value, item) for item in items if item not in ("", "*"))
    if "*" in items:  # the submodules named by the package's __all__: every file under its directory
        wide.add(_directory(arg.value.split(".")))


def _imports(tree, rel):
    """(names, wide) of the file ``rel``: the dotted module names ``tree`` may import, and the path prefixes ("" every file,
    ``pkg/`` the files under it) of the repository files a dynamic import may load by a name the closure cannot read: an
    ``import_module``, ``__import__`` or ``importlib`` that is not a call with a literal name (an alias, a variable, a
    ``getattr``, a name that is no literal, a string that is one of these names), see the module docstring."""
    package, names, wide, handled = rel.split("/")[:-1], [], set(), set()
    for node in ast.walk(tree):
        if id(node) in handled:
            continue
        if isinstance(node, ast.Import):
            names.extend(a.name for a in node.names)
            if any(a.asname and a.name.split(".")[0] == "importlib" for a in node.names):
                wide.add("")
        elif isinstance(node, ast.ImportFrom):
            up = node.level - 1 if node.level else 0
            from_importlib = (node.module or "").split(".")[0] == "importlib" and not node.level
            if (from_importlib and any(a.name not in DYNAMIC[:2] for a in node.names)) or any(
                    a.asname and a.name in DYNAMIC for a in node.names):
                wide.add("")
            if up > len(package):
                continue
            base = (package[:len(package) - up] if node.level else []) + (node.module.split(".") if node.module else [])
            names.extend([".".join(base)] + [".".join(base + [a.name]) for a in node.names if a.name != "*"])
            if any(a.name == "*" for a in node.names):  # from pkg import *: the submodules named by pkg.__all__
                wide.add(_directory(base))
        elif isinstance(node, ast.Call) and (getattr(node.func, "attr", None) or getattr(node.func, "id", None)) in DYNAMIC[:2]:
            handled.add(id(node.func))
            if isinstance(getattr(node.func, "value", None), ast.Name):
                handled.add(id(node.func.value))
            _dynamic_call(node, names, wide)
        elif (isinstance(node, ast.Name) and node.id in DYNAMIC) or (isinstance(node, ast.Attribute) and node.attr in DYNAMIC) or (
                isinstance(node, ast.Constant) and type(node.value) is str and node.value in DYNAMIC):
            wide.add("")
    return [n for n in names if n], wide


def _file_imports(root, rel):
    """(names, wide) of ``_imports`` for the tracked file ``rel``: read (never followed, at most MAX_MODULE_BYTES) and parsed;
    _Unsafe with the finished reason ``<rel> <why>`` when it cannot be."""
    try:
        got = _read_file(root, rel.split("/"), MAX_MODULE_BYTES)
        tree = ast.parse(got[0]) if got else None
    except _Unsafe as unsafe:
        raise _Unsafe("%s %s" % (rel, unsafe))
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        raise _Unsafe("%s cannot be parsed" % rel)
    if tree is None:
        raise _Unsafe("%s cannot be read" % rel)
    return _imports(tree, rel)


class PlanCache:
    """The reads of one command about one root and one head, kept so that the second row does not repeat them: the tracked
    set (``git ls-files``), the tree problem (``git status``) and ``git rev-parse HEAD``, each once; each file's import list
    (``_file_imports``) once; each closure once per (roots tuple, only_tests). A refusal (_Unsafe) is kept like an answer, so
    every row that reaches an unreadable file sees the same reason. ``stale_reason`` binds the cache to the root and head of
    its first call and refuses another (_Refused). It lives for one command and is never written to disk; ``stale_reason``
    without it (``cache=None``) reads everything again for every row. A file changed after the first row's read keeps the
    first answer for the later rows (the uncached path reads it again); the tree problem is read at the first row that
    reaches it and kept, so a change after it is not seen (on CI the checkout does not change during a plan). It has no
    public method (``stale_reason`` is its one caller) and takes no parameter."""

    def __init__(self):
        self._bound = None
        self._memo = {}

    def _bind(self, root, head):
        """Serve ``root`` at ``head`` from now on; _Refused when the cache was made for another root or head."""
        if self._bound is None:
            self._bound = (root, head)
        elif self._bound != (root, head):
            raise _Refused("cache was made for another root or head (a PlanCache serves one root and one head), got %s at %s" % (
                _clean(root, 80), _clean(head, 80)))

    def _once(self, key, make):
        """The answer of ``make()`` for ``key``, made once; an _Unsafe it raises is kept and raised again, with its message."""
        if key not in self._memo:
            try:
                self._memo[key] = (True, make())
            except _Unsafe as unsafe:
                self._memo[key] = (False, str(unsafe))
        ok, value = self._memo[key]
        if not ok:
            raise _Unsafe(value)
        return value

    def _tracked_set(self):
        return self._once(("tracked",), lambda: frozenset(_tracked(self._bound[0])))

    def _head_output(self):
        """(exit code, stdout) of ``git rev-parse HEAD``."""
        return self._once(("head",), lambda: _git(self._bound[0], "rev-parse", "HEAD"))

    def _tree_status(self):
        return self._once(("tree",), lambda: _tree_problem(self._bound[0]))

    def _imports_of(self, rel):
        return self._once(("file", rel), lambda: _file_imports(self._bound[0], rel))

    def _closure_of(self, roots, only_tests):
        """``_closure`` of the tuple ``roots``, made once per (roots, only_tests)."""
        return self._once(("closure", roots, only_tests),
                          lambda: _closure(self._bound[0], list(roots), self._tracked_set(), only_tests, self._imports_of))


def _closure(root, roots, tracked, only_tests, imports=None):
    """(paths, wide): the paths that ``roots`` (tracked paths) depend on: themselves, their packages' ``__init__.py`` and,
    for a ``.py`` file, every module it imports, transitively (only under ``tests/`` when ``only_tests``); ``wide`` the path
    prefixes of ``_imports`` (the tracked ``.py`` files under a prefix other than "" are followed too). The files an import
    could name are all listed, tracked or not: a dependency deleted later, or a repository file that comes to shadow a
    standard module, then shows in the diff. ``imports`` is None (each file is read and parsed here) or the function of a
    PlanCache that gives the (names, wide) of a file."""
    if imports is None:
        def imports(rel):
            return _file_imports(root, rel)
    seen, listed, wide, todo = set(), set(), set(), list(roots)
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        if rel not in tracked:
            raise _Unsafe("%s is not a tracked file" % rel)
        seen.add(rel)
        parts = rel.split("/")
        todo.extend(init for init in ("/".join(parts[:i]) + "/__init__.py" for i in range(1, len(parts))) if init in tracked)
        if not rel.endswith(".py"):
            continue
        names, spread = imports(rel)
        for prefix in sorted(spread - wide):
            todo.extend(f for f in sorted(tracked) if prefix and f.startswith(prefix) and _code(f))
        wide |= spread
        for name in names:
            base = name.replace(".", "/")
            for f in (base + ".py", base + "/__init__.py"):
                if not only_tests or f.startswith("tests/"):
                    listed.add(f)
                    todo.extend([f] if f in tracked else [])
    return seen | listed, wide


def stale_reason(root, head, path, modules, proof, current_fingerprint, cache=None):
    """"" when the id is PROVEN at ``head``, else the one-line reason it is STALE (see the module docstring). ``path`` is the
    target, ``modules`` the KILL tuple, ``proof`` None or the (sha, fingerprint, tests) tuple, ``current_fingerprint`` the
    row's, ``cache`` None (every read is made again) or an exact PlanCache of one command (the reads of the earlier rows are
    reused; the answer is the same). Exact types only (_Refused otherwise)."""
    _exact("root", root, str)
    _exact("head", head, str)
    _exact("path", path, str)
    _exact("modules", modules, tuple, str)
    _exact("current_fingerprint", current_fingerprint, str)
    if cache is not None and type(cache) is not PlanCache:
        raise _Refused("cache must be None or an exact PlanCache (a subclass or another type is refused), got type %s" % (
            _clean(type(cache).__name__, 40)))
    if SHA.fullmatch(head) is None:
        raise _Refused("head must be 40 or 64 lowercase hex digits, got %s" % _clean(head, 80))
    if PATH_CHARS.fullmatch(path) is None or any(p in ("", ".", "..") or p.startswith("-") for p in path.split("/")):
        raise _Refused("path must be a relative repository path, got %s" % _clean(path, 80))
    if any(MODULE.fullmatch(m) is None for m in modules):
        raise _Refused("modules must be tests.test<x> names, got %s" % _clean(repr(modules), 80))
    if proof is not None:
        _exact("proof", proof, tuple)
        if len(proof) != 3 or type(proof[0]) is not str or type(proof[1]) is not str:
            raise _Refused("proof must be None or an exact (sha, fingerprint, tests) tuple")
        _exact("proof tests", proof[2], tuple, str)
        if SHA.fullmatch(proof[0]) is None or FP.fullmatch(proof[1]) is None or _tests_problem(proof[2], None):
            raise _Refused("proof must hold a sha, a fingerprint and tests of the grammar")
    if cache is not None:
        cache._bind(root, head)
    if proof is None:
        return "no proof recorded"
    sha = proof[0]
    if proof[1] != current_fingerprint:
        return "the row changed (fingerprint %s, proof %s)" % (current_fingerprint, proof[1])
    code, _ = _git(root, "rev-parse", "--verify", "--quiet", sha + "^{commit}")
    if code == 1:
        return "the proof sha %s is unknown to git" % sha[:12]
    if code != 0:
        return "git failed (rev-parse, exit %d)" % code
    code, _ = _git(root, "merge-base", "--is-ancestor", sha, head)
    if code == 1:
        return "the proof sha %s is not an ancestor of the head" % sha[:12]
    if code != 0:
        return "git failed (merge-base, exit %d)" % code
    roots = [m.replace(".", "/") + ".py" for m in modules]
    try:
        if cache is None:
            tracked = _tracked(root)
            deps, wide = _closure(root, [path], tracked, False)
            more, spread = _closure(root, roots, tracked, True)
        else:
            deps, wide = cache._closure_of((path,), False)
            more, spread = cache._closure_of(tuple(roots), True)
    except _Unsafe as unsafe:
        return "dependency unknown: %s" % _clean(str(unsafe), 160)
    deps, wide = deps | more, wide | spread
    code, out = _git(root, "rev-parse", "HEAD") if cache is None else cache._head_output()
    if code != 0:
        return "git failed (rev-parse HEAD, exit %d)" % code
    if out.decode("ascii", "replace").strip() != head:
        return "the head %s is not checked out (HEAD is %s)" % (head[:12], _clean(out.decode("ascii", "replace").strip()[:12], 12))
    problem = _tree_problem(root) if cache is None else cache._tree_status()
    if problem:
        return problem
    pathspec = ["--"] + ([] if "" in wide else sorted(deps) + list(FIXED_DEPS) + sorted(wide))  # "--": a file may be named like a revision
    code, out = _git(root, "--literal-pathspecs", "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", sha, head, *pathspec)
    if code != 0:
        return "git failed (diff, exit %d)" % code
    names = [os.fsdecode(n) for n in out.split(b"\0") if n]
    names = [n for n in names if n in deps or any(n == f or n.startswith(f + "/") for f in FIXED_DEPS)
             or (_code(n) and any(n.startswith(w) for w in wide))]
    return "%s changed since the proof at %s" % (_clean(names[0], 120), sha[:12]) if names else ""


def proof_line(table_name, ident, sha, fp, tests):
    """``PROOF <table file name> <id> <sha> <fingerprint> <tests>`` with tests ``-`` or comma-joined. Exact types; the
    parts must be what ``record`` accepts (_Refused otherwise)."""
    for name, value in (("table_name", table_name), ("ident", ident), ("sha", sha), ("fp", fp)):
        _exact(name, value, str)
    _exact("tests", tests, tuple, str)
    if TABLE_NAME.fullmatch(table_name) is None or ID.fullmatch(ident) is None or SHA.fullmatch(sha) is None \
            or FP.fullmatch(fp) is None or _tests_problem(tests, None):
        raise _Refused("proof_line arguments are not a table name, an id, a sha, a fingerprint and tests of the grammar")
    return "PROOF %s %s %s %s %s" % (table_name, ident, sha, fp, ",".join(tests) or "-")


# ---- record -------------------------------------------------------------------------------------------------------------
def _parse(argv):
    """{option: value} of ``record --head SHA --log FILE``; _Refused for anything else."""
    if not argv:
        raise _Refused(USAGE)
    if argv[0] != "record":
        raise _Refused("unknown command %s; %s" % (_clean(argv[0], 40), USAGE))
    given = {}
    for i in range(1, len(argv), 2):
        if argv[i] not in ("--head", "--log"):
            raise _Refused("unknown argument %s; %s" % (_clean(argv[i], 40), USAGE))
        if argv[i] in given:
            raise _Refused("%s given twice; %s" % (argv[i], USAGE))
        if i + 1 >= len(argv):
            raise _Refused("%s needs a value; %s" % (argv[i], USAGE))
        given[argv[i]] = argv[i + 1]
    if len(given) != 2:
        raise _Refused("--head and --log are both required; " + USAGE)
    if SHA.fullmatch(given["--head"]) is None:
        raise _Refused("--head needs the full lowercase hex commit sha (40 or 64 digits), got %s" % _clean(given["--head"], 80))
    try:
        os.fsencode(given["--log"]).decode("utf-8")
    except ValueError:
        raise _Refused("--log must be valid UTF-8 text without a NUL byte, got %s" % _clean(given["--log"], 80))
    if given["--log"] == "" or "\0" in given["--log"]:
        raise _Refused("--log needs a file path, got %s" % _clean(given["--log"], 80))
    return given


def _read_log(root, path):
    """The text of the saved log file; _Stop when it is not safely readable UTF-8 text or is a proof file of this tree."""
    full = os.path.abspath(path)
    where = "ERROR log %s: " % _clean(path, 80)
    _between("log")
    try:
        got = _read_file("/", [p for p in full.split("/") if p], MAX_LOG_BYTES) if full != "/" else None
    except _Unsafe as unsafe:
        raise _Stop([where + str(unsafe)])
    if got is None:
        raise _Stop([where + "does not exist"])
    try:
        text = got[0].decode("utf-8")
    except UnicodeDecodeError:
        raise _Stop([where + "is not valid UTF-8"])
    try:
        pdir = _open_dir(root, PROOF_DIR.split("/"))
    except _Unsafe:
        pdir = None  # reading the proof files reports it
    if pdir is not None:
        try:
            for name in os.listdir(pdir):
                st = os.stat(name, dir_fd=pdir, follow_symlinks=False)
                if (st.st_dev, st.st_ino) == (got[1].st_dev, got[1].st_ino):
                    raise _Stop([where + "is a proof file of this tree"])
        finally:
            os.close(pdir)
    return text


def _parse_lines(text, head):
    """({(table, id): (line number, sha, fp, tests)}, errors): the PROOF lines of the log text."""
    found, errors = {}, []
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw[:-1] if raw.endswith("\r") else raw
        stamp = STAMP.match(line)
        line = line[stamp.end():] if stamp else line
        if not line.startswith("PROOF"):
            continue
        f = line.split(" ")
        tests = tuple(f[5].split(",")) if len(f) == 6 and f[5] != "-" else ()
        if len(f) != 6 or f[0] != "PROOF" or TABLE_NAME.fullmatch(f[1]) is None or ID.fullmatch(f[2]) is None \
                or SHA.fullmatch(f[3]) is None or FP.fullmatch(f[4]) is None or _tests_problem(tests, None):
            errors.append("ERROR log line %d: not a PROOF line of the grammar (PROOF <table> <id> <sha> <fingerprint> <tests>)" % number)
        elif f[3] != head:
            errors.append("ERROR log line %d: sha %s is not --head" % (number, f[3][:12]))
        elif (f[1], f[2]) in found and found[(f[1], f[2])][1:] != (f[3], f[4], tests):
            errors.append("ERROR log line %d: two different PROOF lines for %s %s" % (number, f[1], f[2]))
        else:
            found[(f[1], f[2])] = (number, f[3], f[4], tests)
    if not found and not errors:
        errors.append("ERROR log: no PROOF line")
    return found, errors


def _read_table(root, rel):
    """(M, KILL) of the table file ``rel`` (assignments of M, KILL and the optional GUARD); _Unsafe when unusable."""
    got = _read_file(root, rel.split("/"), MAX_FILE_BYTES)
    nodes, problem = _assignments(got[0], ("M", "KILL", "GUARD")) if got else (None, "does not exist")
    values = {}
    for name in ("M", "KILL"):
        if problem is None and name not in nodes:
            problem = "%s is missing" % name
        if problem is None:
            values[name], problem = _literal(nodes[name], name)
        if problem is None and type(values[name]) is not dict:
            problem = "%s must be a dict" % name
        bad = [k for k in values[name] if type(k) is not str or ID.fullmatch(k) is None] if problem is None else []
        if bad:
            problem = "%s id %s is outside the id grammar (%s)" % (name, _clean(bad[0] if type(bad[0]) is str else repr(bad[0]), 80), ID_RULE)
    if problem is not None:
        raise _Unsafe(problem)
    return values["M"], values["KILL"]


def _proof_text(name, proofs):
    out = ["# Proofs of %s/%s: written by python -m tests.ci_proofs record; do not edit by hand." % (TABLE_DIR, name), "PROOF = {"]
    for ident in sorted(proofs):
        sha, fp, tests = proofs[ident]
        out.append('    "%s": ("%s", "%s", (%s)),' % (ident, sha, fp, ", ".join('"%s"' % t for t in tests) + ("," if len(tests) == 1 else "")))
    return "\n".join(out + ["}", ""])


def _record(root, head, log):
    code, _ = _git(root, "rev-parse", "--verify", "--quiet", head + "^{commit}")
    if code != 0:
        raise _Stop(["ERROR head: --head %s is not a commit of this repository" % head])
    if _git(root, "merge-base", "--is-ancestor", head, "HEAD")[0] != 0:
        raise _Stop(["ERROR head: --head %s is not an ancestor of HEAD" % head])
    problem = _tree_problem(root)
    if problem:
        raise _Stop(["ERROR tree: " + problem])
    found, errors = _parse_lines(_read_log(root, log), head)
    try:
        tracked = _tracked(root)
    except _Unsafe as unsafe:
        raise _Stop(["ERROR tree: %s" % unsafe])
    tables, updates = {}, {}
    for (table, ident), (number, sha, fp, tests) in sorted(found.items()):
        rel = "%s/%s" % (TABLE_DIR, table)
        if rel not in tables:
            try:
                if rel not in tracked:
                    raise _Unsafe("is not a tracked table at HEAD")
                tables[rel] = _read_table(root, rel)
            except _Unsafe as unsafe:
                tables[rel] = None
                errors.append("ERROR table %s: %s" % (rel, unsafe))
        if tables[rel] is None:
            continue
        m, kill = tables[rel]
        row = m.get(ident)
        modules = kill.get(ident)
        if not (type(row) is tuple and len(row) == 3 and all(type(x) is str for x in row) and type(modules) is tuple
                and all(type(x) is str for x in modules)):
            errors.append("ERROR table %s id %s: not an id of the table with a readable row and KILL tuple" % (rel, ident))
        elif fp != fingerprint(row[0], row[1], row[2], modules):
            errors.append("ERROR table %s id %s: fingerprint is not the current row's (the row changed since the proof run)" % (rel, ident))
        elif _tests_problem(tests, modules):
            errors.append("ERROR table %s id %s: %s" % (rel, ident, _tests_problem(tests, modules)))
        else:
            updates.setdefault(table, {})[ident] = (sha, fp, tests)
    if not errors:
        for table, new in sorted(updates.items()):
            rel = "%s/%s" % (TABLE_DIR, table)
            kill = {k: v for k, v in tables[rel][1].items() if type(v) is tuple and all(type(x) is str for x in v)}
            proofs, bad = load_proofs(root, rel, kill)
            errors.extend(bad)
            proofs.update(new)
            updates[table] = proofs
    if errors:
        raise _Stop(errors)
    for table, proofs in sorted(updates.items()):
        rel = "%s/%s" % (PROOF_DIR, table)
        try:
            _write_file(root, rel, _proof_text(table, proofs).encode("ascii"))
        except _Unsafe as unsafe:
            raise _Stop(["ERROR proof %s: %s" % (rel, unsafe)])
        print("record: wrote %s (%d ids)" % (rel, len(proofs)))
        sys.stdout.flush()
    return 0


def main(argv, root=None):
    """Exit code of ``record``; see the module docstring. Exact types only (a subclass is refused with exit 2): ``argv`` an
    exact list of exact str, ``root`` None or an exact str."""
    try:
        _exact("argv", argv, list, str)
        if root is not None:
            _exact("root", root, str)
        given = _parse(argv)
    except _Refused as err:
        print("ci_proofs: refused: %s" % err, file=sys.stderr)
        return 2
    root = os.path.abspath(root if root is not None else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        return _record(root, given["--head"], given["--log"])
    except _Stop as stop:
        for line in stop.lines:
            print(line)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
