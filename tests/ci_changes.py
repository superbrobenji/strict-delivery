"""Task C-a.2 (records stream 30, owner approval 2026-12-14; reuses Task CI30.5): decide whether the docs suite of docs.yml must run.

``strict-delivery.yml`` runs on a pull request when a changed file is left included by its ``on.pull_request.paths`` list (GitHub's
ordered rule: a pattern starting with ``!`` removes the files it matches, any other pattern adds them). When it runs, the docs
suite of ``docs.yml`` is a second run of the same tests, so it may be skipped. This command prints ``suite=false`` only when it is
certain that strict-delivery.yml runs for the pull request (some changed path is included by that list); in every other case it
prints ``suite=true`` (fail closed: the docs suite runs).

    python -m tests.ci_changes --base REF --head SHA

The changed set is read from ``git -C ROOT diff --name-status -z --no-renames <merge-base> <head>``, where the merge base is ``git merge-base <base> <head>``.
The listing is a NUL-terminated run of pairs, a status and a path. Every guard below runs on the whole listing, deleted entries included (GitHub's diff holds
them, so they count toward its 3000-file limit and a deleted name must still be UTF-8); only then are the ``D`` entries dropped, so ``decide`` never reads a
deleted name or the old name of a rename (``--no-renames`` prints it as a ``D``; GitHub's path-filter listing of them is not documented, and a rename is read
by its new name only).
The line ``suite=true`` or ``suite=false`` is printed and appended to the file named by the environment variable GITHUB_OUTPUT by ``_write_output`` below
(its path rows are in tests/test_ci_changes.py). Exit codes: 0 for either value; 1 when the output write is refused (stderr ``ERROR output: <reason>``; the docs job
still runs, its condition is ``!= 'false'``); 2 for a refused argument (stderr ``ci_changes: refused: ...``, before anything runs).

The matcher accepts only the five forms of the paths list (SUPPORTED, each optionally ``!``-prefixed); any other entry makes
``read_patterns`` raise ``ValueError`` naming it, and the command falls back to ``suite=true``. The fallbacks, each with one stderr
line ``ci_changes: suite=true because ...``: any git failure (the command cannot run, a non-zero exit, output that is not a
commit id or not NUL-terminated), an unsupported pattern, a listing that is empty or not whole pairs of status and path, a status
other than exactly A, D, M or T (git prints no R or C under --no-renames; an empty status, a lowercase one or one with a score is refused too), a changed path
(a deleted one too) that is not UTF-8, an unreadable strict-delivery.yml, a listing of more than 3000 entries (deleted ones counted) and a listing in
which every entry is a deletion (nothing is left for ``decide``). GitHub's workflow syntax reference (section "Git diff comparisons",
https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) says: "If the generated diff contains more
than 3,000 files and the files the workflow filter matches are not in the first 3,000" the workflow does not run; so, with more
than 3000 files in the diff (deleted ones included), strict-delivery.yml may not run although a later path is included.

Input domain (row: input -> verdict -> test in tests/test_ci_changes.py):
  1 path x pattern, generated -> equals the model and the hand oracle -> test_matcher_generated
  2 changed sets -> true, false, false, true, true -> test_suite_decision; deleted and renamed-away names unread (D1-D8) -> RealGitTest
  2b 3000 entries -> unchanged; 3001, deleted entries counted -> true and a stderr line -> test_more_than_3000_files_run_the_suite, RealGitTest (E1, E2)
  3 names, generated (spaces, quotes, newline, non-UTF-8, case, pathspec magic) -> exact match; non-UTF-8 true -> test_names_generated
  3b statuses: A, M, T read, D dropped after every guard; any other status refused (generated, E7); a listing not in whole pairs refused (E8)
     -> test_each_status_is_read_or_dropped_as_its_name_decides, test_every_other_status_runs_the_suite, test_a_listing_that_is_not_whole_pairs_runs_the_suite
  4 unsupported patterns -> true and a stderr line naming the entry -> test_unknown_pattern_runs_suite
  5 git failures -> true -> test_git_failure_runs_suite
  6 GITHUB_OUTPUT refused -> exit 1, nothing written -> test_output_refusal_fails_closed
  7 exact types and K1-K3 -> exit 2, 2, refused, literal, true -> test_ci_changes_pc1_and_types
  H1 hardening rows: the one path read from input is GITHUB_OUTPUT (row 6; the writer's own rows are in tests.test_ci_changes).
     The other paths are read from the repository itself (strict-delivery.yml) or are names inside git's own output, never opened."""
