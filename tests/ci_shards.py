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

The command line takes no path: the tests directory is this file's own directory. `main(argv, root=..., run=...,
run_parallel=...)` is the seam the tests use to run the same code on fixture trees, and to look at the split without
running it. The unittest discover run this replaces loads the same modules.
"""
import importlib
import os
import re
import stat
import subprocess
import sys
import tempfile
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


def run_modules(package, parent, names):
    """Load and run ``package``.<name> for each name (``parent`` holds the package); 0 only on success with tests run."""
    added = parent not in sys.path
    if added:
        sys.path.insert(0, parent)
    broken = []
    try:
        importlib.invalidate_caches()
        loader, suite = unittest.TestLoader(), unittest.TestSuite()
        for name in names:
            try:  # an ImportError becomes a failing test; any other error at import (a syntax error) is caught here
                suite.addTests(loader.loadTestsFromName("%s.%s" % (package, name)))
            except Exception:  # noqa: BLE001 - reported and counted, the other modules still run
                print("ci_shards: module %s did not load:" % name, file=sys.stderr)
                traceback.print_exc()
                broken.append(name)
        result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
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
        command = [sys.executable, "-m", "unittest", "-v"] + ["%s.%s" % (package, name) for name in group]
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
    sys.exit(main(sys.argv[1:]))
