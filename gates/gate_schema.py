"""Gate ``schema``: every data file carries and obeys its schema (spec Appendix A, §13)."""
from __future__ import annotations

import copy
import os
import stat
import sys
from typing import Callable, Optional

from gates.lib import config, gitinfo, schema, yamlsub
from gates.lib.result import GateError, Result, gate_args, repo_root, run_gate

PRODUCES: tuple = ()


def _root(args: list) -> str:
    ns = gate_args("schema").parse_args(args)
    root = ns.root if ns.root is not None else repo_root()
    try:
        gitinfo.toplevel(root)
    except gitinfo.GitNotFound:
        raise
    except GateError as e:
        raise GateError("%s; run /strict-delivery:init" % e) from None
    gitinfo._require_toplevel(root)
    return root


def _config_read(read: Callable[[str], Optional[bytes]]) -> bytes:
    """The bytes of ``config.yml`` from the caller's ``read`` (Task 4d.4); a refusal or an absent file is a GateError."""
    try:
        return yamlsub.read_via(lambda: read(config.CONFIG_PATH), config.CONFIG_PATH)
    except yamlsub.YamlError as e:
        raise GateError(e.reason) from None


def _raw_config(root: str, data: Optional[bytes] = None) -> object:
    """The parsed ``config.yml``: read by path, or (``data``) parsed from the bytes the caller already read."""
    path = os.path.join(root, config.CONFIG_PATH)
    if data is None and not os.path.lexists(path):
        raise GateError("%s: missing; run /strict-delivery:init" % config.CONFIG_PATH)
    try:
        if data is None:
            return yamlsub.load(path, config.CONFIG_PATH)
        return yamlsub.load_bytes(data, config.CONFIG_PATH)
    except yamlsub.YamlError as e:
        raise GateError("%s (line %d)" % (e.reason, e.line) if e.line else e.reason) from None


def _read_text(root: str, rel: str, read: Optional[Callable] = None) -> str:
    if read is None:
        data = yamlsub._read_regular_file(os.path.join(root, *rel.split("/")), rel)
    else:
        data = yamlsub.read_via(lambda: read(rel), rel)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise yamlsub.YamlError(0, "%s: not valid UTF-8" % rel) from None


def _check_file(root: str, sch: schema.Schema, rel: str, from_glob: bool, cfg: dict,
                read: Optional[Callable] = None) -> list:
    """The errors of one file; a problem reading it is one error. ``read`` (``None``: by path): see ``check``."""
    full = os.path.join(root, *rel.split("/"))
    try:
        if from_glob:
            mode = os.lstat(full).st_mode
            if not stat.S_ISREG(mode):
                return ["is not a regular file (a directory, symlink or other entry is never followed)"]
        if sch.format == "markdown":
            return schema.validate_markdown(sch, _read_text(root, rel, read))
        if sch.format == "front-matter":
            return schema.validate_front_matter(sch, _read_text(root, rel, read), cfg)
        if sch.format == "managed-block":
            return schema.validate_managed_block(sch, _read_text(root, rel, read))
        data = yamlsub.load(full, rel) if read is None else yamlsub.load_read(lambda: read(rel), rel)
        return schema.validate(sch, data, cfg)
    except yamlsub.YamlError as e:
        return ["%s (line %d)" % (e.reason, e.line) if e.line else e.reason]


def _check_kind(res: Result, root: str, sch: schema.Schema, cfg: dict, read: Optional[Callable] = None) -> None:
    kind = sch.kind
    failed = False
    try:
        entries = schema.entries_of(sch, root, cfg)
        expected = schema.expected_paths(sch, cfg)
    except schema.LayoutError as e:
        res.fail("schema.%s.%s" % (kind, e.rel), str(e))
        return
    except schema.SchemaError as e:
        res.fail("schema.kinds.%s" % kind, str(e))
        return
    if kind not in schema.GENERATED_KINDS:
        present = {rel for rel, _ in entries}
        for rel in expected:
            if rel not in present:
                res.fail("schema.%s.%s" % (kind, rel), "missing")
                failed = True
    for rel, from_glob in entries:
        for problem in _check_file(root, sch, rel, from_glob, cfg, read):
            res.fail("schema.%s.%s" % (kind, rel), problem)
            failed = True
    if not failed:
        res.passed("schema.%s" % kind)


def check(args: list, *, read: Optional[Callable[[str], Optional[bytes]]] = None) -> Result:
    """The gate. ``read`` (Task 4d.4; ``None``: every file is read by path, as ever): for a caller that reads the files
    itself (``doctor``, through its descriptor walk), a callable ``read(rel)`` that gives the exact ``bytes`` of the file
    ``rel`` below the root, ``None`` when it is absent, or raises a ``YamlError`` for a refusal. Every file this gate
    reads (``config.yml`` and the data files of every produced kind) is asked of it, ``config.yml`` once; the existence
    and type checks of the layout stay by path (``lstat`` and listing only, nothing is opened)."""
    yamlsub.need_read(read)
    root = _root(args)
    config_bytes = None if read is None else _config_read(read)
    raw = _raw_config(root, config_bytes)
    produced = schema.produced_kinds()
    try:
        loaded, problems = schema.scan_dir()
    except schema.SchemaError as e:
        raise GateError(str(e)) from None
    res = Result("schema")
    checked = [k for k in schema.KNOWN_KINDS if k == "config" or k in produced]
    failed = False
    for name, reason in problems:
        res.fail("schema.kinds.%s" % name, reason)
        failed = True
    for k in sorted(produced - set(schema.KNOWN_KINDS)):
        res.fail("schema.kinds.%s" % k, "produced kind is not in KNOWN_KINDS")
        failed = True
    bad = {name for name, _ in problems}
    for k in checked:
        if k not in loaded and k not in bad:
            res.fail("schema.kinds.%s" % k, "gates/schemas/%s.yml: missing" % k)
            failed = True
    if not failed:
        res.passed("schema.kinds")
    if "config" not in loaded:
        return res
    errors = schema.validate(loaded["config"], raw, copy.deepcopy(config.DEFAULTS))
    for e in errors:
        res.fail("schema.config.%s" % config.CONFIG_PATH, e)
    if errors:
        return res
    res.passed("schema.config")
    cfg = config.load(root) if read is None else config.load_read(root, lambda: config_bytes)
    for k in checked:
        if k != "config" and k in loaded:
            _check_kind(res, root, loaded[k], cfg, read)
    return res


if __name__ == "__main__":
    sys.exit(run_gate("schema", check))
