"""Tool ``doctor``: checks an initialised project and writes nothing (spec 4; plan Task 4d.3; rulings (4c), (4d)).

``python3 -m gates.tools.doctor --root R [--json]`` prints one line per check, in a fixed order, and exits 0 only
when every line passes, 1 for a FAIL, 2 for a usage error. ``doctor`` is a command, not a gate: it is in neither
``GATES`` nor ``run_all``. It makes no git write call, calls no ``gh`` write, and calls ``index.render`` (in memory),
never ``index.regenerate``. Standard library only.

Files doctor reads itself (CLAUDE.md, .gitignore, settings.json, the CI workflow) go through ``_read_bytes``: each
component is opened from the descriptor of the one before with ``O_NOFOLLOW``.
``.strict-delivery/config.yml``, the context file, every register record, the architecture file and the two hook files
are read once through the per-run ``_Reader`` (that same walk): the config is parsed by ``config.load_read``, the context
file by ``context.load_text``, and ``gate_schema.check``, ``index.render`` and ``githooks.status`` take their bytes from
the reader (``read=``, ``_lib_read``, ``_hook_read``), so no file is opened twice in a run; the plugin manifest is read
once by ``_Reader.manifest`` (``plugin.manifest``: opened non-blocking and ``fstat``ed; a symlinked ``plugin.json`` is
followed, FS6). The plan folders' handoffs of ``index.render`` are read the same way. Files a library still reads by path
are not covered by that: the framework's own files (the schemas, templates and profiles under its install directory), which
lie outside the repository under test.
"""
from __future__ import annotations

import errno
import json
import os
import stat
import sys
from typing import Optional

from gates import gate_schema
from gates.lib import config, context, dispatch, gitinfo, host, managed, plugin, schema, templates, yamlsub
from gates.lib.result import GateError, Line, Result, gate_args, run_check, safe_text
from gates.tools import githooks, index

WORKFLOW = ".github/workflows/strict-delivery.yml"
SETTINGS = ".claude/settings.json"
CONFIG = ".strict-delivery/config.yml"
UNSET = "unset (Claude Code default)"
NEITHER = "neither extra installed: this repository is gated only inside Claude sessions"
NOT_FW = ("%s is the framework's own directory; pass the target repository's top level with --root <path>, "
          "or run /strict-delivery:doctor from a consumer repository")
FAILED_VERSION = "not checked: doctor.version failed"
FAILED_INDEXES = "not checked: doctor.indexes failed"
UPGRADE = "stale; run /strict-delivery:upgrade"
SHOWN_MAX = 64
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_DIRECTORY = getattr(os, "O_DIRECTORY", 0)


class _Unreadable(Exception):
    """A file doctor reads itself cannot be read; the message is the reason (without the path).

    ``kind`` names what the ``lstat`` found (``symlink`` for the last component, ``parent-symlink`` for a component above it,
    ``notregular`` or ``other``; F-20261212-pmdf: the text of a refusal depends on the position); ``late`` is True when the refusal
    came from the open or the ``fstat`` of the descriptor (the object changed after its ``lstat``), False otherwise."""

    def __init__(self, reason: str, kind: str = "other", late: bool = False) -> None:
        super().__init__(reason)
        self.kind, self.late = kind, late


def _why(e: BaseException) -> str:
    return str(e) if isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e)


def _read(root: str, rel: str) -> Optional[str]:
    """The text of the regular file ``rel`` under ``root`` (see ``_read_bytes``); non-UTF-8 is a reason."""
    data = _read_bytes(root, rel)
    if data is None:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise _Unreadable("is not valid UTF-8") from None


def _read_bytes(root: str, rel: str) -> Optional[bytes]:
    """The bytes of the regular file ``rel`` under ``root``; ``None`` when it is absent. Every component is
    ``lstat``ed (a symlink or a non-directory parent and a non-regular file are refused) and then opened from the
    descriptor of the one before it with ``O_NOFOLLOW`` (a parent also ``O_DIRECTORY``, the file also ``O_NONBLOCK``)
    and the file ``fstat``ed, so an object swapped in after its check is refused and never read outside the root and a
    FIFO never blocks; any OSError is a reason."""
    parts = rel.split("/")
    try:
        fd = os.open(root, os.O_RDONLY | _DIRECTORY)
    except OSError as e:
        raise _Unreadable("cannot be read (%s)" % (e.strerror or type(e).__name__)) from None
    try:
        for i, part in enumerate(parts):
            shown = "/".join(parts[:i + 1])
            last = i == len(parts) - 1
            try:
                st = os.lstat(part, dir_fd=fd)
            except FileNotFoundError:
                return None
            except OSError as e:
                raise _Unreadable("cannot be read (%s)" % (e.strerror or type(e).__name__)) from None
            if stat.S_ISLNK(st.st_mode):
                raise _Unreadable("is a symlink" if last else "parent %s is a symlink" % shown,
                                  "symlink" if last else "parent-symlink")
            if last and not stat.S_ISREG(st.st_mode):
                raise _Unreadable("is not a regular file", "notregular")
            if not last and not stat.S_ISDIR(st.st_mode):
                raise _Unreadable("parent %s is not a directory" % shown)
            flags = os.O_RDONLY | _NOFOLLOW | (_NONBLOCK if last else _DIRECTORY)
            try:
                nxt = os.open(part, flags, dir_fd=fd)
            except OSError as e:
                raise _Unreadable(_open_reason(e, part, fd, shown, last), "other", True) from None
            os.close(fd)
            fd = nxt
        if not stat.S_ISREG(os.fstat(fd).st_mode):  # swapped to a FIFO or a directory after the lstat
            raise _Unreadable("is not a regular file", "notregular", True)
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            data = fh.read()
    except OSError as e:
        raise _Unreadable("cannot be read (%s)" % (e.strerror or type(e).__name__)) from None
    finally:
        if fd >= 0:
            os.close(fd)
    return data