import builtins
import os
import re
import stat
import subprocess
import sys

WORKFLOW = ".github/workflows/strict-delivery.yml"
SUPPORTED = ("**", "X/**", "**.md", "X/**.md", "exact")
SPECIAL = "?+[]{}!\\"  # characters of GitHub's filter patterns this matcher does not model: an entry holding one is refused
SPECIAL_RE = re.compile("[" + re.escape(SPECIAL) + "]")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/@+-]{0,199}")  # a ref or sha: ASCII, no leading dash, at most 200 characters
COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
READ_STATUSES = (b"A", b"D", b"M", b"T")  # the statuses git prints under --no-renames (added, deleted, modified, type-changed); any other is refused
GIT_TIMEOUT = 120
USAGE = "usage: python -m tests.ci_changes --base REF --head SHA"
# the errors of the git seam that fail closed: any Exception, and a BaseExceptionGroup (3.11+; the name is absent on 3.9)
SEAM_ERRORS = (Exception,) + ((builtins.BaseExceptionGroup,) if hasattr(builtins, "BaseExceptionGroup") else ())


class _Refused(Exception):
    pass


class _Fallback(Exception):
    pass


def _show(text):
    """``text`` cut to 60 characters and escaped to ASCII, so a long or odd value is never copied whole."""
    return ascii(text[:60]) + ("..." if len(text) > 60 else "")


def _show_output(value):
    """A bounded ASCII form of untrusted text for a message: a str is quoted and escaped once; any other value (an id or a key
    that is not a str) is its ``ascii()`` form, bounded."""
    if type(value) is not str:
        value = ascii(value)
        return value if len(value) <= 80 else value[:80] + "..."
    return ascii(value if len(value) <= 80 else value[:80] + "...")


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
                _show_output(name), _show_output(multiline))
    path = env.get("GITHUB_OUTPUT")
    if path is None:
        return ""
    if "\0" in path or not os.path.isabs(path):
        return "GITHUB_OUTPUT must be an absolute path, got %s" % _show_output(path)
    try:
        raw = os.fsencode(path)
        raw.decode("utf-8")
    except ValueError:  # UnicodeEncodeError (a lone surrogate) and UnicodeDecodeError (a surrogate-escaped byte)
        return "GITHUB_OUTPUT must be valid UTF-8 text (a lone surrogate or a byte that is not UTF-8 is refused), got %s" % _show_output(path)
    names = [name for name in raw.split(b"/") if name]
    if raw.endswith(b"/"):  # (a path of slashes only ends in one too, so ``names`` is never empty below)
        return "GITHUB_OUTPUT must name a file, got %s" % _show_output(path)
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


def _form(entry):
    """(negated, form, stem) of one entry of the paths list; ``form`` is one of SUPPORTED. ValueError naming the entry otherwise."""
    negated = entry.startswith("!")
    body = entry[1:] if negated else entry
    if not body or SPECIAL_RE.search(body):
        raise ValueError("unsupported pattern %s (it is empty or holds one of %s)" % (_show(entry), " ".join(SPECIAL)))
    if body == "**":
        return negated, "**", ""
    if body == "**.md":
        return negated, "**.md", ""
    if "*" not in body:
        return negated, "exact", body
    for form, tail in (("X/**", "/**"), ("X/**.md", "/**.md")):
        stem = body[:-len(tail)]
        if body.endswith(tail) and stem and "*" not in stem:
            return negated, form, stem
    raise ValueError("unsupported pattern %s (a * only as ** alone, **.md, X/** or X/**.md)" % _show(entry))


