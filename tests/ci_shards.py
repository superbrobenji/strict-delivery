"""Task CI1: one shard of the test suite, for the parallel `shard` jobs of the CI workflow.

    python -m tests.ci_shards --shards N --index K [--workers W]        (K is 1-based; W is 1 to 8, default 1)

Lists the test modules at the top of the tests directory (the files `test[A-Za-z0-9_]*.py`), splits them into N shards
greedily by weight (heaviest module first, each into the lightest shard so far, ties by name and by shard number),
prints shard K's module list, runs those modules with verbosity 2 and exits 0 only when the run succeeded and ran at
least one test. Exit 1: a test failure, an error, a module that does not import, or zero tests. Exit 2: any refused
input (the arguments, or a tests tree the runner cannot place); nothing is run then. The shards depend only on the
sorted module names and the integer weights below, so every interpreter and OS computes the same ones.

Task CImut.T5: with W above 1 the shard's modules are split again, by the same greedy rule, into min(W, number of modules)
groups, and each group runs in its own worker process (`python -m unittest -v <modules>`), all started together. When
every worker has ended, each worker's stdout and then its stderr are printed whole, in worker order, under a header line. Exit
0 only when every worker exited 0 and its stderr (where unittest writes its summary) holds a `Ran N tests` line with N of at
least 1; a worker killed by a signal fails.

Task CI30.3a: after each module's tests (and its load) the run prints one line `MODULE-TIME <py> <module> <seconds>` (<py> is the
running interpreter's major.minor, <seconds> the whole seconds, rounded half up; a module that did not load has no line). A worker
is this file run as `python ci_shards.py --worker PACKAGE PARENT MODULE...`, which prints the same lines inside its own output
(on stderr, where unittest writes). `python -m tests.ci_shards record --log FILE [--log FILE ...]` rewrites tests/ci_weights.py
from the MODULE-TIME lines of saved ubuntu shard logs: see `record`.

The command line takes no path but the logs of `record`: the tests directory is this file's own directory. `main(argv, root=...,
run=..., run_parallel=...)` is the seam the tests use to run the same code on fixture trees, and to look at the split without
running it. The unittest discover run this replaces loads the same modules.
"""
import importlib
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
import traceback
import types
import unittest