def _parents(root: str, rel: str) -> None:
    """Refuse a symlink or a non-directory among the parents of ``rel`` (``config.load_read`` through a path read would follow a
    symlinked parent and read outside the root); an absent parent is left to the reader's own reason."""
    parts = rel.split("/")
    for i in range(len(parts) - 1):
        shown = "/".join(parts[:i + 1])
        try:
            st = os.lstat(os.path.join(root, shown))
        except OSError:
            return
        if stat.S_ISLNK(st.st_mode):
            raise _Unreadable("parent %s is a symlink" % shown)
        if not stat.S_ISDIR(st.st_mode):
            raise _Unreadable("parent %s is not a directory" % shown)


def _open_reason(e: OSError, name: str, fd: int, shown: str, last: bool) -> str:
    """The reason an ``O_NOFOLLOW`` open failed: a symlink put in place after the ``lstat`` is named as one."""
    link = e.errno in (errno.ELOOP, errno.EMLINK)
    if not link and e.errno == errno.ENOTDIR:
        try:
            link = stat.S_ISLNK(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode)
        except OSError:
            link = False
    if link:
        return "is a symlink" if last else "parent %s is a symlink" % shown
    if e.errno == errno.ENOTDIR:
        return "parent %s is not a directory" % shown
    return "cannot be read (%s)" % (e.strerror or type(e).__name__)


class _Reader:
    """The per-run read-once reader (plan Task 4d.4; F-20261129-4hj9): one is made by ``_lines`` for the root.

    ``bytes(rel)``: the bytes of the regular file ``rel`` (an exact ``str``, a normalised ``/``-separated path below the
    root: no empty, ``.`` or ``..`` component and no NUL, else a ``GateError``) read through ``_read_bytes``' descriptor
    walk; ``None`` when absent; ``_Unreadable`` for a refusal. The first ask reads; every later ask for the same ``rel``
    returns the same bytes (or ``None``) or raises the same refusal and opens nothing.

    ``at(base, rel)``: the same for ``rel`` below an exact ``str`` ``base``: the root (as given or as ``os.path.abspath``
    spells it) or the git common directory of the root, the two bases ``_locate`` returns (the hooks directory may lie below
    the common directory); any other base is a ``GateError`` and nothing is opened (F-20261212-z4da). ``bytes(rel)`` is
    ``at(root, rel)``, and the memo is keyed by ``(base, rel)``.

    ``manifest(framework_dir)``: ``plugin.manifest`` of an exact ``str`` directory, read once the same way (the result
    is the one parsed ``dict``, not to be changed; a ``GateError`` is remembered and raised again with its text). The
    manifest is not read through the walk: a symlinked ``plugin.json`` is followed (FS6, OQ-D1 (a)); the library
    opens it non-blocking and refuses a non-regular file. The ``dict`` goes to ``plugin.version_in`` and
    ``plugin.repository_slug_in``."""

    def __init__(self, root: str) -> None:
        self.root = root
        self._memo: dict = {}
        self._common_dir_memo: Optional[str] = None

    def _common(self) -> str:
        """The git common directory of the root (``_common_dir``), asked of git once per reader."""
        if self._common_dir_memo is None:
            self._common_dir_memo = _common_dir(self.root)
        return self._common_dir_memo

    def bytes(self, rel: str) -> Optional[bytes]:
        return self.at(self.root, rel)

    def at(self, base: str, rel: str) -> Optional[bytes]:
        if type(base) is not str:
            raise GateError("the base to read from must be a str")
        if type(rel) is not str:
            raise GateError("the path to read must be a str")
        parts = rel.split("/")
        if "\x00" in rel or any(p in ("", ".", "..") for p in parts):
            raise GateError("%s: not a normalised relative path" % safe_text(rel))
        if base != self.root and base != os.path.abspath(self.root) and base != self._common():
            raise GateError("%s: not the root or the git common directory of the root" % safe_text(base))  # F-20261212-z4da
        slot = ("file", base, rel)  # a 3-tuple: it never equals the key of a manifest (a 2-tuple)
        if slot not in self._memo:
            try:
                self._memo[slot] = (True, _read_bytes(base, rel))
            except _Unreadable as e:
                self._memo[slot] = (False, e)
        ok, value = self._memo[slot]
        if ok:
            return value
        raise _Unreadable(str(value), value.kind, value.late)

    def manifest(self, framework_dir: str) -> dict:
        if type(framework_dir) is not str:
            return plugin.manifest(framework_dir)  # refuses it with its own GateError
        key = ("manifest", framework_dir)  # a 2-tuple: it never equals a file key (a 3-tuple)
        if key not in self._memo:
            try:
                self._memo[key] = (True, plugin.manifest(framework_dir))
            except GateError as e:
                self._memo[key] = (False, e)
        ok, value = self._memo[key]
        if ok:
            return value
        raise GateError(str(value))


def _normalised(rel: str) -> bool:
    """True when ``rel`` is a normalised relative path: no NUL and no empty, ``.`` or ``..`` component (the rule of ``_Reader.at``)."""
    return "\x00" not in rel and not any(p in ("", ".", "..") for p in rel.split("/"))