def _matches(form, stem, path):
    """Does a pattern of ``form`` (``**`` matches any characters, ``/`` and a newline included) match the whole ``path``."""
    if form == "exact":
        return path == stem
    if form.startswith("X/") and not path.startswith(stem + "/"):
        return False
    if form.endswith(".md") and not path.endswith(".md"):
        return False
    return True


def read_patterns(text):
    """The quoted entries of ``on.pull_request.paths`` of the workflow ``text``, as written (a leading ``!`` kept). ValueError naming
    the entry for any entry that is not one of the SUPPORTED forms, a line of the list that is not a quoted entry, and a key of the
    pull_request trigger other than ``types`` and ``paths`` (a ``branches`` or ``paths-ignore`` key would change when it runs)."""
    entries, block = [], ""
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            block = "on" if stripped == "on:" else ""
        elif block == "":
            continue
        elif indent == 2:
            block = "pull_request" if stripped == "pull_request:" else "on"
        elif block != "on" and indent == 4:
            key = stripped.partition(":")[0]
            if key not in ("types", "paths"):
                raise ValueError("unsupported key %s of on.pull_request" % _show(key))
            block = "paths" if key == "paths" else "pull_request"
        elif block == "paths" and indent == 6:
            found = re.fullmatch(r"- '([^']*)'(?:\s+#.*)?", stripped)
            if found is None:
                raise ValueError("unsupported entry of on.pull_request.paths: %s" % _show(stripped))
            _form(found.group(1))
            entries.append(found.group(1))
    return entries


def included(patterns, path):
    """GitHub's ordered rule: is ``path`` left included by the list ``patterns``. A ``!`` pattern removes the files it matches, any
    other pattern adds them, the last pattern that matches decides. ValueError for an unsupported entry."""
    keep = False
    for entry in patterns:
        negated, form, stem = _form(entry)
        if _matches(form, stem, path):
            keep = not negated
    return keep


def decide(changed, patterns):
    """True when the docs suite must run: False only when some path of ``changed`` is included by ``patterns`` (so, only when
    ``changed`` is not empty)."""
    return not any(included(patterns, path) for path in changed)


def _run_git(argv):
    done = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                          timeout=GIT_TIMEOUT)
    return done.returncode, done.stdout


def _call(git, argv):
    """(exit code, stdout bytes) of the git seam, or _Fallback when it raised or returned anything else."""
    try:
        result = git(argv)
    except SEAM_ERRORS as err:
        raise _Fallback("git could not run (%s)" % type(err).__name__)
    if type(result) is not tuple or len(result) != 2 or type(result[0]) is not int or type(result[1]) is not bytes:
        raise _Fallback("git returned a result that is not (exit code, bytes)")
    return result


def _changed(root, base, head, git):
    """The names ``decide`` reads: the added, modified and type-changed paths between the merge base of ``base`` and ``head`` and
    ``head``. Every guard (NUL termination, whole pairs, the status set, UTF-8, an empty listing, the 3000-entry limit) runs on the
    whole ``--name-status -z --no-renames`` listing, deleted entries included, because GitHub's diff holds them; only then are the
    ``D`` entries dropped (a deleted name and the old name of a rename are never read). _Fallback on any git failure or odd output."""
    code, out = _call(git, ["git", "-C", root, "merge-base", base, head])
    if code != 0:
        raise _Fallback("git merge-base failed (exit %d)" % code)
    mergebase = out.rstrip(b"\n").decode("ascii", "replace")
    if COMMIT.fullmatch(mergebase) is None:
        raise _Fallback("git merge-base printed no commit id")
    code, out = _call(git, ["git", "-C", root, "diff", "--name-status", "-z", "--no-renames", mergebase, head])
    if code != 0:
        raise _Fallback("git diff failed (exit %d)" % code)
    if out and not out.endswith(b"\0"):
        raise _Fallback("git diff output is not NUL-terminated")
    fields = out.split(b"\0")[:-1]
    if not fields:
        raise _Fallback("no file changed")
    if len(fields) % 2 != 0:
        raise _Fallback("git diff listed a status without a path or a path without a status")
    entries = list(zip(fields[0::2], fields[1::2]))
    for status, _ in entries:
        if status not in READ_STATUSES:
            raise _Fallback("git diff printed the status %s, which is not one of A, D, M or T" % _show(status.decode("latin-1")))
    try:
        listed = [(status, raw.decode("utf-8")) for status, raw in entries]
    except UnicodeDecodeError:
        raise _Fallback("a changed path is not UTF-8")
    if len(listed) > 3000:
        raise _Fallback("more than 3000 files changed (GitHub's path filter reads only the first 3000)")
    names = [name for status, name in listed if status != b"D"]
    if not names:
        raise _Fallback("no added, modified or type-changed file (every changed file was deleted)")
    return names


