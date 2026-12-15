"""Task CI3 and Task CImut T2 and T3: the planted bugs (mutants) of the committed tables, planned and run in CI.

    python -m tests.ci_mutants plan    --head SHA --mode pr|full|push [--base REF] [--pr N]
    python -m tests.ci_mutants run     --head SHA --mode pr|full|push [--base REF] [--pr N] --parts N --part K --python LABEL=PATH --python LABEL=PATH [--timeout SECONDS] [--budget SECONDS]
    python -m tests.ci_mutants summary --head SHA --mode pr|full|push [--base REF] [--pr N] --parts N

THE TABLE CONVENTION. A task commits one table at ``.strict-delivery/mutants/<task-id>.py`` (the directory is TABLE_DIR; the
file name matches ``[A-Za-z0-9][A-Za-z0-9._-]*.py``). Every tracked file under that directory at the head is a table (a
file under it that is no table name is refused); a file elsewhere is not run. A table holds literal assignments and nothing
else (it is parsed with ``ast`` and is never executed, imported or evaluated by this runner):

    M = {"id": ("relative/path.py", "old text", "new text")}      # par_mutants' table, so it stays usable there
    KILL = {"id": ("tests.test_a", "tests.test_b")}              # the test modules that should kill the id
    GUARD = ("id", "id")                                         # optional: the ids that sit on a guard condition

GUARD is an exact tuple of ids of M, each at most once; a table without GUARD counts every id as a guard id (fail closed:
more runs, never fewer). An id is ASCII ``[A-Za-z0-9][A-Za-z0-9._-]{0,63}``, unique across the tables. A path is relative, ASCII
``[A-Za-z0-9_./+@=,-]``, the name of a tracked regular file with exactly one hard link, reached without a symbolic
link, and none of the protected paths (this runner and its tests, the proof records' library ``tests/ci_proofs.py`` and its
tests, every table, every proof file under ``.strict-delivery/mutant-proofs``, every killing module of every table, the
``tests.test*`` modules those import directly or through any ``tests`` module, ``tests/__init__.py``, and
``.github``). ``old``
must occur exactly once in the file's bytes (overlapping occurrences count; no newline translation), else NOT_APPLIED.

THE PROOFS. A table may have a proof file ``.strict-delivery/mutant-proofs/<same file name>`` (read by ``tests/ci_proofs.py``,
written only by ``python -m tests.ci_proofs record``; the proof of an id holds the commit it was proven at, the fingerprint of
its row and the tests that killed it). An id is PROVEN at the head when its proof's fingerprint is its row's, the proof's commit
is an ancestor of the head and nothing the id depends on changed since (``ci_proofs.stale_reason``: its target and what that
imports, its killing modules and every ``tests`` module those import (a literal import of a file outside ``tests/`` is not followed, but a dynamic
import with no literal name makes every tracked ``.py`` file, or every one under its literal ``pkg.`` prefix, a dependency, and a
star import adds the package's files), ``tests/fixtures``, ``tests/__init__.py``, this runner and ``tests/ci_proofs.py``; an import by a name that is no literal, or a module that cannot be read, widens the dependencies or
voids the proof, fail closed: ``ci_proofs`` decides); else it is STALE (also when the proof's commit is not an ancestor of the
head or is unknown to git), and a STALE id has a one-line reason. Every ``ERROR proof ...`` line of ``ci_proofs.load_proofs`` and of
``ci_proofs.orphans`` (a proof file with no table of its name) refuses the command like a bad table: exit 1, nothing runs.
The proofs of a table are read once per command.

THE PLAN. ``plan`` computes the work of one run and prints it. ``--mode pr`` (a pull request; needs ``--base`` and ``--pr``):
a STALE id runs when it is a guard id whose condition changed against the merge base with ``--base``, or when it is in its
table's sample; every other id is PROVEN (printed ``PROVEN | at <sha>`` with the proof's commit) or NOT_SAMPLED. The sample of
a table is the first ceil(n * SAMPLE_PERCENT / 100) of its n ids ranked by sha256 of the seed and the id (``sample``); the seed
of a table is ``<pr>:<head>`` and NUL and the table path, and the plan prints ``seed <pr>:<head>``, so a run can be reproduced.
A guard condition changed when the id is a guard id and its target is added between the merge base and the head, or a
``git diff -U0`` hunk touches the lines of ``old`` at the head (a pure-deletion hunk ``+c,0`` touches lines c and c+1), or the
diff cannot be read (fail closed). ``--mode full`` (a pull request labelled ``mutants-full``, the stream-end run; needs
``--base``, which must still share history with the head): every id of every table runs on its whole KILL modules; no proof is read
for it (it prints ``RUN full``, never ``PROVEN``), so a wrongly PROVEN id of any table is run once at the stream's end, as the
backstop for anything the dependency check misses. ``--mode push`` (a push to main; no ``--base``, no ``--pr``): every STALE id runs. A PROVEN
id is run in no mode but ``full``. The plan then holds the ids to run; they are cut into ``parts`` blocks of
at most IDS_PER_PART ids, at most MAX_PARTS blocks (``split``). ``plan`` writes ``parts=<N>`` and ``matrix=<JSON list
[1,..,N]>`` (``[0]`` when N is 0) to GITHUB_OUTPUT.

``run --parts N --part K`` recomputes the plan and refuses (``ERROR plan: --parts N but the plan has M parts``, exit 1,
nothing run) when its own count differs from N; it then runs block K of the ids to run. ``run`` baselines each distinct KILL
tuple of its part exactly as it is run (the same modules in the same order, on both interpreters), then for each id applies
the one replacement, runs the id's modules on both interpreters at once, restores the file byte for byte, checks the tree is
clean, and prints one line per id. TARGETED RUNS: a STALE id whose proof has recorded tests (a run in mode ``full`` reads no
proof and so ignores them) is run on those test ids only: its baseline is those tests unmutated, as run, on both interpreters; a targeted
KILLED stands, as do TIMEOUT and ERROR; a targeted SURVIVED or SPLIT, or a failing baseline of the tests (a recorded test was
renamed or removed), restores the file, runs the baseline of the whole KILL modules (a failing one is ``ERROR | baseline
failed``) and then the id on its whole KILL modules, and that verdict counts (fail closed). The detail of such an id starts
with ``targeted``, ``modules (targeted SURVIVED)`` (or SPLIT) or ``modules (targeted baseline failed)`` and so says which run
decided; an id without recorded tests runs its whole KILL modules and has no such word::

    <id>: KILLED|SURVIVED|SPLIT|NOT_APPLIED|TIMEOUT|ERROR|NOT_RUN | <detail>

KILLED: both interpreters fail. SURVIVED: both pass. SPLIT: they differ. TIMEOUT: a run exceeded ``--timeout`` seconds
(default DEFAULT_TIMEOUT). NOT_APPLIED: ``old`` occurs 0 times or 2 or more times. ERROR: a refused path, a failing
baseline, a runner failure or a dirty tree. NOT_RUN: the id was not run (its part's time budget was spent; the detail is
``budget``, see THE BUDGET), so nothing is known of it: ``summary`` fails on it and prints no ``PROOF`` line for it. A KILLED line ends with `` ; tests=<ids>``: the test ids ``tests.test<x>.<Class>.<method>``
of the id's KILL modules that failed on both interpreters (``ci_proofs.killing_tests`` of each interpreter's output; a test of another
module, imported by a killing one, is left out), sorted, at most ``ci_proofs.MAX_TESTS``, or
`` ; tests=-`` when either interpreter's failures cannot be read or no such test failed on both. The lines are also appended to the file named by the environment variable
GITHUB_OUTPUT as the one-line output ``lines_<K>=zlib1:<base64>``, the lines joined by "\\n" and compressed (zlib level 9, then
base64: the 20 parts share the 1 MiB of a job's outputs; ``_encode_lines``, ``_decode_lines``). GITHUB_OUTPUT must be an absolute path of valid UTF-8 text that names a
regular file or a file that does not exist yet, reached without a symbolic link in any component (the file included; every
component is opened with O_NOFOLLOW from the root, so a swap after the check is refused too); a symbolic link, a directory,
a FIFO or another special file, a name too long, a path that is not UTF-8 text (a lone surrogate, a surrogate-escaped byte)
or does not name a file is ``ERROR output: <reason>`` and exit 1, never a traceback. ``summary --parts N`` recomputes the plan
(N must equal its count) and reads the plan job's result (MUTANT_PLAN_RESULT), the matrix job's aggregate result
(MUTANT_RESULT) and the lines of each part (MUTANT_LINES_1..MUTANT_LINES_20, each empty, meaning no lines, or the encoded text above;
any other text is ``FAIL job k: undecodable lines (<reason>)``) from the environment. It fails unless the plan
job is ``success`` and the matrix job is ``success`` (N > 0) or ``skipped`` (N = 0), and on a missing, duplicated, unknown
or unreadable line, a line of an id the plan did not run, a non-empty MUTANT_LINES_k with k above N, any NOT_APPLIED,
TIMEOUT or ERROR, and any NOT_RUN (one ``FAIL job k: <n> NOT_RUN ids: <id>, <id>`` line per part with such ids: its
number, the count and the ids); survivors, SPLIT ids, PROVEN ids and NOT_SAMPLED ids are listed and do not fail it. After that listing it
prints one ``PROOF <table file name> <id> <sha> <fingerprint> <tests>`` line per KILLED id (the head, the row's current
fingerprint, the tests of its line, ``-`` when it has none; ``ci_proofs.proof_line``): THE RECORD STEP. After a run in mode
``full`` (label ``mutants-full``, the stream-end run), save the summary job's log and run ``python -m tests.ci_proofs record
--head SHA --log FILE`` on the head's checkout; it rewrites the proof files from those lines, and a commit of them makes those ids
PROVEN at the next head. The lines of a job are
separated by "\\n" only, and each is empty (exactly "") or one result line whose detail
is printable ASCII; any other text (another line separator such as \\r or U+2028, a whitespace-only line, a character
outside printable ASCII) is ``FAIL job k: unreadable line``.

THE BUDGET. ``run --budget SECONDS`` (a ``run`` option only; 60 to 1680, default PART_BUDGET = 1500, 25 minutes) is the time a part
may spend, counted from the start of ``main``. A test run (a baseline, or an id's run on both interpreters) starts only while the
budget less the time since that start is more than 0; when a run cannot start, its id and every id not yet run that would have
run print ``<id>: NOT_RUN | budget`` (ids already done keep their lines, and so does an id that needs no test run: an id whose
path was refused, or that has no recorded tests and whose baseline failed, or that has recorded tests and whose baseline and
whose KILL modules' baseline both failed before the cut (both read from the cache), stays an ERROR; an id whose old text is not in its
file exactly once stays NOT_APPLIED; an id whose file no longer opens as the checked regular file stays an ERROR), and no run
starts after that. Each run's timeout is the smaller of
``--timeout`` and the budget left. A run whose timeout was the budget left (that is at most ``--timeout``) and that timed out was
cut by the budget: it ends the part's runs the same way, its id is ``NOT_RUN | budget`` and not TIMEOUT, so TIMEOUT keeps its
meaning (a run whose timeout was ``--timeout``, the budget left being more, that times out is a TIMEOUT). The file of a cut id is
put back byte for byte, as after any run. ``run`` exits 0 for a NOT_RUN line, as for a TIMEOUT (``summary`` fails on it), and 1
when any line it writes is an ERROR.

Exit 0: success. Exit 1: a table, base or head refused, or an ERROR line (``ERROR <where>: <reason>`` names the table and
id), or a ``tests`` module that the closure of the oracle reaches and cannot read and parse (``ERROR oracle <path>:
<reason>``: a path that is not a regular file, a file with more than one hard link, a file larger than 8 MiB, an
unreadable or unparsable one; the run is refused before anything is mutated). Exit 2: refused arguments (nothing is run). ``main(argv, root=..., execute=..., env=..., clock=...)`` is the seam the tests use:
``execute(python_path, modules, root, timeout)`` returns ``(exit code, text, timed out)`` for one test run (``modules`` are
test modules, or the test ids of a targeted run); ``clock()`` returns the seconds (a number) and is ``time.monotonic`` when
``clock`` is None (the budget's start is its first reading, at the entry of ``main``; ``run`` reads it once more before each
run, until one cannot start). POSIX only.
"""
import ast
import base64
import hashlib
import os
import re
import signal
import stat
import subprocess
import sys
import threading
import time
import zlib