def _need_root(root: object, name: str) -> None:
    if type(root) is not str or root == "" or "\x00" in root:
        raise GateError("%s: must be a non-empty str without a NUL character" % name)


def _need_paths(paths: object, name: str) -> None:
    """Every element of ``paths`` is an exact ``str`` that is a normalised relative path (``planned`` keys, ``skip``)."""
    for rel in paths:  # type: ignore[attr-defined]
        if type(rel) is not str or not _normalised(rel):
            raise GateError("%s: %s is not a normalised relative path of type str" % (name, safe_text(rel)))


def _need_planned(planned: object, name: str = "planned") -> None:
    if type(planned) is not dict:
        raise GateError("%s: must be a dict" % name)
    _need_paths(planned, name)
    for rel, data in planned.items():
        if data is not None and type(data) is not bytes:
            raise GateError("%s: the value of %s must be bytes or None" % (name, safe_text(rel)))


class _Planned(_Reader):
    """The reader of ``existing`` (owner Q-CFG30-1 (b)): the bytes init plans to write (``planned[rel]``, exact ``bytes``) are served
    for ``rel`` below the root, so doctor judges the repository as it will stand after the apply; every other ask (a ``None`` value
    is a block write, whose file is read as it stands; a path not in ``planned``; the git common directory) is the reader's own walk.
    ``root`` is an exact non-empty ``str`` without NUL; ``planned`` an exact ``dict`` of normalised relative paths to ``bytes``
    or ``None``; else a ``GateError`` naming the parameter."""

    def __init__(self, root: str, planned: dict) -> None:
        _need_root(root, "root")
        _need_planned(planned)
        super().__init__(root)
        self._planned = dict(planned)

    def at(self, base: str, rel: str) -> Optional[bytes]:
        if type(base) is str and type(rel) is str and (base == self.root or base == os.path.abspath(self.root)):
            data = self._planned.get(rel)
            if type(data) is bytes:
                return data
        return super().at(base, rel)


def _config_reason(root: str, e: _Unreadable) -> str:
    """The reason of ``doctor.input`` for a refusal of the config read. A refusal of the descriptor walk (``late``: the
    object changed after the check) is its own text. A refusal at the check keeps the texts of FS7 and the P1 file-slot
    row (``expected_c``): a non-regular file ``cannot read file (not a regular file)``; a symlink ``is a symlink``, and
    for a symlink that does not resolve (``os.stat`` fails, nothing is opened) ``cannot read file (<strerror>)``."""
    if e.late:
        return str(e)
    if e.kind == "notregular":
        return "cannot read file (not a regular file)"
    if e.kind == "symlink":
        try:
            os.stat(os.path.join(root, CONFIG))
        except OSError as err:
            return "cannot read file (%s)" % (err.strerror or type(err).__name__)
    return str(e)


def _fail(id_: str, reason: str) -> Line:
    return Line("FAIL", "doctor." + id_, reason)


def _pass(id_: str, reason: str = "") -> Line:
    return Line("PASS", "doctor." + id_, reason)


def _framework_sha() -> Optional[str]:
    """The framework checkout's commit (``None`` when it is not a git top level); the call of Task 4d.1."""
    try:
        return gitinfo.head_sha(plugin.framework_dir())
    except GateError:
        return None


# ---------------------------------------------------------------------------------------------------- the lines
def _python() -> Line:
    if sys.version_info >= (3, 9):
        return _pass("python")
    return _fail("python", "Python %d.%d is older than 3.9" % (sys.version_info[0], sys.version_info[1]))


def _context(rd: "_Reader", cfg: dict) -> Line:
    """``doctor.context`` (plan :5102, Amendment C; F-20261125-a2wx): the file at ``paths.context`` is read once by the
    run's reader (a symlink, a non-regular file and non-UTF-8 are refused with doctor's file-state texts; the schema
    check of ``doctor.registers`` takes the same bytes) and exactly those bytes are validated by the production
    validator ``context.load_text``, whose ``GateError`` text is the reason (Note C-2: ``<rel>: missing; run
    /strict-delivery:init`` for an absent file)."""
    rel = cfg["paths"]["context"]
    try:
        data = rd.bytes(rel)
        if data is not None:
            data.decode("utf-8")
    except _Unreadable as e:
        return _fail("context", "%s: %s" % (rel, e))
    except UnicodeDecodeError:
        return _fail("context", "%s: is not valid UTF-8" % rel)
    if data is None:
        raise GateError("%s: missing; run /strict-delivery:init" % rel)
    context.load_text(data, rel, cfg)
    return _pass("context")


def _inside_framework(root: str) -> bool:
    real = os.path.realpath(root)
    fw = os.path.realpath(plugin.framework_dir())
    return real == fw or real.startswith(fw.rstrip(os.sep) + os.sep)


def _common_dir(root: str) -> str:
    """The absolute git common directory (git's own answer; the linked worktrees' hooks live in its ``hooks``)."""
    common = gitinfo._run(root, "rev-parse --git-common-dir", ["rev-parse", "--git-common-dir"])
    text = gitinfo._text(common.stdout, "rev-parse --git-common-dir")
    return os.path.abspath(os.path.join(root, text[:-1] if text.endswith("\n") else text))


def _locate(root: str, directory: str) -> Optional[tuple]:
    """``(base, parts)``: the hooks ``directory`` below the root or below the git common directory (the only two places a
    hooks directory may be; a linked worktree's lies outside the root), as the components under that base; ``None`` for
    any other place (H7), which no read may reach."""
    for base in (os.path.abspath(root), _common_dir(root)):
        rel = os.path.relpath(directory, base)
        if rel == ".":
            return base, []
        if rel != ".." and not rel.startswith(".." + os.sep):
            return base, rel.split(os.sep)
    return None


