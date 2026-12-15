"""Task PB-LINT (records stream 34; owner Q-PB-1 (a), 2026-12-15; planted-bug-audit-2026-12-15.md section 5 (a)): the lint of the
planted-bug tables under ``.strict-delivery/mutants/``.

The four checks (stream-common lines 70, 84, 100) over every table as it is committed at HEAD:

    84.1   one id per non-GUARD target line (a message id is not counted here; see 70);
    70     one id per message: one message id for each string token of a line;
    84.2   a comparison swap only on the boundary: > and >=, < and <=, == and !=, in and not in, is and is not;
    dup    no two ids, in any tables, with the same effect (byte-identical mutated target);
    guard  a GUARD literal in every table (``GUARD = ()`` counts: it says that no id is a guard id).

and, besides them, ``load``: a table or a target that cannot be read as the check needs it (see below).

HOW IT READS. Every table and every target comes from the git objects of HEAD (``git ls-tree -r HEAD``, ``git show HEAD:<path>``);
the working tree is never read, so the state of its files cannot change the verdict, and a change that is not committed is not
linted until it is. A path whose mode is not 100644 or 100755 (a link, 120000; a submodule, 160000) or that is absent at HEAD is a
``load`` break; so are a table that is not UTF-8, does not parse with ``ast``, binds M, KILL or GUARD twice, holds a dict key twice,
or whose M is not an exact dict of id to an exact 3-tuple of exact str (path, old, new) or whose GUARD is not an exact tuple of
exact str (a subclass cannot be written in a literal, so the exact-type refusal is reached only through the shapes above); and an id
whose ``old`` is empty or does not occur exactly once in its target's bytes (overlapping occurrences count, as in
``tests/ci_mutants.py``: its NOT_APPLIED). A statement of a table that is none of those three assignments is left to the CI runner.

THE LINE AND THE KIND OF AN ID. The line of an id is the 1-based line of the start of ``old`` in the target. Its kind comes from the
``tokenize`` tokens of ``old`` and ``new`` (an f-string is one STRING token on every interpreter; a text that does not tokenize, or
holds an ERRORTOKEN, has no kind): a MESSAGE when both have the same token types and every differing token is a STRING; a
comparison SWAP when the only difference is one comparison operator, ``not in`` and ``is not`` counted as one operator; else other.

DECISIONS (owner delegation, test detail; the controller ledgered D1-D5; these three are the implementer's reading, logged in the
report):
    - 84.1 and 70 count ids per table. A gap table plants on a line of an earlier task's table by design (the audit's "gap" tables),
      so the same line in two tables is no break; only ``dup`` is across tables, because the brief says "in any tables".
    - A table with no GUARD literal has every id as a guard id (the CI runner's reading), so it gets the ``guard`` break and no 84.1
      break until it names its guard ids.
    - ``<expr> is not object()`` is normalised to True when ``<expr>`` is a dotted name; any other expression is not normalised
      (a missed duplicate, never a false one).

KNOWN_BREAKS is the data: every break at the head when this module was written, each with the stream that owns its table. The
owning stream drops the id at its next table commit (stream-common 83) and then removes its line from KNOWN_BREAKS (line 18: the
cross-stream pin is this one list), in the commit after it: the lint reads HEAD, so the commit that drops the id still sees the break
and the commit that removes the line sees it gone. The module never edits a table. Lines of this module are not mutated (line 74), so the rules'
strength is the fixture tests below: each builds a git repository of its own in its sandbox and calls ``lint`` on it, the function
the real-tree tests call.

This module is no killing module of any table, so the CI runner does not protect it."""
import ast
import collections
import hashlib
import io
import os
import re
import subprocess
import tokenize
import unittest

from tests.helpers import CLEARED_ENV, GitIsolatedTestCase, commit_all, git, make_repo

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE_DIR = ".strict-delivery/mutants"
FILE_MODES = ("100644", "100755")
SYMBOLIC = ("<", "<=", ">", ">=", "==", "!=")
BOUNDARY_PAIRS = frozenset(frozenset(pair) for pair in ((">", ">="), ("<", "<="), ("==", "!="), ("in", "not in"), ("is", "is not")))
CMP = "CMP"
NOT_OBJECT = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*[ \t]+is[ \t]+not[ \t]+object[ \t]*\([ \t]*\)")
Row = collections.namedtuple("Row", "stem ident path line kind detail guard key")