from tests import ci_proofs

TABLE_DIR = ".strict-delivery/mutants"
DEFAULT_TIMEOUT = 900  # seconds per interpreter run: the slowest module of the suite is a few minutes on ubuntu-24.04
PART_BUDGET = 1500  # seconds a part of ``run`` may spend before its ids are NOT_RUN (25 minutes); ``--budget`` sets it
MIN_BUDGET = 60  # the least ``--budget``
MAX_BUDGET = 1680  # the most ``--budget`` (28 minutes)
NOT_RUN_LINE = "%s: NOT_RUN | budget"  # the line of an id the budget did not let run
MAX_TABLE_BYTES = 1 << 20
MAX_PATH_LENGTH = 300
MAX_MODULE_BYTES = 8 << 20  # the largest tests module the closure of the oracle reads
PROTECTED_FILES = ("tests/ci_mutants.py", "tests/test_ci_mutants.py", "tests/ci_proofs.py", "tests/test_ci_proofs.py")  # the
# runner, the splitter (one module), the proof records' library and their tests
PROTECTED_DIRS = (TABLE_DIR, ci_proofs.PROOF_DIR, ".github")
VERDICTS = ("KILLED", "SURVIVED", "SPLIT", "NOT_APPLIED", "TIMEOUT", "ERROR", "NOT_RUN")
MODES = ("pr", "full", "push")
SAMPLE_PERCENT = 25  # v0.2's mutants.sample_percent default (V2-65 cut 3)
IDS_PER_PART = 8  # the plan cuts the ids to run into parts of at most this many
MAX_PARTS = 20  # and into at most this many parts
LINES_FORMAT = "zlib1:"  # the start of a part's lines on the wire: zlib level 9, then base64 (the 20 parts share 1 MiB of job outputs)
MAX_DECODED_BYTES = 8 << 20  # the most a part's lines may inflate to: a bomb is refused, never expanded

NUMBER = re.compile(r"[1-9][0-9]{0,5}")  # at most six digits: option values are never long numeric text
PARTS_NUMBER = re.compile(r"0|[1-9][0-9]{0,5}")  # --parts of summary may be 0 (a plan with nothing to run)
DIGITS = re.compile(r"[0-9]{1,9}")  # the digits of a number this module turns into an int: never long numeric text
HUNK = re.compile(rb"@@ -[0-9]{1,9}(?:,[0-9]{1,9})? \+([0-9]{1,9})(?:,([0-9]{1,9}))? @@(?: .*)?")  # git diff -U0 hunk header
DIFF_LINE = (b"diff --git ", b"index ", b"--- ", b"+++ ", b"+", b"-", b"\\ No newline at end of file")  # the lines a hunk can hold
REF = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./-]*")
HEAD = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
LABEL = re.compile(r"[A-Za-z0-9._-]{1,16}")
TABLE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.py")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
MODULE = re.compile(r"tests\.test[A-Za-z0-9_]*")
PATH_CHARS = re.compile(r"[A-Za-z0-9_./+@=,-]+")
LINE = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]{0,63}): (KILLED|SURVIVED|SPLIT|NOT_APPLIED|TIMEOUT|ERROR|NOT_RUN)( \|[ -~]*)?")  # the detail is printable ASCII
ENCODED = re.compile(r"zlib1:[A-Za-z0-9+/]*={0,2}")  # a part's lines on the wire: LINES_FORMAT and base64 text, no line break
RAN = re.compile(r"^Ran (\d+) tests?", re.M)
TESTS = re.compile(r"(?:^| ; )tests=([^ ;|]*)$")  # the end of a KILLED line's detail: the tests that killed the id
PROVEN_PREFIX = "PROVEN at "  # what _stale returns for a proven id, followed by the proof's sha
JOB_ENV = re.compile(r"MUTANT_(RESULT|LINES)_(.*)", re.S)  # every name that looks like a job's result or lines
USAGE = ("usage: python -m tests.ci_mutants (plan|run|summary) --head SHA --mode pr|full|push [--base REF] [--pr N] "
         "[--parts N] [--part K] [--python LABEL=PATH --python LABEL=PATH] [--timeout SECONDS] [--budget SECONDS]")
OPTIONS = {"plan": ("--head", "--mode", "--base", "--pr"),
           "run": ("--head", "--mode", "--base", "--pr", "--parts", "--part", "--python", "--timeout", "--budget"),
           "summary": ("--head", "--mode", "--base", "--pr", "--parts")}
REQUIRED = {"plan": ("--head", "--mode"), "run": ("--head", "--mode", "--parts", "--part"),
            "summary": ("--head", "--mode", "--parts")}


class _Refused(ValueError):
    """An argument the command refuses: main() prints it and exits 2. split, open_target and count_problem raise it for an
    argument of the wrong type (exact types only: an exact type is accepted, a subclass is refused)."""


class _Stop(Exception):
    """A refusal that ends the command before anything runs: printed as ``ERROR <where>: <reason>``, exit 1."""

    def __init__(self, where, message):
        Exception.__init__(self, message)
        self.where = where
        self.message = message


def _show(value):
    """A bounded ASCII form of untrusted text for a message: a str is quoted and escaped once; any other value (an id or a key
    that is not a str) is its ``ascii()`` form, bounded."""
    if type(value) is not str:
        value = ascii(value)
        return value if len(value) <= 80 else value[:80] + "..."
    return ascii(value if len(value) <= 80 else value[:80] + "...")


def _clean(text, limit=200):
    """Untrusted text as one printable ASCII line: escapes, no quotes, bounded."""
    text = text if len(text) <= limit else text[:limit] + "..."
    text = text.encode("ascii", "backslashreplace").decode("ascii")
    return re.sub(r"[^ -~]", lambda m: "\\x%02x" % ord(m.group()), text)


# ---- the lines of a part on the wire --------------------------------------------------------------------------------
def _encode_lines(lines):
    """The one-line text of the result ``lines`` of a part (each a LINE, so ASCII) that ``run`` writes to GITHUB_OUTPUT:
    LINES_FORMAT, then the base64 of the zlib level 9 compression of the lines joined by "\\n". No list of lines gives text
    with a line break in it (base64 has none)."""
    return LINES_FORMAT + base64.b64encode(zlib.compress("\n".join(lines).encode("ascii"), 9)).decode("ascii")