# Task CImut.T5: seconds per test module, the rounded mean (half up) over the ten macOS Python 3.13 shard jobs (macos-15; five
# per run) of the push runs 46325468288 (main at 94fe5e3) and 46318328619 (main at 288019f), the two most recent that
# succeeded when the table was made: every module has two samples. Each test's seconds are the time between its result line and
# the previous one in the verbose job log (the first result line of a job counts 0: importing the shard is no test's time); a
# result line without the module's name (a test with a docstring) belongs to the module of the test name line above it; the
# sums match each job's "Ran N tests in X s" within 1 s. A module at 0 s weighs 1 (see weight()).
WEIGHTS = {
    "test_argparse_text": 97, "test_batch": 0, "test_breakdown": 0, "test_breakdown_c": 4, "test_breakdown_d": 0,
    "test_checkpoints_lib": 17, "test_ci_changes": 1, "test_ci_mutants": 125, "test_ci_shards": 2, "test_cites_lib": 6,
    "test_cites_perf": 6, "test_claims_cli": 46, "test_claims_lib": 28, "test_cleanup_lib": 74, "test_config": 11,
    "test_context_cli": 5, "test_context_lib": 5, "test_context_load_text": 5, "test_context_registry": 2,
    "test_continue_cli": 26, "test_decisions_cli": 61, "test_decisions_lib": 4, "test_detect": 1, "test_dispatch_lib": 30,
    "test_docs_links": 0, "test_drift_cli": 34, "test_drift_lib": 227, "test_evidence_lib": 15, "test_findings_cli": 83,
    "test_findings_lib": 13, "test_fold_table": 0, "test_gate_checkpoint": 376, "test_gate_cites": 7,
    "test_gate_claims": 53, "test_gate_cleanup": 176, "test_gate_context": 26, "test_gate_decisions": 51,
    "test_gate_dispatch": 56, "test_gate_drift": 44, "test_gate_drift_rows": 66, "test_gate_evidence": 83,
    "test_gate_index": 25, "test_gate_register": 64, "test_gate_schema": 12, "test_gate_streams": 258,
    "test_gate_streams_rows": 208, "test_githooks": 127, "test_gitinfo": 110, "test_helpers_fixture": 123,
    "test_hook_agent": 66, "test_hook_edit": 53, "test_hook_entry": 11, "test_hook_session_start": 26, "test_hookio": 1,
    "test_ids": 7, "test_index": 103, "test_loopstats": 3, "test_loopstats_command": 2, "test_managed": 2,
    "test_merge_lib": 12, "test_migrations": 0, "test_nested_selection": 0, "test_playbook": 7, "test_playbook_drift": 0,
    "test_plugin_manifest": 3, "test_print_table": 1, "test_profiles": 5, "test_program_cli": 29, "test_program_merged": 14,
    "test_program_rows": 39, "test_program_rows_c": 9, "test_program_rows_c2": 27, "test_program_rows_d": 23,
    "test_program_schemas": 0, "test_programs_lib": 64, "test_prompt_blocks": 15, "test_prompt_learnings": 12,
    "test_questions_cli": 215, "test_receipt_cli": 2, "test_receipts_lib": 7, "test_result": 3, "test_run_all": 103,
    "test_schema_lib": 4, "test_self_adoption": 359, "test_session_store": 5, "test_shellscan": 75, "test_skill": 17,
    "test_store": 27, "test_templates": 1, "test_tipread": 57, "test_transcript": 0, "test_worktrees": 6, "test_yamlsub": 3,
}
# A module absent from the table weighs its file size in bytes over this many bytes per second, at least 1: 1500 is
# the median of file size / measured seconds over the 63 modules of the table that took 5 s or more (1487 bytes per
# second), rounded up to a multiple of 100. A wrong guess only moves a module to another shard; it never drops or repeats one.
BYTES_PER_SECOND = 1500
MODULE_FILE = re.compile(r"test[A-Za-z0-9_]*\.py")  # ASCII only: not isidentifier, whose Unicode tables differ by Python version
MODULE_NAME = re.compile(r"test[A-Za-z0-9_]*")
PACKAGE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
NUMBER = re.compile(r"[1-9][0-9]{0,5}")  # at most six digits, so int() never sees long text (4300-digit limit of 3.11+)
RAN = re.compile(r"(?m)^Ran ([0-9]{1,9}) tests? in ")  # unittest's own summary line
USAGE = "usage: python -m tests.ci_shards --shards N --index K [--workers W]"
OPTIONS = ("--shards", "--index", "--workers")
REQUIRED = ("--shards", "--index")
LIMITS = {"--shards": 999999, "--index": 999999, "--workers": 8}  # the largest value of each option; the smallest is 1
SEAM_TYPES = (types.FunctionType, types.BuiltinFunctionType)  # the exact types of the run and run_parallel seams
# Task CI30.3a. The seconds of a MODULE-TIME line are at most this many ASCII digits (99999 s is over 27 hours): text of 4300 or
# more digits never reaches int() (the 4300-digit limit of 3.11+).
SECONDS_DIGITS = 5
# a log line as `gh run view --log` writes it: `<job>\t<step>\t<ISO-8601 UTC stamp> <text>`; the first and the stamp are optional
TIME_LINE = re.compile(r"(?:[^\t\n]+\t[^\t\n]+\t)?(?:[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z )?"
                       r"MODULE-TIME ([0-9A-Za-z.]{1,16}) (test[A-Za-z0-9_]*) ([0-9]{1,%d})" % SECONDS_DIGITS)