def _dir_safe(base: str, parts: list) -> bool:
    """True when every component of ``parts`` below ``base`` is a real directory or absent: each is opened from the
    descriptor of the one before it with ``O_NOFOLLOW`` and ``O_DIRECTORY`` (H4: a symlinked parent is never followed)."""
    try:
        fd = os.open(base, os.O_RDONLY | _DIRECTORY)
    except OSError:
        return False
    try:
        for part in parts:
            try:
                nxt = os.open(part, os.O_RDONLY | _NOFOLLOW | _DIRECTORY, dir_fd=fd)
            except FileNotFoundError:
                return True
            except OSError:
                return False
            os.close(fd)
            fd = nxt
        return True
    finally:
        os.close(fd)


def _hooks_dir_safe(root: str, directory: str) -> bool:
    found = _locate(root, directory)
    return found is not None and _dir_safe(found[0], found[1])


def _has_header(rd: "_Reader", root: str, directory: str, name: str) -> bool:
    """True when ``name`` in the hooks ``directory`` is a regular file whose line 2 is the shim header. The file is read
    once by the run's reader (every component below its base opened from the one before with ``O_NOFOLLOW``, never
    outside the root or the common directory, a FIFO never opened blocking); any refusal means no."""
    found = _locate(root, directory)
    if found is None:
        return False
    try:
        data = rd.at(found[0], "/".join(found[1] + [name]))
    except _Unreadable:
        return False
    if data is None:
        return False
    lines = data.split(b"\n")  # line 2 must be complete: a third piece exists
    return len(lines) >= 3 and lines[1] == githooks.HEADER.encode("utf-8")


def _hooks_installed(rd: "_Reader", root: str) -> bool:
    dirs = [gitinfo.hooks_dir(root), os.path.join(_common_dir(root), "hooks")]
    return any(_has_header(rd, root, d, n) for d in dirs for n in githooks.NAMES)


def _hook_read(rd: "_Reader", root: str):
    """The ``read(path)`` ``githooks.status`` takes: the bytes of the hook at the absolute ``path`` from the run's reader (the
    read ``_has_header`` made, when it made one), a refusal of the walk as an ``OSError`` (``foreign``). A hooks directory
    that is neither below the root nor below the git common directory is refused too (nothing there is ever read)."""
    def read(path: str) -> Optional[bytes]:
        where = _locate(root, os.path.dirname(path))
        if where is None:
            raise OSError(errno.EACCES, "not a hooks directory of the repository")
        try:
            return rd.at(where[0], "/".join(where[1] + [os.path.basename(path)]))
        except _Unreadable as e:
            raise OSError(errno.EIO, str(e)) from None
    return read


class _Ci:
    """The state of the CI workflow: ``absent``, ``project``, ``managed`` or an unreadable reason."""

    def __init__(self, root: str) -> None:
        self.text = None
        self.error = None
        try:
            self.text = _read(root, WORKFLOW)
        except _Unreadable as e:
            self.error = "%s: %s" % (WORKFLOW, e)
        if self.error is not None or self.text is None:
            self.kind = "error" if self.error is not None else "absent"
        else:
            self.kind = "managed" if managed.is_generated(self.text) else "project"


def _extras(hooks: bool, ci: _Ci) -> Line:
    if ci.kind == "error":
        return _fail("extras", ci.error)
    project = "CI: %s is a project workflow, not the framework template" % WORKFLOW
    if not hooks and ci.kind != "managed":
        return _pass("extras", NEITHER + ("; " + project if ci.kind == "project" else ""))
    cipart = {"managed": "CI: installed", "absent": "CI: not installed", "project": project}[ci.kind]
    return _pass("extras", "git hooks: %s; %s" % ("installed" if hooks else "not installed", cipart))


def _githooks(rd: "_Reader", root: str) -> list:
    out = []
    if not _hooks_dir_safe(root, gitinfo.hooks_dir(root)):
        # H4, H7 (EX9): the library's status, called without a reader, follows a symlinked parent; doctor refuses first
        for name in githooks.NAMES:
            out.append(_fail("githooks." + name, "foreign"))
    else:
        try:
            res = githooks.status(root, githooks.framework_dir(), read=_hook_read(rd, root))
        except githooks._FrameworkError as e:
            out.append(_fail("githooks.framework", str(e)))
        else:
            for ln in res.lines:  # "githooks.<name>" restated as "doctor.githooks.<name>"
                out.append(Line(ln.status, "doctor." + ln.id, ln.reason))
    value = githooks._hooks_path(root)
    if value is not None:
        out.append(_fail("githooks.hooks-path", "core.hooksPath is set (%s); unset it to install the hooks" % value))
    return out


def _ci_line(cfg: dict, pv: str, text: str, manifest: dict) -> Line:
    """``manifest``: the plugin manifest ``_Reader.manifest`` already read (the one read of the run)."""
    expected = templates.ci_pin(pv, _framework_sha())
    found = templates.pin_of(text)
    if found != expected:
        return _fail("ci", "pin %s differs from %s" % ("not found" if found is None else found, expected))
    if templates.ci_workflow(cfg, expected, plugin.repository_slug_in(manifest)) != text:
        return _fail("ci", "stale")
    return _pass("ci")


