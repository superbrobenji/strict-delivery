"""Task PB-LINT (records stream 34; owner Q-PB-1 (a), 2026-12-15; planted-bug-audit-2026-12-15.md section 5 (a)): the lint of the
planted-bug tables under ``.strict-delivery/mutants/``.

The checks (stream-common lines 70, 84, 100) over every table as it is staged in the git index (in CI the index is HEAD):

    84.1   one id per non-GUARD target line, over all tables (a message id is not counted here; see 70);
    70     one id per message: one message id for each string token of a line, over all tables;
    84.2   a comparison swap only on the boundary: > and >=, < and <=, == and !=, in and not in, is and is not;
    dup    no two ids, in any tables, with the same effect (identical mutated target, ``<expr> is not object()`` read as True);
    guard  a GUARD literal in every table (``GUARD = ()`` counts: it says that no id is a guard id);
    unclassified  no id whose ``old`` or ``new`` holds an f-string with a brace (see VERSION DIFFERENCES): it has no kind.

and, besides them, ``load``: a table or a target that cannot be read as the check needs it (see below).

HOW IT READS. Every table and every target comes from the git index of the repository: modes and object ids from one
``git ls-files -s -z`` of the whole index, filtered here by exact path (a pathspec would match a directory prefix and honour
pathspec magic), the bytes from ``git cat-file blob <id>``; the empty blob is read as b"" without a git call, so an intent-to-add
entry (``git add -N``) reads as an empty file. The real-tree read keeps the caller's GIT_INDEX_FILE, so a pre-commit hook run by
``git commit <path>`` lints what that commit holds. The working tree is never read, so an unstaged edit changes nothing; a change is
linted from ``git add`` on. A path whose mode is not 100644 or 100755 (a link, 120000; a submodule, 160000), that is absent from the
index, that is in conflict (a stage other than 0) or whose blob ``git cat-file`` cannot read is a ``load`` break; so are a table that
is not UTF-8, does not parse with ``ast``, binds M, KILL or GUARD twice, holds a dict key twice, or whose M is not an exact dict of
id to an exact 3-tuple of exact str (path, old, new) or whose GUARD is not an exact tuple of exact str (a subclass cannot be written
in a literal, so the exact-type refusal is reached only through the shapes above); and an id whose ``old`` is empty or does not occur
exactly once in its target's bytes (overlapping occurrences count, as in ``the retired CI mutation runner``: its NOT_APPLIED). A statement of a
table that is none of those three assignments is left to the CI runner.

THE LINE AND THE KIND OF AN ID. The line of an id is the 1-based line of the start of ``old`` in the target. Its kind comes from the
``tokenize`` tokens of ``old`` and ``new`` (an f-string without a brace is one STRING token on every interpreter; a text that holds
an f-string with a brace, does not tokenize, holds an ERRORTOKEN, a form of the list below or ever closes more brackets than it has
opened has no kind): a MESSAGE when both have the same token types and every differing token is a STRING; a comparison SWAP when
the only difference is one comparison operator, ``not in`` and ``is not`` counted as one operator; else other.

VERSION DIFFERENCES of ``tokenize``, each decided so that every interpreter gives one verdict (or, for the second, a stated limit):
    - a fragment that closes more brackets than it opens (``or a == b):``) raises TokenError on 3.9 and tokenizes on 3.12+; the
      reverse (``x == y) (``, a closer before an opener, net depth 0) tokenizes on 3.9 and raises on 3.13. Both have no kind on every
      interpreter: ``_tokens`` returns None when the depth of ``(``, ``[``, ``{`` goes below 0 at any token.
    - an identifier holding a code point assigned after Unicode 13 (U+1E030 is Unicode 15.0) is an ERRORTOKEN on 3.9 and a NAME on
      3.12+; the real tables hold none, and the same code point inside a string token is a STRING on both (row K2).
    - the other differences (F-20261215-4gic): an ``old`` or ``new`` that holds one of these forms (outside a string token)
      has no kind on every interpreter: a CR that ends no CRLF (3.9 ERRORTOKEN, 3.12+ a line end); a last line that is a
      comment (3.9 adds a NEWLINE token after it, 3.12+ does not) or blanks (3.12+ adds an NL token, 3.9 does not); an OP ``$``,
      ``?``, ``!`` or a backtick (3.9 ERRORTOKEN); a leading-zero integer such as ``0777`` (3.12+ one NUMBER, 3.9 two); a NUMBER
      directly followed by a NAME or a NUMBER, as in ``0x``, ``1__0``, ``0b12`` (3.9 splits it, 3.12+ raises).
    - an f-string with a brace (F-20261215-3gra): the two interpreters read what stands in a replacement field differently
      (``f"{x"``, ``f"{x}}"``, ``f"{1_}"``, ``f"{0x}"``, a comment or a newline in a field, a quote reused in a field), so the rule
      is on the text, before ``tokenize`` runs (``classify``): an ``old`` or ``new`` that holds an f-string prefix directly before a
      quote (``FSTRING_QUOTE``: ``f``, ``F``, ``rf``, ``fr`` in any case, not after a letter or an underscore) and a ``{`` or ``}``
      anywhere has no kind on every interpreter, and its id is an ``unclassified`` break. The id still counts as an other id for
      84.1 and dup and is never a message or a swap. The rule fails closed: it also refuses a text that holds no f-string
      (``"f" in {x}``). Without a brace an f-string is one STRING token on 3.9 and, after the merge in ``_tokens``, one STRING of
      the same text on 3.12+ (probed: every prefix spelling and quote kind, escapes, a continuation, a triple-quoted newline, an
      empty body, beside a plain string), so every difference between the two needs a field or a brace.

DECISIONS (owner delegation, test detail; the controller ledgered D1-D5 and the fix-round rulings R1-R4):
    - 84.1 and 70 count ids over all tables, keyed by (path, line) and by (path, line, differing STRING token text) as D3 says; the
      later ids by (table stem, id) break, as ``dup`` does.
    - A table with no GUARD literal has every id as a guard id (the CI runner's reading), so it gets the ``guard`` break and no 84.1
      break until it names its guard ids.
    - ``<expr> is not object()`` is read as True by the parse: a ``Compare`` node with one ``is not`` operator against a bare
      ``object()`` call is replaced by ``True`` in the bytes (the outermost of nested ones; UTF-8 byte offsets); a file that does not
      parse, a chained comparison and a comparison inside an f-string (3.9 gives other columns there than 3.12+, so it is never
      normalised, on every interpreter) are compared as they are (a missed duplicate, never a false one).

KNOWN_BREAKS is the data: every break at the head when this module was written, each with the stream that owns its table. The
owning stream drops the id at its next table commit (stream-common 83) and removes its line from KNOWN_BREAKS (line 18: the
cross-stream pin is this one list) in the same commit: a run before the commit (after ``git add``) and after it are green. The module
never edits a table. Lines of this module are not mutated (line 74), so the rules'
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
import warnings
from unittest import mock

from tests.helpers import CLEARED_ENV, GitIsolatedTestCase, commit_all, git, make_repo

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE_DIR = ".strict-delivery/mutants"
FILE_MODES = ("100644", "100755")
SYMBOLIC = ("<", "<=", ">", ">=", "==", "!=")
BOUNDARY_PAIRS = frozenset(frozenset(pair) for pair in ((">", ">="), ("<", "<="), ("==", "!="), ("in", "not in"), ("is", "is not")))
CMP = "CMP"
OBJECT_CALL = re.compile(r"is\s+not\s+object\s*\(\s*\)")  # the gate of ``normalise``: the parse runs only on a file that matches it
LINE_END = re.compile(rb"\r\n|\r|\n")  # the line ends the parser counts
BARE_CR = re.compile(r"\r(?!\n)")  # a CR that ends no CRLF: 3.9 makes it an ERRORTOKEN, 3.12+ a line end
BLANK_LAST = re.compile(r"(?:\A|\n)[ \t\f]+\Z")  # a last line of blanks: 3.12+ adds an NL token with no text, 3.9 none
LEADING_ZERO = re.compile(r"0[0-9_]*[1-9][0-9_]*")  # a decimal integer with a leading zero (``0777``): 3.12+ one NUMBER, 3.9 two
FSTRING_START = getattr(tokenize, "FSTRING_START", None)  # None before 3.12, where an f-string is one STRING token
FSTRING_END = getattr(tokenize, "FSTRING_END", None)
# an f-string prefix (f, F, rf, fr in any case) directly before a quote, not after a letter or an underscore (a name ending in f); a
# digit before it passes (``1f"{x}"`` is a number and an f-string), so that no f-string with a brace escapes ``classify``'s refusal
FSTRING_QUOTE = re.compile(r"""(?<![^\W\d])(?:[fF][rR]?|[rR][fF])['"]""")
EMPTY_BLOB = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"  # the sha1 object id of an empty file (git hash-object of an empty file)
Row = collections.namedtuple("Row", "stem ident path line kind detail guard key")


class LoadError(Exception):
    """A table that cannot be read as a table of this lint."""


class GitFailed(RuntimeError):
    """A git call that exited with a status other than 0."""


def _git_bytes(root, *args):
    # every name of CLEARED_ENV is removed but GIT_INDEX_FILE: a pre-commit hook of ``git commit <path>`` names its own index there
    env = {k: v for k, v in os.environ.items() if k not in CLEARED_ENV or k == "GIT_INDEX_FILE"}
    proc = subprocess.run(["git", "-C", root] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if proc.returncode != 0:
        raise GitFailed("git %s failed: %s" % (" ".join(args), proc.stderr.decode("utf-8", "replace")))
    return proc.stdout


def index_entries(root):
    """{path: (mode text, object id)} of every entry of the index (``git ls-files -s -z``, the whole index, one call). An entry
    with a stage other than 0 (a conflict) has the mode ``unmerged``."""
    entries = {}
    for entry in _git_bytes(root, "ls-files", "-s", "-z").split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            mode, oid, stage = meta.decode("ascii").split(" ")
            entries[os.fsdecode(path)] = (mode, oid) if stage == "0" else ("unmerged", oid)
    return entries


def index_blob(root, oid):
    """The bytes of the blob ``oid`` (``git cat-file blob``); the empty blob is b"" without a git call; ``LoadError`` when git
    cannot read the object."""
    if oid == EMPTY_BLOB:
        return b""
    try:
        return _git_bytes(root, "cat-file", "blob", oid)
    except GitFailed as err:
        raise LoadError("cannot be read: %s" % str(err).strip())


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


def _unstable(raw):
    """Whether ``raw`` (the tokens of ``tokenize``) holds, outside an f-string, a form that 3.9 and 3.12+ read differently: an NL
    token with no text (a last line that is a comment: 3.9 adds a NEWLINE token after it; a last line of blanks: 3.9 has no such
    token), an OP ``$``, ``?``, ``!`` or a backtick (3.9: an ERRORTOKEN), a leading-zero integer (``0777``), or a NUMBER directly
    followed by a NAME or a NUMBER (``0x``, ``1__0``, ``0b12``: 3.9 splits them, 3.12+ raises)."""
    depth, prev = 0, None
    for t in raw:
        if t.type == FSTRING_START:
            depth += 1
        elif t.type == FSTRING_END:
            depth -= 1
        elif depth == 0:
            if (t.type == tokenize.NL and t.string == "") or (t.type == tokenize.OP and t.string in ("$", "?", "!", "`")):
                return True
            if t.type == tokenize.NUMBER and LEADING_ZERO.fullmatch(t.string):
                return True
            if prev is not None and prev.type == tokenize.NUMBER and prev.end == t.start and t.type in (tokenize.NAME, tokenize.NUMBER):
                return True
            prev = t
    return False


def _tokens(text):
    """[(type, string)] of ``text`` with each f-string as one STRING token (an f-string with a brace never gets here: ``classify``
    refuses it first), or None (no kind) when it does not tokenize, holds an ERRORTOKEN, a bare CR, a last line of blanks or a form
    of ``_unstable``, or when its tokens ever close more brackets than they have opened (3.9 raises on a text that closes more than
    it opens, 3.12+ tokenizes it; 3.9 tokenizes ``) (`` and 3.13 raises): one verdict on every interpreter."""
    if BARE_CR.search(text) or BLANK_LAST.search(text):
        return None
    try:
        raw = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    if any(t.type == tokenize.ERRORTOKEN for t in raw) or _unstable(raw):
        return None
    if FSTRING_START is None:
        out = [(t.type, t.string) for t in raw]
    else:
        offsets = [0]
        for line in io.StringIO(text).readlines():
            offsets.append(offsets[-1] + len(line))
        out, depth, begin = [], 0, None
        for t in raw:
            if t.type == FSTRING_START:
                if depth == 0:
                    begin = t.start
                depth += 1
            elif t.type == FSTRING_END:
                depth -= 1
                if depth == 0:
                    out.append((tokenize.STRING, text[offsets[begin[0] - 1] + begin[1]:offsets[t.end[0] - 1] + t.end[1]]))
            elif depth == 0:
                out.append((t.type, t.string))
    open_brackets = 0
    for typ, string in out:
        if typ == tokenize.OP and string in ("(", "[", "{"):
            open_brackets += 1
        elif typ == tokenize.OP and string in (")", "]", "}"):
            open_brackets -= 1
            if open_brackets < 0:
                return None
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
    """("message", differing old tokens), ("swap", (old operator, new operator)), ("other", None) or ("unclassified", None): the last
    when ``old`` or ``new`` holds an f-string prefix before a quote (``FSTRING_QUOTE``) and a ``{`` or ``}``, checked on the text
    before ``tokenize`` runs, so that every interpreter gives the one verdict."""
    if any(FSTRING_QUOTE.search(text) and ("{" in text or "}" in text) for text in (old, new)):
        return "unclassified", None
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


def _is_not_object_call(node):
    """Whether ``node`` is ``<expr> is not object()``: one operator, ``is not``, against a bare ``object()`` call."""
    if not (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.IsNot)):
        return False
    call = node.comparators[0]
    return isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "object" and not call.args and not call.keywords


def normalise(data):
    """``data`` (the bytes of a mutated file) with each ``<expr> is not object()`` replaced by ``True``, found by the parse (a
    ``Compare`` node's span in UTF-8 byte offsets; the outermost of nested ones; none inside an f-string); ``data`` itself when it
    does not hold the text of such a comparison, is not UTF-8 or does not parse."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    if not OBJECT_CALL.search(text):
        return data
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return data
    starts = [0] + [m.end() for m in LINE_END.finditer(data)]
    found, stack = [], [tree]
    while stack:  # every node but the subtrees of f-strings: 3.9 gives other columns there than 3.12+
        node = stack.pop()
        if isinstance(node, ast.JoinedStr):
            continue
        if _is_not_object_call(node):
            found.append(node)
        stack.extend(ast.iter_child_nodes(node))
    spans = [(starts[n.lineno - 1] + n.col_offset, starts[n.end_lineno - 1] + n.end_col_offset) for n in found]
    kept, end = [], 0
    for begin, stop in sorted(spans, key=lambda span: (span[0], -span[1])):
        if begin >= end:
            kept.append((begin, stop))
            end = stop
    for begin, stop in reversed(kept):
        data = data[:begin] + b"True" + data[stop:]
    return data


def lint_files(modes, read):
    """(breaks, where) of the tables in ``modes`` (path -> git mode); ``read(path)`` gives the bytes of a path in the index, or
    raises ``LoadError``. ``breaks`` is the sorted list of (table stem, id, rule); ``where`` maps a break to the text that locates it."""
    breaks, where, blobs, rows = set(), {}, {}, []

    def add(stem, ident, rule, text):
        breaks.add((stem, ident, rule))
        where.setdefault((stem, ident, rule), text)

    def blob(path):
        if path not in blobs:
            try:
                blobs[path] = read(path)
            except LoadError as err:
                blobs[path] = err
        if isinstance(blobs[path], LoadError):
            raise blobs[path]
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
                    table, ident, path, "absent from the index" if path not in modes else "mode " + modes[path]))
                continue
            try:
                data = blob(path)
            except LoadError as err:
                add(stem, name, "load", "%s: id %s: target %s %s" % (table, ident, path, err))
                continue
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
            mutated = data[:first] + new_b + data[first + len(old_b):]
            kind, detail = classify(old, new)
            digest = hashlib.sha256(normalise(mutated)).hexdigest()
            rows.append(Row(stem, ident, path, line, kind, detail, guard is None or ident in guard, (path, digest)))
    lines, messages = collections.defaultdict(list), collections.defaultdict(list)
    for row in rows:
        if row.kind == "message":
            messages[(row.path, row.line, row.detail)].append((row.stem, row.ident))
        elif not row.guard:
            lines[(row.path, row.line)].append((row.stem, row.ident))
        if row.kind == "swap" and frozenset(row.detail) not in BOUNDARY_PAIRS:
            add(row.stem, row.ident, "84.2", "%s:%d %s -> %s" % (row.path, row.line, row.detail[0], row.detail[1]))
        if row.kind == "unclassified":
            add(row.stem, row.ident, "unclassified", "%s:%d holds an f-string with a brace: unclassified on every interpreter "
                "(3.9 and 3.12+ tokenize f-string fields differently)" % (row.path, row.line))
    for (path, line), ids in lines.items():
        for stem, ident in sorted(ids)[1:]:
            add(stem, ident, "84.1", "%s:%d" % (path, line))
    for (path, line, _), ids in messages.items():
        for stem, ident in sorted(ids)[1:]:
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
    """(breaks, where) of the tables in the index of the repository ``root`` (the caller's GIT_INDEX_FILE when set); see
    ``lint_files``."""
    entries = index_entries(root)
    return lint_files({path: entry[0] for path, entry in entries.items()}, lambda path: index_blob(root, entries[path][1]))


# Every break at the head the module was written at (block/records-lint on ed1c09d3), each with the stream that owns its table.
KNOWN_BREAKS = (
    ("6R.2", "", "guard"),  # residual: the table has no GUARD literal
    ("L2.1a", "", "guard"),  # residual: the table has no GUARD literal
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

    @staticmethod
    def put(root, rel, content):
        """Write ``content`` (str) to ``rel`` of the working tree of ``root``, as it is, with no ``git`` call."""
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(content.encode("utf-8"))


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
        # F3a, F3c: the key is (path, line) over all tables; the later by (table stem, id) breaks
        with self.subTest("cross-table"):
            files = {"x.py": "A = alpha\nB = beta\n",
                     table_path("xa"): table_text({"z-id": ("x.py", "alpha", "ONE")}),
                     table_path("xb"): table_text({"a-id": ("x.py", "alpha", "TWO")})}
            breaks, where = lint(self.build(files))
            self.assertEqual(breaks, [("xb", "a-id", "84.1")])  # xa sorts before xb, though z-id sorts after a-id
            self.assertEqual(where[("xb", "a-id", "84.1")], "x.py:1")
        with self.subTest("cross-table guard and non-guard"):
            files = {"x.py": "A = alpha\nB = beta\n",
                     table_path("xa"): table_text({"g-id": ("x.py", "alpha", "ONE")}, ("g-id",)),
                     table_path("xb"): table_text({"n-id": ("x.py", "alpha", "TWO")})}
            self.assertEqual(lint(self.build(files))[0], [])

    def test_rule_70_one_id_per_message(self):  # L4, L5
        target = 'D = fn("same text")\nE = fn("first text", "second text")\nH = fn("guard text")\n'
        files = {"t.py": target}
        tables = {
            # L4: two message ids on the same string token (declared in the reverse of their sorted order)
            "t70-same": ({"m-b": ("t.py", '"same text"', '"one"'), "m-a": ("t.py", '"same text"', '"two"')}, ()),
            # the rule has no GUARD exemption (its own line: the key is over all tables)
            "t70-guard": ({"p": ("t.py", '"guard text"', '"three"'), "q": ("t.py", '"guard text"', '"four"')}, ("p", "q")),
            # L5: two message ids on one line, different string tokens
            "t70-different": ({"n1": ("t.py", '"first text"', '"f1"'), "n2": ("t.py", '"second text"', '"s1"')}, ()),
        }
        for stem, (m, guard) in tables.items():
            files[table_path(stem)] = table_text(m, guard)
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("t70-guard", "q", "70"), ("t70-same", "m-b", "70")])
        self.assertEqual(where[("t70-same", "m-b", "70")], "t.py:1")
        # F3b: the key is (path, line, token text) over all tables; the later by (table stem, id) breaks
        with self.subTest("cross-table"):
            files = {"x.py": 'A = fn("one text")\n',
                     table_path("xa"): table_text({"z-id": ("x.py", '"one text"', '"ONE"')}),
                     table_path("xb"): table_text({"a-id": ("x.py", '"one text"', '"TWO"')})}
            breaks, where = lint(self.build(files))
            self.assertEqual(breaks, [("xb", "a-id", "70")])
            self.assertEqual(where[("xb", "a-id", "70")], "x.py:1")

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
        for stem, (m, _) in tables.items():
            files[table_path(stem)] = table_text(m, tuple(m))  # every id is a guard id: the ids share lines, 84.1 is not under test
        breaks, where = lint(self.build(files))
        self.assertEqual(breaks, [("d2", "dd-2", "dup"), ("d2", "e-2", "dup"), ("d5", "e-3", "dup"), ("d6", "e-4", "dup")])
        self.assertEqual(where[("d2", "dd-2", "dup")], "d.py:1 same effect as d1 dd-1")
        # F4a-F4e: each case is one target holding SENTINEL once, an id "a" that sets it to ``a_new`` (a condition set to True) and an
        # id "b" that sets it to ``b_new`` (the same condition made ``<expr> is not object()``); "b" is a dup of "a" when the parse
        # reads the comparison as True
        plain = "if SENTINEL:\n    pass\n"
        # X1-X7: the file also holds a plain ``y is not object()``, so the gate regex passes and the walk runs; each row is wrong in
        # one condition of ``_is_not_object_call`` only, so a mutant that drops that condition alone makes the row a dup
        beside = "z = y is not object()\nif SENTINEL:\n    pass\n"
        # Y1-Y4: a comparison inside an f-string is never normalised, on every interpreter (3.9 reports other columns there); the
        # controls Y5 (a plain comparison beside an f-string) and Y6 (an f-string inside the compared expression) are normalised
        cases = [  # (name, target, a_new, b_new, is a dup)
            ("name", plain, "True", "x is not object()", True),
            ("dotted name", plain, "True", "a.b is not object()", True),
            ("call", plain, "True", "f(x) is not object()", True),
            ("subscript", plain, "True", "a[0] is not object()", True),
            ("parenthesised expression", plain, "True", "(a or b) is not object()", True),
            ("call tail", plain, "True", "a.b(c).w is not object()", True),
            ("chained comparison", plain, "a < True", "a < b is not object()", False),
            ("file that does not parse", "SENTINEL\n)\n", "True", "x is not object()", False),
            ("object(1)", plain, "True", "x is not object(1)", False),
            ("object(x=1)", plain, "True", "x is not object(x=1)", False),
            ("string literal", "s = SENTINEL\n", '"True"', '"x is not object()"', False),
            ("CRLF line ends", b"p = 1\r\nq = 2\r\nif SENTINEL:\r\n    pass\r\n", "True", "x is not object()", True),
            ("CR line ends", b"p = 1\rq = 2\rif SENTINEL:\r    pass\r", "True", "x is not object()", True),
            ("UTF-8 bytes before it", "s = 'é'; t = SENTINEL\n", "True", "x is not object()", True),
            ("nested, outermost kept", plain, "True", "(a is not object()) is not object()", True),
            # X1: a chained comparison whose first operator is ``is not`` (``a < b is not object()`` above is refused by its first
            # operator too, so it cannot show the length test alone)
            ("X1 more than one operator", beside, "True", "x is not object() < b", False),
            ("X2 is, not is not", beside, "True", "x is object()", False),
            ("X3 no call", beside, "True", "x is not object", False),
            ("X4 not a bare name", beside, "True", "x is not o.object()", False),
            ("X5 another name", beside, "True", "x is not obj()", False),
            ("X6 object(1) beside the plain one", beside, "True", "x is not object(1)", False),
            ("X7 object(k=1) beside the plain one", beside, "True", "x is not object(k=1)", False),
            ("Y1 f-string, triple-quoted field after text", 'a = f"""text\n{SENTINEL}"""\nb = 1\n', "True", "x is not object()", False),
            ("Y2 f-string, indented multi-line", 'if 1:\n    a = f"""text\n{SENTINEL}"""\n    b = 1\n', "True", "x is not object()", False),
            ("Y3 f-string, single-quoted continuation", 'a = f"text\\\n{SENTINEL}"\nb = 1\n', "True", "x is not object()", False),
            ("Y4 two comparisons in one f-string", 'a = f"{SENTINEL} {y is not object()}"\n', "True", "x is not object()", False),
            ("Y5 a plain comparison beside an f-string", 'a = f"{y is not object()}"\nif SENTINEL:\n    pass\n', "True", "x is not object()", True),
            ("Y6 an f-string in the compared expression", plain, "True", 'f"""t\n{v}""" is not object()', True),
        ]
        files = {}
        for i, (name, content, a_new, b_new, is_dup) in enumerate(cases):
            files["c%d.py" % i] = content
            files[table_path("c%d" % i)] = table_text({"a": ("c%d.py" % i, "SENTINEL", a_new), "b": ("c%d.py" % i, "SENTINEL", b_new)},
                                                      ("a", "b"))
        breaks, where = lint(self.build(files))
        holds_fstring = ("Y6 an f-string in the compared expression",)  # the one ``b_new`` that holds an f-string with a brace
        for i, (name, content, a_new, b_new, is_dup) in enumerate(cases):
            with self.subTest(name):
                expected = [("c%d" % i, "b", "dup")] if is_dup else []
                if name in holds_fstring:  # its fragment is unclassified (F-20261215-3gra) besides being a dup
                    expected.append(("c%d" % i, "b", "unclassified"))
                self.assertEqual([b for b in breaks if b[0] == "c%d" % i], expected)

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
        with self.subTest("conflict"):  # F2c: a table and a target at stage 1/2/3 after a merge that conflicts
            table = table_path("cf-table")
            root = self.build({"t.py": "alpha = 1\n", table: table_text({"c1": ("t.py", "alpha", "beta")}),
                               table_path("cf-ref"): table_text({"z": ("t.py", "alpha", "gamma")}),
                               table_path("cf-ok"): table_text({"k": ("ok.py", "alpha", "gamma")}), "ok.py": "alpha = 1\n"})
            git(root, "checkout", "-q", "-b", "side")
            self.put(root, "t.py", "alpha = 2\n")
            self.put(root, table, table_text({"c1": ("t.py", "alpha", "zeta")}))
            commit_all(root, "side")
            git(root, "checkout", "-q", "main")
            self.put(root, "t.py", "alpha = 3\n")
            self.put(root, table, table_text({"c1": ("t.py", "alpha", "eta")}))
            commit_all(root, "main")
            git(root, "merge", "side", check=False)
            self.assertEqual(sorted(set(line.split("\t")[1] for line in git(root, "ls-files", "-u").splitlines())), sorted([table, "t.py"]))
            breaks, where = lint(root)
            self.assertEqual(breaks, [("cf-ref", "z", "load"), ("cf-table", "", "load")])
            self.assertIn("unmerged", where[("cf-table", "", "load")])
            self.assertIn("unmerged", where[("cf-ref", "z", "load")])
        with self.subTest("intent-to-add"):  # F2d, F2e: ``git add -N`` stores the empty blob; the working tree holds a valid file
            root = self.build({"t.py": "alpha = 1\n", table_path("ita-ref"): table_text({"r": ("ita-target.py", "alpha", "beta")})})
            self.put(root, "ita-target.py", "alpha = 1\n")
            self.put(root, table_path("ita-table"), table_text({"i": ("t.py", "alpha", "beta")}))
            git(root, "add", "-N", "ita-target.py", table_path("ita-table"))
            breaks, where = lint(root)
            self.assertEqual(breaks, [("ita-ref", "r", "load"), ("ita-table", "", "load")])
            self.assertIn("M is missing", where[("ita-table", "", "load")])
            self.assertIn("does not occur exactly once in ita-target.py", where[("ita-ref", "r", "load")])
        with self.subTest("unreadable blob"):  # an index entry whose object git cannot read
            ghost = "1" * 40
            root = self.build({"t.py": "alpha = 1\n", table_path("ub-ref"): table_text({"r": ("ghost.py", "alpha", "beta")})})
            git(root, "update-index", "--add", "--cacheinfo", "100644,%s,ghost.py" % ghost)
            git(root, "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (ghost, table_path("ub-table")))
            breaks, where = lint(root)
            self.assertEqual(breaks, [("ub-ref", "r", "load"), ("ub-table", "", "load")])
            self.assertIn("cannot be read", where[("ub-table", "", "load")])
            self.assertIn("cannot be read", where[("ub-ref", "r", "load")])

    def test_reads_the_index(self):  # F2a, F2b, F2f
        table = table_path("ix")
        two = {"i1": ("t.py", "alpha", "ZETA"), "i2": ("t.py", "beta", "ETA")}  # two non-guard ids on one line: 84.1 on i2
        one = {"i1": ("t.py", "alpha", "ZETA")}
        files = {"t.py": "A = alpha + beta\n", table: table_text(two)}
        with self.subTest("staged"):  # F2a: the id is dropped and the table staged, not committed
            root = self.build(files)
            self.assertEqual(lint(root)[0], [("ix", "i2", "84.1")])
            self.put(root, table, table_text(one))
            git(root, "add", table)
            self.assertIn("i2", git(root, "show", "HEAD:" + table))  # the commit still holds the id
            self.assertEqual(lint(root)[0], [])
        with self.subTest("unstaged"):  # F2b: an edit of a table or of its target in the working tree is not seen
            root = self.build(files)
            self.put(root, table, table_text(one))
            self.put(root, "t.py", "A = gamma\n")
            self.assertEqual(lint(root)[0], [("ix", "i2", "84.1")])
        with self.subTest("index file"):  # F2f: the real-tree read honours the caller's GIT_INDEX_FILE
            root = self.build(files)
            other = os.path.join(self.tmp, "other-index")
            env = {"GIT_INDEX_FILE": other}
            git(root, "read-tree", "HEAD", env=env)
            self.put(root, table, table_text(one))
            git(root, "add", table, env=env)
            with mock.patch.dict(os.environ, env):
                self.assertEqual(lint(root)[0], [])
            self.assertEqual(lint(root)[0], [("ix", "i2", "84.1")])  # the repository's own index still holds both ids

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
        # the boundary swaps (a4300, a4301) and the message id u-msg (one message, u-other next to a message) pass; the two ids on one
        # f-string with a brace are unclassified (F-20261215-3gra), and as other ids on one line the second is an 84.1 break
        self.assertEqual(breaks, [("pc1", "b4300", "84.2"), ("pc1", "b4301", "84.2"), ("pc1", "f-msg-1", "unclassified"),
                                  ("pc1", "f-msg-2", "84.1"), ("pc1", "f-msg-2", "unclassified"), ("pc1", "u-msg2", "70")])
        self.assertEqual(where[("pc1", "f-msg-1", "unclassified")], "k.py:6 holds an f-string with a brace: unclassified on every "
                         "interpreter (3.9 and 3.12+ tokenize f-string fields differently)")
        self.assertEqual(where[("pc1", "f-msg-2", "84.1")], "k.py:6")
        # F1a-F1f (the version difference of ``tokenize``): a fragment that ever closes more brackets than it opens has no kind on
        # every interpreter. The swaps are off the boundary (== to <), so a fragment read as a swap would be an 84.2 break; the two ids
        # on one message token would be a 70 break if the fragment were a message, and are an 84.1 break as plain ids.
        with self.subTest("unmatched closer"):
            target = ("if p or a1 == b1) or c1 == d1):\nx2 = a2 == b2]\nx3 = a3 == b3}\nprint(\"msgone\")\ny5 = (a5 == b5)\n"
                      "z6 = f(x6)) == y6\nw7 = x7 == y7) (\n")
            m = {
                "u1": ("c.py", "a1 == b1)", "a1 < b1)"),  # F1a: a swap fragment with an unmatched )
                "u2": ("c.py", "c1 == d1)", "c1 < d1)"),  # F1a: on the same line, so it counts under 84.1
                "u3": ("c.py", "x2 = a2 == b2]", "x2 = a2 < b2]"),  # F1b: an unmatched ]
                "u4": ("c.py", "x3 = a3 == b3}", "x3 = a3 < b3}"),  # F1b: an unmatched }
                "m1": ("c.py", '"msgone")', '"aaa")'),  # F1c: a message fragment with an unmatched )
                "m2": ("c.py", '"msgone")', '"bbb")'),
                "s-bal": ("c.py", "(a5 == b5)", "(a5 < b5)"),  # F1d: balanced, a swap
                "u5": ("c.py", "f(x6)) == y6", "f(x6)) < y6"),  # F1e: opens and closes, then closes once more
                "u6": ("c.py", "x7 == y7) (", "x7 < y7) ("),  # F1f: a closer, then an opener, net depth 0
            }
            breaks, where = lint(self.build({"c.py": target, table_path("pc1-closer"): table_text(m)}))
            self.assertEqual(breaks, [("pc1-closer", "m2", "84.1"), ("pc1-closer", "s-bal", "84.2"), ("pc1-closer", "u2", "84.1")])
        # Z1-Z4 (F-20261215-4gic): the other differences of ``tokenize`` between 3.9 and 3.12+. Each id is an off-boundary swap
        # (== to <) of a line that ends in one of the forms below; a fragment holding one has no kind on every interpreter, so none
        # is an 84.2 break (the first four of ``refused``, which hold an f-string with a brace, are ``unclassified`` breaks, and so
        # are the first three of ``ok``). The other forms of ``ok`` tokenize alike on both and stay swaps.
        with self.subTest("tokenize version differences"):
            refused = [
                'f"{x"', 'f"{a)}"', 'f"{(a}"', 'f"{x}}"',  # Z1: an f-string field with an unterminated brace, or a closer
                "$", "?", "!",  # Z2: characters 3.9 refuses and 3.12+ reads as operators
                "0777", "1__0", "0x", "0b12",  # Z3: number forms the two read differently
                "\n# c", "\n  ", "\r", "\rx",  # Z4: a last line that is a comment or blanks, a bare CR
            ]
            ok = ['f"{x:{y}}"', 'f"{{"', 'f"{x!r}"', "0xFF", "1_000", "00", "09.5", "1e5", "# c"]  # "# c": a comment after code
            target, m_bad, m_ok = "", {}, {}
            for tails, table, prefix in ((refused, m_bad, "z"), (ok, m_ok, "k")):
                for j, tail in enumerate(tails):
                    old = "%s%02d == w%02d %s" % (prefix, j, j, tail)
                    target += old + "\n"
                    table["%s%02d" % (prefix, j)] = ("v.py", old, old.replace("==", "<", 1))
            m_bad["z-only"] = ("v.py", "# c-only", "# d-only")  # Z4: a comment-only fragment
            target += "# c-only\n"
            breaks, where = lint(self.build({"v.py": target, table_path("pc1-bad"): table_text(m_bad),
                                             table_path("pc1-ok"): table_text(m_ok)}))
            self.assertEqual(breaks, [("pc1-bad", "z%02d" % j, "unclassified") for j in range(4)]
                             + [("pc1-ok", "k%02d" % j, "unclassified") for j in range(3)]
                             + [("pc1-ok", "k%02d" % j, "84.2") for j in range(3, len(ok))])
        # W1-W10 (F-20261215-3gra): an f-string with a brace has no kind on every interpreter, whatever stands in its fields: the rule
        # is on the text (``FSTRING_QUOTE`` and a brace), so the two interpreters cannot differ. Each id is an off-boundary swap
        # (== to <) of a line that ends in the tail: an ``unclassified`` break is the verdict of a refused tail, an 84.2 break shows
        # that a control is read as a swap, and no break that a tail is read and is no kind.
        with self.subTest("f-string rule"):
            prefixes = ("f", "F", "rf", "rF", "Rf", "RF", "fr", "fR", "Fr", "FR")
            quotes = ("'", '"', "'''", '"""')
            pairs = [(p, q) for p in prefixes for q in quotes]
            self.assertEqual(len(pairs), 40)
            refused = {  # id -> tail
                "w1": 'f"{1_}"', "w2": 'f"{0x}"', "w3": 'f"{x # c\n}"', "w4": 'f"{x\n}"', "w5": 'f"{v} body"',
                # W10: a digit before the prefix is a number and an f-string, not a name (``1f"{1_}"``: 3.9 one STRING token, 3.13 raises)
                "w10-1": '1f"{x}"', "w10-2": '1f"{1_}"', "w10-3": '0f"{x"', "w10-4": '1e5f"{x}"', "w10-5": '1.f"{x}"',
                "w10-6": '9F"{x}"', "w10-7": '1rf"{x}"', "w10-8": 'a1f"{x}"',  # the last is a name and a string: a false refusal
                "w8-3": '"f" in {x}',  # W8: a false refusal the rule accepts (fail closed)
            }
            for j, (p, q) in enumerate(pairs):  # W6: every prefix spelling by every quote kind around a field
                refused["w6-%02d" % j] = "%s%s{x}%s" % (p, q, q)
            # W8: no prefix: a name ending in f, ``"f"`` with no brace (3b.3 NA-6), a hex number then a string, ``1_f`` then a string,
            # a name that starts with an underscore
            controls = {"c1": 'xf"{x}"', "c2": '"f" in w', "c3": '0xf"{x}"', "c4": '1_f"{x}"', "c5": '_f"{x}"'}
            target, m_bad, m_ctl, m_msg = "", {}, {}, {}
            for ident, tail in sorted(refused.items()):
                old = "%s == w %s" % (ident.replace("-", "_"), tail)
                target += old + "\n"
                m_bad[ident] = ("f.py", old, old.replace("==", "<", 1))
            for ident, tail in sorted(controls.items()):
                old = "%s == w %s" % (ident, tail)
                target += old + "\n"
                m_ctl[ident] = ("f.py", old, old.replace("==", "<", 1))
            for j, (p, q) in enumerate(pairs):  # W7: no brace: a message, two ids on one token
                old = "%s%sab%02d%s" % (p, q, j, q)
                target += "m%02d = %s\n" % (j, old)
                m_msg["w7-%02d-a" % j] = ("f.py", old, old.replace("ab", "ac", 1))
                m_msg["w7-%02d-b" % j] = ("f.py", old, old.replace("ab", "ad", 1))
            files = {"f.py": target, table_path("pc1-fbad"): table_text(m_bad), table_path("pc1-fctl"): table_text(m_ctl),
                     table_path("pc1-fmsg"): table_text(m_msg)}
            breaks, where = lint(self.build(files))
            for ident in refused:
                with self.subTest(ident):
                    self.assertIn(("pc1-fbad", ident, "unclassified"), breaks)
            self.assertEqual([b for b in breaks if b[0] == "pc1-fbad"], sorted(("pc1-fbad", ident, "unclassified") for ident in refused))
            # c1, c2, c3 and c5 tokenize alike on both interpreters and are swaps (84.2); c4 has no kind on both (``1_f`` is a NUMBER
            # then a NAME on 3.9, an error on 3.13): no break
            self.assertEqual([b for b in breaks if b[0] == "pc1-fctl"], [("pc1-fctl", c, "84.2") for c in ("c1", "c2", "c3", "c5")])
            # W7: brace-free f-strings are messages (the second id on a token is a 70 break, not an unclassified one)
            self.assertEqual([b for b in breaks if b[0] == "pc1-fmsg"], [("pc1-fmsg", "w7-%02d-b" % j, "70") for j in range(40)])
            self.assertEqual(where[("pc1-fbad", "w1", "unclassified")], "f.py:1 holds an f-string with a brace: unclassified on every "
                             "interpreter (3.9 and 3.12+ tokenize f-string fields differently)")


class NewTableTest(Sandbox):
    """Task R3 (R3-1): the lint still refuses a table added after the CI planted-bug tooling was retired."""

    def test_an_added_table_with_a_break_is_a_new_break(self):  # R3-1: the new-table check, mirror of RealTreeTest
        files = {"t.py": "A = alpha + beta\n"}
        # two non-guard ids on one line of the target: the 84.1 break, in a table no entry of KNOWN_BREAKS names
        files[table_path("r3-added")] = table_text({"a-one": ("t.py", "alpha", "zeta"), "b-two": ("t.py", "beta", "eta")})
        root = self.build(files)
        breaks, _where = lint(root)
        self.assertEqual([b for b in breaks if b not in KNOWN_BREAKS], [("r3-added", "b-two", "84.1")])


class NoCiMutationToolingTest(unittest.TestCase):
    """Task R3 (R3-2): no tracked file outside the allowlist names a retired CI planted-bug module, workflow or proof directory."""
    NAMES = ("ci" + "_mutants", "ci" + "_proofs", "mutant" + "-proofs", "mutants" + r"\.yml")
    ALLOWLIST = (":!docs", ":!.strict-delivery/state", ":!tests/test_playbook.py", ":!tests/test_mutant_tables.py")

    def test_no_ci_mutation_tooling(self):
        for name in self.NAMES:
            proc = subprocess.run(["git", "grep", "-l", "-E", name, "--", "."] + list(self.ALLOWLIST), cwd=REPO,
                                  capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 1, "%s: %s" % (name, proc.stdout + proc.stderr))
            self.assertEqual(proc.stdout, "")


class RealTreeTest(unittest.TestCase):
    """Row L17: the tables in the index of this checkout (HEAD in CI) against KNOWN_BREAKS, exactly, in both directions."""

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
