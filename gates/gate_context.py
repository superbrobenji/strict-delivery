"""Gate ``context``: a session's required reads against its read receipts (spec 9, 12; plan Task 5a.3; task domain
table 5a.3 with its binding controller decisions).

The narrow promise (owner answer Q-B5plan-4 (a), ruling R5a-4): the gate checks the reads of the session that makes a
dispatch or a commit through Claude Code. It does not check the reads of a role that neither dispatches nor commits
(reviewers, verifiers, investigators): for them the context list is printed, not gated. A receipt proves that the file
was opened at that content, not that it was read in full (the Read tool truncates long files, so a full read cannot
be told apart).

``--session KEY`` is required. With ``--kind KIND`` the list is ``context.required`` over ``every``, the kind, the role and
the handoff's ``required_reads``. Without ``--kind`` (the hooks' call, owner answer Q-RS18-1 (A), Task R3.2) it is
``every`` and the role's list alone, and ``--handoff``, ``--plan``, ``--program``, ``--stream`` and ``--brief`` are
refused (``--<flag> needs --kind``); one line per id, in list order: ``context.unresolved.<path>`` (a placeholder has no
value), ``context.file.<path>`` (the resolved file is not a readable regular file now), ``context.read.<path>`` (no
receipt row of the session holds the file, or none at its current content). ``PASS context.reads`` when nothing
failed. An entry with ``lines`` passes on any current receipt of the file (owner answer Q-RD-7 (a)). Every input
problem is ``FAIL context.input`` (``check`` raises ``GateError``). The gate prints ``FAIL`` under every profile; the
refusal on ``strict`` is the caller's, through ``context.enforced``. ``PRODUCES = ("context",)``: ``check schema``
checks ``context.yml`` once ``gates.producers`` lists this module; receipts are never read by it (owner answer
Q-B5plan-5 (b)). The gate writes nothing and makes no git call of its own.
"""
from __future__ import annotations

import os
import posixpath
import stat
import sys
from typing import Optional

from gates.lib import config, context, dispatch, gitinfo, receipts
from gates.lib.result import GateError, Result, _Once, gate_args, repo_root, run_gate

PRODUCES: tuple = ("context",)


def _args(args: list):
    p = gate_args("context")
    for flag, text in (("--session", "the session key (required)"),
                       ("--kind", "the session kind (optional: without it the list is every plus roles[--role], and "
                                  "--plan, --program, --stream, --brief and --handoff are refused)"),
                       ("--role", "the role"), ("--plan", "the plan slug"), ("--program", "the program name"),
                       ("--stream", "the stream id"), ("--brief", "the brief path"),
                       ("--handoff", "the handoff whose required_reads join the list")):
        p.add_argument(flag, default=None, action=_Once, help=text)
    return p.parse_args(args)


def _root(ns) -> str:
    root = ns.root if ns.root is not None else repo_root()
    if root == "":
        raise GateError("--root: must not be empty")
    try:
        gitinfo.toplevel(root)
    except gitinfo.GitNotFound:
        raise
    except GateError as e:
        raise GateError("%s; run /strict-delivery:init" % e) from None
    return root


def _handoff_rel(ns, kind: str, vals: dict, cfg: dict):
    """The repository-relative handoff: ``--handoff`` under the CLI's rules (D5a1-Q5 (A)), else the kind's default when
    its placeholders resolve, else ``None``."""
    if ns.handoff is not None:
        v = ns.handoff
        if v == "" or v.startswith("/") or "{" in v or "}" in v or "\0" in v or ".." in v.split("/") \
                or posixpath.normpath(v) != v or v == ".":
            raise GateError("--handoff: must be a normalised repo-relative path without placeholders")
        return v
    if kind in context.HANDOFFS:
        return context.resolve(context.HANDOFFS[kind], vals, cfg)
    return None


def _extras(root: str, cfg: dict, kind: str, vals: dict, ns) -> list:
    rel = _handoff_rel(ns, kind, vals, cfg)
    if rel is None:
        return []
    top = os.path.realpath(gitinfo.toplevel(root))
    joined = os.path.join(top, rel)
    try:
        link = stat.S_ISLNK(os.lstat(joined).st_mode)  # the path as given, before any realpath
    except (OSError, ValueError):
        link = False
    if link:
        raise GateError("%s: the handoff is a symbolic link; it is read as a regular file only" % joined)
    path = context.absolute(root, rel)
    if not path.startswith(top.rstrip("/") + "/"):
        raise GateError("%s: the handoff is outside this repository's tree" % path)
    return context.handoff_reads(path, cfg)