def _workflow(root):
    try:
        with open(os.path.join(root, WORKFLOW), "rb") as handle:
            return handle.read().decode("utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise _Fallback("%s cannot be read (%s)" % (WORKFLOW, getattr(err, "strerror", None) or type(err).__name__))


def _parse(argv):
    given = {}
    position = 0
    while position < len(argv):
        name = argv[position]
        if name not in ("--base", "--head"):
            raise _Refused("unknown argument %s; %s" % (_show(name), USAGE))
        if name in given:
            raise _Refused("%s is given twice; %s" % (name, USAGE))
        if position + 1 >= len(argv):
            raise _Refused("%s needs a value; %s" % (name, USAGE))
        given[name] = argv[position + 1]
        position += 2
    for name in ("--base", "--head"):
        if name not in given:
            raise _Refused("%s is required; %s" % (name, USAGE))
        if REF.fullmatch(given[name]) is None:
            raise _Refused("%s needs a ref or sha of ASCII letters, digits and . _ / @ + - (at most 200, the first a letter or "
                           "digit), got %s" % (name, _show(given[name])))
    return given["--base"], given["--head"]


def main(argv, root=None, env=None, git=None):
    """Exit code of the command; see the module docstring. Exact types only (an exact type is accepted, a subclass is refused):
    ``argv`` an exact list of exact str; ``root`` None or an exact str; ``env`` None, ``os.environ`` itself, or an exact dict of
    exact str to exact str; ``git`` None or a callable taking the command list and returning (exit code, stdout bytes). Any other
    value: exit 2 and one ``ci_changes: refused:`` line on stderr, before anything runs."""
    if type(argv) is not list or any(type(item) is not str for item in argv):
        print("ci_changes: refused: argv must be an exact list of exact str (a subclass, a tuple or another type is refused), "
              "got type %s" % _show(type(argv).__name__), file=sys.stderr)
        return 2
    if root is not None and type(root) is not str:
        print("ci_changes: refused: root must be None or an exact str (a subclass, bytes or a path object is refused), got type %s"
              % _show(type(root).__name__), file=sys.stderr)
        return 2
    if env is not None and env is not os.environ and not (
            type(env) is dict and all(type(k) is str and type(v) is str for k, v in env.items())):
        print("ci_changes: refused: env must be None, os.environ itself, or an exact dict of exact str to exact str (a subclass or "
              "another mapping is refused), got type %s" % _show(type(env).__name__), file=sys.stderr)
        return 2
    if git is not None and not callable(git):
        print("ci_changes: refused: git must be None or a callable, got type %s" % _show(type(git).__name__), file=sys.stderr)
        return 2
    try:
        base, head = _parse(argv)
    except _Refused as err:
        print("ci_changes: refused: %s" % err, file=sys.stderr)
        return 2
    root = os.path.abspath(root if root is not None else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env = os.environ if env is None else env
    git = _run_git if git is None else git
    try:
        patterns = read_patterns(_workflow(root))
        suite = decide(_changed(root, base, head, git), patterns)
    except ValueError as err:
        suite = True
        print("ci_changes: suite=true because %s" % err, file=sys.stderr)
    except _Fallback as err:
        suite = True
        print("ci_changes: suite=true because %s" % err, file=sys.stderr)
    line = "suite=%s" % ("true" if suite else "false")
    print(line)
    problem = _write_output(env, [("suite", "true" if suite else "false", False)])
    if problem:
        print("ERROR output: %s" % problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