LABELS = ("3.9", "3.13")  # the interpreters of the CI shard jobs
RECORD_USAGE = "usage: python -m tests.ci_shards record --log FILE [--log FILE ...]"
WORKER = "--worker"
OUTPUT_NAME = "ci_weights.py"  # the data module `record` rewrites, in the tests directory
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC  # O_NONBLOCK: a FIFO that slipped in never blocks the open
MAX_SHOWN = 12  # the problems of one refusal named in its message


class Refused(Exception):
    """An input the runner refuses: main() prints it and exits 2."""


def show(text):
    """A bounded ASCII form of untrusted text for a message."""
    return ascii(text if len(text) <= 80 else text[:80] + "...")


def _exact_texts(where, name, value):
    """Refuse (TypeError) anything but a list of str, neither of them a subclass."""
    if type(value) is not list or any(type(item) is not str for item in value):
        raise TypeError("ci_shards.%s: %s must be a list of str (exact types, no subclass), got %s"
                        % (where, name, type(value).__name__))


def _exact_text(where, name, value):
    if type(value) is not str:
        raise TypeError("ci_shards.%s: %s must be a str (an exact str, no subclass), got %s" % (where, name, type(value).__name__))


def number(option, text):
    _exact_text("number", "option", option)
    _exact_text("number", "text", text)
    if option not in LIMITS:
        raise ValueError("ci_shards.number: %s is not an option of the runner" % show(option))
    high = LIMITS[option]
    if NUMBER.fullmatch(text) is None or int(text) > high:
        raise Refused("%s needs a whole number from 1 to %d (ASCII digits, no sign, no leading zero), got %s"
                      % (option, high, show(text)))
    return int(text)


def parse(argv):
    _exact_texts("parse", "argv", argv)
    given = {}
    i = 0
    while i < len(argv):
        option = argv[i]
        if option not in OPTIONS:
            raise Refused("unknown argument %s; %s" % (show(option), USAGE))
        if option in given:
            raise Refused("%s given twice; %s" % (option, USAGE))
        if i + 1 >= len(argv):
            raise Refused("%s needs a value; %s" % (option, USAGE))
        given[option] = number(option, argv[i + 1])
        i += 2
    for option in REQUIRED:
        if option not in given:
            raise Refused("%s is required; %s" % (option, USAGE))
    return given["--shards"], given["--index"], given.get("--workers", 1)


def check_package(path, label):
    """Refuse a package below the tests root (``label`` is its name relative to the root) that holds a test file:
    discover would load it, this runner cannot place it."""
    if not (os.path.isdir(path) and os.path.isfile(os.path.join(path, "__init__.py"))):
        return  # discover enters packages only
    if os.path.islink(path):
        raise Refused("package %s is a symbolic link" % show(label))
    for name in sorted(os.listdir(path)):
        child = os.path.join(label, name)
        if name.startswith("test") and name.endswith(".py"):
            raise Refused("%s sits inside a package; only top-level test modules can be placed" % show(child))
        check_package(os.path.join(path, name), child)


def list_modules(root):
    """The module names (file names without .py) at the top of ``root``, sorted; Refused for anything else discover loads."""
    if os.path.islink(root):
        raise Refused("tests root %s is a symbolic link" % show(root))
    if not os.path.isdir(root):
        raise Refused("tests root %s is not a directory" % show(root))
    names = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not (name.startswith("test") and name.endswith(".py")):
            check_package(path, name)
        elif MODULE_FILE.fullmatch(name) is None:
            raise Refused("%s is not named test[A-Za-z0-9_]*.py in ASCII" % show(name))
        elif not stat.S_ISREG(os.lstat(path).st_mode):  # lstat: a symbolic link, directory or FIFO is refused unopened
            raise Refused("%s is not a regular file (a symbolic link, directory or special file)" % show(name))
        else:
            names.append(name[:-3])
    return names