class LoadError(Exception):
    """A table that cannot be read as a table of this lint."""


def _git_bytes(root, *args):
    env = {k: v for k, v in os.environ.items() if k not in CLEARED_ENV}
    proc = subprocess.run(["git", "-C", root] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if proc.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), proc.stderr.decode("utf-8", "replace")))
    return proc.stdout


def head_modes(root):
    """{path: git mode text} of every entry of HEAD's tree (``git ls-tree -r -z HEAD``)."""
    modes = {}
    for entry in _git_bytes(root, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            modes[os.fsdecode(path)] = meta.split(b" ")[0].decode("ascii")
    return modes


def head_blob(root, path):
    """The bytes of ``path`` at HEAD (``git show HEAD:<path>``)."""
    return _git_bytes(root, "show", "HEAD:" + path)


def parse_table(data):
    """(M, GUARD or None) of a table's bytes; ``LoadError`` with the reason otherwise."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise LoadError("not valid UTF-8")
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        raise LoadError("cannot be parsed")
    found = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in ("M", "KILL", "GUARD")):
            name = node.targets[0].id
            if name in found:
                raise LoadError("%s is bound twice" % name)
            found[name] = node.value
    values = {}
    for name, node in found.items():
        try:
            values[name] = ast.literal_eval(node)
            keys = [ast.literal_eval(key) for key in node.keys] if isinstance(node, ast.Dict) else []
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            raise LoadError("%s is not a literal" % name)
        if len(set(keys)) != len(keys):
            raise LoadError("%s holds a dict key twice" % name)
    if "M" not in values:
        raise LoadError("M is missing")
    if type(values["M"]) is not dict:
        raise LoadError("M is not a dict")
    guard = values.get("GUARD")
    if "GUARD" in values and (type(guard) is not tuple or any(type(g) is not str for g in guard)):
        raise LoadError("GUARD is not an exact tuple of str")
    return values["M"], guard


def _tokens(text):
    """[(type, string)] of ``text`` with each f-string as one STRING token, or None when it does not tokenize."""
    try:
        raw = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    if any(t.type == tokenize.ERRORTOKEN for t in raw):
        return None
    start_type = getattr(tokenize, "FSTRING_START", None)
    if start_type is None:
        return [(t.type, t.string) for t in raw]
    offsets = [0]
    for line in io.StringIO(text).readlines():
        offsets.append(offsets[-1] + len(line))
    out, depth, begin = [], 0, None
    for t in raw:
        if t.type == start_type:
            if depth == 0:
                begin = t.start
            depth += 1
        elif t.type == tokenize.FSTRING_END:
            depth -= 1
            if depth == 0:
                out.append((tokenize.STRING, text[offsets[begin[0] - 1] + begin[1]:offsets[t.end[0] - 1] + t.end[1]]))
        elif depth == 0:
            out.append((t.type, t.string))
    return out


def _comparisons(tokens):
    """``tokens`` with each comparison operator as one (CMP, text) token; ``not in`` and ``is not`` are one."""
    out, i = [], 0
    while i < len(tokens):
        typ, string = tokens[i]
        after = tokens[i + 1] if i + 1 < len(tokens) else None
        if (typ, string, after) == (tokenize.NAME, "not", (tokenize.NAME, "in")):
            out.append((CMP, "not in"))
            i += 2
            continue
        if (typ, string, after) == (tokenize.NAME, "is", (tokenize.NAME, "not")):
            out.append((CMP, "is not"))
            i += 2
            continue
        if (typ == tokenize.NAME and string in ("in", "is")) or (typ == tokenize.OP and string in SYMBOLIC):
            out.append((CMP, string))
        else:
            out.append((typ, string))
        i += 1
    return out


def classify(old, new):
    """("message", differing old tokens), ("swap", (old operator, new operator)) or ("other", None)."""
    a, b = _tokens(old), _tokens(new)
    if a is None or b is None:
        return "other", None
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if diff and all(a[i][0] == tokenize.STRING and b[i][0] == tokenize.STRING for i in diff):
            return "message", tuple(a[i][1] for i in diff)
    ca, cb = _comparisons(a), _comparisons(b)
    if len(ca) == len(cb):
        diff = [i for i in range(len(ca)) if ca[i] != cb[i]]
        if len(diff) == 1 and ca[diff[0]][0] == CMP and cb[diff[0]][0] == CMP:
            return "swap", (ca[diff[0]][1], cb[diff[0]][1])
    return "other", None


def lint_files(modes, read):
    """(breaks, where) of the tables in ``modes`` (path -> git mode); ``read(path)`` gives the bytes of a path at HEAD.
    ``breaks`` is the sorted list of (table stem, id, rule); ``where`` maps a break to the text that locates it."""
    breaks, where, blobs, rows = set(), {}, {}, []

    def add(stem, ident, rule, text):
        breaks.add((stem, ident, rule))
        where.setdefault((stem, ident, rule), text)

    def blob(path):
        if path not in blobs:
            blobs[path] = read(path)
        return blobs[path]

    prefix = TABLE_DIR + "/"
    for table in sorted(modes):
        rest = table[len(prefix):]
        if not table.startswith(prefix) or "/" in rest or not rest.endswith(".py"):
            continue
        stem = rest[:-3]
        if modes[table] not in FILE_MODES:
            add(stem, "", "load", "%s has mode %s (100644 or 100755 only)" % (table, modes[table]))
            continue
        try:
            m, guard = parse_table(blob(table))
        except LoadError as err:
            add(stem, "", "load", "%s: %s" % (table, err))
            continue
        if guard is None:
            add(stem, "", "guard", "%s has no GUARD literal" % table)
        for ident, row in m.items():
            name = ident if type(ident) is str else ""
            if type(ident) is not str or type(row) is not tuple or len(row) != 3 or any(type(x) is not str for x in row):
                add(stem, name, "load", "%s: id %r: not an exact str id with an exact 3-tuple of str (path, old, new)" % (table, ident))
                continue
            path, old, new = row
            if path not in modes or modes[path] not in FILE_MODES:
                add(stem, name, "load", "%s: id %s: target %s is %s" % (
                    table, ident, path, "absent at HEAD" if path not in modes else "mode " + modes[path]))
                continue
            data = blob(path)
            try:
                old_b, new_b = old.encode("utf-8"), new.encode("utf-8")
                data.decode("utf-8")
            except UnicodeError:
                add(stem, name, "load", "%s: id %s: old, new or the target %s is not valid UTF-8" % (table, ident, path))
                continue
            first = data.find(old_b) if old_b else -1
            if first < 0 or data.find(old_b, first + 1) >= 0:
                add(stem, name, "load", "%s: id %s: old is empty or does not occur exactly once in %s" % (table, ident, path))
                continue
            line = data.count(b"\n", 0, first) + 1
            mutated = (data[:first] + new_b + data[first + len(old_b):]).decode("utf-8")
            kind, detail = classify(old, new)
            digest = hashlib.sha256(NOT_OBJECT.sub("True", mutated).encode("utf-8")).hexdigest()
            rows.append(Row(stem, ident, path, line, kind, detail, guard is None or ident in guard, (path, digest)))
    tables = collections.defaultdict(list)
    for row in rows:
        tables[row.stem].append(row)
    for stem, mine in tables.items():
        lines, messages = collections.defaultdict(list), collections.defaultdict(list)
        for row in mine:
            if row.kind == "message":
                messages[(row.path, row.line, row.detail)].append(row.ident)
            elif not row.guard:
                lines[(row.path, row.line)].append(row.ident)
            if row.kind == "swap" and frozenset(row.detail) not in BOUNDARY_PAIRS:
                add(stem, row.ident, "84.2", "%s:%d %s -> %s" % (row.path, row.line, row.detail[0], row.detail[1]))
        for (path, line), idents in lines.items():
            for ident in sorted(idents)[1:]:
                add(stem, ident, "84.1", "%s:%d" % (path, line))
        for (path, line, _), idents in messages.items():
            for ident in sorted(idents)[1:]:
                add(stem, ident, "70", "%s:%d" % (path, line))
    same = collections.defaultdict(list)
    for row in rows:
        same[row.key].append(row)
    for group in same.values():
        group.sort(key=lambda row: (row.stem, row.ident))
        for row in group[1:]:
            add(row.stem, row.ident, "dup", "%s:%d same effect as %s %s" % (row.path, row.line, group[0].stem, group[0].ident))
    return sorted(breaks), where


def lint(root):
    """(breaks, where) of the tables at HEAD of the repository ``root``; see ``lint_files``."""
    return lint_files(head_modes(root), lambda path: head_blob(root, path))


# Every break at the head the module was written at (block/records-lint on ed1c09d3), each with the stream that owns its table.
KNOWN_BREAKS = (
    ("3b.2-F", "P2C-7", "84.1"),  # hooks: gates/lib/bashpolicy.py:551, a second id on a non-guard condition
    ("3b.3", "GA-22", "84.2"),  # bash: gates/lib/bashpolicy.py:2019, != to <
    ("3b.3", "GM-5", "70"),  # bash: gates/lib/bashpolicy.py:2054, a second id on one message token
    ("3b.3", "N262", "70"),  # bash: gates/lib/bashpolicy.py:1771, a second id on one message token
    ("4d-mutants", "d3-dr-158-1", "84.2"),  # config: gates/tools/doctor.py:258, >= to <
    ("4d-mutants", "d3-dr-519-3", "dup"),  # config: gates/tools/doctor.py:649, the same effect as d3-dr-519-1
    ("4d-mutants", "d3-dr-526-1", "84.1"),  # config: gates/tools/doctor.py:655, a second id on a non-guard condition
    ("4d.3", "d3-dr-84-4", "84.1"),  # config: gates/tools/doctor.py:97, a second id on a non-guard condition
    ("4d.3-fr1", "d3-fr1-71", "84.2"),  # config: gates/tools/init.py:596, == to <=
    ("6R.2", "", "guard"),  # residual: the table has no GUARD literal
    ("6R.2", "RF-K3", "70"),  # residual: scripts/release.py:52, a second id on one message token
    ("L2.1a", "", "guard"),  # residual: the table has no GUARD literal
    ("R3.2", "R32-F3", "84.2"),  # hooks: gates/gate_context.py:98, != to >
)


def table_text(m, guard=()):
    """The text of a table: ``M``, an empty ``KILL`` and, unless ``guard`` is None, ``GUARD`` (a tuple of ids)."""
    text = "M = %r\nKILL = {}\n" % (m,)
    if guard is not None:
        text += "GUARD = %r\n" % (tuple(guard),)
    return text


def table_path(stem):
    return "%s/%s.py" % (TABLE_DIR, stem)


class Sandbox(GitIsolatedTestCase):
    """A fresh git repository per ``build`` call, inside the test's own sandbox (stream-common line 65)."""
    built = 0

    def build(self, files, links=None, gitlinks=(), executable=()):
        """Write ``files`` (relative path -> str or bytes) and ``links`` (relative path -> link text), commit them, add the
        ``gitlinks`` (a submodule entry, mode 160000) in a second commit; return the root. ``executable`` paths get mode 755."""
        Sandbox.built += 1
        root = os.path.join(self.tmp, "repo%d" % Sandbox.built)
        os.mkdir(root)
        make_repo(root)
        for rel, content in files.items():
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(content if type(content) is bytes else content.encode("utf-8"))
            if rel in executable:
                os.chmod(path, 0o755)
        for rel, text in (links or {}).items():
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            os.symlink(text, path)
        commit_all(root, "fixture")
        for rel in gitlinks:
            git(root, "update-index", "--add", "--cacheinfo", "160000,%s,%s" % ("1" * 40, rel))
        if gitlinks:
            git(root, "commit", "-q", "-m", "gitlinks")
        return root


class RulesTest(Sandbox):
    """Rows L1-L16 of the input-domain table: each test builds a repository and calls ``lint`` on it; every expected break list is
    written by hand."""

    def test_rule_84_1_one_id_per_non_guard_line(self):  # L1, L2, L3
        target = 'A = alpha + beta\nB = gamma + delta\nC = fn("msg text") + omega\n'
        files = {"t.py": target}
        tables = {
            # L1: two non-guard ids that are no message, on line 1; declared in the reverse of their sorted order
            "t841-plain": ({"b-two": ("t.py", "alpha", "zeta"), "a-one": ("t.py", "beta", "eta")}, ()),
            # L2: two GUARD ids on one line
            "t841-guard": ({"g1": ("t.py", "gamma", "x1"), "g2": ("t.py", "delta", "x2")}, ("g1", "g2")),
            # the same line with one GUARD id and one non-guard id: one non-guard id, no break
            "t841-mixed": ({"k1": ("t.py", "gamma", "g1"), "k2": ("t.py", "delta", "d1")}, ("k1",)),
            # L3: one non-guard id and one message id on one line
            "t841-message": ({"m1": ("t.py", '"msg text"', '"msg txet"'), "n1": ("t.py", "omega", "zeta")}, ()),
        }
        for stem, (m, guard) in tables.items():
            files[table_path(stem)] = table_text(m, guard)
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("t841-plain", "b-two", "84.1")])
        self.assertEqual(where[("t841-plain", "b-two", "84.1")], "t.py:1")

    def test_rule_70_one_id_per_message(self):  # L4, L5
        target = 'D = fn("same text")\nE = fn("first text", "second text")\n'
        files = {"t.py": target}
        tables = {
            # L4: two message ids on the same string token (declared in the reverse of their sorted order)
            "t70-same": ({"m-b": ("t.py", '"same text"', '"one"'), "m-a": ("t.py", '"same text"', '"two"')}, ()),
            # the rule has no GUARD exemption
            "t70-guard": ({"p": ("t.py", '"same text"', '"three"'), "q": ("t.py", '"same text"', '"four"')}, ("p", "q")),
            # L5: two message ids on one line, different string tokens
            "t70-different": ({"n1": ("t.py", '"first text"', '"f1"'), "n2": ("t.py", '"second text"', '"s1"')}, ()),
        }
        for stem, (m, guard) in tables.items():
            files[table_path(stem)] = table_text(m, guard)
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("t70-guard", "q", "70"), ("t70-same", "m-b", "70")])
        self.assertEqual(where[("t70-same", "m-b", "70")], "t.py:1")

    def test_rule_84_2_boundary_swaps_only(self):  # L6, L7
        operators = ("<", "<=", ">", ">=", "==", "!=", "in", "not in", "is", "is not")
        allowed = {(">", ">="), (">=", ">"), ("<", "<="), ("<=", "<"), ("==", "!="), ("!=", "=="), ("in", "not in"),
                   ("not in", "in"), ("is", "is not"), ("is not", "is")}  # written by hand, both directions
        cells = [(a, b) for a in operators for b in operators if a != b]
        self.assertEqual(len(cells), 90)
        self.assertEqual(len(allowed), 10)
        self.assertEqual(len([cell for cell in cells if cell not in allowed]), 80)
        target = "".join("c%02d = x %s y\n" % (i, a) for i, (a, b) in enumerate(cells))
        m = {"c%02d" % i: ("t.py", "c%02d = x %s y" % (i, a), "c%02d = x %s y" % (i, b)) for i, (a, b) in enumerate(cells)}
        expected = [("t842-all", "c%02d" % i, "84.2") for i, cell in enumerate(cells) if cell not in allowed]
        # L7: a swap with another token change is not a pure swap; neither are two swaps, a text that does not tokenize, or a
        # change that is no comparison
        other = {"s1": ("s.py", "s1 = p > q", "s1 = p >= r"), "s2": ("s.py", "s2 = p > q", "s2 = p < q + 1"),
                 "s3": ("s.py", "s3 = p > q < r", "s3 = p >= q <= r"), "s4": ("s.py", "s4 = p + q", "s4 = p - q"),
                 "s5": ("s.py", "s5 = (p >", "s5 = (p <")}
        files = {"t.py": target, "s.py": "s1 = p > q\ns2 = p > q\ns3 = p > q < r\ns4 = p + q\ns5 = (p > q)\n",
                 table_path("t842-all"): table_text(m), table_path("t842-other"): table_text(other)}
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, expected)
        self.assertEqual(where[("t842-all", "c01", "84.2")], "t.py:2 < -> >")  # cells[1] is ("<", ">")

    def test_rule_dup_same_effect(self):  # L8, L9, L10
        target = "F = alpha + beta\nG = value\nif found is not None:\n    pass\n"
        tables = {
            "d1": ({"dd-1": ("d.py", "alpha", "ALPHA"), "e-1": ("d.py", "found is not None", "True")}, ()),
            # L8: the same mutated file by another old text, in another table
            "d2": ({"dd-2": ("d.py", "F = alpha", "F = ALPHA"), "e-2": ("d.py", "None", "object ( )")}, ()),
            # L10: the same line as dd-1, another effect
            "d3": ({"ok-1": ("d.py", "beta", "BETA")}, ()),
            # a call that is no object() is no True
            "d4": ({"ctl": ("d.py", "None", "list ( )")}, ()),
            # L9: any spacing inside the call
            "d5": ({"e-3": ("d.py", "None", "object()")}, ()),
            "d6": ({"e-4": ("d.py", "None", "object(  )")}, ()),
        }
        files = {"d.py": target}
        for stem, (m, guard) in tables.items():
            files[table_path(stem)] = table_text(m, guard)
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("d2", "dd-2", "dup"), ("d2", "e-2", "dup"), ("d5", "e-3", "dup"), ("d6", "e-4", "dup")])
        self.assertEqual(where[("d2", "dd-2", "dup")], "d.py:1 same effect as d1 dd-1")

    def test_rule_guard_required(self):  # L11, L12
        files = {"t.py": "A = alpha + beta\n"}
        tables = {
            # L11: no GUARD literal; every id of it is a guard id, so two ids on one line are no 84.1 break
            "gd-none": ({"a1": ("t.py", "alpha", "x1"), "a2": ("t.py", "beta", "x2")}, None),
            # L12: GUARD = ()
            "gd-empty": ({"a3": ("t.py", "alpha", "x3")}, ()),
            "gd-some": ({"a4": ("t.py", "alpha", "x4")}, ("a4",)),
        }
        for stem, (m, guard) in tables.items():
            files[table_path(stem)] = table_text(m, guard)
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("gd-none", "", "guard")])

    def test_load_errors(self):  # L13
        # "M a dict subclass literal": a literal cannot build a subclass, so the exact-type refusal of M is reached by M = [] (the
        # list row) and by every non-dict literal; there is no row for a dict subclass.
        files = {
            "t.py": "alpha = 1\nbeta = 2\n", "twice.py": "k = 1\nk = 1\n", "over.py": "aaaa\n", "run.py": "alpha = 1\n",
            "sub.py": "x\n",  # replaced by a submodule entry (mode 160000) in the second commit
        }
        guarded = {
            "ld-zero": {"z": ("t.py", "absent text", "x")},
            "ld-two": {"two": ("twice.py", "k = 1", "k = 2")},
            "ld-overlap": {"ov": ("over.py", "aaa", "bbb")},
            "ld-absent": {"gone": ("nothere.py", "x", "y")},
            "ld-link-target": {"lk": ("link.py", "alpha", "gamma")},
            "ld-gitlink-target": {"gl": ("sub.py", "x", "y")},
            "ld-empty-old": {"em": ("t.py", "", "x")},
            "ld-row2": {"r2": ("t.py", "alpha")},
            "ld-row-bytes": {"rb": ("t.py", b"alpha", "x")},
            "ld-exec": {"ex": ("run.py", "alpha", "gamma")},  # modes 755 are accepted
        }
        for stem, m in guarded.items():
            files[table_path(stem)] = table_text(m)
        raw = {
            "ld-dup-key": 'M = {"d": ("t.py", "alpha", "x"), "d": ("t.py", "beta", "y")}\nGUARD = ()\n',
            "ld-m-list": "M = []\nGUARD = ()\n",
            "ld-m-missing": "GUARD = ()\n",
            "ld-twice": "M = {}\nM = {}\nGUARD = ()\n",
            "ld-guard-list": "M = {}\nGUARD = []\n",
            "ld-syntax": "M = {\n",
            "ld-not-literal": 'M = {"a": NAME}\nGUARD = ()\n',
            "ld-utf8": b"M = {}\nGUARD = ()\n# \xff\n",
        }
        for stem, text in raw.items():
            files[table_path(stem)] = text
        links = {"link.py": "t.py", table_path("ld-table-link"): "ld-zero.py"}
        root = self.build(files, links=links, gitlinks=("sub.py", table_path("ld-table-gitlink")),
                          executable=(table_path("ld-exec"), "run.py"))
        breaks, where = lint(root)
        expected = [("ld-absent", "gone"), ("ld-dup-key", ""), ("ld-empty-old", "em"), ("ld-gitlink-target", "gl"),
                    ("ld-guard-list", ""), ("ld-link-target", "lk"), ("ld-m-list", ""), ("ld-m-missing", ""),
                    ("ld-not-literal", ""), ("ld-overlap", "ov"), ("ld-row-bytes", "rb"), ("ld-row2", "r2"), ("ld-syntax", ""),
                    ("ld-table-gitlink", ""), ("ld-table-link", ""), ("ld-twice", ""), ("ld-two", "two"), ("ld-utf8", ""),
                    ("ld-zero", "z")]
        self.assertEqual(breaks, sorted((stem, ident, "load") for stem, ident in expected))
        self.assertIn("mode 120000", where[("ld-table-link", "", "load")])
        self.assertIn("mode 160000", where[("ld-table-gitlink", "", "load")])

    def test_pc1_rows(self):  # L14, L15 (and an f-string row); both interpreters run it
        big = {"a4300": "1" * 4300, "b4300": "1" * 4300, "a4301": "2" * 4301, "b4301": "2" * 4301}  # K1: 4300 and 4301 digits
        target = "".join("%s = x > %s\n" % (name, digits) for name, digits in big.items())
        target += 'm = "\U0001e030 text" + omega\nf = f"{v} body"\n'  # K2: U+1E030 (Unicode 15.0), in a message token
        m = {}
        for name, digits in big.items():
            old = "%s = x > %s" % (name, digits)
            m[name] = ("k.py", old, old.replace("x > ", "x >= " if name[0] == "a" else "x < ", 1))
        m["u-msg"] = ("k.py", '"\U0001e030 text"', '"\U0001e030 txet"')
        m["u-msg2"] = ("k.py", '"\U0001e030 text"', '"\U0001e030 tuxt"')
        m["u-other"] = ("k.py", "omega", "zeta")
        m["f-msg-1"] = ("k.py", 'f"{v} body"', 'f"{v} bodz"')
        m["f-msg-2"] = ("k.py", 'f"{v} body"', 'f"{v} bodk"')
        breaks, where = lint(self.build({"k.py": target, table_path("pc1"): table_text(m)}))
        # the boundary swaps (a4300, a4301) and the message ids (u-msg, f-msg-1: one message each, u-other next to a message) pass
        self.assertEqual(breaks, [("pc1", "b4300", "84.2"), ("pc1", "b4301", "84.2"), ("pc1", "f-msg-2", "70"), ("pc1", "u-msg2", "70")])


class RealTreeTest(unittest.TestCase):
    """Row L17: the tables at HEAD of this checkout against KNOWN_BREAKS, exactly, in both directions."""

    @classmethod
    def setUpClass(cls):
        cls.breaks, cls.where = lint(REPO)

    def test_tables_have_no_new_break(self):
        new = [b for b in self.breaks if b not in KNOWN_BREAKS]
        self.assertEqual(new, [], "\n".join(
            "table %s id %r rule %s (%s): drop or fix it at your next table commit" % (b[0], b[1], b[2], self.where[b]) for b in new))

    def test_known_breaks_are_still_breaks(self):
        gone = [b for b in KNOWN_BREAKS if b not in self.breaks]
        self.assertEqual(gone, [], "\n".join("remove %r from KNOWN_BREAKS in tests/test_mutant_tables.py" % (b,) for b in gone))

    def test_known_breaks_are_sorted_and_unique(self):
        self.assertEqual(list(KNOWN_BREAKS), sorted(set(KNOWN_BREAKS)))
        for entry in KNOWN_BREAKS:
            self.assertTrue(type(entry) is tuple and len(entry) == 3 and all(type(x) is str for x in entry), entry)


if __name__ == "__main__":
    unittest.main()