def _block_line(root: str, cfg: dict, pv: str, rel: str, style: str, kind: str, render) -> Line:
    id_ = kind
    try:
        text = _read(root, rel)
    except _Unreadable as e:
        return _fail(id_, "%s: %s" % (rel, e))
    if text is None:
        return _fail(id_, "missing")
    try:
        block = managed.find_block(text, style)
    except managed.ManagedError as e:
        return _fail(id_, "malformed: %s" % e)
    if block is None:
        return _fail(id_, "missing")
    errs = schema.validate_managed_block(schema.load_schema(os.path.join(schema.SCHEMAS_DIR, kind + ".yml")), text)
    if errs:
        return _fail(id_, "malformed: %s" % errs[0])
    if block.version != pv:
        return _fail(id_, "version %s differs from the plugin %s" % (block.version, pv))
    try:
        body = render(cfg)
    except GateError as e:
        return _fail(id_, "cannot render the block: %s" % e)
    if block.body != body:
        return _fail(id_, UPGRADE)
    return _pass(id_)


def _lib_read(rd: "_Reader"):
    """The ``read(rel)`` the libraries take (``gate_schema.check``, ``index.render``): the reader's bytes, a refusal as a
    ``YamlError`` naming the file, the shape their own file errors already have (a schema problem, a refused record)."""
    def read(rel: str) -> Optional[bytes]:
        try:
            return rd.bytes(rel)
        except _Unreadable as e:
            raise yamlsub.YamlError(0, "%s: %s" % (rel, e)) from None
    return read


def _register_fails(root: str, read, skip: frozenset) -> dict:
    """The failing ids of ``gate_schema.check`` in order, each with its reasons: ``{id: [reason, ...]}``. An id
    ``schema.<kind>.<rel>`` whose ``rel`` is in ``skip`` is dropped (the file is one init writes; ``rel`` is the text after the
    second ``.``, for a kind holds no ``.``); ``schema.kinds.*`` (the framework's own schemas) is never dropped."""
    if type(skip) is not frozenset:
        raise GateError("skip: must be a frozenset")
    _need_paths(skip, "skip")
    res = gate_schema.check(["--root", root], read=read)
    fails: dict = {}
    for ln in res.lines:
        if ln.status != "FAIL":
            continue
        parts = ln.id.split(".", 2)
        if len(parts) == 3 and parts[1] != "kinds" and parts[2] in skip:
            continue
        fails.setdefault(ln.id, []).append(ln.reason)
    return fails


def _registers(root: str, read, skip: frozenset = frozenset()) -> Line:
    fails = _register_fails(root, read, skip)
    if not fails:
        return _pass("registers")
    return _fail("registers", ", ".join(fails))


class _IntText(str):
    """A JSON number kept as its text (no ``int()`` runs, so no interpreter's digit limit can fire)."""


class _Refused(Exception):
    pass


def _pairs(pairs: list) -> dict:
    out = {}
    for k, v in pairs:
        if k in out:
            raise _Refused("duplicate key")
        out[k] = v
    return out


def _constant(name: str):
    raise _Refused("constant")


def _float(text: str) -> float:
    value = float(text)
    if value != value or value in (float("inf"), float("-inf")):
        raise _Refused("not finite")
    return value


def _settings(root: str) -> dict:
    """The parsed ``.claude/settings.json`` (``{}`` when absent); a refusal is a ``GateError`` with the reason."""
    try:
        text = _read(root, SETTINGS)
    except _Unreadable as e:
        raise GateError("%s: %s" % (SETTINGS, e)) from None
    if text is None:
        return {}
    try:
        if text.startswith("\ufeff"):
            raise _Refused("BOM")
        data = json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant, parse_int=_IntText,
                          parse_float=_float)
    except (ValueError, RecursionError, _Refused):
        raise GateError("%s: invalid JSON" % SETTINGS) from None
    if type(data) is not dict:
        raise GateError("%s: the top level must be an object" % SETTINGS)
    return data


def _shown(value: object) -> str:
    if type(value) is not str:
        return "a value that is not a string"
    return value if len(value) <= SHOWN_MAX else value[:SHOWN_MAX] + "..."


def _subagents(root: str) -> Line:
    data = _settings(root)
    env = data.get("env", {})
    if type(env) is not dict:
        raise GateError("%s: env must be an object" % SETTINGS)
    parts = []
    for name in (dispatch.ENV_DEPTH, dispatch.ENV_CONCURRENT):
        if name not in env:
            parts.append("%s=%s" % (name, UNSET))
            continue
        try:
            dispatch.limits_of({}, {name: env[name]})
        except ValueError:
            return _fail("subagents", "%s: %s=%s must be a decimal integer of at least 1" % (SETTINGS, name,
                                                                                            _shown(env[name])))
        parts.append("%s=%s" % (name, env[name]))
    return _pass("subagents", "; ".join(parts))


def _protection(root: str, cfg: dict) -> Line:
    try:
        slug = host.github_remote(root)
    except GateError as e:
        return _fail("protection", "cannot read the origin remote: %s" % e)
    if slug is None:
        return _pass("protection", "not checked: no GitHub remote")
    branch = cfg["base_branch"]
    try:
        state = host.read_state(root, slug, branch)
        missing = host.missing(state) if _shape_ok(state) else None
    except GateError as e:
        return _fail("protection", "cannot read %s: %s" % (slug, e))
    if missing is None:
        return _fail("protection", "cannot read %s: unexpected host answer" % slug)
    if not state["protected"] and not missing:
        missing = ["branch %s is not protected" % branch]
    if missing:
        return _fail("protection", "; ".join(missing))
    return _pass("protection", "%s %s is protected" % (slug, branch))