def weight(root, name):
    if name in WEIGHTS:
        return max(1, WEIGHTS[name])
    return max(1, os.lstat(os.path.join(root, name + ".py")).st_size // BYTES_PER_SECOND)


def split(weights, count):
    """``weights`` is {module: integer weight >= 1}. Returns count lists of module names, each sorted by name."""
    out = [[] for _ in range(count)]
    load = [0] * count
    for name in sorted(weights, key=lambda n: (-weights[n], n)):
        k = load.index(min(load))
        out[k].append(name)
        load[k] += weights[name]
    return [sorted(shard) for shard in out]


class _TimedModule(unittest.TestSuite):
    """The tests of one loaded module. When its run ends, however it ends, it writes `MODULE-TIME <py> <module> <seconds>` to
    ``stream``: the seconds are the module's load plus its run. The teardown of a module's last class runs when the next module's
    first test starts (unittest's own rule), so it counts for that module, and the last teardown of the run for none."""

    def __init__(self, tests, name, load_seconds, stream):
        super().__init__(tests)
        self._time_name, self._time_load, self._time_stream = name, load_seconds, stream

    def run(self, result, debug=False):
        began = time.monotonic()
        try:
            return super().run(result, debug)
        finally:
            seconds = self._time_load + time.monotonic() - began
            lead = "" if sys.exc_info()[0] is None else "\n"  # an exception ended the run: a result line may be unfinished
            self._time_stream.write("%sMODULE-TIME %d.%d %s %d\n" % (lead, sys.version_info[0], sys.version_info[1],
                                                                      self._time_name, int(seconds + 0.5)))
            self._time_stream.flush()


def run_modules(package, parent, names, stream=None):
    """Load and run ``package``.<name> for each name (``parent`` holds the package); 0 only on success with tests run. The
    results and the MODULE-TIME lines go to ``stream`` (default: stdout, looked up at the call)."""
    stream = sys.stdout if stream is None else stream
    added = parent not in sys.path
    if added:
        sys.path.insert(0, parent)
    broken = []
    try:
        importlib.invalidate_caches()
        loader, suite = unittest.TestLoader(), unittest.TestSuite()
        for name in names:
            began = time.monotonic()
            try:  # an ImportError becomes a failing test; any other error at import (a syntax error) is caught here
                loaded = loader.loadTestsFromName("%s.%s" % (package, name))
            except Exception:  # noqa: BLE001 - reported and counted, the other modules still run
                print("ci_shards: module %s did not load:" % name, file=sys.stderr)
                traceback.print_exc()
                broken.append(name)
                continue
            suite.addTest(_TimedModule([loaded], name, time.monotonic() - began, stream))
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    finally:
        if added:
            sys.path.remove(parent)
    if broken:
        return 1
    if result.testsRun == 0:
        print("ci_shards: no test ran in this shard", file=sys.stderr)
        return 1
    return 0 if result.wasSuccessful() else 1


def _worker_failure(code, text):
    """Why a worker failed, or None. ``code`` is its exit code (negative: the signal that ended it; None: it did not start) and
    ``text`` its whole stderr, where unittest writes its summary: a line a test prints to stdout is no summary. The summary
    line counts: the exit code of a run of zero tests differs by Python version."""
    if code is None:
        return "could not start"
    if code < 0:
        return "killed by signal %d" % -code
    ran = RAN.findall(text)
    if not ran or int(ran[-1]) < 1:
        return "no test ran"
    if code != 0:
        return "exit code %d" % code
    return None


def run_workers(package, parent, groups):
    """Run each group of ``package``.<name> modules in its own worker process, all started together (``parent`` holds the package
    and is the workers' directory). Prints each worker's whole stdout and then its whole stderr, in worker order under a header
    line, then a line on
    stderr for each failed worker; returns 0 only when every worker succeeded (see _worker_failure)."""
    _exact_text("run_workers", "package", package)
    _exact_text("run_workers", "parent", parent)
    if type(groups) is not list or any(type(group) is not list for group in groups):
        raise TypeError("ci_shards.run_workers: groups must be a list of lists of str (exact types), got %s" % type(groups).__name__)
    for group in groups:
        _exact_texts("run_workers", "each group", group)
    if PACKAGE_NAME.fullmatch(package) is None:
        raise ValueError("ci_shards.run_workers: %s is not an ASCII package name" % show(package))
    if not groups:
        raise ValueError("ci_shards.run_workers: no worker to run")
    for group in groups:
        if not group or any(MODULE_NAME.fullmatch(name) is None for name in group):
            raise ValueError("ci_shards.run_workers: each worker needs test modules named test[A-Za-z0-9_]*, got %s" % show(repr(group)))
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = []
    for group in groups:
        logs = (tempfile.TemporaryFile(), tempfile.TemporaryFile())  # stdout, stderr: files, not pipes, so no worker blocks on one
        command = [sys.executable, os.path.abspath(__file__), WORKER, package, parent] + group
        try:
            proc = subprocess.Popen(command, cwd=parent, env=env, stdout=logs[0], stderr=logs[1])
        except OSError as err:
            logs[1].write(("ci_shards: could not start the worker: %s\n" % err).encode("utf-8", "replace"))
            proc = None
        started.append((group, proc, logs))
    failed = []
    for number_, (group, proc, logs) in enumerate(started, 1):
        code = None if proc is None else proc.wait()
        texts = []
        for log in logs:
            log.seek(0)
            texts.append(log.read().decode("utf-8", "replace"))
            log.close()
        print("ci_shards: worker %d of %d: %s" % (number_, len(started), " ".join("%s.%s" % (package, name) for name in group)))
        for text in texts:  # the worker's stdout whole, then its stderr whole
            sys.stdout.write(text if text == "" or text.endswith("\n") else text + "\n")
        reason = _worker_failure(code, texts[1])
        if reason is not None:
            failed.append((number_, reason))
    sys.stdout.flush()
    for number_, reason in failed:
        print("ci_shards: worker %d of %d failed: %s" % (number_, len(started), reason), file=sys.stderr)
    return 1 if failed else 0


def worker(argv):
    """The process of one worker of run_workers: ``argv`` is [package, parent, module, ...]. It runs the modules as run_modules
    does, with unittest's own output on stderr (where `python -m unittest` writes it, and where _worker_failure looks)."""
    _exact_texts("worker", "argv", argv)
    if len(argv) < 3 or PACKAGE_NAME.fullmatch(argv[0]) is None or any(MODULE_NAME.fullmatch(name) is None for name in argv[2:]):
        print("ci_shards: refused: a worker needs PACKAGE PARENT MODULE..., got %s" % show(repr(argv)), file=sys.stderr)
        return 2
    if sys.path and sys.path[0] == os.path.dirname(os.path.abspath(__file__)):
        del sys.path[0]  # the directory of this script: `python -m unittest` has the current directory there instead
    return run_modules(argv[0], argv[1], argv[2:], stream=sys.stderr)


class _Held:
    """Open directory and file descriptors, with the (device, inode) of each, closed together."""

    def __init__(self):
        self.fds, self.ids = [], []

    def add(self, fd):
        self.fds.append(fd)
        st = os.fstat(fd)
        self.ids.append((st.st_dev, st.st_ino))

    def close(self):
        for fd in reversed(self.fds):
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds, self.ids = [], []


def _fs_open(name, flags, dir_fd):
    return os.open(name, flags, dir_fd=dir_fd)


def _checked(stage):
    """Called after the checks of a stage of `record` ("log": every log opened; "output": the output file opened) and before the
    stage's use of what it opened. It does nothing; a test replaces it to change a path in between."""


def _walk(held, root_real, parts, role, final):
    """Open ``root_real``, then each name of ``parts`` below it (``final`` "dir" or "file" for the last), each step from the
    descriptor above with O_NOFOLLOW and never by a path, so a swap after a check cannot lead outside the root. Every kind of
    object but the wanted one is refused by name; returns the descriptor of the last name."""
    fd = _fs_open(root_real, DIR_FLAGS, None)
    held.add(fd)
    for i, name in enumerate(parts):
        where = "%s %s" % (role, show("/".join(parts[:i + 1])))
        want_dir = i < len(parts) - 1 or final == "dir"
        try:
            st = os.lstat(name, dir_fd=fd)
        except FileNotFoundError:
            raise Refused("%s does not exist" % where)
        except OSError as err:
            raise Refused("%s cannot be read (%s)" % (where, err.strerror))
        if stat.S_ISLNK(st.st_mode):
            raise Refused("%s is a symbolic link" % where)
        if want_dir and not stat.S_ISDIR(st.st_mode):
            raise Refused("%s is not a directory" % where)
        if not want_dir and not stat.S_ISREG(st.st_mode):
            raise Refused("%s is not a regular file" % where)
        try:
            fd = _fs_open(name, DIR_FLAGS if want_dir else FILE_FLAGS, fd)
        except OSError as err:
            raise Refused("%s cannot be read (%s)" % (where, err.strerror))
        held.add(fd)
        if held.ids[-1] != (st.st_dev, st.st_ino):
            raise Refused("%s changed while it was read" % where)
    return fd


def _unchanged(held, root_real, parts, role, final):
    """Refuse unless the names of ``parts`` still lead to the objects ``held`` holds."""
    fresh = _Held()
    try:
        _walk(fresh, root_real, parts, role, final)
        same = fresh.ids == held.ids
    except Refused:
        same = False
    finally:
        fresh.close()
    if not same:
        raise Refused("%s %s changed while it was read" % (role, show("/".join(parts))))


def _below(text, role, root_abs, root_real):
    """The names of the path ``text`` below the repository root (the root as given, or resolved)."""
    if "\0" in text:
        raise Refused("%s %s contains a NUL byte" % (role, show(text)))
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("%s %s is not valid UTF-8 text" % (role, show(text)))
    if ".." in text.split(os.sep):
        raise Refused("%s %s has a .. component" % (role, show(text)))
    full = os.path.abspath(text)
    for base in (root_abs, root_real):
        if full.startswith(base.rstrip(os.sep) + os.sep):
            return full[len(base.rstrip(os.sep)) + 1:].split(os.sep)
    raise Refused("%s %s is outside the repository root" % (role, show(text)))


def _record_logs(argv):
    logs = []
    i = 0
    while i < len(argv):
        if argv[i] != "--log":
            raise Refused("unknown argument %s; %s" % (show(argv[i]), RECORD_USAGE))
        if i + 1 >= len(argv):
            raise Refused("--log needs a value; %s" % RECORD_USAGE)
        logs.append(argv[i + 1])
        i += 2
    if not logs:
        raise Refused("--log is required; %s" % RECORD_USAGE)
    return logs


def _read_lines(fd, shown):
    """{(label, module): [(log, line number, seconds)]} of the MODULE-TIME lines of the log open at ``fd``. A line is ended by
    "\\n" only. A line without the text MODULE-TIME is ignored; any other must be exactly the grammar (TIME_LINE)."""
    found = {}
    with os.fdopen(fd, "rb", closefd=False) as fh:
        for number_, raw in enumerate(fh, 1):
            if b"MODULE-TIME" not in raw:
                continue
            text = raw.decode("utf-8", "replace")
            if text.endswith("\n"):
                text = text[:-1]
            line = TIME_LINE.fullmatch(text)
            if line is None:
                raise Refused("log %s line %d: not a valid MODULE-TIME line" % (show(shown), number_))
            found.setdefault((line.group(1), line.group(2)), []).append((shown, number_, int(line.group(3))))
    return found


def _problems(found, names):
    """The coverage problems of the lines of all the logs against the module ``names``, each named."""
    problems = []
    for label in sorted({label for label, _ in found if label not in LABELS}):
        problems.append("label %s is not %s" % (show(label), " or ".join(LABELS)))
    for label, name in sorted(key for key in found if key[0] in LABELS and key[1] not in names):
        problems.append("%s %s is no module of tests/" % (label, name))
    for label in LABELS:
        for name in names:
            count = len(found.get((label, name), ()))
            if count == 0:
                problems.append("missing a line for %s %s" % (label, name))
            elif count > 1:
                problems.append("%d lines for %s %s" % (count, label, name))
    return problems


def _render(values, sources):
    """The text of tests/ci_weights.py: literals only, sorted keys, one entry per line. ``values`` is {label: {module: seconds}};
    ``sources`` the names of the logs it came from (none: the committed file before the first record)."""
    lines = ["# Measured seconds per test module and interpreter, written by `python -m tests.ci_shards record`.",
             "# Literals only: WEIGHTS is {interpreter: {module: seconds}}; PROVISIONAL is {} right after a record."]
    if sources:
        lines.append("# Source: shard logs " + ", ".join(ascii(source) for source in sources))
    else:
        lines.append("# Source: none yet; Task CI30.3b fills this from main's push run with `record`.")
    lines.append("WEIGHTS = {")
    for label in LABELS:
        if not values[label]:
            lines.append('    "%s": {},' % label)
            continue
        lines.append('    "%s": {' % label)
        lines.extend('        "%s": %d,' % (name, values[label][name]) for name in sorted(values[label]))
        lines.append("    },")
    lines.extend(["}", "PROVISIONAL = {}"])
    return "\n".join(lines) + "\n"


def _write_output(held, tests_name, text):
    """Replace the output file (the last name ``held`` holds, in the directory above it) by ``text``: a new file in that directory,
    written whole and synced, then renamed over the old one."""
    directory = held.fds[-2]
    temporary = "%s.%d.tmp" % (OUTPUT_NAME, os.getpid())
    where = "%s/%s" % (tests_name, OUTPUT_NAME)
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644, dir_fd=directory)
    except OSError as err:
        raise Refused("%s/%s cannot be created (%s)" % (tests_name, temporary, err.strerror))
    try:
        try:
            data = text.encode("utf-8")
            while data:
                data = data[os.write(fd, data):]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(temporary, OUTPUT_NAME, src_dir_fd=directory, dst_dir_fd=directory)
    except OSError as err:
        try:
            os.unlink(temporary, dir_fd=directory)
        except OSError:
            pass
        raise Refused("%s cannot be replaced: %s" % (where, err))


