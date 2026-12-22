"""Policy of the Bash hook (Task 3b.2, standard library only): the text refusals that run first on every command, the
alias-aware git words, the git writes and their target check, and the refusals of a git commit.

Every text check folds ASCII letters only and reads the raw text AND the space-joined quote-removed words of
``shellscan.scan`` (controller ruling R1), so ``--no""-verify`` and ``deci""de`` do not hide a word. No ``str.lower``,
``casefold``, ``isprintable`` or any Unicode database call is made here, so the verdicts do not depend on the interpreter's
Unicode database (decision CD6). The reasons are fixed texts that state the way out (ruling R2) and never echo the
command. ``commit_refusals`` takes a ``Policy`` already built for the TARGET root (``pre_bash`` calls ``target_root``
first and builds that policy from the root it returns, decision CD2); ``git_call`` reads the git words once for both.
"""
from __future__ import annotations

import dataclasses
import inspect
import os
import re
import types
import urllib.parse
from typing import Callable, Mapping, Optional

from gates.lib import config, gitinfo, prbody, shellscan, worktrees
from gates.lib.merge import agent_may_merge
from gates.lib.result import GateError, Result, safe_text

COMMIT_WORDS = ("commit",)
PUSH_WORDS = ("push",)
MERGE_WORDS = ("merge", "pull")
# The git subcommands that write by name (ruling (3b)); branch, checkout and switch write by option (WRITE_OPTIONS).
GIT_WRITES = ("commit", "push", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset", "update-ref",
              "tag", "stash", "worktree", "symbolic-ref", "replace", "filter-branch", "pack-refs", "gc", "fast-import",
              # F-20261210 (part 2c, finding 2): the rest of the `git help -a` list (2.50.1) that writes a ref in every form: a
              # push by another name, the importers, the GUIs of commit and push (man page sentence in the W1 table of the
              # tests), and the command that runs a git command in each repository of a list.
              "send-pack", "quiltimport", "archimport", "cvsimport", "cvsserver", "p4", "gui", "citool", "for-each-repo")
# F-20261129-idtw (probe: each candidate in a temporary repository, the refs, packed-refs, HEAD and logs before and after): the six
# last names above write a ref in every form (symbolic-ref HEAD x, replace A B, filter-branch, pack-refs, gc, fast-import). These
# subcommands write a ref or the reflog only in the forms named here (``git notes list``, ``reflog show``, ``remote -v`` write
# nothing): a word of the arguments that is one of the actions makes the command a write (``is_git_write``), and, in a text that is
# not one plain command, the subcommand token followed by an action token (``_views_indicated``).
WRITE_ACTIONS = {
    "notes": ("add", "append", "copy", "edit", "merge", "remove", "prune"),
    "reflog": ("delete", "expire", "drop"),
    "remote": ("add", "rename", "remove", "rm", "prune", "set-head", "update"),
    "bisect": ("start", "good", "bad", "new", "old", "skip", "reset", "run", "replay"),
    "maintenance": ("run",),
    # F-20261210 (part 2c, finding 2; probe: scratch probe_w1.py against real git 2.50.1): `submodule add` writes the refs of
    # the new module under .git/modules, `update` checks out in each module, `foreach` runs any command, `deinit` and
    # `absorbgitdirs` move the module's git directory; `scalar run` is `maintenance run` (prefetch refs, pack-refs, gc); `hook
    # run` runs any hook; `reflog drop` (2.50) is `reflog delete` for a whole reflog.
    "submodule": ("add", "update", "foreach", "deinit", "absorbgitdirs"),
    "scalar": ("run",),
    "hook": ("run",),
}
# F-20261210-m3ru, F-20261210-fu89 (part 2c, findings 3 and 4): the subcommands that name their action in the first word that is
# no option, where the actions are not all listable (``bisect`` takes terms the user chooses, ``refs`` grows a subcommand per
# release, ``svn`` has one per Subversion command): a write unless that word is one of the read-only ones (fail closed; no
# word at all, ``git refs`` and ``git bisect --help``, is usage text). Read-only members: ``bisect log``, ``visualize``,
# ``view``, ``terms``, ``help``; ``refs verify``, ``list``, ``exists`` (2.50.1 lists ``migrate`` and ``verify``); ``svn`` the
# subcommands that only print (man page sentences in the W1 table of the tests).
WRITE_UNLESS = {
    "bisect": ("log", "visualize", "view", "terms", "help"),
    "refs": ("verify", "list", "exists"),
    "svn": ("info", "log", "blame", "find-rev", "propget", "proplist", "show-externals", "show-ignore", "help"),
}
# Per subcommand: short option letters and long option names that create, move, copy, delete or force a ref (plan
# :3336, decision Q4: plus track, orphan and detach; a short cluster holding a letter and a unique long prefix count).
WRITE_OPTIONS = {
    "branch": ("cCmMdDft", ("copy", "move", "delete", "force", "track")),
    "checkout": ("bBft", ("force", "track", "orphan", "detach")),
    "switch": ("cCftd", ("create", "force-create", "force", "discard-changes", "track", "orphan", "detach")),
}
INHERITED_GIT_ENV = ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE")
HOME_NAMES = ("home", "xdg_config_home")
_BINDERS = ("export", "unset", "declare", "typeset", "readonly", "local", "read", "mapfile", "readarray", "getopts",
            "for", "select")
_ASSIGN_TARGET = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")
_ENV_NAMES = tuple(sorted(shellscan._ALLOW))
_OK_OPTIONS = ("--no-pager", "-P")
_VALUE_OPTIONS = ("-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--attr-source")
# R11 (F-20261216-5w6c): git's global options as git 2.50.1's git(1) OPTIONS lists them, in the three kinds ``_c_step`` reads: no
# value (consumes nothing), a value in the next word (``-C`` and ``_VALUE_OPTIONS``), and the long options that also take their
# value after ``=`` (``--exec-path`` takes it only there and is also a no-value option; ``--list-cmds`` only there). Any other
# option word is unknown to this reader (a newer or older git, a misspelling): the run stays open to the end of the view.
_NO_VALUE_OPTIONS = frozenset(("-v", "--version", "-h", "--help", "--exec-path", "--html-path", "--man-path", "--info-path",
                               "-p", "--paginate", "-P", "--no-pager", "--bare", "--no-replace-objects", "--no-lazy-fetch",
                               "--no-optional-locks", "--no-advice", "--literal-pathspecs", "--glob-pathspecs",
                               "--noglob-pathspecs", "--icase-pathspecs"))
_SEPARATE_VALUE_OPTIONS = frozenset(("-C",) + _VALUE_OPTIONS)
_EQUALS_OPTIONS = frozenset(o for o in _VALUE_OPTIONS if o[:2] == "--") | {"--exec-path", "--list-cmds"}
_N_SHORT_VALUES = "mFcCt"
_N_LONG_VALUES = ("message", "file", "author", "date", "template", "reuse-message", "reedit-message", "fixup",
                  "squash", "cleanup", "pathspec-from-file", "trailer")