def _decode_lines(text):
    """The list of lines ``text`` (an exact str, from the environment) encodes: the decoded text cut at "\\n" only. An empty
    list of lines encodes to the text that decodes to ``[""]``. Anything else raises _Refused with the reason: ``not zlib1
    base64 text`` (ENCODED does not match the whole text, a trailing line break included), ``base64: <error>``,
    ``base64: not canonical`` (the base64 text is not the one ``base64.b64encode`` gives for the bytes it decodes to: extra
    padding after a complete group, which Python 3.9 accepts and 3.13 refuses itself as ``base64: <error>``, or unused bits
    that are not zero), ``zlib: <error>``, ``zlib: incomplete stream`` (the data ends before the end of the zlib stream, the
    empty data included), ``zlib: trailing data`` (bytes follow the end of the stream), ``larger than 8 MiB`` (the text
    inflates to more than MAX_DECODED_BYTES: at most that many bytes are inflated, then one more is asked for) or ``not
    ASCII``. An exception of the zlib or base64 module that is none of these is not caught."""
    if type(text) is not str:
        raise _Refused("text must be an exact str (a subclass, bytes or another type is refused), got type %s"
                       % _clean(type(text).__name__, 40))
    if ENCODED.fullmatch(text) is None:
        raise _Refused("not zlib1 base64 text")
    try:
        data = base64.b64decode(text[len(LINES_FORMAT):], validate=True)
    except ValueError as err:  # binascii.Error
        raise _Refused("base64: %s" % _clean(str(err), 80))
    if base64.b64encode(data).decode("ascii") != text[len(LINES_FORMAT):]:  # one text per byte string, on 3.9 and 3.13 alike
        raise _Refused("base64: not canonical")
    inflater = zlib.decompressobj()
    try:
        inflated = inflater.decompress(data, MAX_DECODED_BYTES + 1)
    except zlib.error as err:
        raise _Refused("zlib: %s" % _clean(str(err), 80))
    if len(inflated) > MAX_DECODED_BYTES or inflater.unconsumed_tail:
        raise _Refused("larger than 8 MiB")
    if not inflater.eof:
        raise _Refused("zlib: incomplete stream")
    if inflater.unused_data:
        raise _Refused("zlib: trailing data")
    try:
        return inflated.decode("ascii").split("\n")
    except UnicodeDecodeError:
        raise _Refused("not ASCII")


# ---- arguments ----------------------------------------------------------------------------------------------------
def _to_int(text):
    """The int of ``text``, which is at most nine ASCII digits (never the number of a long numeric text); else ValueError."""
    if DIGITS.fullmatch(text) is None:
        raise ValueError("not a short run of ASCII digits")
    return int(text)


def _number(option, text):
    if NUMBER.fullmatch(text) is None:
        raise _Refused("%s needs a whole number from 1 to 999999 (ASCII digits, no sign, no leading zero), got %s"
                      % (option, _show(text)))
    return _to_int(text)


def _parts_number(command, text):
    low = 0 if command == "summary" else 1
    if PARTS_NUMBER.fullmatch(text) is None or not low <= _to_int(text) <= MAX_PARTS:
        raise _Refused("--parts needs a whole number from %d to %d (ASCII digits, no sign, no leading zero), got %s"
                      % (low, MAX_PARTS, _show(text)))
    return _to_int(text)


def _parse(argv):
    """(command, {option: value}); ``--python`` holds a list of (label, path)."""
    if not argv:
        raise _Refused(USAGE)
    command = argv[0]
    if command not in OPTIONS:
        raise _Refused("unknown command %s; %s" % (_show(command), USAGE))
    given = {"--python": []}
    i = 1
    while i < len(argv):
        option = argv[i]
        if option not in OPTIONS[command]:
            raise _Refused("unknown argument %s; %s" % (_show(option), USAGE))
        if option != "--python" and option in given:
            raise _Refused("%s given twice; %s" % (option, USAGE))
        if i + 1 >= len(argv):
            raise _Refused("%s needs a value; %s" % (option, USAGE))
        value = argv[i + 1]
        if option == "--parts":
            given[option] = _parts_number(command, value)
        elif option in ("--pr", "--part", "--timeout"):
            given[option] = _number(option, value)
        elif option == "--budget":  # MIN_BUDGET to MAX_BUDGET: at most six ASCII digits are turned into a number
            if NUMBER.fullmatch(value) is None or not MIN_BUDGET <= _to_int(value) <= MAX_BUDGET:
                raise _Refused("--budget needs a whole number from %d to %d (ASCII digits, no sign, no leading zero), got %s"
                               % (MIN_BUDGET, MAX_BUDGET, _show(value)))
            given[option] = _to_int(value)
        elif option == "--mode":
            if value not in MODES:
                raise _Refused("--mode needs pr, full or push, got %s" % _show(value))
            given[option] = value
        elif option == "--base":
            if REF.fullmatch(value) is None or ".." in value or value.endswith(("/", ".lock")):
                raise _Refused("--base needs a branch or ref name (letters, digits, _ . / -, no .., not starting with - or "
                              "a dot-dot), got %s" % _show(value))
            given[option] = value
        elif option == "--head":
            if HEAD.fullmatch(value) is None:
                raise _Refused("--head needs the full lowercase hex commit sha (40 or 64 digits), got %s" % _show(value))
            given[option] = value
        else:
            label, sep, path = value.partition("=")
            if not sep or LABEL.fullmatch(label) is None or not path or "\0" in path:
                raise _Refused("--python needs LABEL=PATH (label of 1-16 letters, digits, . _ -), got %s" % _show(value))
            if not os.path.isabs(path):
                raise _Refused("--python path must be absolute, got %s" % _show(path))
            if any(label == other for other, _ in given["--python"]):
                raise _Refused("--python label %s given twice" % _show(label))
            given["--python"].append((label, path))
        i += 2
    for option in REQUIRED[command]:
        if option not in given:
            raise _Refused("%s is required; %s" % (option, USAGE))
    mode = given["--mode"]
    for option, wanted in (("--base", mode in ("pr", "full")), ("--pr", mode == "pr")):
        if wanted and option not in given:
            raise _Refused("%s is required for --mode %s; %s" % (option, mode, USAGE))
        if option in given and not wanted:
            raise _Refused("%s is refused for --mode %s; %s" % (option, mode, USAGE))
    if command == "run" and len(given["--python"]) != 2:
        raise _Refused("run needs two --python LABEL=PATH options, got %d" % len(given["--python"]))
    if "--part" in given and given["--part"] > given["--parts"]:
        raise _Refused("--part %d is past --parts %d" % (given["--part"], given["--parts"]))
    return command, given


# ---- git ----------------------------------------------------------------------------------------------------------
def _git(root, *args):
    p = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout


def _tracked_files(root):
    """{path: mode} of the index (mode ``conflict`` for an unmerged path)."""
    code, out = _git(root, "ls-files", "-s", "-z")
    if code != 0:
        raise _Stop("tree", "git ls-files failed")
    found = {}
    for record in out.split(b"\0"):
        if not record:
            continue
        meta, _, name = record.partition(b"\t")
        fields = meta.split()
        if len(fields) != 3:
            raise _Stop("tree", "git ls-files printed an entry this runner cannot read")
        path = os.fsdecode(name)
        found[path] = fields[0].decode("ascii") if fields[2] == b"0" else "conflict"
    return found


def _tree_problem(root):
    """The text of a problem with the tree (``git status`` shows any change, tracked or untracked), or ''."""
    code, out = _git(root, "status", "--porcelain", "--untracked-files=all")
    if code != 0:
        return "git status failed"
    text = out.decode("utf-8", "replace").strip()
    if text:
        first = text.splitlines()[0]
        return "the tree is not clean (%d entries, first: %s)" % (len(text.splitlines()), _clean(first, 80))
    return ""


def _check_head(root, head):
    code, out = _git(root, "rev-parse", "--verify", "--quiet", head + "^{commit}")
    code2, out2 = _git(root, "rev-parse", "HEAD")
    if code != 0 or code2 != 0 or out.strip() != out2.strip():
        raise _Stop("head", "the checkout is at %s, not at --head %s" % (_clean(out2.decode("ascii", "replace").strip(), 64), head))


def _merge_base(root, base, head):
    """The merge base of ``base`` and ``head`` (a full lowercase hex sha); _Stop for a base that is missing or shares no history."""
    code, out = _git(root, "merge-base", base, head)
    if code != 0 or HEAD.fullmatch(out.decode("ascii", "replace").strip()) is None:
        raise _Stop("base %s" % base, "is missing or shares no history with the head")
    return out.decode("ascii").strip()


def _table_paths(tracked):
    """(table paths, errors): every tracked file under TABLE_DIR; one that is no table name is an error line."""
    prefix = TABLE_DIR + "/"
    paths, errors = [], []
    for path in sorted(tracked):
        if not path.startswith(prefix):
            continue
        if TABLE_NAME.fullmatch(path[len(prefix):]) is None:
            errors.append("ERROR table %s: not a table file name (a table is %s/<task-id>.py, the name from [A-Za-z0-9._-])"
                          % (_clean(path), TABLE_DIR))
        else:
            paths.append(path)
    return paths, errors


# ---- tables -------------------------------------------------------------------------------------------------------
def _ident_text(ident):
    return ident if type(ident) is str and ID.fullmatch(ident) else _show(ident)  # (ascii, not repr: repr differs between 3.9 and 3.13)