def record(argv, root=None):
    """`python -m tests.ci_shards record --log FILE [--log FILE ...]`: rewrite tests/ci_weights.py from the MODULE-TIME lines of
    saved ubuntu shard logs. ``root`` is the tests directory (default: this file's directory); the repository root is its parent.
    Every log and the output lie below the repository root and are reached without a symbolic link below it (the root itself is
    resolved); a log is a regular file; no two logs, and no log and the output, are the same file. Each of the interpreters in
    LABELS needs exactly one line for every tests/test*.py module over all the logs, else nothing is written. The output is a
    new file renamed over the old one. Returns 0, or 2 after a refusal (printed like main's)."""
    _exact_texts("record", "argv", argv)
    if root is not None:
        _exact_text("record", "root", root)
    tests_dir = os.path.abspath(root if root is not None else os.path.dirname(__file__))
    repo = os.path.dirname(tests_dir)
    root_real = os.path.realpath(repo)
    tests_name = os.path.basename(tests_dir)
    output = _Held()
    opened = []  # (names below the root, _Held)
    try:
        logs = _record_logs(argv)
        _walk(output, root_real, [tests_name, OUTPUT_NAME], "output", "file")
        names = list_modules(tests_dir)
        for text in logs:
            parts = _below(text, "log", repo, root_real)
            held = _Held()
            opened.append((parts, held))
            _walk(held, root_real, parts, "log", "file")
            shown = "/".join(parts)
            if held.ids[-1] == output.ids[-1]:
                raise Refused("log %s is the same file as the output file" % show(shown))
            for before, other in opened[:-1]:
                if held.ids[-1] == other.ids[-1]:
                    raise Refused("log %s is the same file as log %s" % (show(shown), show("/".join(before))))
        _checked("log")
        found = {}
        for parts, held in opened:
            for key, lines in _read_lines(held.fds[-1], "/".join(parts)).items():
                found.setdefault(key, []).extend(lines)
        for parts, held in opened:
            _unchanged(held, root_real, parts, "log", "file")
        problems = _problems(found, names)
        if problems:
            more = "" if len(problems) <= MAX_SHOWN else "; and %d more" % (len(problems) - MAX_SHOWN)
            raise Refused("; ".join(problems[:MAX_SHOWN]) + more)
        values = {label: {name: found[(label, name)][0][2] for name in names} for label in LABELS}
        _checked("output")
        _unchanged(output, root_real, [tests_name, OUTPUT_NAME], "output", "file")
        _write_output(output, tests_name, _render(values, ["/".join(parts) for parts, _ in opened]))
    except Refused as err:
        print("ci_shards: refused: %s" % err, file=sys.stderr)
        return 2
    finally:
        output.close()
        for _, held in opened:
            held.close()
    print("ci_shards: wrote %s/%s: %d interpreters, %d modules each" % (tests_name, OUTPUT_NAME, len(LABELS), len(names)))
    return 0