_LOWER = shellscan._LOWER
_TOKEN = shellscan._TOKEN_CLASS
_SEPARATORS = frozenset(";&|\n()")
_WAY = "run it with the ! prefix if you must, or ask the owner"
_BANG = "the human can run the command with the ! prefix"
_ASCII_ALNUM = frozenset("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
_NOT_UTF8 = "git status --porcelain gave output that is not valid UTF-8"  # gitinfo._text's error for the unstaged paths
UNSTAGED_REASON = "tracked file has unstaged changes; stage it or stash it, so the gates read the tree being committed"


# Row A2 (R6a-2, controller decision 04:36): ``callable()`` is False for a ``staticmethod`` object on 3.9 and True on 3.10 and
# later (a ``classmethod`` object is False on both), so a ``staticmethod`` or ``classmethod`` object, or a subclass of either, is
# refused as "must be callable" on every interpreter, with the same text, before the arity check (``Policy.state_access`` and
# ``commit_refusals``' ``run_gates``).
_CALLABLE_WRAPPERS = (staticmethod, classmethod)


def _function_of_no_arguments(fn) -> bool:
    """Row F4d-3 (ET25's accepted column "a callable of no arguments", R4d-3 ruling): a Python function
    (``types.FunctionType``) or a method of one (``types.MethodType`` whose ``__func__`` is a ``types.FunctionType``), each
    exact, whose signature binds no arguments. A builtin, a class, a ``functools.partial`` and a callable object are
    refused, so the verdict is the same on 3.9 and 3.13 (``inspect.signature(print)`` is unreadable on 3.9 only). Row U1
    (F-20261128-b4pm, V1 narrowing as in ``_function_of_one_argument``): a function that carries one of
    ``_SIGNATURE_SOURCES`` is refused too, since inspect reads those in place of its code, differently on 3.9 and 3.13."""
    target = fn.__func__ if type(fn) is types.MethodType else fn
    if type(target) is not types.FunctionType:
        return False
    if any(hasattr(target, name) for name in _SIGNATURE_SOURCES):   # row U1 (F-20261128-b4pm)
        return False
    try:
        inspect.signature(fn).bind()
    except (TypeError, ValueError):
        return False
    return True


_SIGNATURE_SOURCES = ("__signature__", "__wrapped__", "_partialmethod", "__partialmethod__")


def _function_of_one_argument(run) -> bool:
    """Row F4d-3r (ET31's accepted column "a callable taking one `str` and returning `Result`", R4d-3 ruling): a Python
    function or a method of one, each exact, whose signature binds one positional argument; the ``Result`` is read after
    the call, as before. A function that carries one of ``_SIGNATURE_SOURCES`` is refused too (V1 narrowing): inspect
    reads those attributes in place of the function's own code, and differently on 3.9 and 3.13 (a ``__signature__``
    str, ``_partialmethod`` against ``__partialmethod__``, a ``__wrapped__`` chain to ``print``)."""
    func = run.__func__ if type(run) is types.MethodType else run
    if type(func) is not types.FunctionType or any(hasattr(func, name) for name in _SIGNATURE_SOURCES):
        return False
    try:
        inspect.signature(run).bind(None)
    except (TypeError, ValueError):   # no one-argument binding, or (a method of no parameter) an unreadable signature
        return False
    return True


@dataclasses.dataclass(frozen=True)
class Policy:
    root: str
    cfg: Optional[dict]
    cfg_error: Optional[str]
    env: Mapping
    aliases: dict
    branch: Optional[str]
    base: str
    agent_key: str
    cwd: str
    state_access: Callable

    def __post_init__(self) -> None:
        """Rows ET20-ET25 (Q-RS4-1 (A), CDP6): every field's exact type; ``env`` is the one named exception (T:101 PO7:
        a ``dict``, a ``dict`` subclass or a read-only ``types.MappingProxyType``). Rows F4d-2, F4d-3 and F4d-5: a
        non-empty ``agent_key`` (ET10's verdict), a ``state_access`` of no arguments, and no assignment after this."""
        for name in ("root", "cwd"):
            value = getattr(self, name)
            if type(value) is not str or not os.path.isabs(value):
                raise TypeError("Policy.%s must be a str" % name)
        if self.cfg is not None and type(self.cfg) is not dict:
            raise TypeError("Policy.cfg must be None or a dict")
        for name in ("cfg_error", "branch"):
            value = getattr(self, name)
            if value is not None and type(value) is not str:
                raise TypeError("Policy.%s must be None or a str" % name)
        if not isinstance(self.env, dict) and type(self.env) is not types.MappingProxyType:
            raise TypeError("Policy.env must be a dict or a read-only mapping")
        _check_aliases(self.aliases)
        for name in ("base", "agent_key"):
            if type(getattr(self, name)) is not str:
                raise TypeError("Policy.%s must be a str" % name)
        if self.agent_key == "":   # row F4d-2 (R4d-2)
            raise TypeError("Policy.agent_key must be a non-empty str")
        if isinstance(self.state_access, _CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13
            raise TypeError("Policy.state_access must be callable")
        if not callable(self.state_access):
            raise TypeError("Policy.state_access must be callable")
        if not _function_of_no_arguments(self.state_access):   # row F4d-3 (R4d-3)
            raise TypeError("Policy.state_access must be a function or method of no arguments")


def _fold(text: str) -> str:
    return text.translate(_LOWER)


def _views(text: str) -> list:
    """The raw text and the space-joined quote-removed words (ruling R1), each ASCII-folded."""
    return [_fold(text), _fold(" ".join(shellscan.scan(text).words))]


def _runs(text: str) -> list:
    """The tokens of ``text``: maximal runs of ``[0-9A-Za-z_-]``."""
    out = []
    cur = []
    for ch in text:
        if ch in _TOKEN:
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur = []
    if cur:
        out.append("".join(cur))
    return out


def _path_runs(text: str) -> list:
    """Like ``_runs``, but a run that touches a ``/`` (a component of a path, as in the value ``/home/u``) is the one-character
    token ``/``: it keeps its place and names no variable (F-20261221-zerofail)."""
    out = []
    start = -1
    for at in range(len(text) + 1):
        inside = at < len(text) and text[at] in _TOKEN
        if inside and start < 0:
            start = at
        elif not inside and start >= 0:
            path = (start > 0 and text[start - 1] == "/") or text.startswith("/", at)
            out.append("/" if path else text[start:at])
            start = -1
    return out


def _segments(view: str) -> list:
    """The token lists of the simple commands of one folded view (cut at ``; & | newline ( )``), path components apart."""
    out = []
    cur = []
    for ch in view:
        if ch in _SEPARATORS:
            out.append(_path_runs("".join(cur)))
            cur = []
        else:
            cur.append(ch)
    out.append(_path_runs("".join(cur)))
    return out


def _home_moved(view: str) -> bool:
    """Whether the folded ``view`` moves ``HOME`` or ``XDG_CONFIG_HOME``. Linear in the length of ``view`` (rows TX53,
    PB5, F-20261126-mqie): no slice of the text or of the tokens after the current one is made per occurrence or token."""
    for name in HOME_NAMES:
        at = view.find(name)
        while at >= 0:
            before = view[at - 1] if at > 0 else ""
            end = at + len(name)
            if before not in _TOKEN and (view.startswith("=", end) or view.startswith("+=", end)) and before != "$":
                return True
            at = view.find(name, at + 1)
    for seg in _segments(view):
        # One pass from the right: what the tokens after the current one hold (a name of HOME_NAMES; for ``env`` also a
        # ``-uNAME`` of it; for ``printf`` whether the first ``-v`` after it is followed by a name of HOME_NAMES).
        name_after = env_after = printf_after = False
        for n in range(len(seg) - 1, -1, -1):
            tok = seg[n]
            if (tok in _BINDERS and name_after) or (tok == "printf" and printf_after) or (tok == "env" and env_after):
                return True
            if tok in HOME_NAMES:
                name_after = env_after = True
            elif tok.startswith("-u") and tok[2:] in HOME_NAMES:
                env_after = True
            if tok == "-v":
                printf_after = n + 1 < len(seg) and seg[n + 1] in HOME_NAMES
    return False


def text_refusals(text: str, agent_id: Optional[str] = None) -> list:
    """The FAIL lines of the text checks (no config needed), in the order no-verify, hooks-path, git-config-env, home,
    decide; each id at most once. Every check also reads the nested texts of a shell operand (``_nested_views``, F-20261129-dgha for no-verify,
    F-20261210-m87c for the others: a split spelling inside the operand has the plain spelling's line)."""
    shellscan._check_str(text, "text")
    if agent_id is not None and (type(agent_id) is not str or agent_id == ""):   # row ET10
        raise TypeError("agent_id must be None or a non-empty str")
    out = []
    nested = [_fold(view) for pair in _nested_views(text)[0] for view in pair]   # F-20261129-dgha: `bash -c 'git commit --no""-verify'`
    if any(t.startswith("--no-v") for v in nested for t in _runs(v)):
        out.append("FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; "
                   "the human can run the command with the ! prefix")
    views = nested   # F-20261210-m87c (part 2c): the other checks read the nested texts too, as the no-verify check does (the first pair is the outer text's two views)
    if any("hookspath" in v for v in views):
        out.append("FAIL hook.bash.bypass.hooks-path: core.hooksPath is refused; the human can run the command with "
                   "the ! prefix")
    if any("git_config_" in v or "--config-env" in v for v in views):
        out.append("FAIL hook.bash.bypass.git-config-env: GIT_CONFIG_* and --config-env are refused; the human can "
                   "run the command with the ! prefix")
    if any(_home_moved(v) for v in views):
        out.append("FAIL hook.bash.bypass.home: moving HOME or XDG_CONFIG_HOME is refused; the human can run the "
                   "command with the ! prefix")
    if agent_id is not None and any("decision" in v and any(t in ("decide", "withdraw") for t in _runs(v))
                                    for v in views):
        out.append("FAIL hook.bash.decide: decisions decide and withdraw come only from the human, who runs them with "
                   "the ! prefix, or from the main session recording the owner's exact words (spec §7.1)")
    return out


def _check_aliases(aliases: object) -> dict:
    if type(aliases) is not dict:
        raise TypeError("aliases must be a dict")
    for k, v in aliases.items():
        if type(k) is not str or type(v) is not str:
            raise TypeError("aliases must map str to str")
    return aliases


def _words_of(text: str) -> set:
    return {w for w in COMMIT_WORDS + PUSH_WORDS + MERGE_WORDS if shellscan.token_in(text, w)}


# Owner answer Q-HK6-1 (a) (F-20261128-pqc4, R4-1): "RULE-A judges each `-c` operand recursively, so a git write inside it
# is refused as in plain text; nothing allowed today becomes allowed." Controller decisions D1 (the nested texts), D2 (the
# depth bound: the outer text is depth 0; a text at this depth that holds one more is refused, fail closed), N7 (the
# effective words read them too), D9 (ANSI-C quoting in a nested text), D10 (watch, parallel) and D11 (a shell reading stdin).
NESTED_C_DEPTH = 4
_COMMAND_ENDS = frozenset((";", ";;", "&&", "||", "|", "|&", "&", "(", ")", "\n"))   # shellscan's operators ending a command
_SPLIT_STRING = "split-string"
_JOINERS = ("eval", "watch", "parallel")   # D1, D10: their words, space-joined, are one command text
# D11 (replaces D10's wrapper list): a shell word (a D1 shell by basename, or "$SHELL") at any position of a simple command,
# after any prefix (the prefixes are an open set: nice, timeout, stdbuf, time, chrt, ionice, setsid, ...); the redirections
# (their target is no script operand); the shell options taking a value. Fix round 7a, decision 11 (R6b-3): ``_SHELLS`` keeps
# its ten members, five more than D1's names (bash, sh, zsh, dash, ksh): narrowing it would newly accept ``git log | fish``;
# ``git log | grep fish`` is D11's accepted cost (fail closed), pinned by R7ShellsTest.
_SHELLS = frozenset(("bash", "sh", "zsh", "dash", "ksh", "mksh", "ash", "fish", "csh", "tcsh"))
_SHELL_VARIABLES = ("$SHELL", "${SHELL}")
_REDIRECTS = frozenset(("<", ">", ">>", "<<", "<<<", "<<-", "<>", "<&", ">&", ">|", "&>", "&>>"))
_SHELL_VALUE_OPTIONS = frozenset(("-o", "-O", "+o", "+O", "--rcfile", "--init-file"))


def _operands(words: tuple) -> list:
    """The nested texts one level below a text whose quote-removed words are ``words`` (decision D1), one simple command
    at a time: every word after a single-dash option word holding ``c`` or ``S`` (and the rest of that word after its
    ``S``: ``env -S'...'``), every word after a ``--`` word naming a prefix of ``--split-string`` (and its ``=`` value), the
    space-joined words after ``eval``, ``watch`` or ``parallel`` (decision D10). The first of these in a command takes the
    rest of it. One pass over the words."""
    out: list = []
    armed = False
    joined = None
    for word in words + (";",):
        if word in _COMMAND_ENDS:
            if joined is not None:
                out.append(" ".join(joined))
            armed, joined = False, None
        elif joined is not None:
            joined.append(word)
        elif armed:
            out.append(word)
        elif word in _JOINERS:
            joined = []
        elif word[:1] == "-" and word[1:2] != "-":
            armed = "c" in word or "S" in word
            if "S" in word:
                out.append(word[word.index("S") + 1:])
        elif word[:2] == "--":
            name, _eq, value = word[2:].partition("=")
            if name and _SPLIT_STRING.startswith(name):
                armed = True
                out.append(value)
    return out


_DIGITS = frozenset("0123456789")


_ASCII_FOLD = {code: code + 32 for code in range(65, 91)}   # `A`-`Z` to `a`-`z` only: no ``str.lower``, no Unicode database call (CD6)


def _stdin_path(word: str) -> bool:
    """Rows K1, SP (F-20261129-kdtx, F-20261211-ky9a, -jf9g; controller decisions, fail closed): whether ``word`` (quote-removed by
    the scanner), with every run of ``/`` collapsed to one, may name stdin, so the shell may read its script from stdin: it holds a
    ``..`` segment (absolute or relative: ``/tmp/../dev/stdin``, ``x/../../dev/stdin``), or it is absolute and holds a ``.`` segment
    (``/./dev/stdin``), or its ASCII case-fold starts with ``/dev/`` or ``/proc/`` (``/dev/stdin``, ``/dev/fd/0``,
    ``/proc/self/fd/0`` and their ``//``, ``/./``, ``/../`` and ``$$`` spellings; ``/DEV/stdin`` on a case-insensitive volume). A
    relative word whose only dot segments are ``.`` (``./run.sh``) cannot leave the working directory and keeps its verdict. A
    symlink that reaches ``/dev/stdin`` is a stated limit (no listing of files, plan :3792)."""
    path = re.sub("/+", "/", word)
    parts = path.split("/")
    if ".." in parts or (path[:1] == "/" and "." in parts):   # row SP: a climb, or a dot segment of an absolute path
        return True
    return path.translate(_ASCII_FOLD).startswith(("/dev/", "/proc/"))   # row SP: a case-insensitive volume


_RUN_TIME = frozenset("$`*?[{~")   # `$` also stands for ANSI-C and locale quoting: the scanner removes the quotes and keeps the `$`


_OPENERS = ("=(", "<(", ">(")   # process substitution (``=(`` is zsh's): the scanner splits an unquoted one into its first character and `(`


# Row SC (F-20261212-sxiu, controller decision 2026-12-12 17:44): the quote-removed words that change the working directory of
# the shell that runs them: bash's and zsh's `cd`, `pushd`, `popd` and zsh's `chdir` (its other name of `cd`); any such word of
# a text, in any position and at any nesting level, counts (fail closed: the hook does not track the working directory).
_CHDIR_WORDS = frozenset(("cd", "pushd", "popd", "chdir"))


def _run_time(word: str) -> bool:
    """Row S1 (F-20261210-4tcy, controller decision): whether ``word`` (quote-removed by the scanner) is no literal word: it
    holds a parameter, command or arithmetic expansion, a backtick, a glob character, a brace, a tilde, or the ``$`` of ANSI-C
    or locale quoting, so bash may make it ``/dev/stdin`` only at run time. Row PS (F-20261211-nz23, controller decision): a
    word that starts with a process-substitution opener (``=(``, ``<(``, ``>(``) is one too. Row EQ (F-20261211-nz23, controller
    decision 2026-12-11 23:01): so is a word that starts with ``=``, zsh's equals expansion (``=cat`` is the path of ``cat`` on
    ``$PATH``); the scanner removes quotes, so a quoted ``'=cat'`` is read as ``=cat`` (fail closed). A ``=`` that is not the
    first character (``a=b``) is none. After a stdin shell such a word gets the line a ``/dev/stdin`` operand gets (fail
    closed). No Unicode database call (decision CD6)."""
    if word[:1] == "=":   # row EQ: zsh's equals expansion `=cat`, `=stdin`, `=`, `==x`
        return True
    if word.startswith(_OPENERS):   # row PS: a quoted word is kept whole by the scanner
        return True
    return any(ch in _RUN_TIME for ch in word)


def _no_operand(word: str, ahead: str) -> bool:
    """Row U2 (U-2, decision 11): whether ``word``, after a shell word, is no provable script operand: the scanner splits ``2>&1``
    into ``2``, ``>&`` and ``1``, so a word of ASCII digits just before a redirection (``ahead``, the next word) is its file
    descriptor, and the shell is read as one that reads stdin (fail closed). A word that only expands at run time, ``{name}``
    (bash's variable form of a descriptor) included, is no operand either: ``_run_time`` (row S1) refuses it first. No Unicode
    database call (decision CD6)."""
    return ahead in _REDIRECTS and bool(word) and _DIGITS.issuperset(word)


def _after_shell(state: tuple, word: str, ahead: str, moved: bool) -> tuple:
    """Decision D11: the ``(skip, operand, forced)`` state of the words after a shell word, one ``word`` further (``ahead``
    is the word after it): ``skip``: this word is a redirection's target or the value of a ``_SHELL_VALUE_OPTIONS`` option
    (it is no script operand); ``operand``: a single-dash ``c`` option or a script operand was seen (not a file-descriptor
    number of a redirection: ``_no_operand``); ``forced``: an ``s`` option was
    seen, or (rows K1, S1) a word that may name stdin (``_stdin_path``) or may become a path only at run time
    (``_run_time``: F-20261210-4tcy) came before any operand, or (row SC, F-20261212-sxiu, controller decision 2026-12-12 17:44)
    a relative word (no leading ``/``) came before any operand in a text that may change the working directory (``moved``:
    ``_CHDIR_WORDS``): the hook does not track the working directory, so such a word may name stdin (fail closed)."""
    skip, operand, forced = state
    if skip:
        return False, operand, forced
    if word in _REDIRECTS:
        return True, operand, forced
    if word[:1] in ("-", "+"):
        return word in _SHELL_VALUE_OPTIONS, operand or ("c" in word and word[:2] != "--"), forced or "s" in word
    if moved and word[:1] != "/" and not operand:   # row SC: `cd /dev && ... | bash stdin` (the script is relative to the new directory)
        return False, operand, True
    if (_stdin_path(word) or _run_time(word)) and not operand:   # rows K1, S1: the script operand may name stdin (now or at run time)
        return False, operand, True
    if _no_operand(word, ahead):   # row U2
        return False, operand, forced
    return False, True, forced


def _shell_word(word: str) -> bool:
    """Decision D11: whether ``word`` is a shell: a D1 shell by basename (``_SHELLS``) or ``_SHELL_VARIABLES``. An
    assignment ``NAME=value`` (no ``/`` before its first ``=``) is none: ``SHELL=/bin/bash git status`` is judged as it was
    when D10's code skipped assignments (the existing G1 cells pin it); ``/tmp/a=b/bash`` is a path and a shell."""
    name, equals, _value = word.partition("=")
    return not (equals and "/" not in name) and (_basename(word) in _SHELLS or word in _SHELL_VARIABLES)


def _stdin_shell(words: tuple, moved: bool) -> bool:
    """Decision D11: whether a simple command of ``words`` runs a shell that reads its commands from stdin: a ``_shell_word``
    at any position, after any prefix, with no single-dash ``c`` option and no script operand after it (a redirection's
    target and a ``_SHELL_VALUE_OPTIONS`` value are none; neither is a file-descriptor number before a redirection nor a
    word that may become a path only at run time, row S1, ``_run_time``, nor, when ``moved``, a relative word, row SC), or
    with an ``s`` option after it. Each shell word of the command starts one state of ``_after_shell``; equal states merge,
    so the pass is linear."""
    states: set = set()
    padded = words + (";",)
    for at, word in enumerate(padded):
        if word in _COMMAND_ENDS:
            if any(forced or not operand for _skip, operand, forced in states):
                return True
            states = set()
        else:
            states = {_after_shell(state, word, padded[at + 1], moved) for state in states}
            if _shell_word(word):
                states.add((False, False, False))
    return False


def _ansi_escape(text: str) -> bool:
    """Decision D9: whether ``text`` holds ANSI-C quoting ``$'`` with a backslash after it (not decoded: fail closed)."""
    at = text.find("$'")
    return at >= 0 and text.find("\\", at) >= 0


def _nested_views(text: str, extended: bool = True) -> tuple:
    """``(views, refused, stdin)``: the two views (the raw text, its space-joined quote-removed words; ruling R1) of ``text``
    and of each nested text down to depth ``NESTED_C_DEPTH`` (each text scanned once, decision D4); ``refused``: a text at
    that depth holds one more (decision D2), or a text with a nested text holds ANSI-C quoting with a backslash (decision
    D9); ``stdin``: a text runs a shell reading stdin (decision D11; row SC: when a text at any level holds a ``_CHDIR_WORDS``
    word, a relative script word of every text counts as one that may name stdin). When ``stdin`` holds (row U1, F-20261129-yfwb: a
    ``git`` token split inside the quotes of the text the shell reads), each word of any of those texts that holds a quote
    or a backslash is also judged as a text of its own: its two views are added (a word with neither adds nothing the
    views of its text do not hold). ``extended`` False leaves those added views out (F-20261210-p6q5: the views of the text's own
    words, as 8c9e41c read them)."""
    views: list = []
    quoted: list = []
    scanned: list = []   # the words of each text, for the stdin reading after the loop (row SC: a directory word at any level counts)
    level = [text]
    refused = False
    for _depth in range(NESTED_C_DEPTH + 1):
        below: list = []
        for one in level:
            words = shellscan.scan(one).words
            scanned.append(words)
            views.append((one, " ".join(words)))
            quoted.extend(word for word in words if any(ch in word for ch in "\"'\\"))
            nested = _operands(words)
            refused = refused or (bool(nested) and _ansi_escape(one))
            below.extend(nested)
        level = below
    moved = any(not _CHDIR_WORDS.isdisjoint(words) for words in scanned)
    stdin = any(_stdin_shell(words, moved) for words in scanned)
    if stdin and extended:   # row U1 (U-1): a stdin shell reads what its feed holds, so each word that holds a quote or a backslash is a text
        views.extend((word, " ".join(shellscan.scan(word).words)) for word in quoted)
    return views, refused or bool(level), stdin


def effective_words(text: str, aliases: dict) -> set:
    """The whole-token ``commit``, ``push``, ``merge`` and ``pull`` words of ``text`` that count (decisions Q2, R1): only
    when ``text`` also holds a ``git`` token (ASCII-folded); an alias name after it adds the words of its expansion
    (chains followed, cycles end), and an alias that starts with ``!`` adds ``commit``, ``push`` and ``merge``."""
    shellscan._check_str(text, "text")
    _check_aliases(aliases)
    return _effective_words(text, aliases, True)


def _effective_words(text: str, aliases: dict, extended: bool) -> set:
    """``effective_words`` of a checked ``text``; ``extended`` False reads the views of the text's own words only (the views
    ``_nested_views`` computes without row U1's per-word views)."""
    found: set = set()
    for raw in [view for pair in _nested_views(text, extended)[0] for view in pair]:   # Q-HK6-1 (a), decision N7: nested texts too
        toks = _runs(_fold(raw))
        if "git" not in toks:
            continue
        found |= _words_of(raw)
        seen: set = set()
        todo = [t for t in toks[toks.index("git") + 1:] if t in aliases]
        while todo:
            name = todo.pop()
            if name in seen:
                continue
            seen.add(name)
            expansion = aliases[name]
            if expansion.startswith("!"):
                found |= set(COMMIT_WORDS + PUSH_WORDS + MERGE_WORDS[:1])
                continue
            # R2-3: an expansion is read through both views as the command text is (ruling R1): `com""mit` holds `commit`
            for seen_view in (expansion, " ".join(shellscan.scan(expansion).words)):
                found |= _words_of(seen_view)
                todo.extend(t for t in _runs(_fold(seen_view)) if t in aliases)
    return found


def _basename(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def _option_word(word: str) -> str:
    return word.split("=", 1)[0]


def is_git_write(sub: str, args) -> bool:
    """Whether the git subcommand ``sub`` (exact, case-sensitive; already alias-resolved) with ``args`` is a write.
    A ``sub`` that is not a ``str``, or ``args`` holding a non-``str`` word, raises ``TypeError``; an empty ``sub``
    raises ``GateError`` (the table's row GW13: a callable never receives them, the refusal is the fail-closed reading)."""
    if type(sub) is not str:
        raise TypeError("subcommand must be a str")
    if sub == "":
        raise GateError("an empty git subcommand")
    if type(args) is not list or any(type(word) is not str for word in args):   # row ET14
        raise TypeError("git words must be a list of str")
    if sub in GIT_WRITES:
        return True
    if sub in WRITE_ACTIONS and any(word in WRITE_ACTIONS[sub] for word in args):   # F-20261129-idtw: a write only in the forms that name an action
        return True
    if sub in WRITE_UNLESS:   # F-20261210-m3ru, -fu89: the first word that is no option names the action; a read-only one is no write
        first = next((word for word in args if word[:1] != "-"), None)
        return first is not None and first not in WRITE_UNLESS[sub]
    if sub in WRITE_ACTIONS:
        return False
    if sub not in WRITE_OPTIONS:
        return False
    letters, longs = WRITE_OPTIONS[sub]
    for word in args:
        if word.startswith("--"):
            name = _option_word(word)[2:]
            if name and any(long.startswith(name) for long in longs):
                return True
        elif word.startswith("-") and len(word) > 1 and any(ch in letters for ch in word[1:]):
            return True
    return False


@dataclasses.dataclass(frozen=True)
class GitCall:
    """What the words of one plain command say about git: ``lines`` of steps 2-4 (not-git, index, target, global
    options), the ``-C`` directory, the alias-resolved subcommand and its words."""
    lines: list
    argv_C: Optional[str]
    sub: Optional[str]
    args: list
    expansion_words: list
    expansions: list = dataclasses.field(default_factory=list)  # the alias values followed, in order (R1-3)
    env_refused: bool = False  # the ``env`` wrapper was refused: an option, an operand off the allow-list, or a name that is
    #                            not ASCII (U1, F-20261126-ej5r); its not-git line stands for a git write too

    def __post_init__(self) -> None:
        """Row F4d-1c (R4d-1): every field's exact type, as each construction in ``git_call`` passes it; row F4d-5b: no
        assignment after this."""
        for name in ("lines", "args", "expansion_words", "expansions"):
            value = getattr(self, name)
            if type(value) is not list or any(type(word) is not str for word in value):   # row F4d-1c
                raise TypeError("GitCall.%s must be a list of str" % name)
        for name in ("argv_C", "sub"):
            value = getattr(self, name)
            if value is not None and type(value) is not str:   # row F4d-1c
                raise TypeError("GitCall.%s must be None or a str" % name)
        if type(self.env_refused) is not bool:   # row F4d-1c
            raise TypeError("GitCall.env_refused must be a bool")


def _env_unwrap(argv: tuple, lines: list) -> tuple:
    """``(argv after env, operands, refused)``: ``-i``, ``-u NAME`` and ``NAME=V`` only; other options and other names are
    refused (one level); ``refused`` is true for an option, an operand off the allow-list and an operand-shaped word
    (``NAME=V``, ``NAME`` not an ASCII identifier) that is not accepted."""
    n = 1
    operands = []
    while n < len(argv):
        word = argv[n]
        if word == "-i":
            n += 1
        elif word == "-u" and n + 1 < len(argv) and not operands:
            n += 2
        elif word.startswith("-"):
            lines.append("FAIL hook.bash.not-git: env option %s is refused; %s" % (safe_text(_option_word(word)), _WAY))
            return (), operands, True
        elif "=" in word and word[0] != "=" and all(ch in _ASCII_ALNUM or ch == "_" for ch in word.split("=", 1)[0]):
            name = word.split("=", 1)[0]  # ASCII only: no Unicode-database call (CD6, V2d)
            if name not in _ENV_NAMES:
                lines.append("FAIL hook.bash.not-git: env operand %s is refused; %s" % (safe_text(name), _WAY))
                return (), operands, True
            operands.append(name)
            n += 1
        else:
            return argv[n:], operands, "=" in word and word[0] != "="
    return argv[n:], operands, False


def _resolve(sub: str, rest: list, aliases: dict) -> tuple:
    """The alias-resolved ``(subcommand, words, expansions)``; the words of an expansion come first and ``expansions``
    holds each alias value followed, in order. A ``!`` alias gives ``None`` for the subcommand."""
    seen = set()
    extra: list = []
    followed: list = []
    while sub != "commit" and _fold(sub) in aliases and _fold(sub) not in seen:
        seen.add(_fold(sub))
        expansion = aliases[_fold(sub)]
        followed.append(expansion)
        if expansion.startswith("!"):
            return None, extra + rest, followed
        words = list(shellscan.scan(expansion).words)
        n = 0
        while n < len(words) and words[n].startswith("-"):
            n += 2 if words[n] in _VALUE_OPTIONS else 1
        if n >= len(words):
            return None, extra + rest, followed
        sub = words[n]
        extra = words[n + 1:] + extra
    return sub, extra + rest, followed


def git_call(scan, aliases: dict) -> Optional[GitCall]:
    """The reading of a plain command; ``None`` when it has no program word."""
    if type(scan) is not shellscan.Scan:   # row ET17
        raise TypeError("scan must be a shellscan.Scan")
    _check_aliases(aliases)   # row ET18 (as ET12)
    lines: list = []
    for name, _value in scan.assignments:
        if name == "GIT_INDEX_FILE":
            lines.append("FAIL hook.bash.index: GIT_INDEX_FILE is refused for a commit; %s" % _WAY)
        elif name in _ASSIGN_TARGET:
            lines.append("FAIL hook.bash.target: %s is refused; %s" % (name, _WAY))
    argv = scan.argv
    if not argv:
        return None
    program = argv
    operands: list = []
    env_refused = False
    if _basename(argv[0]) == "env":
        program, operands, env_refused = _env_unwrap(argv, lines)
        for name in operands:
            if name == "GIT_INDEX_FILE":
                lines.append("FAIL hook.bash.index: GIT_INDEX_FILE is refused for a commit; %s" % _WAY)
            elif name in _ASSIGN_TARGET:
                lines.append("FAIL hook.bash.target: %s is refused; %s" % (name, _WAY))
        if not program:
            return GitCall(lines, None, None, [], [], env_refused=env_refused)
    if _basename(program[0]) != "git":
        lines.append("FAIL hook.bash.not-git: the program is not git; %s" % _WAY)
        return GitCall(lines, None, None, [], [], env_refused=env_refused)
    words = list(program[1:])
    argv_C = None
    seen_option = False
    n = 0
    while n < len(words) and words[n].startswith("-"):
        word = words[n]
        if word == "-C":
            if n + 1 >= len(words) or seen_option or argv_C is not None:
                lines.append("FAIL hook.bash.global-option.-C: -C must be the first git option and take one "
                             "directory; %s" % _WAY)
                if argv_C is not None or seen_option:
                    lines.append("FAIL hook.bash.target: -C names more than one directory; %s" % _WAY)
            if n + 1 < len(words) and argv_C is None and not seen_option:
                argv_C = words[n + 1]
            n += 2
            continue
        if word not in _OK_OPTIONS:
            lines.append("FAIL hook.bash.global-option.%s: git option %s before the subcommand is refused; %s"
                         % (safe_text(_option_word(word)), safe_text(_option_word(word)), _WAY))
            if word in _VALUE_OPTIONS:
                n += 1
        seen_option = True
        n += 1
    if n >= len(words):
        return GitCall(lines, argv_C, None, [], [])
    sub, args, followed = _resolve(words[n], words[n + 1:], aliases)
    if sub == "push":   # UF-A (task 3b.3): the index line of a push names the push, not a commit; the other texts stay
        lines = [ln.replace("refused for a commit", "refused for a git push") if ln.startswith("FAIL " + _INDEX_ID + ":") else ln
                 for ln in lines]
    expansion = args[:len(args) - len(words[n + 1:])] if sub is not None else []
    return GitCall(lines, argv_C, sub, args, expansion, followed)


def n_flag(args) -> bool:
    """Whether the words of a ``commit`` hold ``-n`` as a short cluster (read left to right; the letters of
    ``_N_SHORT_VALUES`` take the rest of the cluster or the next word as a value, which is skipped; decision CD9: after
    ``--`` the words are still read)."""
    if type(args) is not list or any(type(word) is not str for word in args):   # row ET16
        raise TypeError("args must be a list of str")
    n = 0
    while n < len(args):
        word = args[n]
        n += 1
        if word.startswith("--"):
            name = _option_word(word)[2:]
            if "=" not in word and name and any(v.startswith(name) for v in _N_LONG_VALUES):
                n += 1
        elif word.startswith("-") and len(word) > 1:
            for k, ch in enumerate(word[1:]):
                if ch == "n":
                    return True
                if ch in _N_SHORT_VALUES:
                    if k == len(word) - 2:
                        n += 1
                    break
    return False


def _state_shape(got: object) -> bool:
    """Row ET10 as corrected (fix round 1, F-20261210-xvnb): whether a ``Policy.state_access()`` result is a tuple of three, the
    first an exact ``frozenset`` of ``str``, the second an exact ``list`` of ``str``, the third an exact 4-tuple or ``None``."""
    if type(got) is not tuple or len(got) != 3:
        return False
    tops, fails, record = got
    return (type(tops) is frozenset and all(type(top) is str for top in tops)
            and type(fails) is list and all(type(fail) is str for fail in fails)
            and (record is None or type(record) is tuple and len(record) == 4))


def target_root(scan, argv_C: Optional[str], p: Policy) -> tuple:
    """``(root, fails)``: the git top level of the named directory (``-C`` or the scanner's ``cd``, joined to
    ``cwd`` and ``realpath``ed), or of ``cwd``; ``root`` is ``None`` when ``fails`` is not empty. The top level must be one
    of the worktrees ``p.state_access()`` (the caller's ``worktrees.allowed`` pair plus its dispatch record) names; a
    ``-C`` together with ``cd`` is refused. A NUL in ``cwd`` or in the named directory is refused with the "has no git top
    level" line before any os call (row A3, R6a-3: ``realpath`` raises ``ValueError`` on 3.13 only). A path ``os`` cannot encode
    (a lone high surrogate; ``realpath`` raises ``UnicodeEncodeError`` on 3.13 and on 3.9 on Linux) gets the same line (row LS4)."""
    if type(scan) is not shellscan.Scan:   # row ET26 (as ET17)
        raise TypeError("scan must be a shellscan.Scan")
    if argv_C is not None and type(argv_C) is not str:   # row ET27
        raise TypeError("argv_C must be None or a str")
    if type(p) is not Policy:   # row ET28 (CDP6)
        raise TypeError("p must be a Policy")
    if argv_C is not None and scan.cd is not None:
        return None, ["FAIL hook.bash.target: -C and cd both name a directory; use one; %s" % _WAY]
    named = argv_C if argv_C is not None else scan.cd
    if named == "":
        return None, ["FAIL hook.bash.target: an empty directory has no git top level; %s" % _WAY]
    where = p.cwd if named is None else os.path.join(p.cwd, named)
    for path in (where, p.cwd):   # row A3 (R6a-3): a NUL is refused before any os call, on every interpreter
        if "\0" in path:
            return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(path), _WAY)]
    try:
        top = os.path.realpath(gitinfo.toplevel(os.path.realpath(where)))
    except (GateError, UnicodeEncodeError):   # row LS4: the same refusal on every interpreter and platform
        return None, ["FAIL hook.bash.target: %s has no git top level; %s" % (safe_text(where), _WAY)]
    got = p.state_access()
    if not _state_shape(got):   # row T1 (F-20261210-xvnb): ET10's exact shape, a wrong one is this check's refusal (fail closed)
        return None, ["FAIL hook.bash.target: the caller's allowed worktrees cannot be read (a wrong shape); %s" % _WAY]
    tops, why, _record = got
    if top in tops:
        return top, []
    fails = ["FAIL hook.bash.target: %s is not a worktree this caller may write in (allowed: %s); %s"
             % (safe_text(top), ", ".join(safe_text(t) for t in sorted(tops)) or "none", _WAY)]
    return None, fails + ["FAIL hook.bash.target: %s; %s" % (safe_text(w), _WAY) for w in why]


def _has_word(text: str, word: str) -> bool:
    return any(word in _runs(view) for view in _views(text))


def _alias_names_after_git(text: str, aliases: dict) -> list:
    """The alias names held after the first ``git`` token of either view of ``text``, in order."""
    out = []
    for view in _views(text):
        toks = _runs(view)
        if "git" in toks:
            out.extend(t for t in toks[toks.index("git") + 1:] if t in aliases)
    return out


def _reached_texts(body: str, aliases: dict) -> list:
    """The texts of the alias values a ``!`` alias ``body`` names (the git alias names after its ``git`` token, R2-2), chains
    followed through plain values (every alias name they hold) and ``!`` values (the names after their ``git`` token);
    cycles end. A leading ``!`` is cut from each text."""
    out: list = []
    seen: set = set()
    todo = _alias_names_after_git(body, aliases)[::-1]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        value = aliases[name]
        if value.startswith("!"):
            out.append(value[1:])
            todo.extend(reversed(_alias_names_after_git(value[1:], aliases)))
        else:
            out.append(value)
            for view in _views(value):
                todo.extend(t for t in reversed(_runs(view)) if t in aliases)
    return out


def shell_alias_texts(call: GitCall, aliases: dict) -> list:
    """The shell texts a plain call reaches through ``!`` aliases (decision U-1, F-20261126-g6mw): the body of each ``!``
    value ``call`` followed (without the ``!``) and the texts that body reaches (``_reached_texts``; chains followed through
    both views, cycles end). The caller judges each as a text it cannot parse as one plain command."""
    if type(call) is not GitCall:   # row F4d-1a (R4d-1)
        raise TypeError("call must be a GitCall")
    _check_aliases(aliases)   # row F4d-1a (as ET12)
    out: list = []
    for value in call.expansions:
        if value.startswith("!"):
            out.append(value[1:])
            out.extend(_reached_texts(value[1:], aliases))
    return out


_WORD_RE = re.compile(r"(?:\\[ \t\n]|[^ \t\n])+")   # R2: a word ends at an unescaped ASCII space, tab or newline only
_PLAIN_NAME = frozenset(_ASCII_ALNUM | {".", "_", "-"})   # R4: the characters of git's subcommand or of a program name
_PLAIN_WORD = _PLAIN_NAME | {"/"}   # R8 only: `/` opens no shell construct (quote, escape, expansion, substitution, redirection, glob), so a path is no piece of a split value
_QUOTE_CHARS = str.maketrans("", "", "'\"\\")   # R3': dropped from a word before its git tokens are read (see c_option_in_text)
_CONSTRUCT_CHARS = str.maketrans("", "", "'\"\\$")   # R12: dropped from a construct word before its tokens are read (see _c_step)


def c_option_in_text(text: str) -> bool:
    """Whether ``text`` (not one plain git command, or a ``!`` alias body) holds git's global option ``-c``: a whole token
    ``-c`` (case-sensitive; ``-C`` is another option) in the option run of a ``git`` word, in the raw text or the quote-removed
    words joined by a space (ruling R1). Ruling N1 (F-20261126-2z9y) as read by owner answer Q-PLG-FIX (a) 2026-12-16 and plan
    :3335 ("``git -c`` / ``--config-env`` before a subcommand", F-20261216-k8mm): ``-c`` only before the subcommand, fail
    closed where the words cannot tell. Each view is split into words on unescaped ASCII space, tab and newline (R2; never
    ``str.split``). A word with a ``git`` token (ASCII fold; ``git``, ``/usr/bin/git``, ``$(git``, ``"git"``, ``git;``) opens
    a run (R3): the words after it. In a run a word starting with ``-`` is an option, read as one of the three kinds of R11
    (git 2.50.1's git(1) OPTIONS, F-20261216-5w6c): ``-C`` and an option of ``_VALUE_OPTIONS`` without ``=`` consume the next
    word as their value; the no-value options (``-p``, ``--bare``, ``--no-pager``, ...) and the long options with their ``=``
    value consume nothing; any other option word is unknown (a newer or older git, a misspelling) and keeps the run open to
    the end of the view, fail closed (R8's ``loose``); the first word that is neither
    an option nor a consumed value and holds only ASCII letters, digits, ``.``, ``_`` and ``-`` (git's subcommand, or a program
    a shell runs next) ends the run, while a word with any other character may be half of a split value and does not (R4).
    R8 (F-20261216-s6ch, fail closed over every construct the word split can cut: a quote, a backslash, ``$``, a backtick, a
    redirection, ``=``, a non-ASCII character; not ``/``, which opens no construct, so a path value such as ``-C /abs/repo``
    does not open the run: hooks 32): once a run holds such a word (``_keeps_run_open``), a plain name no longer ends it, the run
    stays open to the end of the view. The text holds ``-c`` when an option or a consumed value of some run has
    ``-c`` or ``--config-env`` (R10, plan :3335) as its first token, read with ``'``, ``"`` and ``\\`` dropped and a ``$`` before a
    quote dropped (R9: ``"-c"``, ``$'-c'``, ``\\-c``); R5: ``-c``, ``-c=x``; every git word is read. So ``git grep -c x``,
    ``git log; wc -c f`` and ``cut -c1-3`` are not refused, ``git -C x -c a=b log``, ``git -C -c a=b log``, ``git --frob log
    -c`` and ``git -C "$r" grep -c x`` are. One pass over the words per view (R6): the open runs are kept as three flags (some
    run awaits a value; some run is open; some run is open to the end), never one scan per git word. The tokens after a ``git``
    token inside its own word are the first words of its run (R7, decision of 2026-12-16: ``LANG=git,-c,a=b,push`` holds
    ``-c``, and ``git;ls -c x`` does not, since ``ls`` ends the run; an unknown option among those tokens keeps the run open to the end of
    the view too, R11). R7' (F-20261216-e29v, hooks 32): those tokens come from ``_runs``, which also cuts a value at ``/``, ``.``
    and ``=``, so the run state of the tokens cannot be trusted to line up with git's words (``git,-C,/a/b,-c,x=y,log``,
    ``GIT,-p,-C,--git-dir=/x,-c,3``); so every token after a ``git`` token in its own word that reads as ``-c`` or
    ``--config-env`` is a hit whatever the run state (fail closed: ``git,log,-c`` holds ``-c`` too), while the words after the
    word keep their run state (``git;ls -c x`` stays unrefused). The ``git`` tokens of a word (and the tokens after them,
    R7) are read with the word's quote characters and backslashes dropped (R3'), so that ``gi""t -C '/a b' -c a=b log``, whose
    raw view holds no ``git`` token and whose quote-removed view splits the value ``/a b`` into two words, still holds ``-c``
    (the old reading held it; fail closed). R12 (F-20261216-8ivh, final review FR-K F1, hooks 33; closes F-20261216-amrh): in an open
    run (awaiting, opened or loose), a word that holds any character outside ``_PLAIN_WORD`` (a construct: a brace list, a quote,
    ``$``, a backslash, a glob, a comma) is a hit when any token of ``_runs`` over the word, read with ``'``, ``"``, ``\\`` and
    ``$`` dropped, is ``-c`` or ``--config-env`` (a ``--config-env=...`` token included): the shell expands ``{-c,core.pager=x}``
    or ``""$'-c'`` into git's own ``-c``, and ``git -p,-c,x,log`` holds the token in a later comma-glued word. Words made only of
    ``_PLAIN_WORD`` characters, the run's end, R1-R11 and R7' are unchanged. R13 (F-20261216-asat, delta review RD F1, hooks 33;
    closes F-20261216-wgfn): a word that holds a ``git`` token, a further token after it and, after the ``git`` token, a character
    that ``_runs`` cuts a value at (outside ``[0-9A-Za-z_-]``, but for the word's own glue character, the first one after the
    ``git`` token, and ``;``, ``|``, ``&`` and a newline: ``_glued_cut``) leaves the run open to the end of the view (``loose``),
    so a ``-c`` or ``--config-env`` in a later separate word is read: ``git,-C,/a/b -c x log`` (the piece ``b`` of the cut value
    ended the run before). ``git,log -c x``, ``git,-C,ab log -c x``, ``git;ls -c x`` and ``git,log;ls -c x`` keep their verdicts. Linear."""
    shellscan._check_str(text, "text")
    for view in (text, " ".join(shellscan.scan(text).words)):
        awaiting = opened = loose = False   # some open run awaits a value; some open run awaits its next word; a run is open to the end (R8)
        for word in _WORD_RE.findall(view):
            hit, now_awaiting, now_opened, loose = _c_step(word, awaiting, opened, loose)
            if hit:
                return True
            gtoks = _runs(word.translate(_QUOTE_CHARS))   # R3': the git tokens are read with quotes and backslashes dropped
            first_git = next((n for n, tok in enumerate(gtoks) if _fold(tok) == "git"), None)
            if first_git is not None:   # R3: the git tokens of the word open runs of their own; R7: its later tokens are their words
                own_awaiting = own_opened = own_loose = False
                for n in range(first_git, len(gtoks)):
                    if n > first_git:
                        if gtoks[n] in ("-c", "--config-env"):   # R7': a -c token after a git token of its own word is a hit, whatever the run state
                            return True
                        _hit, own_awaiting, own_opened, own_loose = _c_step(gtoks[n], own_awaiting, own_opened, own_loose)   # R7': only the run state of the later tokens (the hit is read above)
                    if _fold(gtoks[n]) == "git":
                        own_opened = True
                now_awaiting = now_awaiting or own_awaiting
                now_opened = now_opened or own_opened
                loose = loose or own_loose   # R11: an unknown option among the word's own tokens keeps the run open to the end of the view
                if _glued_cut(word.translate(_QUOTE_CHARS)):   # R13: a cut piece of a value in the glued word
                    loose = now_opened = True
            awaiting, opened = now_awaiting, now_opened
    return False


def _glued_cut(text: str) -> bool:
    """R13 (F-20261216-asat, final-review delta RD F1, hooks 33): whether ``text`` (a word, quotes and backslashes dropped) holds
    a ``git`` token (ASCII fold; the first one), a further token after it, and after the ``git`` token a character outside
    ``[0-9A-Za-z_-]`` that is neither the glue (the first character after the ``git`` token: the comma of ``IFS=,``) nor one of
    the command separators ``;``, ``|``, ``&`` and a newline. Such a character is a place where ``_runs`` cuts a value
    (``/``, ``.``, ``=``, ``<``, ``$``, ``~``, a non-ASCII character), so a later piece of the value ends the run before the
    real ``-c`` of a later word (``git,-C,/a/b -c x log``); the caller then keeps the run open to the end of the view. The
    separators keep R7's decision (``git;ls -c x`` and ``git,log;ls -c x`` stay False). Linear."""
    n = len(text)
    i = 0
    while i < n:
        if text[i] not in _TOKEN:
            i += 1
            continue
        j = i
        while j < n and text[j] in _TOKEN:
            j += 1
        if _fold(text[i:j]) == "git":
            rest = text[j:]
            if not any(ch in _TOKEN for ch in rest):
                return False   # no further token: nothing after the git token to cut
            return any(ch not in _TOKEN and ch != rest[0] and ch not in ";|&\n" for ch in rest)
        i = j
    return False


def _keeps_run_open(unit: str) -> bool:
    """R8: whether ``unit`` holds a character outside the plain-word set (``_PLAIN_NAME`` and ``/``: a quote, a backslash, ``$``,
    a backtick, ``<``, ``>``, ``=``, a non-ASCII character, ...: it may be half of a value that the word split cut), but for
    two words that hold no shell construct and keep the run as before: a plain word (a name or a path) with trailing ``;``,
    ``|`` or ``&`` (the command ends there, so ``git log; wc -c f`` stays unrefused), and an option whose name and value after
    its first ``=`` are plain words (``--git-dir=x``, ``--git-dir=/a/.git``). ``/`` is no trigger (hooks 32, F-20261216-s6ch's
    side effect): ``git -C /abs/repo grep -c foo`` ends the run at ``grep``, as ``git -C absrepo grep -c foo`` does."""
    if all(ch in _PLAIN_WORD for ch in unit.rstrip(";|&")):   # a plain word, with or without trailing control characters
        return False
    name, equals, value = unit.partition("=")
    return not (unit[0] == "-" and equals and all(ch in _PLAIN_WORD for ch in name + value))


def _c_step(unit: str, awaiting: bool, opened: bool, loose: bool) -> tuple:
    """One word of ``c_option_in_text``'s pass (or one token that follows a ``git`` token inside its word), given the state of
    the open runs: ``awaiting`` (some run awaits an option's value), ``opened`` (some run awaits its next word), ``loose`` (some
    run is open to the end of the view, R8: it holds a word ``_keeps_run_open``, so a plain name no longer ends it). Returns
    ``(hit, awaiting, opened, loose)`` for the next word; ``hit`` is True when ``unit`` is an option or a consumed value that
    has ``-c`` or ``--config-env`` as its first token with ``'``, ``"`` and ``\\`` dropped and a ``$`` before a quote dropped
    (R5, R9, R10). R11 (F-20261216-5w6c): an option word is read as one of three kinds from git's own grammar: a value in the
    next word (``_SEPARATE_VALUE_OPTIONS``), no value or a long option with its ``=`` value (``_NO_VALUE_OPTIONS``,
    ``_EQUALS_OPTIONS``: consume nothing, so the word after them is read as an option or the subcommand), or unknown (it sets
    ``loose``: the run stays open to the end of the view). R12 (F-20261216-8ivh): in an open run (``awaiting``, ``opened`` or
    ``loose``) a ``unit`` with a character outside ``_PLAIN_WORD`` is a hit when a token of ``_runs`` over it, with ``'``, ``"``,
    ``\\`` and ``$`` dropped, is ``-c`` or ``--config-env``."""
    if (awaiting or opened or loose) and any(ch not in _PLAIN_WORD for ch in unit) and any(
            tok in ("-c", "--config-env") for tok in _runs(unit.translate(_CONSTRUCT_CHARS))):
        return True, False, False, loose   # R12: a construct word of an open run that holds a -c or --config-env token (the shell may hand it to git whole)
    norm = (unit[1:] if unit[:2] in ("$'", '$"') else unit).translate(_QUOTE_CHARS)
    first_c = _runs(norm)[:1] in (["-c"], ["--config-env"])
    now_awaiting = now_opened = False
    if (awaiting or opened) and _keeps_run_open(unit):
        loose = True
    if awaiting:   # the unit is a consumed value
        if first_c:
            return True, False, False, loose
        now_opened = True
    if opened:
        if norm[:1] == "-":
            if first_c:
                return True, False, False, loose
            name, equals, _value = norm.partition("=")
            if not equals and norm in _SEPARATE_VALUE_OPTIONS:   # R11: the next word is its value
                now_awaiting = True
            elif norm in _NO_VALUE_OPTIONS or (equals and name in _EQUALS_OPTIONS):   # R11: consumes nothing
                now_opened = True
            else:
                loose = True   # R11: an option this reader does not know (newer or older git, misspelt) keeps the run open to the end of the view
        elif not all(ch in _PLAIN_NAME for ch in unit):   # maybe the second half of a split value
            now_opened = True
    return False, now_awaiting, now_opened or loose, loose


def expansion_c_option(call: GitCall) -> bool:
    """Whether a plain (not ``!``) alias value that ``call`` followed holds ``-c`` among its leading options (``alias.x = -c
    a=b status``): the global options of the command after alias resolution (ruling N1). ``-C`` and the options of
    ``_VALUE_OPTIONS`` take a value, which is skipped as ``_resolve`` skips it."""
    if type(call) is not GitCall:   # row F4d-1b (R4d-1)
        raise TypeError("call must be a GitCall")
    for value in call.expansions:
        if value.startswith("!"):
            continue
        words = shellscan.scan(value).words
        n = 0
        while n < len(words) and words[n].startswith("-"):
            if words[n] == "-c":
                return True
            n += 2 if words[n] in _VALUE_OPTIONS or words[n] == "-C" else 1
    return False


# RULE-A (owner answer Q-HK5-1 (a), task-3b.2-domain-r2-draft.md section 0): the whole tokens that make a text which is not
# one plain git command a git write: the GIT_WRITES names, branch, checkout and switch (no option needed), fetch (owner
# answer Q-HK5-4 (a)); and every alias name of the policy aliases (``write_text_refusals``).
WRITE_TEXT_WORDS = GIT_WRITES + ("branch", "checkout", "switch", "fetch")
_NOT_GIT = "the program is not git"
_NOT_GIT_ID = "hook.bash.not-git"   # the id of git_call's lines for a program that is not git or a refused env wrapper
_INDEX_ID = "hook.bash.index"   # the id of git_call's GIT_INDEX_FILE line


def _write_indicated(text: str, aliases: dict) -> bool:
    """Whether ``text`` or one of its nested texts (Q-HK6-1 (a), ``_nested_views``), each read alone, holds a ``git`` token
    and an INDICATOR; a nesting past ``NESTED_C_DEPTH`` (decision D2) or an ANSI-C nested text (D9) counts as one, and so
    does a ``git`` token in any view of a text that runs a shell reading stdin (D11), fail closed."""
    views, refused, stdin = _nested_views(text)
    if refused or (stdin and any(shellscan.token_in(view, "git", True) for pair in views for view in pair)):
        return True
    return any(_views_indicated(pair, aliases) for pair in views)


def _views_indicated(views: tuple, aliases: dict) -> bool:
    """Whether ``views`` (a raw text and its quote-removed words, ruling R1) hold a ``git`` token (ASCII fold) and an
    INDICATOR: a ``WRITE_TEXT_WORDS`` token (case-sensitive) or an alias name of ``aliases`` (ASCII fold)."""
    if not any(shellscan.token_in(view, "git", True) for view in views):
        return False
    return (any(shellscan.token_in(view, word) for view in views for word in WRITE_TEXT_WORDS)
            or any(_action_indicated(view) for view in views)
            or any(shellscan.token_in(view, name, True) for view in views for name in aliases))


def _action_indicated(view: str) -> bool:
    """Whether ``view`` holds a ``WRITE_ACTIONS`` subcommand token followed, later in the view, by one of its actions
    (F-20261129-idtw: ``notes add``, ``remote rm``; ``notes list`` and ``remote -v`` hold none). Case-sensitive, as the other
    indicators; the token after the subcommand may be an option or a value (fail closed). Linear."""
    later: set = set()   # the tokens after the current one, read from the right
    for tok in reversed(_runs(view)):
        if tok in WRITE_ACTIONS and any(word in later for word in WRITE_ACTIONS[tok]):
            return True
        later.add(tok)
    return _unless_indicated(view)


_TOKEN_RUN = re.compile("[0-9A-Za-z_-]+")   # ``_runs``' tokens, with their places
_NOT_A_COMMAND_WORD = frozenset("/.=:@")   # a character next to ``refs`` or ``svn`` that makes it part of a ref name, a path or a URL


def _unless_indicated(view: str) -> bool:
    """F-20261210-m3ru, -fu89: whether ``view`` holds a ``WRITE_UNLESS`` subcommand token (not part of a path, a ref name or
    a URL: no ``/ . = : @`` next to it) followed, later in the view, by a token that is no option and not one of its read-only
    words (``git bisect slow HEAD``, ``git refs migrate``; ``bisect log`` and a bare ``bisect`` are none). Fail closed: the first
    such token may be an option's value or the next command's word. Linear."""
    nxt = None   # the first token after the current one that is no option, read from the right
    for hit in reversed(list(_TOKEN_RUN.finditer(view))):
        tok = hit.group()
        if tok in WRITE_UNLESS and nxt is not None and nxt not in WRITE_UNLESS[tok] and \
                view[hit.start() - 1:hit.start()] not in _NOT_A_COMMAND_WORD and view[hit.end():hit.end() + 1] not in _NOT_A_COMMAND_WORD:
            return True
        if tok[:1] != "-":
            nxt = tok
    return False


def write_text_refusals(text: str, aliases: dict, agent_key: str) -> list:
    """RULE-A (Q-HK5-1 (a); T:690 for ``!`` bodies; CDP2-CDP4): the lines for a git write in a text that is not one plain git
    command, for every actor (``agent_key`` is checked, the verdict does not read it). The text is not plain (``<reason>``:
    the scanner's reason), or plain with a program word that is not git after the ``env`` unwrap, or no program word (``the
    program is not git``); or it is a plain git command whose alias chain reaches ``!`` bodies, which git hands to ``sh``
    (``the program is not git``, each body judged). When such a text holds a ``git`` token and an INDICATOR the result is
    ruling N1's ``-c`` line when git's global ``-c`` is in it (``c_option_in_text``: a whole token ``-c`` in the option run of a
    ``git`` word, so ``-c`` before the subcommand, not ``git grep -c`` or ``wc -c``; Q-PLG-FIX (a) 2026-12-16, plan :3335,
    F-20261216-k8mm), then the compound write line; otherwise ``[]``. A text whose
    effective words hold ``commit`` gives ``[]``: it keeps its own compound line (T:691), and so does a ``!`` body that
    reaches ``commit`` (decision R2-2's alias line); the effective words are those of the text's own words, not the ``commit``
    that only a stdin feed's per-word views add (F-20261210-p6q5). Expected lines: ``FAIL hook.bash.compound: a git write runs as its own
    command (<reason>); <way out>``."""
    scan = shellscan.scan(text)   # raises TypeError("text must be str, not <type>") for any other type (row ET37)
    _check_aliases(aliases)
    shellscan._check_str(agent_key, "agent_key")
    call = git_call(scan, aliases) if scan.plain else None
    if scan.plain and call is not None and not any(ln.startswith("FAIL " + _NOT_GIT_ID) for ln in call.lines):
        texts = shell_alias_texts(call, aliases)   # a plain git command: only its `!` bodies are text git does not show
        if any(_has_word(body, "commit") for body in texts):
            return []
    else:
        if "commit" in _effective_words(text, aliases, False):   # F-20261210-p6q5: a `commit` only a stdin feed adds hides nothing
            return []
        texts = [text]
    if not any(_write_indicated(t, aliases) for t in texts):
        return []
    lines = []
    if any(c_option_in_text(t) for t in texts):
        lines.append("FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused; %s" % _WAY)
    reason = safe_text(scan.reason) if not scan.plain else _NOT_GIT
    return lines + [_COMPOUND_WRITE % reason]


def _alias_lines(call: GitCall, p: Policy, out: list) -> list:
    """The lines for the alias values ``call`` followed (R1-3, plan :3697, table CD7): each value, plain or ``!``, is read
    by every ``text_refusals`` member as the command text is; a ``!`` value that reaches a ``commit`` word, in its own text
    or in the value of a git alias it names (R2-2, chains followed, cycles end; both views), is refused, since the shell
    command it runs cannot be checked, and its ``-n`` is read as the command's is. ``out`` holds the lines of the earlier
    steps: an alias ``--no-verify`` line is not added beside a ``no-verify`` line of ``out``."""
    agent = None if p.agent_key == "session" else p.agent_key
    lines: list = []

    def add(line: str) -> None:
        if line not in lines:
            lines.append(line)
    for value in call.expansions:
        shell = value.startswith("!")
        body = value[1:] if shell else value
        texts = [body] + (_reached_texts(body, p.aliases) if shell else [])
        for text in texts:
            for line in text_refusals(text, agent):
                if line.split(":", 1)[0].endswith(".no-verify"):
                    if not any("no-verify" in ln for ln in out):
                        add("FAIL hook.bash.bypass.no-verify: an alias holds --no-verify; " + _BANG)
                else:
                    add(line)
        if shell and any(_has_word(text, "commit") for text in texts):
            if any(n_flag(list(shellscan.scan(text).words)) for text in texts):
                add("FAIL hook.bash.bypass.n-flag: git commit -n skips the hooks; " + _BANG)
            add("FAIL hook.bash.alias: a git alias that runs a shell command holding commit is refused, its commit "
                "cannot be checked; " + _BANG)
    return lines


def _unstaged_paths(root: str) -> list:
    """``gitinfo.unstaged_paths(root)``; when that raises (a tracked path whose name is not UTF-8, row HR6, is the only
    cause git's own success hides), the same ``git status --porcelain=v1 -z`` entries (``gitinfo._unstaged_raw``) are read as
    bytes and each name decoded with ``surrogateescape``, so ``safe_text`` shows it as ``\\udcXX`` and the other paths stay
    listed (R1-6). A second failure raises the first error. Any other first error (a root that is not the top level, a git
    failure) is raised as it is (R2-1). Neither call rewrites ``.git/index`` (F-20261129-usi6)."""
    try:
        return gitinfo.unstaged_paths(root)
    except GateError as first:
        if str(first) != _NOT_UTF8:
            raise
        try:
            raws = gitinfo._unstaged_raw(root)
        except GateError:
            raise first from None
        return [raw.decode("utf-8", "surrogateescape") for raw in raws]


def commit_refusals(text: str, p: Policy, run_gates: Callable, stop: bool = False) -> list:
    """The FAIL lines for a text whose ``effective_words`` hold ``commit``, in the plan's order (steps 1 to 8). A text
    that is not plain gives the ``compound`` line alone; steps 7 and 8 run only when no earlier step refused, the gates
    only when the unstaged check found nothing; ``run_gates`` is never called after a refusal. ``stop`` (the target was
    refused, so ``p`` is not the target's policy) returns after step 5, before the config, unstaged and gate steps."""
    shellscan._check_str(text, "text")
    if type(p) is not Policy:   # row ET30 (CDP6)
        raise TypeError("p must be a Policy")
    if isinstance(run_gates, _CALLABLE_WRAPPERS):   # row A2 (R6a-2): the same text on 3.9 and 3.13
        raise TypeError("run_gates must be callable")
    if not callable(run_gates):   # row ET31: also when no commit word is read
        raise TypeError("run_gates must be callable")
    if not _function_of_one_argument(run_gates):   # row F4d-3r (R4d-3)
        raise TypeError("run_gates must be a function or method of one argument")
    if type(stop) is not bool:   # row ET32
        raise TypeError("stop must be a bool")
    if "commit" not in effective_words(text, p.aliases):
        return []
    scan = shellscan.scan(text)
    if not scan.plain:
        return ["FAIL hook.bash.compound: git commit runs as its own command (%s); %s" % (safe_text(scan.reason), _WAY)]
    out: list = []
    for name in INHERITED_GIT_ENV:
        if name in p.env:
            out.append("FAIL hook.bash.target: the hook inherited %s; %s" % (name, _WAY))
    call = git_call(scan, p.aliases)
    if call is None:
        return out
    out = call.lines + out
    if call.sub == "commit":
        if n_flag(call.args):
            out.append("FAIL hook.bash.bypass.n-flag: git commit -n skips the hooks; the human can run the command "
                       "with the ! prefix")
    out = out + _alias_lines(call, p, out)
    if stop:
        return out
    if p.cfg_error is not None:
        out.append("FAIL hook.bash.config: %s; no commit runs until the config loads; fix the config file, or %s"
                   % (safe_text(p.cfg_error), _BANG))
    if out:
        return out
    try:
        paths = _unstaged_paths(p.root)
    except GateError as e:
        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]
    paths = list(dict.fromkeys(paths))  # an unmerged path is listed twice by git diff: one line per path (CD10)
    # F-20261216-3v92 (owner Q-PLG-FIX, 2026-12-16): the user's .claude/settings.json is never a reason to refuse a commit
    paths = [path for path in paths if path != gitinfo.HARNESS_SETTINGS]
    if paths:
        return ["FAIL hook.bash.unstaged: %s: %s" % (safe_text(path), UNSTAGED_REASON) for path in paths]
    try:
        result = run_gates(p.root)
    except GateError as e:
        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]
    if not isinstance(result, Result):
        return ["FAIL hook.bash.gates: the gate runner returned no result; " + _BANG]
    return _gate_fail_lines(result)