def _shape_ok(state: object) -> bool:
    keys = ("protected", "pr_required", "admins", "merge_commit", "squash", "rebase")
    return type(state) is dict and sorted(state) == sorted(keys) and all(type(state[k]) is bool for k in keys)


# ---------------------------------------------------------------------------------------------------- the run
def _guarded(lines: list, id_: str, fn) -> object:
    """Run ``fn``; append its Line (or Lines); an exception is ``FAIL doctor.<id>: cannot be checked: ...``."""
    try:
        out = fn()
    except GateError as e:  # the check refused with its own reason
        lines.append(_fail(id_, str(e)))
        return None
    except Exception as e:
        lines.append(_fail(id_, "cannot be checked: %s" % _why(e)))
        return None
    lines.extend(out if type(out) is list else [out])
    return out


def _version_line(cfg: dict, pv: str) -> Line:
    if cfg["framework_version"] == pv:
        return _pass("version")
    return _fail("version", "framework_version %s differs from the plugin %s; run /strict-delivery:upgrade"
                 % (cfg["framework_version"], pv))


def _blocks() -> tuple:
    """``(id, rel, style, render)`` of the two managed blocks, the renderers looked up at the call."""
    return (("claude-block", "CLAUDE.md", managed.HTML, templates.claude_block_body),
            ("gitignore-block", ".gitignore", managed.HASH, templates.gitignore_block_body))


def _hooks_found(rd: "_Reader", root: str, extra_installed: bool) -> tuple:
    """``(found, installed)`` of the hooks directory git uses: ``found`` is ``_locate``'s answer (``None``: outside the
    repository, never read); ``installed``: a shim of ours is there, or ``extra_installed``. Apart from ``_hooks_unsafe``, so that
    a raise of the safety check leaves the caller ``installed``, as ``_lines`` had it at f3090ca."""
    # owner Q-RC14-3, 2026-11-25 (Note H-2): "D-1: judge only the hooks dir git actually uses; with hooksPath
    # outside the root and no shim there, report 'not installed', no FAIL, even if old shims sit in .git/hooks. D-2:
    # an outside dir holding the shims also reports 'not installed', no FAIL": a hooks directory outside the root
    # and the git common dir (`_locate` None) is never read, and the default .git/hooks is then not looked at
    found = _locate(root, gitinfo.hooks_dir(root))
    installed = found is not None and (extra_installed or _hooks_installed(rd, root))
    return found, installed


def _hooks_unsafe(found: Optional[tuple]) -> bool:
    """``unsafe``: a component of the hooks directory ``found`` is a symlink or not a directory."""
    # F-20261125-h7nn (CD17 "a symlink anywhere is a conflict"; Amendment H H4/H7 fail closed): an unsafe hooks
    # directory is reported `foreign` per hook whatever the installed gate says; owner Q-RC14-2 (b), 2026-11-25: only
    # one inside the repository (below the root or the git common dir): "A hooksPath outside the root with no shim
    # reports 'not installed', with no FAIL"
    unsafe = found is not None and not _dir_safe(found[0], found[1])
    return unsafe


def _rendered(root: str, cfg: dict, read) -> dict:
    """The generated files ``index.render`` makes (in memory), ``{rel: text}``; a refusal is its ``GateError``."""
    return dict(index.render(root, cfg, read))


def _tracked_hits(root: str, rendered: dict) -> list:
    idx = os.environ.get("GIT_INDEX_FILE")  # GT13: inherited by design, but it must name a regular file (a FIFO would block git)
    if idx is not None:
        try:
            regular = stat.S_ISREG(os.lstat(os.path.join(root, idx)).st_mode)
        except (OSError, ValueError):
            regular = False
        if not regular:
            raise GateError("cannot be checked: GIT_INDEX_FILE %s is not a regular file" % idx)
    tracked = gitinfo.tracked_files(root)
    return sorted(k for k in rendered if k in tracked)


def _tracked(root: str, rendered: dict) -> Line:
    hit = _tracked_hits(root, rendered)
    return _fail("generated-tracked", ", ".join(hit)) if hit else _pass("generated-tracked")


