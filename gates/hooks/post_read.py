"""PostToolUse Read handler (Task R3.1, plan R3.1; spec section 9): every Read of a file appends one receipt row
``{path: realpath, sha: blob id}`` to ``<paths.receipts>/<session>.yml`` through ``receipts.record`` (partial reads
included, under every profile). It never blocks the Read and prints nothing on success. A problem is one stderr line,
``FAIL hook.post-read.config: <reason>`` (the config is invalid), ``FAIL hook.post-read.input: <reason>`` (no string
``file_path``) or ``FAIL hook.post-read.record: <reason>`` (``record`` raised an ``Exception``), and the hook exits 0
(PostToolUse has no deny channel). A ``BaseException`` that is not an ``Exception`` (``KeyboardInterrupt``,
``SystemExit``) is left to the entry, which prints nothing and exits 0. Standard library only."""
from __future__ import annotations

import sys

from gates.lib import receipts
from gates.lib.hookio import HookContext, Outcome
from gates.lib.result import GateError, safe_text


def _report(what: str, reason: str) -> None:
    sys.stderr.write("FAIL hook.post-read.%s: %s\n" % (what, reason))


def handle(ctx: HookContext) -> Outcome:
    if type(ctx) is not HookContext:
        raise TypeError("ctx must be HookContext, got %s" % type(ctx).__name__)
    if ctx.cfg is None:
        _report("config", ctx.cfg_error)
        return Outcome()
    tool_input = ctx.tool_input
    path = tool_input.get("file_path") if type(tool_input) is dict else None
    if type(path) is not str:
        _report("input", "tool_input.file_path must be a string")
        return Outcome()
    try:
        receipts.record(ctx.root, ctx.cfg, ctx.session_id, path)
    except Exception as e:
        _report("record", safe_text(e) if isinstance(e, GateError) else safe_text("%s: %s" % (type(e).__name__, e)))
    return Outcome()