def main(argv, root=None, run=run_modules, run_parallel=run_workers):
    """Exit code of the command. ``root`` is the tests directory (default: this file's directory); ``run`` is called as
    run(package, parent, names) and ``run_parallel`` as run_parallel(package, parent, groups) (``groups``: the lists of
    names, one per worker, when --workers is above 1); each is replaced only by tests that look at the split without running
    it. Every parameter takes exact types only: a list of str, a str or None, plain functions (TypeError otherwise)."""
    _exact_texts("main", "argv", argv)
    if root is not None:
        _exact_text("main", "root", root)
    for name, seam in (("run", run), ("run_parallel", run_parallel)):
        if type(seam) not in SEAM_TYPES:
            raise TypeError("ci_shards.main: %s must be a plain function (an exact function type), got %s" % (name, type(seam).__name__))
    root = os.path.abspath(root if root is not None else os.path.dirname(__file__))
    if argv[:1] == ["record"]:  # Task CI30.3a: not a shard run; its arguments are its own (see record)
        return record(argv[1:], root=root)
    try:
        count, index, workers = parse(argv)
        if index > count:
            raise Refused("--index %d is past --shards %d" % (index, count))
        package = os.path.basename(root)
        if PACKAGE_NAME.fullmatch(package) is None:
            raise Refused("tests root name %s is not an ASCII package name" % show(package))
        names = list_modules(root)
        if count > len(names):
            raise Refused("--shards %d asks for more shards than the %d test modules; a shard would be empty"
                          % (count, len(names)))
    except Refused as err:
        print("ci_shards: refused: %s" % err, file=sys.stderr)
        return 2
    weights = {name: weight(root, name) for name in names}
    mine = split(weights, count)[index - 1]
    print("ci_shards: shard %d of %d: %d modules, weight %d" % (index, count, len(mine), sum(weights[n] for n in mine)))
    for name in mine:
        print("  %s.%s" % (package, name))
    sys.stdout.flush()
    if workers == 1:
        return run(package, os.path.dirname(root), mine)
    return run_parallel(package, os.path.dirname(root), split({name: weights[name] for name in mine}, min(workers, len(mine))))


if __name__ == "__main__":
    if sys.argv[1:2] == [WORKER]:
        sys.exit(worker(sys.argv[2:]))
    sys.exit(main(sys.argv[1:]))