def _lines(root: object) -> list:
    lines: list = []
    _guarded(lines, "python", _python)
    if type(root) is not str or root == "":
        lines.append(_fail("input", "--root must not be empty"))
        return lines
    if "\x00" in root:
        lines.append(_fail("input", "--root holds a NUL character"))
        return lines
    root = os.path.abspath(root)
    rd = _Reader(root)
    try:
        if _inside_framework(root):
            lines.append(_fail("input", NOT_FW % root))
            return lines
        try:
            _parents(root, CONFIG)
            cfg = config.load_read(root, lambda: rd.bytes(CONFIG))
        except _Unreadable as e:
            lines.append(_fail("input", "%s: %s" % (CONFIG, _config_reason(root, e))))
            return lines
    except (GateError, ValueError, OSError) as e:
        lines.append(_fail("input", str(e) if isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e)))
        return lines
    lines.append(_pass("input"))
    _guarded(lines, "context", lambda: _context(rd, cfg))
    read = _lib_read(rd)
    fw = plugin.framework_dir()
    pv = None
    try:
        pv = plugin.version_in(rd.manifest(fw))
    except GateError as e:
        lines.append(_fail("version", str(e)))
    else:
        lines.append(_version_line(cfg, pv))
    ci = _Ci(root)
    installed = False
    unsafe = False
    try:
        found, installed = _hooks_found(rd, root, False)
        unsafe = _hooks_unsafe(found)
        lines.append(_extras(installed, ci))
    except Exception as e:
        lines.append(_fail("extras", "cannot be checked: %s" % _why(e)))
    if installed or unsafe:
        _guarded(lines, "githooks", lambda: _githooks(rd, root))
    if ci.kind == "managed":
        if pv is None:
            lines.append(_fail("ci", FAILED_VERSION))
        else:
            _guarded(lines, "ci", lambda: _ci_line(cfg, pv, ci.text, rd.manifest(fw)))
    for id_, rel, style, render in _blocks():
        if pv is None:
            lines.append(_fail(id_, FAILED_VERSION))
        else:
            _guarded(lines, id_, lambda: _block_line(root, cfg, pv, rel, style, id_, render))
    _guarded(lines, "registers", lambda: _registers(root, read))
    rendered: dict = {}

    def _indexes() -> Line:
        rendered.update(_rendered(root, cfg, read))
        return _pass("indexes")
    ok = _guarded(lines, "indexes", _indexes) is not None
    if ok:
        _guarded(lines, "generated-tracked", lambda: _tracked(root, rendered))
    else:
        lines.append(_fail("generated-tracked", FAILED_INDEXES))
    _guarded(lines, "subagents", lambda: _subagents(root))
    lines.append(_pass("merge-mode", "merge.mode is %s" % cfg["merge"]["mode"]))
    _guarded(lines, "protection", lambda: _protection(root, cfg))
    return lines


def _fails_of(id_: str, fn) -> list:
    """The FAIL lines of ``_guarded(.., id_, fn)``."""
    got: list = []
    _guarded(got, id_, fn)
    return [ln for ln in got if ln.status == "FAIL"]


def _need_hooks(hooks: object) -> None:
    if type(hooks) is not frozenset:
        raise GateError("hooks: must be a frozenset")
    for name in hooks:  # type: ignore[attr-defined]
        if type(name) is not str or name not in githooks.NAMES:
            raise GateError("hooks: %s is not a hook of this framework" % safe_text(name))


def _index_object(root: str, cfg: dict, reason: str) -> str:
    """The object a ``doctor.indexes`` refusal is about (FR1-c c33 item 2): ``paths.<k>`` named by a ``cfg: paths.<k> ...`` text gives
    its configured directory; else the head of the text before ``: `` (its ``:<line>`` suffix dropped) when that names an existing
    repository path, or equals a configured path or lies below one (exact comparison; absent, or reached through a link or a file);
    else the config (a record id, a prose head, a reason with no ``: ``). A configured path that itself holds ``: `` is read whole: the head starts with the longest
    configured path the text starts with (then ``/``, ``:`` or ``: ``)."""
    if reason.startswith("cfg: paths."):
        value = cfg["paths"].get(reason[len("cfg: paths."):].split(" ", 1)[0])
        if type(value) is str:
            return value
    cut = 0
    for configured in cfg["paths"].values():
        if type(configured) is str and len(configured) > cut and reason.startswith(configured) and reason[len(configured):][:1] in ("/", ":"):
            cut = len(configured)
    tail = reason[cut:].split(": ", 1)[0]
    base, _, line = tail.rpartition(":")
    if line != "" and all(c in "0123456789" for c in line) and (base != "" or cut > 0):  # ASCII digits only (no Unicode table)
        tail = base
    head = reason[:cut] + tail
    on_config = any(type(v) is str and (head == v or head.startswith(v + "/")) for v in cfg["paths"].values())
    return head if _normalised(head) and (os.path.lexists(os.path.join(root, head)) or on_config) else CONFIG


def _hooks_shown(root: str, found: tuple) -> str:
    """The hooks directory as doctor shows it: below the root as a relative path, below the git common directory as an absolute one."""
    base, parts = found
    if base == os.path.abspath(root):
        return "/".join(parts) or "."
    return os.path.join(base, *parts)


