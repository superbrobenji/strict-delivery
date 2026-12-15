"""The installed plugin's manifest: its directory, the version and the repository it names (plan Task 3d.1).

``manifest`` reads ``<framework_dir>/.claude-plugin/plugin.json`` strictly: UTF-8, JSON without duplicate keys,
``NaN``/``Infinity`` or a number that is not finite (``1e400``), or an integer of more than 4300 digits (the ``int()`` limit of Python 3.11 and later, applied on
every interpreter), an object at the top. Every refusal is a ``GateError`` naming the file. Standard library only."""
from __future__ import annotations

import json
import math
import os
import re
import stat

from gates.lib import result
from gates.lib.result import GateError

MANIFEST = ".claude-plugin/plugin.json"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
REPOSITORY = re.compile(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(\.git)?\Z")
MAX_DIGITS = 4300


class _Refused(Exception):
    """A manifest problem found while parsing; ``args[0]`` is the reason."""


class _IntText(str):
    """An integer of the manifest, kept as its text: no ``int()`` runs, so ``PYTHONINTMAXSTRDIGITS`` and the
    interpreter's version change nothing. It is not an exact ``str``, so a reader that wants a string refuses it."""


def _pairs(pairs: list) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise _Refused("duplicate key " + result._frozen_repr(key))
        out[key] = value
    return out


def _constant(name: str):
    raise _Refused("the constant %s is not allowed" % name)


def _integer(text: str) -> _IntText:
    if len(text.lstrip("-")) > MAX_DIGITS:
        raise _Refused("an integer of more than %d digits is not allowed" % MAX_DIGITS)
    return _IntText(text)


def _float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):   # 1e400 parses to inf: the same class as the constant Infinity
        raise _Refused("a number that is not finite is not allowed")
    return value


def framework_dir() -> str:
    """The directory holding the imported ``gates`` package: its parent, absolute."""
    import gates
    return os.path.dirname(os.path.dirname(os.path.abspath(gates.__file__)))


def _nonblocking(path: str, flags: int) -> int:
    """The ``opener`` of ``manifest``'s read: the same open with ``O_NONBLOCK`` added."""
    return os.open(path, flags | getattr(os, "O_NONBLOCK", 0))


def manifest(framework_dir: str) -> dict:
    """The parsed ``<framework_dir>/.claude-plugin/plugin.json``; a ``GateError`` naming it for any problem.

    A symlinked file is followed (FS6, OQ-D1 (a)); the file is opened non-blocking and its descriptor ``fstat``ed, so a
    FIFO swapped in after the ``stat`` is refused (``is not a regular file``) and never blocks the read. A caller that
    needs several keys reads once and passes the dict to ``version_in`` and ``repository_slug_in``."""
    if type(framework_dir) is not str or "\x00" in framework_dir:   # before any filesystem call (decision U1)
        raise GateError("framework_dir %s is not a str without a NUL character"
                        % result.safe_text(_shown(framework_dir)))
    path = os.path.join(framework_dir, *MANIFEST.split("/"))

    def refuse(reason: str) -> GateError:
        return GateError("%s: %s" % (MANIFEST, reason))
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise refuse("is not a regular file")
        with open(path, "rb", opener=_nonblocking) as fh:  # a FIFO swapped in after the stat never blocks
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                raise refuse("is not a regular file")
            raw = fh.read()
    except OSError as e:
        raise refuse("cannot be read (%s)" % result._type_name(e)) from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise refuse("is not valid UTF-8") from None
    try:
        data = json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant, parse_int=_integer,
                          parse_float=_float)
    except _Refused as e:
        raise refuse(e.args[0]) from None
    except RecursionError:
        raise refuse("nesting is too deep") from None
    except ValueError:  # json.JSONDecodeError
        raise refuse("is not valid JSON") from None
    if type(data) is not dict:
        raise refuse("the top level must be an object")
    return data


def _shown(value: object) -> str:
    try:
        return result._raw(value)
    except Exception:
        return result._type_name(value)


def _string(data: dict, key: str) -> str:
    if key not in data:
        raise GateError("%s: %s is missing" % (MANIFEST, key))
    value = data[key]
    if type(value) is not str:
        raise GateError("%s: %s must be a string, got %s" % (MANIFEST, key, _shown(value)))
    return value


def version_in(data: dict) -> str:
    """The ``version`` of an already parsed manifest (``manifest``'s result, read once by the caller): an exact ``str`` of
    the form ``X.Y.Z`` (no ``v``, suffix, leading zero or space); a ``GateError`` otherwise. ``data`` is an exact ``dict``."""
    _require_dict(data)
    value = _string(data, "version")
    if not VERSION.match(value):
        raise GateError("%s: version %s is not of the form X.Y.Z" % (MANIFEST, value))
    return value


def version(framework_dir: str) -> str:
    """The manifest's ``version``: an exact ``str`` of the form ``X.Y.Z`` (no ``v``, suffix, leading zero or space)."""
    return version_in(manifest(framework_dir))


def _require_dict(data: object) -> None:
    if type(data) is not dict:
        raise GateError("%s: the parsed manifest must be a dict" % MANIFEST)


def _repository(data: dict):
    _require_dict(data)
    value = _string(data, "repository")
    m = REPOSITORY.match(value)
    # Narrower than the plan's :3953 regex (decision of the program controller): a name made only of dots (`.`, `..`)
    # and an owner that starts or ends with `-` are refused with the same error.
    if not m or m.group(2).strip(".") == "" or m.group(1)[0] == "-" or m.group(1)[-1] == "-":
        raise GateError("%s: repository %s is not https://github.com/<owner>/<name>" % (MANIFEST, value))
    return value, m


def repository_url(framework_dir: str) -> str:
    """The manifest's ``repository`` as written, when it fully matches ``REPOSITORY``."""
    return _repository(manifest(framework_dir))[0]


def repository_slug_in(data: dict) -> str:
    """``<owner>/<name>`` (a trailing ``.git`` dropped) of the ``repository`` of an already parsed manifest (``manifest``'s
    result, read once by the caller; an exact ``dict``); a ``GateError`` otherwise."""
    m = _repository(data)[1]
    return "%s/%s" % (m.group(1), m.group(2))


def repository_slug(framework_dir: str) -> str:
    """``<owner>/<name>`` of the manifest's ``repository`` (a trailing ``.git`` dropped)."""
    return repository_slug_in(manifest(framework_dir))