# ---- Task 3b.3 part 1: the push list, the base-checked-out list and the base-update list (plan :3770-3777, :3786; table
# revision 2; decisions Q3-Q11, Q-HK5-1 (a) line for text a list cannot parse). Words are compared as ``str`` exactly (CD10:
# no fold, no Unicode database). Every loop runs once over the words of the command (C4-1).
BASE_WORDS = ("commit", "merge", "pull", "rebase", "cherry-pick", "revert", "am", "reset")
UPDATE_WORDS = ("branch", "checkout", "switch", "update-ref", "fetch", "pull", "worktree", "rebase", "symbolic-ref",
                "filter-branch", "fast-import")
# F-20261210-yvhk: the words of the bound agent's ref list: the writes, the ref-moving words, and every subcommand that writes by an
# action word (WRITE_ACTIONS) or by any first word that is no read-only one (WRITE_UNLESS, so `refs` and `svn` too; fail closed)
REF_WORDS = GIT_WRITES + ("branch", "checkout", "switch", "fetch") + tuple(dict.fromkeys(tuple(WRITE_ACTIONS) + tuple(WRITE_UNLESS)))
# F-20261210-c9e9: `git remote update` fetches, so `remote` is a list word when the text also names `update` (``_update_words``)
LIST_SUBS = frozenset(PUSH_WORDS + BASE_WORDS + UPDATE_WORDS + REF_WORDS + ("remote",))
_COMPOUND_WRITE = ("FAIL hook.bash.compound: a git write runs as its own command (%s; run the pipe/redirect in a separate "
                   "command after the git write); " + _WAY)   # the one shared line