def _check_receipts_at(receipts_at: object) -> None:
    """Exact types of the in-process ``receipts_at`` (stream-common :63): a ``tuple`` of two, ``(root, cfg)``, ``root`` exactly
    a ``str`` and ``cfg`` exactly a ``dict`` or ``None``; anything else, a subclass included, is a ``TypeError``."""
    if type(receipts_at) is not tuple:
        raise TypeError("check: receipts_at must be None or a (root, cfg) tuple, not %s" % type(receipts_at).__name__)
    if len(receipts_at) != 2:
        raise TypeError("check: receipts_at must be a (root, cfg) tuple of 2, not %d" % len(receipts_at))
    if type(receipts_at[0]) is not str:
        raise TypeError("check: receipts_at root must be str, not %s" % type(receipts_at[0]).__name__)
    if receipts_at[1] is not None and type(receipts_at[1]) is not dict:
        raise TypeError("check: receipts_at cfg must be dict or None, not %s" % type(receipts_at[1]).__name__)


def check(args: list, receipts_at: Optional[tuple] = None) -> Result:
    """The gate. ``receipts_at`` is for the Claude Code hooks only (F-20261213-7fef; spec section 9: the gate "checks the reads
    of the session making the dispatch or commit"): ``(root, cfg)`` of the hook that recorded the session's Read receipts
    (``post_read`` records under its own root and config). The receipts are then loaded from there, while the required reads,
    their paths and the profile stay ``--root``'s. ``None`` (the command line) loads them at ``--root`` with its config. A
    ``cfg`` of ``None`` (the receipts root's config did not load: nothing was recorded there) fails ``context.input``; it never
    falls back to the other root's file."""
    if receipts_at is not None:
        _check_receipts_at(receipts_at)
    ns = _args(args)
    if ns.session is None:
        raise GateError("--session KEY is required")
    if ns.kind is None:   # D-R32-K: no value source without a kind
        for flag in ("handoff", "plan", "program", "stream", "brief"):
            if getattr(ns, flag) is not None:
                raise GateError("--%s needs --kind" % flag)
    problem = receipts.session_problem(ns.session)
    if problem:
        raise GateError(problem)
    kind = None
    if ns.kind is not None:
        try:
            kind, _ = context.kind_of(ns.kind)
        except ValueError as e:
            raise GateError(str(e)) from None
    if ns.role is not None and ns.role not in dispatch.ROLES:
        raise GateError("--role: unknown role %s; the roles are %s" % (ns.role, ", ".join(dispatch.ROLES)))
    root = _root(ns)
    cfg = config.load(root)
    ctx = context.load(root, cfg)
    try:
        if kind is None:   # Q-RS18-1 (A): `every` and the role's list only (no kind list, no handoff, no values)
            vals = {}
            needed = context.required(dict(ctx, kinds={}), "plan", ns.role, vals, [], cfg)
        else:
            vals = context.values_for(root, cfg, ns.kind, ns.plan, ns.program, ns.stream, ns.brief)
            extras = _extras(root, cfg, kind, vals, ns)
            needed = context.required(ctx, kind, ns.role, vals, extras, cfg)
    except ValueError as e:
        raise GateError(str(e)) from None
    by_path: dict = {}
    receipts_root, receipts_cfg = (root, cfg) if receipts_at is None else receipts_at
    if receipts_cfg is None:
        raise GateError("receipts root %s: its config did not load, so no read of this session was recorded there; fix its "
                        ".strict-delivery/config.yml" % receipts_root)
    for row in receipts.load(receipts_root, receipts_cfg, ns.session):
        by_path.setdefault(row["path"], []).append(row["sha"])
    res = Result("context")
    seen: set = set()
    verdict: dict = {}
    for entry, resolved in needed:
        if resolved is None:
            fid = "context.unresolved." + entry["path"]
            reason = "needs {%s}" % context.needs(entry["path"], vals)
        else:
            path = context.absolute(root, resolved)
            if path not in verdict:
                try:
                    now = receipts.content_sha(path)
                except GateError:
                    base = "not a readable regular file now"
                    if path.endswith("in-force.md") or path.endswith("/index.yml") or posixpath.basename(path) == "INDEX.md":
                        base += "; run 'python3 -m gates index' to regenerate"
                    verdict[path] = ("context.file." + path, base)
                else:
                    shas = by_path.get(path, [])
                    if now in shas:
                        verdict[path] = None
                    elif shas:
                        verdict[path] = ("context.read." + path, "read at %s, now %s: read it again" % (shas[-1], now))
                    else:
                        verdict[path] = ("context.read." + path, "not read in this session")
            if verdict[path] is None:
                continue
            fid, reason = verdict[path]
        if fid not in seen:
            seen.add(fid)
            res.fail(fid, reason)
    if not res.lines:
        res.passed("context.reads")
    return res


def main(argv=None) -> int:
    return run_gate("context", check, argv)


if __name__ == "__main__":
    sys.exit(main())