def _regular_problem(root, rel, tracked):
    """Why ``rel`` is not a tracked regular file with exactly one hard link, reached without a symbolic link, or ''."""
    mode = tracked.get(rel)
    if mode is None:
        return "is not a tracked regular file"
    if mode == "120000":
        return "is a symbolic link"
    if mode not in ("100644", "100755"):
        return "is not a tracked regular file (mode %s)" % mode
    parts = rel.split("/")
    cur = root
    try:
        for part in parts[:-1]:
            cur = os.path.join(cur, part)
            st = os.lstat(cur)
            if stat.S_ISLNK(st.st_mode):
                return "has a parent that is a symbolic link"
            if not stat.S_ISDIR(st.st_mode):
                return "has a parent that is not a directory"
        st = os.lstat(os.path.join(cur, parts[-1]))
    except OSError as err:
        return "cannot be read (%s)" % (err.strerror or type(err).__name__)
    if stat.S_ISLNK(st.st_mode):
        return "is a symbolic link"
    if not stat.S_ISREG(st.st_mode):
        return "is not a regular file (a directory or special file)"
    if st.st_nlink != 1:
        return "has more than one hard link"
    return ""


class _Row:
    def __init__(self, table, ident, path, old, new, modules, guard, fp):
        self.table, self.id, self.path, self.old, self.new, self.modules = table, ident, path, old, new, modules
        self.guard = guard  # the id sits on a guard condition (every id does when the table has no GUARD)
        self.fp = fp  # the row's fingerprint (ci_proofs.fingerprint)
        self.proof = None  # the id's (sha, fingerprint, tests) in the proof file of its table, if it has one
        self.targets = ()  # the tests a run of this id runs first (its proof's tests, when it is a stale id): else the KILL modules

    @property
    def key(self):
        return (self.table, self.id)


def _literal_assignments(tree):
    """{name: value node} of the assignments; a list of problems when the module holds anything else."""
    found, problems = {}, []
    for node in tree.body:
        ok = (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
              and node.targets[0].id in ("M", "KILL", "GUARD"))
        if not ok:
            problems.append("only the literal assignments M = {...}, KILL = {...} and the optional GUARD = (...) are allowed "
                            "(found %s)" % type(node).__name__)
        elif node.targets[0].id in found:
            problems.append("%s is assigned twice; only the literal assignments M = {...}, KILL = {...} and the optional "
                            "GUARD = (...) are allowed" % node.targets[0].id)
        else:
            found[node.targets[0].id] = node.value
    for name in ("M", "KILL"):
        if name not in found and not problems:
            problems.append("%s is missing; a table holds the literal assignments M = {...} and KILL = {...} and the optional "
                            "GUARD = (...)" % name)
    return found, problems


def _read_literals(node, name):
    """(value, problem): the literal of ``node`` and, for a dict, a problem when one key repeats."""
    try:
        value = ast.literal_eval(node)
        keys = [ast.literal_eval(k) for k in node.keys] if isinstance(node, ast.Dict) else []
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError) as err:
        return None, "%s is not a literal (%s)" % (name, type(err).__name__)
    seen = set()
    for key in keys:
        if key in seen:
            return None, "duplicate key %s in %s" % (_show(key), name)
        seen.add(key)
    return value, None


def _load_table(root, rel, tracked):
    """(rows, errors) of one table file; errors are finished ``ERROR table ...`` lines."""
    errors = []

    def err(message, ident=None):
        errors.append("ERROR table %s%s: %s" % (rel, "" if ident is None else " id " + _ident_text(ident), message))

    try:
        st = os.lstat(os.path.join(root, *rel.split("/")))
    except OSError as e:
        err("cannot be read (%s)" % (e.strerror or type(e).__name__))
        return [], errors
    if not stat.S_ISREG(st.st_mode):
        err("is not a regular file (a symbolic link, directory or special file)")
        return [], errors
    if st.st_size > MAX_TABLE_BYTES:
        err("is too large (more than %d bytes)" % MAX_TABLE_BYTES)
        return [], errors
    with open(os.path.join(root, *rel.split("/")), "rb") as fh:
        data = fh.read(MAX_TABLE_BYTES + 1)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        err("is not valid UTF-8")
        return [], errors
    try:
        tree = ast.parse(text, filename=rel)
    except (SyntaxError, ValueError, MemoryError, RecursionError) as e:
        err("cannot be parsed (syntax error, a NUL byte or nesting too deep: %s)" % type(e).__name__)
        return [], errors
    found, problems = _literal_assignments(tree)
    for problem in problems:
        err(problem)
    if problems:
        return [], errors
    values = {}
    for name in ("M", "KILL", "GUARD"):
        if name in found:
            values[name], problem = _read_literals(found[name], name)
            if problem:
                err(problem)
    if errors:
        return [], errors
    m, kill = values["M"], values["KILL"]
    for name, value in (("M", m), ("KILL", kill)):
        if type(value) is not dict:
            err("%s must be a dict" % name)
    if "GUARD" in values and type(values["GUARD"]) is not tuple:
        err("GUARD must be an exact tuple of ids of M")
    if errors:
        return [], errors
    guard = None  # None: the table has no GUARD, so every id is a guard id
    if "GUARD" in values:
        guard = set()
        for item in values["GUARD"]:
            if type(item) is not str:
                err("GUARD item is not a str", item)
            elif item not in m:
                err("GUARD item is not an id of M", item)
            elif item in guard:
                err("GUARD names this id twice", item)
            else:
                guard.add(item)
        if errors:
            return [], errors
    rows = []
    for ident, value in m.items():
        before = len(errors)
        if type(ident) is not str:
            err("id is not a str", ident)
        elif ID.fullmatch(ident) is None:
            err("id must be ASCII [A-Za-z0-9][A-Za-z0-9._-]{0,63}", ident)
        elif not (type(value) is tuple and len(value) == 3 and all(type(x) is str for x in value)):
            err("value must be a 3-tuple of str (path, old, new)", ident)
        elif value[1] == value[2]:
            err("old equals new", ident)
        elif value[1] == "":
            err("empty old text", ident)
        else:
            try:
                old, new = value[1].encode("utf-8"), value[2].encode("utf-8")
            except UnicodeEncodeError:
                err("old or new is not encodable as UTF-8", ident)
        modules = kill.get(ident) if type(ident) is str else None
        if len(errors) == before and ident not in kill:
            err("no killing module (KILL has no entry for this id)", ident)
        elif len(errors) == before:
            if type(modules) is not tuple or not all(type(x) is str for x in modules):
                err("KILL value must be a tuple of str", ident)
            elif not modules:
                err("no killing module (the KILL tuple is empty)", ident)
            else:
                for module in modules:
                    if MODULE.fullmatch(module) is None or _regular_problem(root, module.replace(".", "/") + ".py", tracked):
                        err("killing module %s is not a tracked tests/test*.py module (name it tests.test_x)" % _show(module),
                            ident)
        if len(errors) == before:
            rows.append(_Row(rel, ident, value[0], old, new, modules, guard is None or ident in guard,
                             ci_proofs.fingerprint(value[0], value[1], value[2], modules)))
    for ident in kill:
        if ident not in m:
            err("id is in KILL but not in M", ident)
    if not errors:
        proofs, bad = ci_proofs.load_proofs(root, rel, kill)  # the proof file of the table, read once
        errors.extend(bad)
        for row in rows:
            row.proof = proofs.get(row.id)
    return rows, errors


def _gather(root, opts):
    """(rows, errors, merge base, tracked files): every table at the head read (``errors`` are finished lines). The merge
    base is None in mode push."""
    head = opts["--head"]
    _check_head(root, head)
    tracked = _tracked_files(root)
    paths, errors = _table_paths(tracked)
    merge_base = None
    if opts["--mode"] != "push":
        merge_base = _merge_base(root, opts["--base"], head)
    rows = []
    for rel in paths:
        got, errs = _load_table(root, rel, tracked)
        rows.extend(got)
        errors.extend(errs)
    errors.extend(ci_proofs.orphans(root, paths))  # a proof file with no table of its name is refused like a bad table
    owners = {}
    for row in rows:
        owners.setdefault(row.id, []).append(row.table)
    for ident, tables in sorted(owners.items()):
        if len(set(tables)) > 1:
            for table in sorted(set(tables)):
                other = ", ".join(t for t in sorted(set(tables)) if t != table)
                errors.append("ERROR table %s id %s: duplicate id, also in %s" % (table, ident, other))
    return sorted(rows, key=lambda r: r.key), errors, merge_base, tracked


def split(keys, parts):
    """``keys`` is a list of (table, id); returns ``parts`` lists: the sorted keys in contiguous blocks, sizes differing by
    at most one, the larger blocks first. Exact types only: ``keys`` an exact list of exact 2-tuples of exact str,
    ``parts`` an exact int of at least 1 (not a bool); anything else raises _Refused before any work."""
    if type(keys) is not list:
        raise _Refused("keys must be an exact list of (table, id) tuples of exact str (a subclass or another type is "
                       "refused), got type %s" % _clean(type(keys).__name__, 40))
    if not all(type(k) is tuple and len(k) == 2 and type(k[0]) is str and type(k[1]) is str for k in keys):
        raise _Refused("keys must be an exact list of (table, id) tuples of exact str: an item is not an exact 2-tuple of "
                       "exact str")
    if type(parts) is not int or parts < 1:
        raise _Refused("parts must be an exact int of at least 1 (a bool, a subclass or another type is refused), got "
                       "type %s" % _clean(type(parts).__name__, 40))
    ordered = sorted(keys)
    size, extra = divmod(len(ordered), parts)
    out, at = [], 0
    for k in range(parts):
        n = size + (1 if k < extra else 0)
        out.append(ordered[at:at + n])
        at += n
    return out