_PUSH_LONG = frozenset(("--force", "--force-if-includes", "--dry-run", "--set-upstream", "--tags", "--follow-tags",
                        "--atomic", "--thin", "--no-thin", "--progress", "--porcelain", "--force-with-lease", "--signed"))
_PUSH_LONG_VALUE = frozenset(("--force-with-lease", "--signed", "--recurse-submodules"))
_PUSH_LETTERS = frozenset("fnvqu46d")
_ZERO = "0"
BASE_PUSH = "FAIL hook.bash.base.push: %s is protected; open a pull request"   # the plan's line (the argument: the base)
BASE_PUSH_WHY = "FAIL hook.bash.base.push: %s; " + _WAY   # a push refused for a stated reason (decision CD11)
PUSH_SOURCE = "FAIL hook.bash.push-source: push another branch from a checkout of it"
REMOTE_COLONS = "a remote word with more than one ':' (a URL with a port); push to a configured remote name"   # review A F4


def _check_list_args(text: object, p: object) -> None:
    """Rows ET1, ET2, ET6 (Q-RS4-1 (A)): the exact types of ``text`` and ``p`` (a ``Policy`` with a non-empty ``base``),
    checked before any scan or git call."""
    shellscan._check_str(text, "text")
    if type(p) is not Policy:
        raise TypeError("p must be Policy, not %s" % type(p).__name__)
    if p.base == "":
        raise TypeError("Policy.base must be a non-empty str")
    if p.branch == "":   # row ET5 (review A F3): a branch is a name or None, never the empty name
        raise TypeError("Policy.branch must be None or a non-empty str")