def existing(root: str, planned: dict, hooks: frozenset) -> list:
    """The FAIL lines ``doctor`` would print after an init apply that writes exactly ``planned`` and installs exactly ``hooks``,
    restricted to the objects the apply leaves as they are (owner Q-CFG30-1 (b), Q-CFG33-1 (a): a catch-all that init's plan runs
    after its own judges). ``[(object, Line), ...]``: ``object`` is the repository-relative path (or ``core.hooksPath``) a FAIL is
    about, the ``Line`` is doctor's own FAIL line; only FAIL lines, in the order of doctor's stages, each stage gated off when the
    apply writes the object it reads. ``root``: the real top level (an exact non-empty ``str`` without NUL); ``planned``: an exact
    ``dict`` of normalised relative paths to the bytes init writes (a block write is ``None``); ``hooks``: an exact ``frozenset``
    of the hook names (``githooks.NAMES``) init installs; else a ``GateError`` naming the parameter. Excluded: ``python`` (the
    interpreter), ``merge-mode`` (never a FAIL), ``protection`` (it reads the host). Reads only; writes nothing, uses no network."""
    _need_root(root, "root")
    _need_planned(planned)
    _need_hooks(hooks)
    root = os.path.abspath(root)
    rd = _Planned(root, planned)
    out: list = []
    try:
        _parents(root, CONFIG)
        cfg = config.load_read(root, lambda: rd.bytes(CONFIG))
    except _Unreadable as e:
        return [(CONFIG, _fail("input", "%s: %s" % (CONFIG, _config_reason(root, e))))]
    except (GateError, ValueError, OSError) as e:
        return [(CONFIG, _fail("input", str(e) if isinstance(e, GateError) else "%s: %s" % (type(e).__name__, e)))]
    read = _lib_read(rd)
    fw = plugin.framework_dir()
    pv = None
    try:
        pv = plugin.version_in(rd.manifest(fw))
    except GateError as e:
        out.append((CONFIG, _fail("version", str(e))))
    else:
        line = _version_line(cfg, pv)
        if CONFIG not in planned and line.status == "FAIL":
            out.append((CONFIG, line))
    ctx = cfg["paths"]["context"]
    if ctx not in planned:
        out.extend((ctx, ln) for ln in _fails_of("context", lambda: _context(rd, cfg)))
    ci = _Ci(root) if WORKFLOW not in planned else None
    if ci is not None and ci.kind == "error":
        out.append((WORKFLOW, _extras(False, ci)))
    try:
        found, installed = _hooks_found(rd, root, bool(hooks))
        unsafe = _hooks_unsafe(found)
    except Exception as e:
        out.append((WORKFLOW, _fail("extras", "cannot be checked: %s" % _why(e))))
        found, installed, unsafe = None, False, False
    if found is not None and (installed or unsafe):
        shown = _hooks_shown(root, found)
        for ln in _fails_of("githooks", lambda: _githooks(rd, root)):
            name = ln.id[len("doctor.githooks."):]
            if name == "hooks-path":
                out.append(("core.hooksPath", ln))
            elif name == "framework":
                out.append((shown, ln))
            elif name in hooks and ln.reason == "missing":
                continue  # apply installs this hook
            elif unsafe:
                out.append((shown, ln))  # the hooks directory itself is the fault, whichever hook the line names
            else:
                out.append((name if shown == "." else shown + "/" + name, ln))
    if ci is not None and ci.kind == "managed":
        if pv is None:
            out.append((WORKFLOW, _fail("ci", FAILED_VERSION)))
        else:
            out.extend((WORKFLOW, ln) for ln in _fails_of("ci", lambda: _ci_line(cfg, pv, ci.text, rd.manifest(fw))))
    for id_, rel, style, render in _blocks():
        if rel in planned:
            continue
        if pv is None:
            out.append((rel, _fail(id_, FAILED_VERSION)))
        else:
            out.extend((rel, ln) for ln in _fails_of(id_, lambda: _block_line(root, cfg, pv, rel, style, id_, render)))
    try:
        fails = _register_fails(root, read, frozenset(planned))
    except GateError as e:
        out.append((CONFIG, _fail("registers", str(e))))
    except Exception as e:
        out.append((CONFIG, _fail("registers", "cannot be checked: %s" % _why(e))))
    else:
        for id_, reasons in fails.items():
            parts = id_.split(".", 2)
            out.append((CONFIG if parts[1] == "kinds" else parts[2], _fail("registers", "; ".join(reasons))))
    rendered: dict = {}

    def _indexes() -> Line:
        rendered.update(_rendered(root, cfg, read))
        return _pass("indexes")
    got = _fails_of("indexes", _indexes)
    if got:
        where = _index_object(root, cfg, got[0].reason)
        out.extend([(where, got[0]), (where, _fail("generated-tracked", FAILED_INDEXES))])
    else:
        for ln in _fails_of("generated-tracked", lambda: [_fail("generated-tracked", p) for p in _tracked_hits(root, rendered)]):
            out.append((ln.reason if ln.reason in rendered else CONFIG, ln))
    if SETTINGS not in planned:
        out.extend((SETTINGS, ln) for ln in _fails_of("subagents", lambda: _subagents(root)))
    return out


def check(args: list) -> Result:
    """``check(["--root", R])``: the doctor lines as a ``Result`` (gate ``doctor``); prints nothing."""
    if type(args) is not list or any(type(a) is not str for a in args):
        raise GateError("args: must be a list of str")
    ns = gate_args("doctor").parse_args(args)
    if ns.root is None:
        raise GateError("--root is required")
    return Result("doctor", _lines(ns.root))


def format_lines(res: Result) -> str:
    """The text form: ``PASS <id>[: <reason>]`` and ``FAIL <id>: <reason>``, each reason through ``safe_text``."""
    out = []
    for ln in res.lines:
        if ln.status == "PASS":
            out.append("PASS %s%s\n" % (safe_text(ln.id), ": " + safe_text(ln.reason) if ln.reason else ""))
        else:
            out.append("FAIL %s: %s\n" % (safe_text(ln.id), safe_text(ln.reason)))
    return "".join(out)


def main(argv: list) -> int:
    """``--root R [--json]`` (``--json`` first or last): 0 when every line passes, 1 for a FAIL, 2 for usage."""
    if type(argv) is not list or any(type(a) is not str for a in argv):
        sys.stderr.write("usage: python3 -m gates.tools.doctor --root R [--json]\n")
        return 2
    args = list(argv)
    as_json = False
    if args[:1] == ["--json"]:
        as_json, args = True, args[1:]
    elif args[-1:] == ["--json"]:
        as_json, args = True, args[:-1]
    try:
        ns = gate_args("doctor").parse_args(args)
    except GateError:
        return 2  # the parser has written the usage or help to stderr
    if ns.root is None:
        sys.stderr.write("usage: python3 -m gates.tools.doctor --root R [--json]\n")
        return 2
    res = run_check("doctor", check, args)
    sys.stdout.write(res.render(True) if as_json else format_lines(res))
    return 0 if res.ok() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