def sample(ids, seed, percent):
    """The sample of ``ids`` for ``seed``: the first ceil(len(ids) * percent / 100) ids ranked by the sha256 hex digest of
    ``seed``, a NUL and the id (the id itself breaks a tie), returned sorted. Exact types only: ``ids`` an exact list of
    unique exact str, ``seed`` an exact str, ``percent`` an exact int from 1 to 100 (a bool is refused); anything else
    (or a text that is not encodable as UTF-8) raises _Refused before any work."""
    if type(ids) is not list or not all(type(i) is str for i in ids) or len(set(ids)) != len(ids):
        raise _Refused("ids must be an exact list of unique exact str (a subclass or another type is refused), got type %s"
                       % _clean(type(ids).__name__, 40))
    if type(seed) is not str:
        raise _Refused("seed must be an exact str (a subclass or another type is refused), got type %s"
                       % _clean(type(seed).__name__, 40))
    if type(percent) is not int or not 1 <= percent <= 100:
        raise _Refused("percent must be an exact int from 1 to 100 (a bool, a subclass or another type is refused), got type %s"
                       % _clean(type(percent).__name__, 40))
    try:
        ranked = sorted((hashlib.sha256((seed + "\0" + i).encode("utf-8")).hexdigest(), i) for i in ids)
    except UnicodeEncodeError:
        raise _Refused("seed and ids must be encodable as UTF-8 (a lone surrogate is refused)")
    return sorted(i for _, i in ranked[:(len(ids) * percent + 99) // 100])


# ---- running ------------------------------------------------------------------------------------------------------
def _run_unittest(python, modules, root, timeout):
    """One test run: (exit code, output text, timed out). The run is a new session so a timeout kills its whole group."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.Popen([python, "-m", "unittest"] + list(modules), cwd=root, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out = proc.communicate(timeout=timeout)[0]
        timed_out = False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        out = proc.communicate()[0] or b""
        timed_out = True
    return proc.returncode, out.decode("utf-8", "replace"), timed_out


class _Result:
    def __init__(self, label, code, text, timed_out):
        ran = RAN.search(text)
        self.label, self.text, self.timed_out = label, text, timed_out
        self.passed = code == 0 and ran is not None and not timed_out and ran.group(1).strip("0") != ""
        if timed_out:
            self.detail = "%s timed out" % label
        else:
            self.detail = "%s %s %s" % (label, ran.group(0) if ran else "no Ran line", "OK" if self.passed else "FAILED")


def _run_pair(execute, pythons, modules, root, timeout):
    """Run ``modules`` on both interpreters at once; the two Results in order. An exception of execute is re-raised."""
    slots = [None, None]

    def work(i):
        label, path = pythons[i]
        try:
            slots[i] = _Result(label, *execute(path, modules, root, timeout))
        except Exception as err:  # noqa: BLE001 - re-raised below, after both runs ended
            slots[i] = err
    threads = [threading.Thread(target=work, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for slot in slots:
        if isinstance(slot, Exception):
            raise slot
    return slots


def _protected_reason(path, files, dirs):
    low = path.lower()  # ASCII only by now, so lower() is the same on every interpreter
    for f in files:
        if low == f:
            return "is protected (equal to %s)" % f
    for d in dirs:
        if low == d or low.startswith(d + "/"):
            return "is protected (%s)" % d
    return ""


def _path_problem(root, path, tracked, files, dirs):
    if PATH_CHARS.fullmatch(path) is None or len(path) > MAX_PATH_LENGTH:
        return "path %s must be relative, at most %d characters of A-Z a-z 0-9 _ . / + @ = , -" % (_show(path), MAX_PATH_LENGTH)
    if any(p in ("", ".", "..", ".git") or p.startswith("-") for p in path.split("/")):
        return "path %s has an empty, '.', '..', '.git' or option-like component" % _show(path)
    why = _protected_reason(path, files, dirs)
    if why:
        return "path %s %s" % (_show(path), why)
    why = _regular_problem(root, path, tracked)
    return "path %s %s" % (_show(path), why) if why else ""


def count_problem(data, old):
    """(index of the one match, '') or (-1, why not): ``data`` is the file's bytes, ``old`` the replaced text encoded as
    UTF-8; overlapping occurrences count. Exact bytes only (a str, a bytes subclass or another type raises _Refused)."""
    if type(data) is not bytes:
        raise _Refused("data must be exact bytes (a str, a subclass or another type is refused), got type %s"
                       % _clean(type(data).__name__, 40))
    if type(old) is not bytes:
        raise _Refused("old must be exact bytes (a str, a subclass or another type is refused), got type %s"
                       % _clean(type(old).__name__, 40))
    first = data.find(old)
    if first < 0:
        return -1, "0 matches"
    if data.find(old, first + 1) >= 0:  # overlapping occurrences count
        return -1, "2 or more matches"
    return first, ""


class _Unsafe(Exception):
    """The path no longer opens as the tracked regular file it was checked to be: a link or another file type was swapped
    in after the check. The message is the finished ``path ... changed after the check (...)`` text."""


def open_target(root, rel, write):
    """The open file (``rb``, or ``r+b`` truncated when ``write``) of the checked path ``rel`` below ``root``.

    Nothing is followed, nothing blocks and nothing is truncated before the file is known to be the right one: every parent
    is opened as a directory with O_NOFOLLOW (one step at a time, from the root), the last component with O_NOFOLLOW and
    O_NONBLOCK (and without O_TRUNC), and the opened file must be a regular file with exactly one hard link (fstat);
    only then is it truncated, through the descriptor. Otherwise _Unsafe (the path was swapped for a symbolic link, a
    directory, a FIFO or a hard link after the check; a hard link would write through to a file elsewhere).

    Exact types only: ``root`` and ``rel`` exact str, ``write`` an exact bool; anything else raises _Refused before
    anything is opened."""
    if type(root) is not str:
        raise _Refused("root must be an exact str (a subclass, bytes or a path object is refused), got type %s"
                       % _clean(type(root).__name__, 40))
    if type(rel) is not str:
        raise _Refused("rel must be an exact str (a subclass, bytes or a path object is refused), got type %s"
                       % _clean(type(rel).__name__, 40))
    if type(write) is not bool:
        raise _Refused("write must be an exact bool (an int or another object is refused), got type %s"
                       % _clean(type(write).__name__, 40))
    flags = (os.O_RDWR if write else os.O_RDONLY) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    parts = rel.split("/")
    try:
        dfd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            for part in parts[:-1]:
                nfd = os.open(part, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0), dir_fd=dfd)
                os.close(dfd)
                dfd = nfd
            fd = os.open(parts[-1], flags, dir_fd=dfd)
        finally:
            os.close(dfd)
    except OSError as err:
        raise _Unsafe("path %s changed after the check (cannot be opened as a regular file: %s)"
                     % (_show(rel), err.strerror or type(err).__name__))
    st = os.fstat(fd)
    problem = ("it is not a regular file" if not stat.S_ISREG(st.st_mode)
               else "it has more than one hard link" if st.st_nlink != 1 else "")
    if not problem and write:
        try:
            os.ftruncate(fd, 0)
        except OSError as err:
            problem = "cannot be truncated: %s" % (err.strerror or type(err).__name__)
    if problem:
        os.close(fd)
        raise _Unsafe("path %s changed after the check (%s)" % (_show(rel), problem))
    return os.fdopen(fd, "r+b" if write else "rb")


def _restore(root, rel, data):
    """'' when the file holds ``data`` again (written and read back through one open), else why it does not."""
    try:
        with open_target(root, rel, True) as fh:
            fh.write(data)
            fh.flush()
            fh.seek(0)
            back = fh.read()
    except _Unsafe as err:
        return str(err)
    except OSError as err:
        return "%s: %s" % (type(err).__name__, _clean(str(err)))
    return "" if back == data else "the bytes read back differ"


def _verdict(results):
    """KILLED, SURVIVED, SPLIT or TIMEOUT of the two Results of one run."""
    if any(r.timed_out for r in results):
        return "TIMEOUT"
    passed = [r.passed for r in results]
    return "SURVIVED" if all(passed) else "KILLED" if not any(passed) else "SPLIT"


def _of_modules(tests, modules):
    """The ids of ``tests`` (``tests.test<x>.<Class>.<method>``) whose module is one of ``modules``, in order: a test that a
    killing module imports from another module runs under that other module's name, and ``ci_proofs record`` refuses it."""
    return [t for t in tests if t.rsplit(".", 2)[0] in modules]


def _killers(row, results):
    """The tests of a KILLED line (``tests=`` is its last field): the test ids of the row's KILL modules that failed on both
    interpreters, sorted and at most ci_proofs.MAX_TESTS, comma-joined; ``-`` when the failures of either run cannot be read
    or no such test failed on both."""
    found = [ci_proofs.killing_tests(r.text) for r in results]
    if any(f is None for f in found):
        return "-"
    return ",".join(_of_modules(sorted(set(found[0]) & set(found[1])), row.modules)[:ci_proofs.MAX_TESTS]) or "-"


def _mutated_run(root, row, data, first, units, run):
    """Apply the one replacement to the file whose bytes are ``data``, run ``units`` on both interpreters at once (``run``,
    the part's gate on the budget: ``_run_rows``) and put the bytes back: (the two Results or None, the ERROR line of a failure or
    '', why the file was not restored or ''). Results None with no line: the budget did not let the run start (the file was
    not written) or cut it; the file is back either way."""
    line, results = "", None

    def apply():
        with open_target(root, row.path, True) as fh:
            fh.write(data[:first] + row.new + data[first + len(row.old):])
    try:
        results = run(units, apply)
    except Exception as err:  # noqa: BLE001 - one ERROR line; the file is restored below
        line = "%s: ERROR | %s" % (row.id, err if isinstance(err, _Unsafe) else "%s: %s" % (type(err).__name__, _clean(str(err))))
        results = None
    finally:
        problem = _restore(root, row.path, data)
    return results, line, problem


def _one_row(root, row, run, baseline, dry):
    """The finished line of one id whose path and first baseline are fine, and whether the tree is still clean. ``dry`` is True
    once the budget has cut the part: nothing may run and nothing is written, so the id ends after its three checks that need no
    run (the file opens as the checked regular file: else the ERROR line; its old text is in it exactly once: else NOT_APPLIED;
    it has recorded tests and both their baseline and the baseline of its KILL modules failed before the cut, both read from
    the cache: else the ``baseline failed`` ERROR line) and is ``NOT_RUN | budget`` when all pass. An id with
    recorded tests runs them first (``targeted``) unless their baseline failed; when that run SURVIVED or SPLIT, or their baseline
    failed, the file is restored, ``baseline`` (the unmutated run of the KILL modules, which says why it failed or '', or None
    when the budget cut it) is asked, and the id runs on its whole KILL modules (``modules``), whose verdict counts. TIMEOUT,
    ERROR and KILLED stand. ``run`` is the part's gate on the budget (``_run_rows``); an id it does not let run, or cuts, is
    ``NOT_RUN | budget``."""
    try:
        with open_target(root, row.path, False) as fh:
            data = fh.read()
    except _Unsafe as err:
        return "%s: ERROR | %s" % (row.id, err), True
    first, problem = count_problem(data, row.old)
    if first < 0:
        return "%s: NOT_APPLIED | %s of old in %s" % (row.id, problem, row.path), True
    if dry:  # the checks above need no run, nor do the two cached baselines below (``run`` is cut: none starts): else it would have run
        if row.targets and baseline(row.targets) and baseline(tuple(row.modules)):  # both failed before the cut: as uncut, no run
            return "%s: ERROR | baseline failed: %s" % (row.id, baseline(tuple(row.modules))), True
        return NOT_RUN_LINE % row.id, True
    stages = [row.targets, tuple(row.modules)] if row.targets else [tuple(row.modules)]
    note = []  # which run decided, when the id has recorded tests
    if row.targets and baseline(row.targets):  # a recorded test is gone or fails unmutated: the whole KILL modules decide
        stages, note = stages[1:], ["modules (targeted baseline failed)"]
    for stage, units in enumerate(stages):
        # (cached: a first run was baselined before any id ran. None: the budget cut it; ``run`` then refuses every later run, so
        # ``_mutated_run`` below gives results None and the id is NOT_RUN)
        why = baseline(units)
        if why:
            return "%s: ERROR | baseline failed: %s" % (row.id, why), True
        results, line, problem = _mutated_run(root, row, data, first, units, run)
        if problem:
            head = line + "; " if line else "%s: ERROR | " % row.id
            return "%sthe file %s was not restored: %s" % (head, row.path, problem), False
        if results is None:
            return line or NOT_RUN_LINE % row.id, True
        verdict = _verdict(results)
        if stage == 0 and len(stages) == 2:
            note = ["targeted"]
            if verdict in ("SURVIVED", "SPLIT"):
                note = ["modules (targeted %s)" % verdict]
                continue
        break
    detail = note + [r.detail for r in results] + (["tests=" + _killers(row, results)] if verdict == "KILLED" else [])
    return "%s: %s | %s" % (row.id, verdict, " ; ".join(detail)), True


def _run_rows(root, rows, tracked, protected_files, pythons, timeout, execute, emit, left):
    """Run ``rows``; ``emit(line)`` gets one finished line per row, in order. Returns whether any line is an ERROR. ``left()``
    is the seconds of the part's budget left (one reading of the clock): a run (a baseline or an id's) starts only while that
    is more than 0, and its timeout is ``timeout`` or the budget left when that is less. A run that cannot start, and a run
    that times out when its timeout was the budget left, end the part's runs for good: that id and every id not yet run that
    would have run is ``NOT_RUN | budget``. An id that needs no test run keeps its own line: an ERROR (the tree is dirty, the
    part stopped, its path was refused, its baseline failed and it has no recorded tests, it has recorded tests and both their
    baseline and the baseline of its KILL modules failed before the cut, or its file no longer opens as the
    checked regular file) or NOT_APPLIED (its old text is not in its file exactly once); the result is True when any line is
    an ERROR."""
    problems = {row.id: _path_problem(root, row.path, tracked, protected_files, PROTECTED_DIRS) for row in rows}
    failed, ran = {}, set()
    cut = []  # [True] once the budget has ended the part

    def run(units, apply=None):
        """The two Results of ``units`` run on both interpreters at once, or None when the budget does not let the run start
        (``apply``, the write of the mutation, is not called) or cuts it: a run whose timeout was the budget left (that is at most
        ``timeout``) timed out, which says the part is out of time and nothing of ``units``."""
        if cut:
            return None
        remaining = left()
        if not remaining > 0:
            cut.append(True)
            return None
        if apply is not None:
            apply()
        results = _run_pair(execute, pythons, list(units), root, min(timeout, remaining))
        if remaining <= timeout and any(r.timed_out for r in results):
            cut.append(True)
            return None
        return results

    def baseline(units):
        """'' when ``units`` pass unmutated on both interpreters, else why not; None when the budget cut the run (each
        distinct tuple runs once)."""
        if units not in ran:
            name = " ".join(units)
            try:
                results = run(units)
            except Exception as err:  # noqa: BLE001
                ran.add(units)
                failed[units] = "%s: %s: %s" % (name, type(err).__name__, _clean(str(err)))
                return failed[units]
            if results is None:
                return None
            ran.add(units)
            bad = [r for r in results if not r.passed]
            if bad:
                failed[units] = "%s failed on %s" % (name, " and ".join(r.detail for r in bad))
                for r in bad:
                    for text_line in r.text.splitlines()[-30:]:
                        emit("| " + _clean(text_line))
        return failed.get(units, "")
    for units in sorted({row.targets or tuple(row.modules) for row in rows if not problems[row.id]}):  # each first run, as it is run
        baseline(units)
    why = _tree_problem(root)
    errored = False
    stopped = ""
    for row in rows:
        first = row.targets or tuple(row.modules)
        if why:
            line = "%s: ERROR | %s after the baseline" % (row.id, why)
        elif stopped:
            line = "%s: ERROR | not run: %s" % (row.id, stopped)
        elif problems[row.id]:
            line = "%s: ERROR | %s" % (row.id, problems[row.id])
        elif first in failed and not row.targets:  # (an id with recorded tests falls back to the KILL modules in _one_row)
            line = "%s: ERROR | baseline failed: %s" % (row.id, failed[first])
        elif cut:  # after the ERROR cases: an id that needs no test run keeps its line, an id that would have run is NOT_RUN
            try:
                line = _one_row(root, row, run, baseline, True)[0]  # (dry: it reads the file and writes nothing)
            except Exception as err:  # noqa: BLE001
                line = "%s: ERROR | %s: %s" % (row.id, type(err).__name__, _clean(str(err)))
        else:
            try:
                line, restored = _one_row(root, row, run, baseline, False)
            except Exception as err:  # noqa: BLE001
                line, restored = "%s: ERROR | %s: %s" % (row.id, type(err).__name__, _clean(str(err))), True
            if restored:
                after = _tree_problem(root)
                if after:
                    line = "%s: ERROR | %s after this id" % (row.id, after)
                    stopped = "%s after %s" % (after.split(" (")[0], row.id)
            else:
                stopped = "the file of %s was not restored" % row.id
        errored = errored or ": ERROR |" in line
        emit(line)
    return errored


def _write_output(env, items):
    """Append ``items``, a list of (name, text, False), to the GITHUB_OUTPUT file as the one line ``name=text`` each (a number,
    a JSON list or the encoded lines of a part, never a newline); the problem text, or ''. The third value is kept for the
    callers that pass it and must be exactly ``False``: the multi-line form ``name<<delimiter`` is gone
    (no caller asks for it since Task CI30.T), and an item with any other third value (``True``, ``0``, ``None``, an int
    subclass) is refused, with nothing written, as ``output item <name>: the third value must be exactly False``.

    GITHUB_OUTPUT missing: nothing is written (a local run; the summary fails ``no line`` for every id of the part).
    Set, it must be an absolute path (empty or relative: refused) of valid UTF-8 text (a lone surrogate or a surrogate-escaped
    byte: refused) that names a regular file, or a file that does not exist yet; a symbolic link, a directory, a FIFO or
    another special file is refused (nothing blocks, nothing is followed), and so is a symbolic link in any parent component:
    every parent is opened as a directory with O_NOFOLLOW, one step at a time from the root (as ``open_target`` does), so a
    link swapped in after the check is refused too."""
    for name, _text, multiline in items:
        if multiline is not False:
            return "output item %s: the third value must be exactly False (the multi-line form is not written), got %s" % (
                _show(name), _show(multiline))
    path = env.get("GITHUB_OUTPUT")
    if path is None:
        return ""
    if "\0" in path or not os.path.isabs(path):
        return "GITHUB_OUTPUT must be an absolute path, got %s" % _show(path)
    try:
        raw = os.fsencode(path)
        raw.decode("utf-8")
    except ValueError:  # UnicodeEncodeError (a lone surrogate) and UnicodeDecodeError (a surrogate-escaped byte)
        return "GITHUB_OUTPUT must be valid UTF-8 text (a lone surrogate or a byte that is not UTF-8 is refused), got %s" % _show(path)
    names = [name for name in raw.split(b"/") if name]
    if raw.endswith(b"/"):  # (a path of slashes only ends in one too, so ``names`` is never empty below)
        return "GITHUB_OUTPUT must name a file, got %s" % _show(path)
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        dfd = os.open("/", os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            for name in names[:-1]:
                nfd = os.open(name, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0), dir_fd=dfd)
                os.close(dfd)
                dfd = nfd
            fd = os.open(names[-1], flags, 0o666, dir_fd=dfd)
        finally:
            os.close(dfd)
    except OSError as err:
        return "cannot write GITHUB_OUTPUT (%s)" % (err.strerror or type(err).__name__)
    try:
        with os.fdopen(fd, "a", encoding="utf-8") as fh:  # the file object owns the descriptor from here
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                return "GITHUB_OUTPUT is not a regular file"
            for name, text, _multiline in items:
                fh.write("%s=%s\n" % (name, text))
    except OSError as err:
        return "cannot write GITHUB_OUTPUT (%s)" % (err.strerror or type(err).__name__)
    return ""


def _parse_module(root, rel):
    """The ast of the module file ``rel`` of ``tests/``, or None when no such file exists; _Stop when it exists and is not
    a regular file with one hard link, is larger than MAX_MODULE_BYTES, cannot be read, or cannot be parsed."""
    where = "oracle " + rel
    try:
        mode = os.lstat(os.path.join(root, rel)).st_mode
    except FileNotFoundError:
        return None
    except OSError as err:
        raise _Stop(where, "cannot be read (%s)" % (err.strerror or type(err).__name__))
    if not stat.S_ISREG(mode):
        raise _Stop(where, "is not a regular file (a symbolic link, directory or special file)")
    try:
        with open_target(root, rel, False) as fh:
            if os.fstat(fh.fileno()).st_size > MAX_MODULE_BYTES:
                raise _Stop(where, "is larger than 8 MiB")
            data = fh.read()
    except _Unsafe as err:
        raise _Stop(where, "cannot be read as a regular file with one hard link (%s)" % _clean(str(err), 120))
    except OSError as err:
        raise _Stop(where, "cannot be read (%s)" % (err.strerror or type(err).__name__))
    try:
        return ast.parse(data, filename=rel)
    except (SyntaxError, ValueError, MemoryError, RecursionError) as err:
        raise _Stop(where, "cannot be parsed (%s)" % type(err).__name__)


def _import_closure(root, modules):
    """The ``tests/`` paths of the oracle of the killing ``modules``: every ``tests.test*`` module they import, directly or
    through any module of ``tests`` (``tests/helpers.py`` and the like are walked but stay mutable), and the package
    ``tests/__init__.py``. Found by ast, nothing imported or run. Forms read: ``import tests.x``, ``from tests import x``,
    ``from tests.x import y``, the relative ``from . import x`` and ``from .x import y``, and ``import_module("tests.x")``
    or ``__import__("tests.x")`` with a literal name (a name built at run time cannot be read, and is not followed).

    A name that is no file ``tests/x.py`` (an attribute of the package, or no module at all) is not followed. Every module
    that is a file must be read and parsed, or the run is refused (_Stop ``oracle <path>``): the path is not a regular
    file (a symbolic link, a directory, a FIFO), has more than one hard link, is larger than MAX_MODULE_BYTES, cannot be
    read, or cannot be parsed."""
    found, todo, seen = {"tests/__init__.py"}, list(modules), set()
    while todo:
        name = todo.pop()
        if name in seen or re.fullmatch(r"tests\.[A-Za-z0-9_]+", name) is None:
            continue
        seen.add(name)
        rel = "tests/" + name.split(".")[1] + ".py"
        if MODULE.fullmatch(name):
            found.add(rel)
        tree = _parse_module(root, rel)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                todo.extend(".".join(a.name.split(".")[:2]) for a in node.names if a.name.startswith("tests."))
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "tests":
                todo.extend("tests." + a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").startswith("tests."):
                todo.append(".".join(node.module.split(".")[:2]))
            elif isinstance(node, ast.ImportFrom) and node.level == 1:  # a module of tests/ imports its siblings
                if node.module is None:
                    todo.extend("tests." + a.name for a in node.names)
                else:
                    todo.append("tests." + node.module.split(".")[0])
            elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str) and node.args[0].value.startswith("tests.") \
                    and (getattr(node.func, "attr", None) or getattr(node.func, "id", None)) in ("import_module", "__import__"):
                todo.append(".".join(node.args[0].value.split(".")[:2]))
    return found


# ---- commands -----------------------------------------------------------------------------------------------------
def _say(text):
    print(text)
    sys.stdout.flush()


def _refusals(errors):
    for line in errors:
        _say(line)
    return 1


def _stale(root, head, row, cache=None):
    """``PROVEN at <sha>`` (the sha of the proof) when ``row`` is proven at ``head``, else the one-line reason it is stale: its
    proof (read once per table) and its fingerprint go to ``ci_proofs.stale_reason``, which answers '' for a proven id. A
    path or module that check refuses (a path with a space, say) makes the id stale, and the run then reports the refusal.
    ``cache`` is the command's one ``ci_proofs.PlanCache`` (or None: every read is made again); it changes no answer."""
    try:
        why = ci_proofs.stale_reason(root, head, row.path, row.modules, row.proof, row.fp, cache=cache)
    except ValueError as err:  # ci_proofs._Refused: fail closed, the id runs (or is sampled) and its path is reported there
        return "proof check refused (%s)" % _clean(str(err), 120)
    return why if why else PROVEN_PREFIX + row.proof[0]


def _proven(why):
    return why.startswith(PROVEN_PREFIX)


def _guard_changed(root, merge_base, head, row, tracked):
    """True when the guard condition of ``row`` changed between ``merge_base`` and ``head``: its target is added there, or a
    ``git diff -U0`` hunk touches the lines of ``old`` at the head (a pure-deletion hunk ``+c,0`` touches lines c and c+1), or
    the target, the file, the diff or a line of it cannot be read, or the path is one the run refuses (fail closed: changed,
    so the run reports the refusal)."""
    path = row.path
    if _path_problem(root, path, tracked, (), ()):
        return True
    code, _ = _git(root, "cat-file", "-e", "%s:%s" % (merge_base, path))
    if code != 0:
        return True  # the target is added
    code, data = _git(root, "show", "%s:%s" % (head, path))
    if code != 0:
        return True
    first, _ = count_problem(data, row.old)
    if first < 0:
        return True  # NOT_APPLIED when it runs
    low = data.count(b"\n", 0, first) + 1
    high = data.count(b"\n", 0, first + len(row.old) - 1) + 1
    code, out = _git(root, "diff", "-U0", "--no-renames", "--no-ext-diff", merge_base, head, "--", path)
    if code != 0:
        return True
    pieces = out.split(b"\n")
    if pieces and pieces[-1] == b"":
        pieces.pop()
    hunks = 0
    for piece in pieces:
        if piece.startswith(b"@@"):
            m = HUNK.fullmatch(piece)
            if m is None:
                return True
            hunks += 1
            start = _to_int(m.group(1).decode("ascii"))
            count = 1 if m.group(2) is None else _to_int(m.group(2).decode("ascii"))
            end = start + 1 if count == 0 else start + count - 1
            if start <= high and end >= low:
                return True
        elif not piece.startswith(DIFF_LINE):
            return True
    return bool(pieces) and hunks == 0


class _Plan:
    """The work of one run: ``entries`` are (row, state, text) in (table, id) order, state RUN, PROVEN or NOT_SAMPLED."""

    def __init__(self, opts, entries):
        self.entries = entries
        self.mode, self.head = opts["--mode"], opts["--head"]
        self.pr = opts.get("--pr")
        self.run = [row for row, state, _ in entries if state == "RUN"]
        self.proven = [row for row, state, _ in entries if state == "PROVEN"]
        self.skipped = [row for row, state, _ in entries if state == "NOT_SAMPLED"]
        self.parts = min(MAX_PARTS, (len(self.run) + IDS_PER_PART - 1) // IDS_PER_PART)


def _make_plan(root, opts):
    """(plan, errors, tracked, rows): the plan of ``opts`` (None when a table, base or head is refused: ``errors`` are
    finished lines)."""
    rows, errors, merge_base, tracked = _gather(root, opts)
    if errors:
        return None, errors, tracked, rows
    mode, head = opts["--mode"], opts["--head"]
    cache = ci_proofs.PlanCache()  # after the head and the tables are checked (_gather): one per command, never kept
    picked = set()
    if mode == "pr":
        by_table = {}
        for row in rows:
            by_table.setdefault(row.table, []).append(row.id)
        for table, ids in by_table.items():
            picked.update((table, i) for i in sample(ids, "%d:%s\0%s" % (opts["--pr"], head, table), SAMPLE_PERCENT))
    entries = []
    for row in rows:
        if mode == "full":  # the stream-end backstop: every id of every table runs on its whole KILL modules, no proof read
            entries.append((row, "RUN", "RUN full"))
            continue
        why = _stale(root, head, row, cache)
        row.targets = row.proof[2] if row.proof is not None else ()  # a stale id runs its recorded tests first
        if _proven(why):
            entries.append((row, "PROVEN", "PROVEN | at " + why[len(PROVEN_PREFIX):]))
        elif mode != "pr":
            entries.append((row, "RUN", "RUN stale (%s)" % why))
        elif row.guard and _guard_changed(root, merge_base, head, row, tracked):
            entries.append((row, "RUN", "RUN guard changed"))
        elif row.key in picked:
            entries.append((row, "RUN", "RUN sampled"))
        else:
            entries.append((row, "NOT_SAMPLED", "NOT_SAMPLED"))
    return _Plan(opts, entries), [], tracked, rows


def _command_plan(opts, root, env):
    plan, errors, tracked, rows = _make_plan(root, opts)
    if errors:
        return _refusals(errors)
    seed = " seed %d:%s" % (plan.pr, plan.head) if plan.mode == "pr" else ""
    _say("ci_mutants: plan mode %s%s sample %d %%: %d to run, %d proven, %d not sampled, %d parts"
         % (plan.mode, seed, SAMPLE_PERCENT, len(plan.run), len(plan.proven), len(plan.skipped), plan.parts))
    for row, state, text in plan.entries:
        _say("  %s %s %s" % (row.table, row.id, text))
    matrix = "[%s]" % ",".join(str(k) for k in range(1, plan.parts + 1)) if plan.parts else "[0]"
    problem = _write_output(env, [("parts", str(plan.parts), False), ("matrix", matrix, False)])
    if problem:
        _say("ERROR output: " + problem)
        return 1
    return 0


def _command_run(opts, root, execute, env, clock, start):
    plan, errors, tracked, rows = _make_plan(root, opts)
    if errors:
        return _refusals(errors)
    if plan.parts != opts["--parts"]:
        raise _Stop("plan", "--parts %d but the plan has %d parts" % (opts["--parts"], plan.parts))
    why = _tree_problem(root)
    if why:
        raise _Stop("tree", why)
    k, n = opts["--part"], opts["--parts"]
    lines = []

    def emit(line):
        if LINE.fullmatch(line):
            lines.append(line)
        _say(line)
    keys = set(split([r.key for r in plan.run], n)[k - 1])
    todo = [r for r in plan.run if r.key in keys]
    _say("ci_mutants: part %d of %d: %d mutants" % (k, n, len(todo)))
    files = set(PROTECTED_FILES) | _import_closure(root, sorted({m for r in rows for m in r.modules}))
    budget = opts.get("--budget", PART_BUDGET)
    errored = _run_rows(root, todo, tracked, {f.lower() for f in files}, opts["--python"],
                        opts.get("--timeout", DEFAULT_TIMEOUT), execute, emit, lambda: budget - (clock() - start))
    problem = _write_output(env, [("lines_%d" % k, _encode_lines(lines), False)])
    if problem:
        _say("ERROR output: " + problem)
        return 1
    return 1 if errored else 0


def _proof_line(row, head, detail):
    """The ``PROOF`` line of a KILLED id for ``python -m tests.ci_proofs record``: the tests are those of the end of its
    line's ``detail`` (``tests=a,b``), or none (``-``: the whole KILL modules run next time) when the line has no such end or
    names tests that are not in the proof grammar; tests outside the row's KILL modules are dropped."""
    m = TESTS.search(detail)
    tests = () if m is None or m.group(1) == "-" else tuple(_of_modules(m.group(1).split(","), row.modules))
    table = os.path.basename(row.table)
    try:
        return ci_proofs.proof_line(table, row.id, head, row.fp, tests)
    except ValueError:  # ci_proofs._Refused: not the grammar
        return ci_proofs.proof_line(table, row.id, head, row.fp, ())


def _command_summary(opts, root, env):
    plan, errors, tracked, rows = _make_plan(root, opts)
    if errors:
        return _refusals(errors)
    n = opts["--parts"]
    expected = {r.id: r for r in plan.run}
    problems, seen = [], {}
    if plan.parts != n:
        problems.append("FAIL plan: --parts %d but the plan has %d parts" % (n, plan.parts))
    valid = {str(k) for k in range(1, MAX_PARTS + 1)}  # the canonical decimal job indexes: no sign, no leading zero
    for name in sorted(env):
        m = JOB_ENV.fullmatch(name)
        if m is not None and m.group(2) not in valid:
            problems.append("FAIL env %s: job index %s is outside 1..%d" % (_show(name), _show(m.group(2)), MAX_PARTS))
    for name, want in (("MUTANT_PLAN_RESULT", "success"), ("MUTANT_RESULT", "success" if plan.run else "skipped")):
        result = env.get(name)
        if result is None:
            problems.append("FAIL %s: no result" % name)
        elif result != want:
            problems.append("FAIL %s: result %s, want %s" % (name, _show(result), want))
    for k in range(1, MAX_PARTS + 1):
        text = env.get("MUTANT_LINES_%d" % k, "")
        if k > n and text != "":
            problems.append("FAIL job %d: lines past the plan's %d parts" % (k, n))
            continue
        if text == "":  # no lines (a part that did not run: its ids fail ``no line`` below)
            continue
        try:
            decoded = _decode_lines(text)
        except _Refused as err:
            problems.append("FAIL job %d: undecodable lines (%s)" % (k, err))
            continue
        for text_line in decoded:  # the lines are cut at "\n" only
            if text_line == "":
                continue
            m = LINE.fullmatch(text_line)
            if m is None:
                problems.append("FAIL job %d: unreadable line %s" % (k, _show(text_line)))
            else:
                seen.setdefault(m.group(1), []).append((m.group(2), (m.group(3) or "")[3:], k))
    counts, listed, proof_lines, not_run = {}, [], [], {}
    for ident in sorted(set(seen) | set(expected)):
        got = seen.get(ident, [])
        if ident not in expected:
            problems.append("FAIL %s: unknown id (the plan did not run it)" % ident)
        elif not got:
            problems.append("FAIL %s: no line" % ident)
        elif len(got) > 1:
            problems.append("FAIL %s: %d lines" % (ident, len(got)))
        else:
            verdict, detail, part = got[0]
            counts[verdict] = counts.get(verdict, 0) + 1
            if verdict == "NOT_RUN":  # listed per part below; the PROOF branch never takes it, so the id stays STALE
                not_run.setdefault(part, []).append(ident)
            if verdict in ("NOT_APPLIED", "TIMEOUT", "ERROR"):
                problems.append("FAIL %s: %s %s" % (ident, verdict, _clean(detail, 120)))
            elif verdict == "KILLED":
                proof_lines.append(_proof_line(expected[ident], plan.head, detail))
            elif verdict in ("SURVIVED", "SPLIT"):
                listed.append("%s: %s (%s) %s" % ("survivor" if verdict == "SURVIVED" else "split", ident,
                                                  expected[ident].table, _clean(detail, 120)))
    for part in sorted(not_run):  # fail closed: a NOT_RUN id was never tried
        problems.append("FAIL job %d: %d NOT_RUN ids: %s" % (part, len(not_run[part]), ", ".join(not_run[part])))
    if not plan.run:
        _say("ci_mutants: summary: no mutants to run (%d proven, %d not sampled)" % (len(plan.proven), len(plan.skipped)))
    else:
        _say("ci_mutants: summary: %d mutants: %s" % (len(expected), ", ".join(
            "%s %d" % (v, counts[v]) for v in VERDICTS if v in counts)))
    for row, state, text in plan.entries:
        if state != "RUN":
            _say("%s: %s (%s) %s" % ("proven" if state == "PROVEN" else "not sampled", row.id, row.table, text))
    for item in listed + proof_lines:
        _say(item)
    for item in problems:
        _say(item)
    if problems:
        _say("ci_mutants: summary FAILED (%d problems)" % len(problems))
        return 1
    return 0


def main(argv, root=None, execute=None, env=None, clock=None):
    """Exit code of the command; see the module docstring. Exact types only (an exact type is accepted, a subclass is
    refused): ``argv`` an exact list of exact str; ``root`` None or an exact str; ``execute`` None or a callable; ``env``
    None, an exact dict of exact str to exact str, or ``os.environ`` itself; ``clock`` None (time.monotonic) or a callable
    that returns the seconds as a number. Any other value: exit 2 and one ``ci_mutants: refused:`` line on stderr, before
    anything runs. The clock is read once here, at entry, for the start of the part's budget; ``run`` reads it once more before
    each run, until one cannot start."""
    if type(argv) is not list or any(type(a) is not str for a in argv):
        print("ci_mutants: refused: argv must be an exact list of exact str (a subclass, a tuple or another type is refused), "
              "got type %s" % _clean(type(argv).__name__, 40), file=sys.stderr)
        return 2
    if root is not None and type(root) is not str:
        print("ci_mutants: refused: root must be None or an exact str (a subclass, bytes or a path object is refused), "
              "got type %s" % _clean(type(root).__name__, 40), file=sys.stderr)
        return 2
    if execute is not None and not callable(execute):
        print("ci_mutants: refused: execute must be None or a callable, got type %s" % _clean(type(execute).__name__, 40),
              file=sys.stderr)
        return 2
    if clock is not None and not callable(clock):
        print("ci_mutants: refused: clock must be None or a callable, got type %s" % _clean(type(clock).__name__, 40),
              file=sys.stderr)
        return 2
    if env is not None and env is not os.environ and not (
            type(env) is dict and all(type(k) is str and type(v) is str for k, v in env.items())):
        print("ci_mutants: refused: env must be None, os.environ itself, or an exact dict of exact str to exact str (a "
              "subclass or another mapping is refused), got type %s" % _clean(type(env).__name__, 40), file=sys.stderr)
        return 2
    clock = time.monotonic if clock is None else clock
    start = clock()  # the part's budget runs from here
    root = os.path.abspath(root if root is not None else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        command, opts = _parse(argv)
    except _Refused as err:
        print("ci_mutants: refused: %s" % err, file=sys.stderr)
        return 2
    env = os.environ if env is None else env
    try:
        if command == "plan":
            return _command_plan(opts, root, env)
        if command == "run":
            return _command_run(opts, root, execute or _run_unittest, env, clock, start)
        return _command_summary(opts, root, env)
    except _Stop as stop:
        _say("ERROR %s: %s" % (stop.where, stop.message))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