def _compound(reason: str) -> str:
    return _COMPOUND_WRITE % reason


def _names_words(text: str, words: tuple) -> bool:
    """Whether a view of ``text`` (ruling R1) holds a ``git`` token and one of ``words`` as whole tokens."""
    for view in _views(text):
        toks = set(_runs(view))
        if "git" in toks and any(word in toks for word in words):
            return True
    return False


def _alias_names(text: str, p: Policy, words: tuple) -> bool:
    """Whether a view of ``text`` holds a ``git`` token and, after it, an alias name whose chain resolves to one of ``words``
    (``effective_words`` follows only the commit, push, merge and pull words; the lists name more). Each name is resolved once."""
    memo: dict = {}
    for view in _views(text):
        toks = _runs(view)
        if "git" not in toks:
            continue
        for tok in toks[toks.index("git") + 1:]:
            if tok in p.aliases:
                if tok not in memo:
                    memo[tok] = _resolve(tok, [], p.aliases)[0] in words
                if memo[tok]:
                    return True
    return False


def _reach(text: str, p: Policy, words: tuple) -> tuple:
    """``(call, lines)`` (Q-HK5-1 (a), table revision 2 section 2): a text that names none of ``words`` (or has no ``git``
    token) is not this list's (``(None, [])``); one that is not plain, or whose program is not git, gives the shared
    compound line (decision Q5 (a)); a plain git command gives its ``GitCall``."""
    if not (_names_words(text, words) or set(words) & effective_words(text, p.aliases) or _alias_names(text, p, words)):
        return None, []
    scan = shellscan.scan(text)
    if not scan.plain:
        return None, [_compound(safe_text(scan.reason))]
    call = git_call(scan, p.aliases)
    if call is None or call.sub is None or any(ln.startswith("FAIL " + _NOT_GIT_ID) for ln in call.lines):
        return None, [_compound(_NOT_GIT)]
    return call, []


def _config_line(p: Policy, what: str) -> list:
    """Decision Q8 (a): a config that does not load refuses ``what`` (the base is unknown)."""
    return ["FAIL hook.bash.config: %s; no %s runs until the config loads; fix the config file, or %s"
            % (safe_text(p.cfg_error), what, _BANG)] if p.cfg_error is not None else []


def _strip_ref(name: str) -> str:
    """Decision Q3 (b): one leading ``refs/``, then one leading ``heads/`` (git completes both)."""
    if name.startswith("refs/"):
        name = name[5:]
    if name.startswith("heads/"):
        name = name[6:]
    return name


def _is_base(name: str, base: str) -> bool:
    """F-20261210-s3k4 (controller decision of 2026-12-10, narrowing CD10's exact comparison for base names only): ``name``, after
    ``_strip_ref``, is the base under the ASCII fold (``_LOWER``, A-Z only: no Unicode database), because a case-insensitive file
    system gives ``Main`` and ``main`` one ref. A non-ASCII case alias stays a different name (a stated limit)."""
    return _strip_ref(_fold(name)) == _fold(base)


def _on_base(p: Policy) -> bool:
    """Whether the checked-out branch is the base (``_is_base`` spelling rule; a detached HEAD is not the base)."""
    return p.branch is not None and _fold(p.branch) == _fold(p.base)


def _push_words(args: list) -> tuple:
    """``(positionals, modes, deletion, unknown)`` of the words of a push (decision Q4 (a), a closed option grammar): the
    value-less options of ``_PUSH_LONG`` and the letters ``_PUSH_LETTERS`` (clusters too); ``--all``, ``--mirror`` and
    ``--prune`` are ``modes``; ``--delete`` and a ``d`` letter are ``deletion``; any other option is ``unknown``."""
    positionals: list = []
    modes = deletion = unknown = after = False
    for word in args:
        if after or word[:1] != "-" or word == "-":
            positionals.append(word)
        elif word == "--":
            after = True
        elif word[:2] == "--":
            name, eq, _value = word.partition("=")
            if name in ("--all", "--mirror", "--prune") and not eq:
                modes = True
            elif name == "--delete" and not eq:
                deletion = True
            elif name.startswith("--no-v"):   # row PU10: `text_refusals` refuses it (bypass.no-verify); this list adds nothing
                pass
            elif not ((name in _PUSH_LONG and (not eq or name in _PUSH_LONG_VALUE))
                      or (name == "--recurse-submodules" and eq)):
                unknown = True
        elif all(ch in _PUSH_LETTERS for ch in word[1:]):
            deletion = deletion or "d" in word
        else:
            unknown = True
    return positionals, modes, deletion, unknown


def _read_once(p: Policy, key: str, read: Callable):
    """Row WH5 (review B F4): one git read per key per command. ``p`` is built once per command and handed to every list, so the
    answer (or the ``GateError``) of ``read`` is kept on the instance under ``key`` (the instance dict: not a field, so the frozen
    ``Policy`` and its equality are unchanged) and the next list reads it from there."""
    cache = p.__dict__.setdefault("_reads", {})
    if key not in cache:
        try:
            cache[key] = (read(), None)
        except GateError as e:
            cache[key] = (None, e)
    value, error = cache[key]
    if error is not None:
        raise error
    return value


def _config(p: Policy, key: str) -> Optional[str]:
    return _read_once(p, key, lambda: gitinfo.config_value(p.root, key))


def _remotes(p: Policy) -> list:
    return _read_once(p, "remotes", lambda: gitinfo.remotes(p.root))


def _refspec_less(p: Policy, reasons: list) -> tuple:
    """``(hit, merge)``: whether a push with no refspec reaches the base (ruling P:3341's four cases, decisions Q5 and GP2,
    GP3): HEAD detached (reason), the current branch is the base, ``branch.<b>.merge`` names it after ``_strip_ref``,
    ``push.default`` is ``matching``, or a remote has a ``remote.<r>.push`` or ``remote.<r>.mirror`` key. A git read error
    refuses (CD14). ``merge`` is the ``branch.<b>.merge`` value read once (row WH5: no key is read twice), ``None`` when the
    branch has none or the case ended before the read."""
    if p.branch is None:
        reasons.append("HEAD is detached; name the destination")
        return False, None
    if _on_base(p):
        return True, None
    merge = None
    try:
        merge = _config(p, "branch.%s.merge" % p.branch)
        if merge is not None and _is_base(merge, p.base):
            return True, merge
        if _config(p, "push.default") == "matching":
            return True, merge
        for remote in _remotes(p):
            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:
                return True, merge
    except GateError as e:
        reasons.append(safe_text(e))
    return False, merge


def push_refusals(text: str, p: Policy, run_gates: Callable) -> list:
    """The FAIL lines of a ``git push`` (plan :3770-3774; decisions Q3-Q9, CD1, CD3, CD11): one ``base.push`` line per push
    (the plan's text; a reason where the plan has none), then ``push-source``, then, only when no earlier line exists, the
    gates of ``run_gates(root, updates)``. A text that is not one plain git command that names ``push`` gives the shared
    compound line (decision Q5 (a)); any other text gives ``[]``."""
    _check_list_args(text, p)
    if isinstance(run_gates, _CALLABLE_WRAPPERS):   # row ET3, A2 (R6a-2): the same text on 3.9 and 3.13
        raise TypeError("run_gates must be callable")
    if not callable(run_gates):   # row ET3
        raise TypeError("run_gates must be callable")
    call, lines = _reach(text, p, PUSH_WORDS)
    if call is None or call.sub != "push":
        return lines
    if p.cfg_error is not None:
        return _config_line(p, "push")
    if call.expansions and call.expansion_words:   # decision Q9 (a): an alias must expand to exactly `push`
        return [BASE_PUSH_WHY % "an alias expands to more than push; name the push explicitly"]
    positionals, modes, deletion, unknown = _push_words(call.args)
    reasons: list = []
    hit = modes
    if unknown:
        reasons.append("unknown push option")
    source_bad = False
    updates: list = []
    refspecs = positionals[1:]
    # decision Q6 (i) (a): HEAD's source is `HEAD`, `@`, the current branch name or `refs/heads/<current>`; a detached HEAD has
    # no current branch, so only `HEAD` and `@` (F-20261213-zv8j: `refs/heads/None` was formatted from the missing branch)
    own = ("HEAD", "@") if p.branch is None else ("HEAD", "@", p.branch, "refs/heads/" + p.branch)
    for n, word in enumerate(positionals):
        x = word[1:] if word[:1] == "+" else word
        if n == 0 and x[:1] != "^" and "*" not in x and x.count(":") > 1:   # review A F4: the remote slot, its own reason
            reasons.append(REMOTE_COLONS)
            continue
        if x[:1] == "^" or "*" in x or x.count(":") > 1:
            hit = True
            continue
        src, colon, dst = x.partition(":")
        if not colon:
            src, dst = x, x
        elif dst == "":
            hit = True
            continue
        if dst in ("HEAD", "@"):
            if p.branch is None:
                reasons.append("HEAD is detached; name the destination")
                continue
            dst = p.branch
        if _is_base(dst, p.base):
            hit = True
        if n == 0:
            continue
        gone = deletion or (colon and src == "")
        if not gone and src not in own:
            source_bad = True
        updates.append((gone, src, dst))
    merge = None
    if deletion and not refspecs:   # git itself refuses `push --delete <remote>`; no update could be built for it
        reasons.append("a deletion names no ref; name it")
    if not refspecs and not modes and not deletion:
        less, merge = _refspec_less(p, reasons)
        hit = less or hit
    out: list = []
    if hit:
        out.append(BASE_PUSH % safe_text(p.base))
    elif reasons:
        out.append(BASE_PUSH_WHY % safe_text(reasons[0]))
    if source_bad:
        out.append(PUSH_SOURCE)
    if out:
        return out
    try:
        head = gitinfo.head_sha(p.root)
        tuples = [("(delete)", _ZERO * len(head), _remote_ref(dst)) if gone else (src, head, _remote_ref(dst))
                  for gone, src, dst in updates]
        if not refspecs:
            tuples = [("refs/heads/%s" % p.branch, head, _remote_ref(merge if merge else p.branch))]
        result = run_gates(p.root, tuples)
    except GateError as e:
        return ["FAIL hook.bash.gates: %s; %s" % (safe_text(e), _BANG)]
    if not isinstance(result, Result):
        return ["FAIL hook.bash.gates: the gate runner returned no result; " + _BANG]
    return _gate_fail_lines(result)


def _gate_fail_lines(result: Result) -> list:
    """The one pass-through of a gate line (the commit gates, the push gates): each FAIL line of ``result``, PASS lines dropped."""
    return ["FAIL hook.bash.gates: %s: %s" % (safe_text(ln.id), safe_text(ln.reason))
            for ln in result.lines if ln.status == "FAIL"]


def _remote_ref(dst: str) -> str:
    return dst if dst.startswith("refs/") else "refs/heads/" + dst


def base_refusals(text: str, p: Policy) -> list:
    """The FAIL line of a ``commit``, ``merge``, ``pull``, ``rebase``, ``cherry-pick``, ``revert``, ``am`` or ``reset``
    while the base is checked out (plan :3775-3777): the exceptions are exactly ``git pull --ff-only``, ``git pull
    --ff-only <r> <base>`` and ``git merge --ff-only <r>/<base>`` with ``<r>`` = ``branch.<base>.remote`` (decision Q10 (a)),
    matched on the text only (decision Q9 (a)). A detached HEAD is not the base. A text that is not one plain git command
    that names one of the words gives the shared compound line (decision Q5 (a))."""
    _check_list_args(text, p)
    call, lines = _reach(text, p, BASE_WORDS)
    if call is None or call.sub not in BASE_WORDS:
        return lines
    if call.sub != "commit" and p.cfg_error is not None:
        return _config_line(p, call.sub)
    if not _on_base(p):
        return []
    line = "FAIL hook.bash.base.checked-out: %s is checked out; work on a branch and open a pull request" % safe_text(p.base)
    args = call.args
    if call.expansion_words or call.sub not in ("pull", "merge") or not args or args[0] != "--ff-only":
        return [line]
    if call.sub == "pull" and args == ["--ff-only"]:
        return []
    try:
        remote = gitinfo.config_value(p.root, "branch.%s.remote" % p.base)
    except GateError as e:
        return ["FAIL hook.bash.base.checked-out: %s; %s" % (safe_text(e), _WAY)]
    if remote and ((call.sub == "pull" and args == ["--ff-only", remote, p.base])
                   or (call.sub == "merge" and args == ["--ff-only", "%s/%s" % (remote, p.base)])):
        return []
    return [line]


def _names_base(word: str, base: str) -> bool:
    """``word`` is the base or ``refs/heads/<base>`` under the ASCII fold (F-20261210-s3k4, ``_is_base``)."""
    word, base = _fold(word), _fold(base)
    return word == base or word == "refs/heads/" + base


_REF_CHARS = _ASCII_ALNUM | frozenset("._/-")


def _plain_branch(word: str) -> bool:
    """A word that can only be a branch name: ASCII letters, digits and ``._/-``, not starting with ``-``, ``.`` or ``/``, no ``..``."""
    return word != "" and word[:1] not in "-./" and ".." not in word and all(ch in _REF_CHARS for ch in word)


def _long_option(word: str, full: str) -> bool:
    """Whether ``word`` is ``--<name>`` or ``--<name>=<value>`` with ``<name>`` a non-empty prefix of ``full`` (git accepts an
    unambiguous abbreviation of a long option; every one of them counts, failing closed)."""
    name = word[2:].partition("=")[0]
    return word[:2] == "--" and name != "" and full[2:].startswith(name)


def _may_be_true(p: Policy, key: str) -> bool:
    """Whether the boolean config ``key`` may be true: unset is false; ``false``, ``no``, ``off`` and ``0`` (any case) are false;
    every other value, the empty value and a valueless key (``config_value`` reads both as ``""``) and a read error count as true."""
    try:
        value = _config(p, key)
    except GateError:
        return True
    return value is not None and _fold(value) not in ("false", "no", "off", "0")


def _rebase_updates_refs(p: Policy) -> bool:
    """Whether ``rebase.updateRefs`` may be true (``_may_be_true``)."""
    return _may_be_true(p, "rebase.updateRefs")


def _ff_only_pull(args: list, p: Policy) -> bool:
    """Plan :3779 (Q-B3plan-3 (a)): exactly ``git pull --ff-only`` and ``git pull --ff-only <r> <base>`` with ``<r>`` =
    ``branch.<base>.remote`` (the words after the subcommand; ``-C W`` and ``cd W &&`` are not in them). A fast-forward pull
    rewrites no branch but the current one (F-20261210-yk69, real-git transcript in the fix report), so these two forms are
    not refused for ``rebase.updateRefs``; every other pull keeps that refusal. A read error is not the form."""
    if args == ["--ff-only"]:
        return True
    if len(args) != 3 or args[0] != "--ff-only" or args[1][:1] == "-" or args[2] != p.base:
        return False
    try:
        remote = _config(p, "branch.%s.remote" % p.base)
    except GateError:
        return False
    return remote is not None and remote != "" and args[1] == remote


_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9-]*")   # a git config variable name: the last part of ``remotes.<group>``


def _config_all(p: Policy, key: str) -> list:
    return _read_once(p, "all:" + key, lambda: gitinfo.config_values(p.root, key))


def _fetch_sources(sub: str, args: list, p: Policy) -> list:
    """The remotes ``fetch``, ``pull`` or ``remote update`` with ``args`` may fetch from (F-20261210-c9e9): ``--all`` or
    ``--multiple`` (and ``remote update`` naming nothing): every configured remote; a word that is a remote: it; a word that is a
    ``remotes.<group>``: its members (every word is looked at, failing closed: an option's value cannot be told from a remote);
    a fetch or pull that names none: every configured remote when ``fetch.all`` may be true (F-20261210-84kc: ``_may_be_true``,
    so an unreadable key counts; ``remote.<r>.skipFetchAll`` only narrows and is not read), else ``branch.<current>.remote``, else
    ``origin``. A ``GateError`` of any other read propagates."""
    words = [w for w in args if w[:1] != "-"]
    if sub == "remote":
        words = words[1:]   # after `update`
    remotes = _remotes(p)
    if any(_long_option(w, "--all") or _long_option(w, "--multiple") for w in args) or (sub == "remote" and not words):
        return list(remotes)
    names: list = []
    resolved = False
    for word in words:
        if word in remotes:
            names.append(word)
            resolved = True
        elif _VARIABLE.fullmatch(word) is not None:
            members = [m for value in _config_all(p, "remotes.%s" % word) for m in value.split()]
            names.extend(members)
            resolved = resolved or bool(members)
        if resolved and sub != "remote":
            break
    if not resolved and sub != "remote":
        tracked =_config(p, "branch.%s.remote" % p.branch) if p.branch is not None else None   # read first: a failure refuses, as before
        if _may_be_true(p, "fetch.all"):
            return list(remotes)
        names.append(tracked if tracked else "origin")
    return names


def _destination_hit(dst: str, base: str) -> bool:
    """Whether the destination of a fetch refspec is the base or a pattern that can hold it or sits under ``refs/heads``
    (finding 2, decision of 2026-12-10): ``*`` matches anything, so ``refs/*``, ``refs/heads/*`` and ``refs/heads/m*`` hit.
    F-20261213-aqp2 (controller decision of 2026-12-13, narrowing): a destination that holds any character outside ASCII (U+0000-U+007F;
    a lone surrogate from a non-UTF-8 config value too) is a hit, whatever it spells: the fail-closed reading of the file system's
    Unicode case fold (U+017F folds to ``s``, so ``refs/head<U+017F>/main`` is ``refs/heads/main`` there), with no Unicode table (spec
    :692 "no result depends on the interpreter's Unicode data"). It refuses ``refs/remotes/o/<non-ASCII>`` too (an accepted over-refusal)."""
    if not dst.isascii():
        return True
    if "*" not in dst:
        return _is_base(dst, base)
    fold, fb = _fold(dst), _fold(base)
    if fold.startswith(("refs/heads/", "heads/")):
        return True
    return any(re.fullmatch(".*".join(re.escape(part) for part in fold.split("*")), name, re.S) is not None
               for name in (fb, "heads/" + fb, "refs/heads/" + fb))


def _local_destination(dst: str) -> bool:
    """hk22-fr F2 (spec :174 "a fetch into a local branch"): whether the destination of a configured fetch refspec is, or may be
    (fail closed), a local branch: a name that is not a full ref (git reads ``other`` as ``refs/heads/other`` for a branch), a name
    under ``refs/heads/``, or a pattern whose fixed start is a start of ``refs/heads/`` (``refs/*``, ``refs/h*``). The default
    ``refs/remotes/<r>/*``, tags and notes are not. The ``refs/`` test of a full ref has no case fold (``Refs/heads/x`` is not a full
    ref, git reads it as a branch name, so it counts); the ``refs/heads/`` tests fold ASCII case (``_fold``, as ``_destination_hit``
    does: a case-insensitive file system gives ``refs/Heads/x`` and ``refs/heads/x`` one ref, F-20261213-dg9g), so ``refs/Heads/x`` and
    ``refs/HEADS/x`` count; ``refs/Remotes/o/x`` does not fold to ``refs/heads/`` and stays not local. F-20261213-aqp2 (controller
    decision of 2026-12-13, narrowing): a destination that holds any character outside ASCII (U+0000-U+007F; a lone surrogate from
    a non-UTF-8 config value too) counts, whatever it spells: the fail-closed reading of the file system's Unicode case fold (U+017F
    folds to ``s``, so ``refs/head<U+017F>/x`` is ``refs/heads/x`` there), with no Unicode table (spec :692 "no result depends on the
    interpreter's Unicode data"); it counts ``refs/remotes/o/<non-ASCII>`` too (an accepted over-refusal). This is the reading of a
    configured ``remote.<r>.fetch`` (``fetch``, ``pull``, ``remote update``, ``remote prune``); a refspec word or a refmap spec with
    a non-empty destination is refused whatever it spells (``_fetch_destination``)."""
    if not dst.isascii():
        return True
    if not dst.startswith("refs/") or _fold(dst).startswith("refs/heads/"):
        return True
    return "*" in dst and "refs/heads/".startswith(_fold(dst.partition("*")[0]))


def _fetch_config_hit(sub: str, args: list, p: Policy, local: bool = False) -> bool:
    """Finding 2 (F-20261210-c9e9): a configured ``remote.<r>.fetch`` value of a remote the command may fetch from whose
    destination is the base or a pattern under ``refs/heads`` moves the local base (``git fetch <r> <branch>`` too: git updates
    the remote-tracking ref of a named branch through the configured refspecs). ``local`` (hk22-fr F2, the bound agent's ref
    list): a destination that is a local branch (``_local_destination``) is a hit, whatever branch. A read that fails refuses
    (fail closed)."""
    try:
        for name in _fetch_sources(sub, args, p):
            for spec in _config_all(p, "remote.%s.fetch" % name):
                spec = spec[1:] if spec[:1] == "+" else spec
                src, colon, dst = spec.partition(":")
                if colon and spec[:1] != "^" and dst != "" and (_local_destination(dst) if local else _destination_hit(dst, p.base)):
                    return True
    except GateError:
        return True
    return False


def _options(args: list) -> list:
    """The words before a ``--`` (the words after it are operands, never options)."""
    return args[:args.index("--")] if "--" in args else args


def _prune_dry_run(args: list) -> bool:
    """F-20261210-jtu6: ``remote prune -n`` or ``--dry-run`` (any unambiguous abbreviation) writes nothing, unless a ``--n...`` option
    may negate it (``--no-dry-run`` after ``-n`` prunes for real in git 2.50: failing closed, any such option cancels the dry run)."""
    opts = _options(args)
    return any(w == "-n" or _long_option(w, "--dry-run") for w in opts) and not any(w[:3] == "--n" for w in opts)


def _add_fetches_mirror(args: list) -> bool:
    """F-20261210-fbra: ``remote add`` with a fetch (``-f``, a short cluster holding ``f``, ``--fetch`` or an abbreviation) and a
    mirror that is not ``--mirror=push`` (``--mirror``, ``--mirror=fetch``, any abbreviation or other value) fetches ``+refs/*:refs/*``
    and moves ``refs/heads/<base>`` (real git: a checked-out branch that sorts after it lets the fetch reach it first)."""
    opts = _options(args)
    return (any(_long_option(w, "--fetch") or (w[:1] == "-" and w[:2] != "--" and "f" in w) for w in opts)
            and any(_long_option(w, "--mirror") and w.partition("=")[2] != "push" for w in opts))


def _update_hit(sub: str, args: list, p: Policy) -> bool:
    """Whether the git subcommand ``sub`` with ``args`` moves the local base ref (spec §4 "refuses an update of the base branch
    from any branch"; plan :3786; decisions Q11 (b), GP4, GP5, F-20261210-j67d): ``branch`` with a write option and the base
    named; ``checkout -B`` / ``switch -C`` naming it; ``update-ref`` and ``symbolic-ref`` naming it, ``update-ref`` of ``HEAD`` (or
    ``@``, without ``--no-deref``) while the base is checked out, and ``update-ref --stdin`` (its input is not in the text);
    ``filter-branch`` unless it names ``--`` and every ref after it is a plain branch name other than the base (``HEAD`` only when
    the base is not checked out); ``fast-import`` (its input is not in the text); ``rebase`` (and ``pull``) with a positional word naming it,
    with ``--update-refs`` or while ``rebase.updateRefs`` may be true; ``branch -m`` of one name while the base is checked out; ``fetch`` and ``pull`` with a refspec whose destination is
    the base or holds ``*`` (a ``--refmap`` value is such a refspec: F-20261213-vw5t); ``worktree add -b/-B`` naming it; ``remote update`` and ``remote prune`` (not ``-n``) of a remote whose
    fetch refspec hits the base; ``remote add`` with a fetch and a mirror that is not ``--mirror=push``."""
    base = p.base
    on_base = _on_base(p)
    words = [w for w in args if w[:1] != "-"]
    if sub == "branch":
        if not is_git_write("branch", args):
            return False
        # a rename with one name renames the CURRENT branch: the base itself when it is checked out
        renames = any(_long_option(w, "--move") or (w[:2] != "--" and w[:1] == "-" and ("m" in w or "M" in w)) for w in args)
        return any(_names_base(w, base) for w in words) or (on_base and renames and len(words) == 1)
    if sub == "update-ref":
        if any(_names_base(w, base) or _long_option(w, "--stdin") for w in args):
            return True
        deletes = any(_long_option(w, "--delete") or (w[:1] == "-" and w[:2] != "--" and "d" in w) for w in args)
        if deletes and any(_fold(w) in ("head", "@") for w in args):   # F-20261210-qdry: `-d [--no-deref] HEAD` deletes .git/HEAD
            return True
        return on_base and "--no-deref" not in args and any(w in ("HEAD", "@") for w in args)
    if sub == "symbolic-ref":
        return any(_names_base(w, base) for w in args)
    if sub == "fast-import":
        return True
    if sub == "filter-branch":
        if "--" not in args:
            return True
        refs = args[args.index("--") + 1:]
        if not refs:   # no ref named: git rewrites HEAD
            return on_base
        return any((on_base if ref in ("HEAD", "@") else not _plain_branch(ref) or _names_base(ref, base)
                    or _fold(ref) == "heads/" + _fold(base))
                   for ref in refs)
    if sub == "rebase":
        return (any(_names_base(w, base) for w in words) or any(_long_option(w, "--update-refs") for w in args)
                or _rebase_updates_refs(p))
    if sub == "pull" and (any(_long_option(w, "--update-refs") for w in args)
                          or (not _ff_only_pull(args, p) and _rebase_updates_refs(p))):
        return True   # a pull that rebases updates the refs `rebase.updateRefs` names (the config may be true: fail closed)
    if sub in ("fetch", "pull"):
        for w in words + _refmap_specs(args)[0]:   # F-20261213-vw5t: a `--refmap=<spec>` value is read as a refspec word is
            dst = (w[1:] if w[:1] == "+" else w).partition(":")[2]
            if ":" in w and not dst.isascii():   # F-20261213-aqp2: a possible case-fold spelling of the base (`_destination_hit`), no Unicode table
                return True
            if ":" in w and (_is_base(dst, base) or "*" in dst):
                return True
        return _fetch_config_hit(sub, args, p)
    if sub == "remote":   # `remote update` and `remote prune` go through the configured refspecs; `remote add -f --mirror` fetches `refs/*`
        if words[:1] == ["add"]:
            return _add_fetches_mirror(args)
        return (words[:1] == ["update"] or (words[:1] == ["prune"] and not _prune_dry_run(args))) and _fetch_config_hit(sub, args, p)
    if sub in ("checkout", "switch"):
        letter = "B" if sub == "checkout" else "C"
        forced = False
        for w in args:
            if w[:2] == "--":
                name, eq, value = w[2:].partition("=")
                create = sub == "switch" and name[:6] == "force-" and "force-create".startswith(name)   # `--force-` abbreviates it
                forced = forced or create
                if create and eq and _names_base(value, base):   # `--force-create=main`
                    return True
            elif w[:1] == "-" and letter in w:
                forced = True
                if _names_base(w[w.index(letter) + 1:], base):
                    return True
        return forced and any(_names_base(w, base) for w in words)
    if sub == "worktree":
        for n, w in enumerate(args):
            if w in ("-b", "-B") and n + 1 < len(args) and _names_base(args[n + 1], base):
                return True
            if w[:2] in ("-b", "-B") and len(w) > 2 and _names_base(w[2:], base):
                return True
    return False


def _update_words(text: str, p: Policy) -> tuple:
    """``UPDATE_WORDS``, and ``remote`` when the text also names ``update``, ``prune`` or ``add`` or uses an alias that resolves to
    ``remote``: only ``git remote update``, ``prune`` and ``add`` fetch or delete refs, so a read-only ``git remote -v`` in a compound
    text is not given the shared compound line."""
    if _names_words(text, ("update", "prune", "add")) or _alias_names(text, p, ("remote",)):   # an alias that resolves to `remote`: fail closed
        return UPDATE_WORDS + ("remote",)
    return UPDATE_WORDS


def base_update_refusals(text: str, p: Policy) -> list:
    """``FAIL hook.bash.base.update`` for a plain git command that moves the local base ref from any branch, for every
    caller (plan :3786, :3801). A text that is not one plain git command that names one of ``UPDATE_WORDS`` gives the shared
    compound line (decision Q5 (a)); a config that does not load refuses a hit (decision Q8 (a))."""
    _check_list_args(text, p)
    call, lines = _reach(text, p, _update_words(text, p))
    if call is None or not _update_hit(call.sub, call.args, p):   # every subcommand `_update_hit` accepts is in UPDATE_WORDS
        return lines
    if p.cfg_error is not None:
        return _config_line(p, call.sub)
    return ["FAIL hook.bash.base.update: %s is protected; do not move it locally, merge a pull request" % safe_text(p.base)]


# ---- Task 3b.3 part 1b: the bound agent's ref list (plan :3778-3785; table rows RF1-RF34, decisions Q12-Q15, CD2, CD5, CD6).
# A bound agent works only on the branch of its dispatch record. Closed grammars (decision Q14 (a)): what a list does not
# name is refused where it could move a ref, failing closed. Names are compared as ``str`` exactly (CD10).
REF_LINE = "FAIL hook.bash.ref: this agent works only on %s; " + _WAY
REF_NONE = "FAIL hook.bash.ref: this agent works only on its recorded branch, and none is recorded; " + _WAY   # no record, or ""
_G_FIRST = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")   # the first character of a group name, ``[a-z0-9]``
_G_REST = _G_FIRST | frozenset("-")
_BRANCH_FILTERS = frozenset(("--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "--sort", "--format"))
_BRANCH_LONG = frozenset(("--list", "--all", "--remotes", "--verbose", "--quiet", "--show-current", "--ignore-case",
                          "--no-color", "--no-column", "--no-abbrev", "--omit-empty", "--color", "--column", "--abbrev"))
_BRANCH_LISTING = frozenset(("--list", "--show-current", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at"))
_REBASE_VALUES = frozenset(("--onto", "-s", "--strategy", "-X", "--strategy-option", "-x", "--exec", "-C", "--whitespace"))


def _ref_state(p: Policy) -> Optional[tuple]:
    """``(role, recorded branch)`` of the calling agent, or ``None`` when its record cannot be read (a ``GateError``, a wrong
    shape: fail closed, row ET10)."""
    try:
        got = p.state_access()
    except GateError:
        return None
    if type(got) is not tuple or len(got) != 3:
        return None
    tops, fails, record = got   # row ET10: tops an exact frozenset of str, fails an exact list of str
    if type(tops) is not frozenset or any(type(top) is not str for top in tops):
        return None
    if type(fails) is not list or any(type(fail) is not str for fail in fails):
        return None
    if type(record) is not tuple or len(record) != 4 or type(record[0]) is not str or type(record[3]) is not str:
        return None
    return record[0], record[3]


def _plain_words(args: list, values=frozenset()) -> list:
    """The words of ``args`` that are not options (a lone ``-`` and every word after ``--`` count; the next word of an option
    of ``values`` is its value and does not)."""
    out: list = []
    skip = after = False
    for word in args:
        if skip:
            skip = False
        elif after or word[:1] != "-" or word == "-":
            out.append(word)
        elif word == "--":
            after = True
        elif word in values:
            skip = True
    return out


def _refmap_specs(args: list) -> tuple:
    """F-20261213-vw5t: ``(specs, rest)`` of a fetch or pull: the values of ``--refmap=<spec>`` and ``--refmap <spec>`` (any
    unambiguous abbreviation, or one git rejects: ``_long_option``, failing closed; a ``--refmap`` last in the words has no value) and
    the words without them. A refmap spec is a fetch refspec that maps the refs named on the command line to local refs (git's
    ``--refmap``), so it is read as a refspec word. The words after a ``--`` are operands."""
    specs: list = []
    rest: list = []
    take = after = False
    for word in args:
        if take:
            specs.append(word)
            take = False
        elif after:
            rest.append(word)
        elif word == "--":
            after = True
            rest.append(word)
        elif _long_option(word, "--refmap"):
            name, eq, value = word.partition("=")
            if eq:
                specs.append(value)
            else:
                take = True
        else:
            rest.append(word)
    return specs, rest


def _fetch_destination(args: list) -> bool:
    """Row RF22: a refspec of a fetch (a word after the remote) with a non-empty destination, which writes a local ref
    (F-20261213-vw5t: a ``--refmap`` spec too, whatever the words after the remote; ``--refmap=`` with an empty value only turns the
    configured mapping off and has no destination). F-20261213-rr4v: a space-form ``--refmap <value>`` is read two ways and a
    destination in either refuses: the refmap-aware reading (``_refmap_specs``: the value is a spec, the words after it are the
    remote slot and refspecs) and the plain-word reading of the parent (``_plain_words(args)[1:]``: the value is the remote slot, so
    ``git fetch --refmap origin main:y`` still reads ``main:y``), whatever git reads the value as."""
    specs, rest = _refmap_specs(args)
    for word in specs + _plain_words(rest)[1:] + _plain_words(args)[1:]:
        if word.partition(":")[2] != "":   # a leading `+` (force) does not change the destination
            return True
    return False


def _branch_refused(args: list, r: str) -> bool:
    """Rows RF13-RF16 (decision Q14 (a), a closed grammar): ``True`` when ``git branch args`` creates, moves, copies, deletes or
    forces a branch other than ``r``, or holds an option outside the grammar. A listing (``--list``, a filter, no name) passes;
    a name without a write option or ``-l`` creates a branch."""
    names: list = []
    mode = None   # "move" (delete, move, copy: the same check of every name) or "force" (the first name only); "move" wins
    listing = after = False
    skip = False
    for word in args:
        if skip:
            skip = False
        elif after or word[:1] != "-" or word == "-":
            names.append(word)
        elif word == "--":
            after = True
        elif word[:2] == "--":
            name, eq, _value = word.partition("=")
            if name in ("--delete", "--move", "--copy"):
                mode = "move"
            elif name in ("--force", "--track", "--no-track"):
                mode = mode or "force"
            elif name in _BRANCH_LONG or name in _BRANCH_FILTERS:
                listing = listing or name in _BRANCH_LISTING
                skip = name in _BRANCH_FILTERS and not eq
            else:
                return True
        else:
            for ch in word[1:]:
                if ch in "dDmMcC":
                    mode = "move"
                elif ch in "ft":
                    mode = mode or "force"
                elif ch == "l":
                    listing = True
                elif ch not in "arvqi":
                    return True
    if mode is not None:
        return any(name != r for name in (names[:1] if mode == "force" else names))
    return bool(names) and not listing


def _switch_refused(sub: str, args: list, r: str) -> bool:
    """Rows RF9-RF12: ``git switch`` / ``git checkout`` with a create, force, detach, track or orphan option, or naming anything
    but the recorded branch, is refused; the forms with ``--`` restore files (``git checkout [<tree>] -- <paths>``)."""
    if is_git_write(sub, args):
        return True
    words: list = []
    for word in args:
        if word == "--":
            return False
        if word[:1] != "-" or word == "-":
            words.append(word)
    return bool(words) and words != [r]


def _less_destination_ok(p: Policy, r: str) -> bool:
    """Row RF19 (decision Q13 (a)): whether a push with no refspec updates only ``r``: ``push.default`` unset, ``simple``,
    ``upstream`` or ``current``; ``branch.<r>.merge`` (when ``push.default`` reads it) names ``r``; no remote has a ``push`` or
    ``mirror`` key. A git read error refuses."""
    try:
        default = _config(p, "push.default")
        if default not in (None, "simple", "upstream", "current"):
            return False
        if default != "current":
            merge = _config(p, "branch.%s.merge" % r)
            if merge is not None and merge not in (r, "refs/heads/" + r):
                return False
        for remote in _remotes(p):
            if _config(p, "remote.%s.push" % remote) is not None or _config(p, "remote.%s.mirror" % remote) is not None:
                return False
    except GateError:
        return False
    return True


def _push_ref_refused(p: Policy, args: list, r: str) -> bool:
    """Rows RF17-RF20: a push with a mode, a tag option, an unknown option, a glob, a malformed refspec, a destination that is not
    ``r`` or ``refs/heads/r`` (``HEAD`` and ``@`` read as the current branch), or no refspec and a destination that is not ``r``."""
    positionals, modes, deletion, unknown = _push_words(args)
    if modes or unknown or "--tags" in args or "--follow-tags" in args:
        return True
    refspecs = positionals[1:]
    if not refspecs:
        return not deletion and not _less_destination_ok(p, r)
    for word in refspecs:
        spec = word[1:] if word[:1] == "+" else word
        src, colon, dst = spec.partition(":")
        if spec[:1] == "^" or "*" in spec:   # an exclusion or a glob (any other malformed spec has a destination that is not r)
            return True
        dst = dst if colon else src
        if dst in ("HEAD", "@"):
            dst = p.branch if p.branch is not None else ""
        if dst != r and dst != "refs/heads/" + r:
            return True
    return False


def _group_branch_ok(role: str, r: str, args: list) -> bool:
    """Rows RF24-RF30: ``worktree add -b <p>/<s>/<g> <path> [<start>]`` by a ``stream_controller`` recorded ``<p>/<s>/main``,
    ``<g>`` matching ``[a-z0-9][a-z0-9-]*`` and not ``main`` (an explicit character set, no Unicode database), in exactly that
    word order."""
    parts = r.split("/")
    if role != "stream_controller" or len(parts) != 3 or parts[2] != "main":
        return False
    if len(args) not in (4, 5) or args[1] != "-b" or args[3][:1] == "-" or (len(args) == 5 and args[4][:1] == "-"):   # args[0] is "add"
        return False
    prefix = "%s/%s/" % (parts[0], parts[1])
    g = args[2][len(prefix):]
    return (args[2].startswith(prefix) and g != "main" and g[:1] in _G_FIRST and all(ch in _G_REST for ch in g))


def ref_refusals(text: str, p: Policy) -> list:
    """The ``FAIL hook.bash.ref`` line of a subagent's git command that moves a ref other than its recorded branch (plan
    :3778-3785): any git write while the worktree is not on the recorded branch or when none is recorded (the action writes of
    ``WRITE_ACTIONS`` and ``WRITE_UNLESS`` too, ``git notes add``, ``git remote add``, ``git refs migrate``: F-20261210-yvhk);
    ``git switch`` /
    ``git checkout`` of anything else, creations, ``git branch`` of another name, a push whose destination is not the recorded
    branch, ``update-ref`` and ``tag``, a fetch or pull with a local destination (a refspec word, or a configured
    ``remote.<r>.fetch`` of a remote it fetches from: ``fetch``, ``pull``, ``remote update``, ``remote prune`` (not ``-n``); a
    ``--refmap`` spec with a destination is a refspec word; hk22-fr F2, hk22-rv1 RV1-1 and RV1-2), ``worktree add`` (except the group branch), a rebase
    with two words, ``stash branch``, ``symbolic-ref`` of two words. The main session is not limited by it. A text that is not
    one plain git command that names one of the words gives the shared compound line (decision Q5 (a))."""
    _check_list_args(text, p)
    call, lines = _reach(text, p, REF_WORDS)
    if call is None or call.sub not in REF_WORDS:
        return lines
    if p.agent_key == "session":
        return []
    sub, args = call.sub, call.args
    state = _ref_state(p)
    role, r = state if state is not None else ("", "")
    line = REF_LINE % safe_text(r) if r != "" else REF_NONE
    if is_git_write(sub, args):   # a recorded "" (or none) is never the checked-out branch, so it is "away" too
        try:
            away = worktrees.bound_branch(p.root) != r
        except GateError:
            away = True
        if away:
            return [line]
    if sub in ("update-ref", "tag"):
        refused = True
    elif sub == "push":
        refused = _push_ref_refused(p, args, r)
    elif sub in ("fetch", "pull"):   # hk22-fr F2 (Ruling 1): `pull` is a fetch into a local branch with a destination; both read the configured refspecs
        refused = _fetch_destination(args) or _fetch_config_hit(sub, args, p, True)
    elif sub == "remote":   # F-20261213-izr9: `remote prune` (not `-n`) deletes the local branches the configured refspecs map, as `update` writes them
        first = _plain_words(args)[:1]
        refused = (first == ["update"] or (first == ["prune"] and not _prune_dry_run(args))) and _fetch_config_hit(sub, args, p, True)
    elif sub == "worktree":
        refused = args[:1] == ["add"] and not _group_branch_ok(role, r, args)
    elif sub == "branch":
        refused = _branch_refused(args, r)
    elif sub in ("switch", "checkout"):
        refused = _switch_refused(sub, args, r)
    elif sub == "rebase":
        refused = len(_plain_words(args, _REBASE_VALUES)) >= 2
    elif sub == "stash":
        refused = _plain_words(args)[:1] == ["branch"]
    elif sub == "symbolic-ref":
        refused = len(_plain_words(args)) >= 2 or "-d" in args or "--delete" in args
    else:
        refused = False
    return [line] if refused else []


# ---- Task 3b.3 part 1c-A: the gh list (table revision 2, R-GH, sections 2.2 and 3.5). Part 1c-B narrows `gh pr merge` and
# `gh api` to the plan's pass shapes (plan :3789-3790): `_merge_line` and `_api_reason` below.
_NOT_GH = "the program is not gh"
GH_COMPOUND = "FAIL hook.bash.compound: gh runs as its own command (%s); " + _WAY   # plan :3788, R-GH
GH_NOT_GH = "FAIL hook.bash.not-gh: the program is not gh; " + _WAY   # CD7: a program word that is not gh
GH_OPTION = "FAIL hook.bash.not-gh: a gh option before the subcommand is refused; " + _WAY   # decision Q16 (i) (a)
GH_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch on the host; " + _WAY   # plan :3791
GH_ALIAS = "FAIL hook.bash.gh-alias: gh alias set and gh alias import can hide a pull-request merge; " + _WAY   # plan :3791
GH_API ="FAIL hook.bash.gh-api: %s; " + _WAY   # plan :3790, ruling (3b): every reason is fixed text, the endpoint and the values are never echoed
_API_MERGE = "the pull-request merge endpoint is refused with every method"
_API_FLAGS = frozenset(("--paginate", "--slurp", "-i", "--include", "--silent", "--verbose"))   # decision Q17 (a): the closed read set
_API_VALUED = frozenset(("-q", "--jq", "-t", "--template", "--cache", "--hostname"))
_API_METHOD = frozenset(("-X", "--method"))
_API_FIELD = frozenset(("-f", "--raw-field", "-F", "--field"))
_API_RAW = frozenset(("-f", "--raw-field"))
_API_SCHEME_HOST = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^/]*")
_API_SLASHES = re.compile(r"/+")
_API_TOKEN = re.compile(r"[A-Za-z0-9_]+")
_API_ROUNDS = 16   # decision Q18 (a): decode until stable; an endpoint that is still changing after this many rounds is refused


def _api_path(word: str) -> tuple:
    """``(path, reason)`` of one endpoint word by ruling (3b) and decision Q18 (a): one leading ``/``, the part from ``?`` or
    ``#`` and a ``scheme://host`` prefix removed, ``%XX`` decoded until stable (an invalid ``%`` stays literal), runs of ``/``
    collapsed and trimmed, ASCII-folded; ``reason`` (fixed text, else ``None``) refuses what does not decode to text, a
    ``.`` or ``..`` segment and a control character after decoding."""
    text = word[1:] if word[:1] == "/" else word
    for mark in ("?", "#"):
        text = text.split(mark, 1)[0]
    found = _API_SCHEME_HOST.match(text)
    if found:
        text = text[found.end():]
    try:
        for _round in range(_API_ROUNDS + 1):
            decoded = urllib.parse.unquote_to_bytes(text).decode("utf-8")
            if decoded == text:
                break
            text = decoded
        else:
            return "", "the endpoint is percent-encoded too deeply"
    except ValueError:   # UnicodeError: a lone surrogate, or bytes that are not UTF-8
        return "", "the endpoint is not text after percent-decoding"
    path = _fold(_API_SLASHES.sub("/", text).strip("/"))
    if any(ord(ch) < 32 or 127 <= ord(ch) < 160 for ch in path) or any(seg in (".", "..") for seg in path.split("/")):
        return "", "the endpoint holds a dot segment or a control character after decoding"
    return path, None


def _api_reason(args: list) -> Optional[str]:
    """The fixed reason ``gh api <args>`` is refused for, else ``None`` (ruling (3b), oracle O6b, decision Q17 (a)): the merge
    endpoint (six non-empty segments ``repos/*/*/pulls/*/merge`` in any word that is no option) with every method; else one
    endpoint, no method but ``GET``, no field or input (graphql: no method, one query from ``-f`` or ``--raw-field`` without the
    token ``mutation`` or ``mergePullRequest``, other fields allowed) and only options of the closed read set."""
    for word in args:
        if word[:1] != "-":
            path, reason = _api_path(word)
            segs = path.split("/")
            if reason is None and len(segs) == 6 and (segs[0], segs[3], segs[5]) == ("repos", "pulls", "merge"):
                return _API_MERGE
    endpoints, methods, fields = [], [], []
    i = 0
    while i < len(args):
        word = args[i]
        i += 1
        if word[:1] != "-":
            endpoints.append(word)
            continue
        name, value = word, None
        if word[:2] == "--":
            if "=" in word:
                name, value = word.split("=", 1)
        elif len(word) > 2:
            name, value = word[:2], word[2:]
            if value[:1] == "=":
                return "an option value that starts with = is refused"
        if name in _API_FLAGS:
            if value is not None:
                return "a flag with a value is refused"
            continue
        if name == "--input":
            return "an input option is refused"
        if name not in _API_VALUED and name not in _API_METHOD and name not in _API_FIELD:
            return "an option outside the read set is refused"
        if value is None:
            if i >= len(args):
                return "an option without its value is refused"
            value = args[i]
            i += 1
        if name in _API_METHOD:
            methods.append(value)
        elif name in _API_FIELD:
            fields.append((name, value))
    if len(endpoints) != 1:
        return "exactly one endpoint is required"
    path, reason = _api_path(endpoints[0])
    if reason is not None:
        return reason
    if path == "":
        return "the endpoint is empty"
    graphql = path == "graphql"
    if len(methods) > 1:
        return "a repeated method option is refused"
    if methods and graphql:
        return "a method option is refused with graphql"
    if methods and methods[0] != "GET":
        return "a method other than GET is refused"
    if not graphql:
        return "a field option is refused outside graphql" if fields else None
    queries = []
    for name, value in fields:
        key, eq, text = value.partition("=")
        if not eq:
            return "a graphql field without = is refused"
        if key == "query":
            if name not in _API_RAW:
                return "the graphql query must come from -f or --raw-field"
            queries.append(text)
    if len(queries) != 1:
        return "exactly one graphql query field is required"
    if any(token in ("mutation", "mergepullrequest") for token in _API_TOKEN.findall(_fold(queries[0]))):
        return "the graphql query holds the token mutation or mergePullRequest"
    return None


def _gh_named(text: str) -> bool:
    """R-GH trigger: a view of ``text`` or of a text nested in it (ruling R1, ASCII-folded; the texts RULE-A reads for git,
    ``_nested_views``: hk22-fr F1, Ruling 2) holds the whole token ``gh`` and the token ``api`` or ``alias``, or both ``pr``
    and ``merge``, or both ``pr`` and ``create`` (Task L2.2), or both ``pr`` and ``new`` (gh's alias of ``pr create``,
    F-20261215-s5tb), or both ``repo`` and ``sync``. A nesting past ``NESTED_C_DEPTH`` and an ANSI-C nested text (the ``refused``
    of ``_nested_views``) add no view here: RULE-A refuses such a text for every actor (``_write_indicated``), git word or not,
    so the hook refuses it with that line and the gh list adds none. When ``text`` runs a shell reading stdin (``stdin`` of
    ``_nested_views``, decision D11; hk22-fc, F-20261213-bdzp, Ruling 2) the tokens of every view also count together, as RULE-A
    reads a ``git`` token in any view (``_write_indicated``): ``echo 'g\\h' api -X PUT x | sh`` names gh through the view of the word
    ``'g\\h'`` and ``api`` through the view of the text, and ``echo gh pr 'mer\\ge' 1 | sh`` likewise."""
    views, _refused, stdin = _nested_views(text)
    sets = [set(_runs(_fold(view))) for pair in views for view in pair]
    if stdin:
        sets.append(set().union(*sets))
    for toks in sets:
        if "gh" in toks and ("api" in toks or "alias" in toks or {"pr", "merge"} <= toks or {"pr", "create"} <= toks
                             or {"pr", "new"} <= toks or {"repo", "sync"} <= toks):
            return True
    return False


GH_MERGE = "FAIL hook.bash.pr-merge: %s; " + _WAY   # plan :3789; the reasons below are fixed texts, never a value of the command
_MERGE_HOST = "merge.mode is host, so an agent may not run gh pr merge"
_MERGE_CONFIG = "merge.mode cannot be read (%s), so gh pr merge is refused"
_MERGE_CD = "the cd directory is in no worktree this caller may use"   # Q16 (iii) (b): `target_root` refuses the directory
_MERGE_OUTSIDE = "the config of the cd directory is outside its repository"
_MERGE_REQUIRED = "gh pr merge needs --merge (or -m) and --match-head-commit with a 40-character lowercase hex sha, each once"
_MERGE_SELECTOR = "gh pr merge takes at most one pull request selector, and it is not empty"
_MERGE_OTHER = ("gh pr merge allows only --delete-branch, --subject, --body, --body-file and --repo besides its two required "
                "options, each at most once, with a value for the last four")
_SHA40 = re.compile(r"[0-9a-f]{40}")   # used with fullmatch: plan :3789 "40 lowercase hex" (ASCII class, no Unicode fold)
_SHA_EQUALS = "--match-head-commit="
_MERGE_FLAGS = {"--merge": "merge", "-m": "merge", "--delete-branch": "delete", "-d": "delete"}   # plan :3789; a name counts once
_MERGE_VALUES = {"--subject": "subject", "-t": "subject", "--body": "body", "-b": "body", "--body-file": "body-file",
                 "-F": "body-file", "--repo": "repo", "-R": "repo"}


def _merge_args_reason(args: list) -> str:
    """The reason (``""`` for none) that the words after ``gh pr merge`` are not the plan's pass shape (plan :3789, oracle O6a,
    CD8): exactly one ``--merge``/``-m`` and one ``--match-head-commit <sha>`` (or ``=sha``), the sha full-matching
    ``[0-9a-f]{40}``; besides those only ``--delete-branch``/``-d`` and the value options ``--subject``/``-t``,
    ``--body``/``-b``, ``--body-file``/``-F``, ``--repo``/``-R`` (the next word is the value, whatever it starts with), each
    name at most once (a repeat is another, unlisted argument); at most one selector (a word that is not an option, not
    empty). No ``=`` form but the sha's, no cluster, exact case. Values are never echoed."""
    seen: set = set()
    selectors, i = 0, 0
    while i < len(args):
        word = args[i]
        i += 1
        if word == "--match-head-commit" or word.startswith(_SHA_EQUALS):
            if "sha" in seen:
                return _MERGE_REQUIRED
            seen.add("sha")
            if word == "--match-head-commit":
                if i >= len(args):
                    return _MERGE_REQUIRED
                word = args[i]
                i += 1
            else:
                word = word[len(_SHA_EQUALS):]
            if _SHA40.fullmatch(word) is None:
                return _MERGE_REQUIRED
        elif word in _MERGE_FLAGS or word in _MERGE_VALUES:
            name = _MERGE_FLAGS[word] if word in _MERGE_FLAGS else _MERGE_VALUES[word]
            if name in seen:
                return _MERGE_OTHER
            seen.add(name)
            if word in _MERGE_VALUES:
                if i >= len(args):
                    return _MERGE_OTHER
                i += 1
        elif word[:1] == "-":
            return _MERGE_OTHER
        else:
            selectors += 1
            if selectors > 1 or word == "":
                return _MERGE_SELECTOR
    if "merge" not in seen or "sha" not in seen:
        return _MERGE_REQUIRED
    return ""


def _merge_line(args: list, p: Policy, scan) -> list:
    """The ``hook.bash.pr-merge`` lines of ``gh pr merge <args>`` (plan :3789): refused unless ``agent_may_merge(p.cfg)``; a
    config that cannot say (a ``GateError``: ``cfg`` None, an invalid ``merge.mode``) is a refusal with the config reason
    (T3 row GT7, GM15); then the shape of ``args`` (``_merge_args_reason``); then, in the ``cd <dir> &&`` form, the
    directory's own config (``_cd_merge_reason``, decision Q16 (iii) (b)). Every actor gets the same line."""
    try:
        allowed = agent_may_merge(p.cfg)
    except GateError as e:
        return [GH_MERGE % (_MERGE_CONFIG % safe_text(p.cfg_error if p.cfg is None and p.cfg_error is not None else e))]
    if not allowed:
        return [GH_MERGE % _MERGE_HOST]
    reason = _merge_args_reason(args)
    if not reason and scan.cd is not None:
        reason = _cd_merge_reason(scan, p)
    return [GH_MERGE % reason] if reason else []


def _cd_merge_reason(scan, p: Policy) -> str:
    """Decision Q16 (iii) (b) (T3 :500; R2 3.5 GT4): the reason (``""`` for none) the ``cd <dir> &&`` form of a ``gh pr merge``
    of the pass shape is refused for its directory. The directory resolves as ``target_root`` resolves it (a git top level the
    caller may use); the config at that top level must allow too (``agent_may_merge`` of ``config.load``, the reading the cwd's
    config gets); a config that does not load, or whose file resolves outside that top level, is the config reason."""
    top, fails = target_root(scan, None, p)
    if fails:
        return _MERGE_CONFIG % _MERGE_CD
    path = os.path.realpath(os.path.join(top, config.CONFIG_PATH))
    if os.path.commonpath([path, top]) != top:
        return _MERGE_CONFIG % _MERGE_OUTSIDE
    try:
        allowed = agent_may_merge(config.load(top))
    except GateError as e:
        return _MERGE_CONFIG % safe_text(e)
    return "" if allowed else _MERGE_HOST


PR_CREATE = "FAIL hook.bash.pr-create: %s; " + _WAY   # Task L2.2 (process learnings C3): every reason is fixed text, no value is echoed
_PR_GRAMMAR = ("gh pr create allows only --base, --head, --title, --body-file, --repo, --label, --reviewer, --assignee, "
               "--milestone and --project (each with its next word as the value, or --body-file=<file>), --draft and "
               "--no-maintainer-edit, and their short forms")
_PR_COUNT = "gh pr create needs exactly one --body-file (or -F)"
_PR_STDIN = "the body file - is standard input, which is not read"
_PR_VALUES = frozenset(("--base", "-B", "--head", "-H", "--title", "-t", "--repo", "-R", "--label", "-l", "--reviewer", "-r",
                        "--assignee", "-a", "--milestone", "-m", "--project", "-p"))
_PR_BODY_FILE = frozenset(("--body-file", "-F"))
_PR_FLAGS = frozenset(("--draft", "-d", "--no-maintainer-edit"))
_PR_BODY_EQUALS = "--body-file="


def _pr_create_lines(args: list, p: Policy, scan) -> list:
    """The ``hook.bash.pr-create`` lines of ``gh pr create <args>``, or of its alias ``gh pr new <args>`` (Task L2.2, process
    learnings C3; F-20261215-s5tb), every actor the same, no git,
    config or state read. The words lie in a closed grammar, read left to right, the first word outside it refusing at once: the
    value options of ``_PR_VALUES`` and ``--body-file``/``-F`` (the next word is the value, whatever it starts with), the one
    ``=`` form ``--body-file=<value>``, and the flags of ``_PR_FLAGS``; a repeat is allowed but the body file options together
    occur exactly once. The value ``-`` (standard input) is refused. The file is the value joined to the command's working
    directory (the ``cd`` directory of the ``cd <dir> &&`` form, else ``p.cwd``; an absolute value stays itself); it is read by
    ``prbody.read_raw``, then judged by ``prbody.text_problems`` and ``prbody.placeholder_hits`` (one line per line holding
    hits, as ``gate_pr_body`` groups them). A passing body gives no line."""
    bodies, i = [], 0
    while i < len(args):
        word = args[i]
        i += 1
        if word.startswith(_PR_BODY_EQUALS):
            bodies.append(word[len(_PR_BODY_EQUALS):])
        elif word in _PR_VALUES or word in _PR_BODY_FILE:
            if i >= len(args):
                return [PR_CREATE % _PR_GRAMMAR]
            if word in _PR_BODY_FILE:
                bodies.append(args[i])
            i += 1
        elif word not in _PR_FLAGS:
            return [PR_CREATE % _PR_GRAMMAR]
    if len(bodies) != 1:
        return [PR_CREATE % _PR_COUNT]
    if bodies[0] == "-":
        return [PR_CREATE % _PR_STDIN]
    try:
        raw = prbody.read_raw(os.path.join(scan.cd if scan.cd is not None else p.cwd, bodies[0]))
    except GateError as e:
        return [PR_CREATE % ("the body file is %s" % e)]
    problems = prbody.text_problems(raw)
    if problems:
        return [PR_CREATE % ("the body file fails check pr-body.%s: %s" % problems[0])]
    by_line: dict = {}
    for line, token in prbody.placeholder_hits(raw.decode("utf-8")):
        by_line.setdefault(line, []).append(token)
    return [PR_CREATE % ("the body file fails check pr-body.placeholder.%d: %s" % (line, ", ".join(by_line[line])))
            for line in sorted(by_line)]


def gh_refusals(text: str, p: Policy) -> list:
    """The lines of the ``gh`` list (plan :3787-3791, R-GH): a text that names ``gh`` with ``api``, ``alias``, ``pr merge``,
    ``pr create`` (``pr new`` is gh's alias of it) or ``repo sync`` is refused unless it is exactly one plain command whose program (after the ``env`` unwrapping of ``git_call``,
    or the ``cd <dir> &&`` form) is ``gh`` by basename. Not plain, or the program is a shell (T3 row GT2, ``sh -c 'gh api x'``):
    ``FAIL hook.bash.compound`` with the scanner's reason (``the program is not gh`` for a shell); another program, or a refused
    ``env`` wrapper: ``FAIL hook.bash.not-gh`` (CD7); an option before the subcommand (decision Q16 (i) (a)): the same id. The
    rules then read the words of the command: ``gh repo sync`` is ``hook.bash.gh-sync``; ``gh alias set`` and ``gh alias import``
    are ``hook.bash.gh-alias``. ``gh pr merge`` is refused (``hook.bash.pr-merge``, a fixed reason) unless ``agent_may_merge`` of
    the config is true and its words are the plan's pass shape (``_merge_line``), and, in the ``cd <dir> &&`` form, the config of
    the directory's top level allows too (decision Q16 (iii) (b)). ``gh pr create`` and its alias ``gh pr new`` (Task L2.2, process learnings C3;
    F-20261215-s5tb) are refused (``hook.bash.pr-create``, fixed reasons) unless their words lie in the closed grammar of ``_pr_create_lines`` and its one body
    file passes the ``prbody`` checks; every other ``gh pr`` subcommand passes.
    ``gh api`` (ruling (3b), oracle O6b, decisions Q17 (a), Q18 (a)): the pull-request merge endpoint (six non-empty segments
    ``repos/*/*/pulls/*/merge`` after the endpoint is normalised) is ``hook.bash.gh-api`` with every method; any other call
    passes only as a read (no method but ``GET``, no field or input, one endpoint, options of the closed read set; graphql: one
    query from ``-f`` or ``--raw-field`` with no token ``mutation`` or ``mergePullRequest``), else ``hook.bash.gh-api`` with a
    fixed reason. Every actor gets the same lines; the config is read for ``pr merge`` only, and git, the caller's worktrees
    (``target_root``) and a second config only for the cd form of a ``pr merge`` of the pass shape."""
    _check_list_args(text, p)
    if not _gh_named(text):
        return []
    scan = shellscan.scan(text)
    if not scan.plain:
        return [GH_COMPOUND % safe_text(scan.reason)]
    argv, refused = scan.argv, False
    if argv and _basename(argv[0]) == "env":
        argv, _operands, refused = _env_unwrap(argv, [])
    if refused or not argv:
        return [GH_NOT_GH]
    if _basename(argv[0]) in _SHELLS:
        return [GH_COMPOUND % _NOT_GH]
    if _basename(argv[0]) != "gh":
        return [GH_NOT_GH]
    words = argv[1:]
    group = words[0] if words else ""
    action = words[1] if len(words) > 1 else ""
    if group[:1] == "-" or (group in ("pr", "repo", "alias") and action[:1] == "-"):
        return [GH_OPTION]
    if group == "api":
        reason = _api_reason(words[1:])
        return [GH_API % reason] if reason else []
    if group == "pr" and action == "merge":
        return _merge_line(words[2:], p, scan)
    if group == "pr" and action in ("create", "new"):   # `new` is gh's alias of `create` (F-20261215-s5tb)
        return _pr_create_lines(words[2:], p, scan)
    if group == "repo" and action == "sync":
        return [GH_SYNC]
    if group == "alias" and action in ("set", "import"):
        return [GH_ALIAS]
    return []
