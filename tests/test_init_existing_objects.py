"""Task 4d.4 part B, F-20261210-58db (owner answer Q-CFG21-1 (a), 2026-12-10): ``init``'s plan refuses, before anything is
written, every existing object that ``doctor`` FAILs on at ``apply`` (plan exit 0, apply exit 1 before this task), with one
conflict line per object naming the path and the doctor check; an object ``doctor`` does not FAIL on stays accepted.

The class is generated: object x existing state x layout (``members``). The expected verdict of each member is written by hand
from ``doctor``'s own text (``gates/tools/doctor.py`` ``_githooks``, ``_dir_safe``, ``_locate``, ``_registers``, the
``indexes`` line; ``gates/tools/index.py`` ``_architecture``, ``_inside_root``, ``_same_dir``; ``gates/gate_schema.py`` and
``gates/lib/schema.py`` ``entries_of``), never read back from ``init``:

* objects: ``.git/hooks`` with ``git_hooks`` false and true; the path keys doctor reads as a file (``architecture``: doctor.indexes,
  a UTF-8 regular file, every parent a real directory; ``index``: doctor.registers, ``schema.overview``, read through
  doctor's reader (Task 4d.4 A2), which refuses a link; ``context``: doctor.context, which init's ``managed`` plan already judges) or
  walks as a directory (``reviews``: doctor.registers, ``schema.review-report``, every component a real directory; ``specs`` and
  ``plans``: doctor.indexes, which resolve every link and must stay inside the repository); the state directories
  (``decisions``, ``findings``, ``claims``, ``plan_state``, ``programs``, ``playbooks``: ``_dir_plan`` already judges them) and
  ``receipts`` (never read by doctor) are controls. Excluded keys: ``state`` (a parent of the state directories, judged with
  them), nothing else of ``config.DEFAULTS["paths"]`` (14 keys: 6 state directories + receipts + context + architecture + index +
  specs + plans + reviews = 14).
* states: absent, regular file, directory, FIFO, dangling link, link to a regular file inside or outside the root, link to a
  directory inside or outside, non-UTF-8 bytes, a parent component that is a link inside or outside; layouts: the default and
  one moved layout (every guarded key under ``design/...``). A member whose state cannot be built on an object (a
  non-UTF-8 directory, a parent link of the root file ``.git`` of ``context``) is filtered out by ``STATES``.
* the invariant (``test_invariant_and_nothing_written``): plan exit 0 implies apply exit 0 (the fixtures hold no other fault, so a
  doctor FAIL is the object's), and a refused plan prints the same lines at apply and leaves the whole sandbox unchanged.

One line per object (F-20261211-y6iv, F-20261211-ijdr F5): an object that another line of the plan names (a planned
directory, a migrate line's ``parent P is not a directory``, the hooks directory's own line) gets no second line, and a link on
a parent that several keys lie below is one object, one line naming the parent, the keys below it and the doctor checks (the
members ``pair-planned-git``, ``pair-below-hooks``, ``pair-migrate-link``, ``pair-migrate-ctl`` (the control: an unrelated fault
still gets its line), ``pair-grandparent-out`` and the ``parent-link-*`` states).

Fix round 1 part b1 (F-20261211-4a2u, review 1 F3; the hooks members stay F-20261211-4a2u's part b2): the members of 58db's
class that the first product left out, each a cell of the product and not a hand list:

* E1 the state directories with mode 000 (state ``unreadable``): ``reviews`` (doctor.registers, ``schema.entries_of`` lists
  it), ``specs`` and ``plans`` (doctor.indexes, ``index._md_files`` lists them), and the state controls ``decisions``,
  ``findings``, ``plan_state`` (doctor.registers and doctor.indexes: the stores and ``_tree_handoffs`` list them), ``claims`` and
  ``programs`` (doctor.registers); ``receipts`` and ``playbooks`` are never listed by doctor: controls, accepted.
* E2 ``.github/workflows/strict-delivery.yml`` with ``ci`` false (object ``ci-off``; ``doctor._Ci`` reads it with ``_read_bytes``:
  doctor.extras): a directory, FIFO, link (dangling, inside, outside), non-UTF-8 bytes, mode 000 (not a parent that is no directory: see ``CI_STATES``).
* E3 (U1) the content of an existing ``context.yml`` (``doctor._context`` calls ``context.load_text`` on the bytes it reads:
  doctor.context) and ``INDEX.md`` (``gate_schema._check_file`` calls ``schema.validate_markdown`` on them: doctor.registers):
  states ``invalid``, ``wrong-tag``, and for the context a 4300- and a 4301-digit integer (PC1: one verdict on both interpreters).
  The line names the validator's reason, which this module does not copy (it checks the form of the line, not the text).
* N1 the workflow object beside another line naming it: ``pair-ci-arch`` (``paths.architecture`` is the workflow path: one object,
  one line naming both keys) and ``pair-ci-named`` (a state directory below it: ``_dir_plan``'s line names it, ours adds none).

Fix round 1 part b2 (F-20261211-4a2u, the rest): W the CI workflow's parents with ci false (``ci-gh``, ``ci-ghwf``) and ci true
(``ci-on-gh``, ``ci-on-ghwf``: ``managed``'s own line stands); K1 ``.git/hooks`` with mode 000 (state ``unreadable`` of ``hooks-off``,
``hooks-on``, ``wt-hooks``); K2 a hook entry beside a valid shim with git_hooks false (``hook-pc``, ``hook-pp``; the controls
``hook-ok``, ``hook-both``; ``pair-hookentry-named``); U2 ``core.hooksPath`` inside the common git directory of a linked worktree
(``hp-cd``); D a generated workflow ``doctor.ci`` FAILs on (``ci-off`` states ``gen-*``); PC1 ``pc1-a7c0-hooks`` and the hook files
of 4300 and 4301 digits. A hook that is ``missing`` or ``stale`` beside a valid shim (``doctor.githooks.<name>``) and a hooks path with
an installed shim (``doctor.githooks.hooks-path``) are not in this product: they are refused through ``doctor.existing`` (FR1-c child 2a1,
F-20261213-bpqs; the cells are in tests/test_init_doctor_b.py, rows R4 and R5), as is a generated workflow at another pin with ci true
(``test_generated_workflow_with_ci_true``).

Fix round 2 (review 5, C58): CF ``.strict-delivery/config.yml`` and its parent in every state (``CONFIG_STATES``, F-20261212-4gip: ``init``
read it with ``config.load``, which follows a link, while ``doctor`` refuses it), and the workflow's link-to-directory states
(F-20261212-itq8). F-20261212-mnwe: the ``parent-link-*`` cells point the link at a directory that holds a valid object of the key
(a UTF-8 architecture.md, a valid INDEX.md, an empty reviews, specs or plans directory), so a plan that judges only the last component of
a path goes red where doctor's reader refuses the first link on the way (INDEX.md).

The class text, per member: no FIFO is ever opened blocking (the reads of ``init`` and of this module use ``O_NONBLOCK``)."""
import contextlib
import errno
import io
import json
import os
import random
import shutil
import stat
import tempfile
from unittest import mock

from gates.lib import config, plugin, templates, yamlsub
from gates.lib.result import GateError
from gates.tools import githooks, init
from tests import helpers
from tests.helpers import git

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 20261211
PREFIX = "FAIL init.conflict: "
HOOKS_CHECK = "doctor.githooks.pre-commit and doctor.githooks.pre-push: foreign"
ARCH_TEXT = "# Architecture\n\n## Overview\n"
OVERVIEW = ("<!-- schema: overview/2 -->\n\n## Architecture\nnone\n\n## Specs and plans\nnone\n\n## Live programs\nnone\n\n"
            "## Open findings\nnone\n\n## In-force decisions\nnone\n")
CONTEXT_TEXT = "schema: context/1\n"
COMMANDS = {"test": "python3 -m unittest", "test_one": "python3 -m unittest {id}", "lint": "ruff check .", "build": "make"}
DEFAULT = {"architecture": "docs/strict-delivery/architecture.md", "index": "docs/strict-delivery/INDEX.md",
           "reviews": "docs/strict-delivery/reviews", "specs": "docs/strict-delivery/specs",
           "plans": "docs/strict-delivery/plans", "context": ".strict-delivery/context.yml"}
MOVED = {"architecture": "design/arch/architecture.md", "index": "design/idx/INDEX.md", "reviews": "design/rev/reviews",
         "specs": "design/spec/specs", "plans": "design/plan/plans", "context": "design/ctx/context.yml"}
LAYOUTS = {"default": DEFAULT, "moved": MOVED}
STATE_KEYS = {"decisions": ".strict-delivery/state/decisions", "findings": ".strict-delivery/state/findings",
              "claims": ".strict-delivery/state/claims", "plan_state": ".strict-delivery/state/plans",
              "programs": ".strict-delivery/state/programs", "playbooks": ".strict-delivery/playbooks"}
CHECK = {"architecture": "doctor.indexes", "index": "doctor.registers", "reviews": "doctor.registers",
         "specs": "doctor.indexes", "plans": "doctor.indexes"}
LINKS = ("link-file-in", "link-file-out", "link-dir-in", "link-dir-out")
PARENT = ("parent-link-in", "parent-link-out")
# Mode 000 is readable by root: the member states ``unreadable`` are filtered out there (the explicit filter, F-20261211-4a2u).
CAN_LOCK = os.geteuid() != 0
LOCKED = ("unreadable",) if CAN_LOCK else ()
CI = ".github/workflows/strict-delivery.yml"
CONTEXT_BAD = {"invalid": "x: 1\n", "wrong-tag": "schema: context/2\n",
               "int4300": "schema: context/1\nevery: " + "9" * 4300 + "\n",
               "int4301": "schema: context/1\nevery: " + "9" * 4301 + "\n"}
INDEX_BAD = {"invalid": "x\n", "wrong-tag": OVERVIEW.replace("overview/2", "overview/1")}
BAD_TEXT = {"index": INDEX_BAD, "context": CONTEXT_BAD}
# By hand: the states of each object (the filter of unbuildable members: a directory-typed key has no non-UTF-8 state).
STATES = {
    "architecture": ("absent", "file", "dir", "fifo", "dangling", *LINKS, "nonutf8", *PARENT, *LOCKED),
    "index": ("absent", "file", "dir", "fifo", "dangling", *LINKS, "nonutf8", *PARENT, *INDEX_BAD, *LOCKED),
    "reviews": ("absent", "file", "dir", "fifo", "dangling", *LINKS, *PARENT, *LOCKED),
    "specs": ("absent", "file", "dir", "fifo", "dangling", "dangling-out", *LINKS, *PARENT, *LOCKED),
    "plans": ("absent", "file", "dir", "fifo", "dangling", "dangling-out", *LINKS, *PARENT, *LOCKED),
    "context": ("absent", "file", "dir", "fifo", "dangling", "link-file-in", "link-file-out", "nonutf8", *CONTEXT_BAD, *LOCKED),
}
# Final review fix round 1 (A3, with U1): a configured path that holds ``": "`` or ``" ("`` is one name, not a head cut at the first ``": "``
# or read as ``X (what)``. The sites that read a conflict line's head: ``dup`` (``_named_objects``: the pair head of ``_doctor_layout``
# names ``<n>/specs`` twice, and the object's own fault gets no second line), ``sib`` (``_named_objects``: a state directory named
# ``<n>`` must not name its sibling ``a``: the reviews link ``a/rev`` keeps its own line), ``overlap`` (``_reported_names``, U1:
# the state directory ``CLAUDE.md/<n>`` below the planned file ``CLAUDE.md`` is ``_dir_plan``'s line already) and ``ctx`` (the
# context-overlap filter of ``_build``, U1: the state directory ``a: x`` is ``_dir_plan``'s line, and its name must not hide the line
# of the context inside the state directory ``<n>``). The product is names x sites; no member is filtered out.
#
# Final review fix round 2 (D1, D2): ``NAMES`` gains ``a: is a symlink``, a configured name that spells the whole line of another
# object (the link ``a``: ``a: is a symlink``), and NAME_SITES gains ``planned`` (D2: ``_doctor_planned``, the caller of
# ``_reported_names`` no site reached; the decisions path is the name with its ``a`` read as ``.claude``, a planned directory). The
# site ``ctx`` reads the link ``a`` (the head of the third name) as its other state directory, so the third name is the line of
# another object there. The other members of the class of D1 are ``COLLIDE``: a configured name that equals another object's head
# plus ``": "`` and its reason, at each reader of a conflict line's head: ``named`` (``_named_objects``: the link ``a``, the reviews
# link ``a/rev`` below it, one line), ``overlap`` (``_state_overlap``: the link ``CLAUDE.md``, the state directory ``CLAUDE.md/x``
# below it), ``planned`` (``_doctor_planned``: the link ``.claude``, architecture ``.claude``) and ``managed`` (``managed``'s own
# line ``<path>: managed block malformed: <reason>`` holds ``": "`` in its reason: the name ``.gitignore: managed block malformed``
# must not hide the path ``.gitignore`` that ``_doctor_planned`` compares).
NAMES = ("a: b", "a (b)", "a: is a symlink")
NAME_SITES = ("dup", "sib", "overlap", "ctx", "planned")
COLLIDE = {"named": "a: is a symlink", "overlap": "CLAUDE.md: is a symlink", "planned": ".claude: is a symlink",
           "managed": ".gitignore: managed block malformed"}
OTHER_NAME = {"a: b": "a: x", "a (b)": "a (x)", "a: is a symlink": "a"}  # the second state directory of ``ctx``
# Final review fix round 4 (F-20261213-7aw3, the rule of F-20261211-y6iv: one line per object): an object that a line of ``_plan_hooks``
# names by a label, not by its path (``githooks.<name>: foreign``, ``<absolute hooks>: exists and is not a directory``, ``core.hooksPath is
# set (<value>)``), gets no second line from ``_doctor_existing``. The product (``label_members``) is producer x judged object x relation
# (equal, below, above, unrelated) x spelling (exact, folded), git_hooks true. Producers (the object, by hand): a foreign hook ``pc``, ``pp``;
# the hooks directory a file, FIFO, link, dangling link (``hk-*``); ``core.hooksPath`` a directory or file (``hp-dir``, ``hp-file``), the
# CI workflow as a FIFO (``hp-ci``) or ``.github`` as a file (``hp-gh``: the workflow below it). Judged: the file and directory keys and
# the context (``LABEL_KEYS``) and the CI workflow (``ci``: equal to ``hp-ci``'s object, below ``hp-gh``'s). No filter: the cells where a
# plan step that runs before ``_plan_hooks`` (or ``_doctor_planned``, after it) already names the object are members too, under F-20261213-usck
# (the rule of F-20261211-y6iv, one line per object; the step that runs first in ``_build`` keeps its line): managed's context line for a
# context below the object (``parent <object> is not a directory``) or equal to one that is no regular file (``exists and is not
# framework-managed``, ``is a symlink``) stands alone, and so does the label line where ``_doctor_planned``'s ``planned directory`` line
# would name a key equal to a linked hooks directory (``hk-link``, architecture or index). The label line is left out only for the very object
# an earlier line names (equal, as ``_doctor_existing`` compares labelled objects): in the ``above`` cells the earlier line names the parent,
# another object, and both lines stand. The state directories are the product of ``skey_members`` below. An object at the top level has no
# ``above``; ``above`` and ``unrelated`` are spelled exactly. The plan steps that run after ``_plan_hooks`` and name the object a second time
# (``_context_overlap`` for ``index`` and ``receipts``, ``_over_long``, the migrate move lines; F-20261215-yevn) are the cells of
# tests/test_init_label_later.py. Hardening (hook
# file a link, directory, FIFO: still ``foreign``), the other hook states (stale, missing, a valid shim: the planned hook's line, no
# label) and git_hooks false (``_hook_entry_faults`` judges) are controls.
PC = ".git/hooks/pre-commit"
FOREIGN = "#!/bin/sh\necho mine\n"
LABEL_OBJECT = {"pc": PC, "pp": ".git/hooks/pre-push", "hk-file": ".git/hooks", "hk-fifo": ".git/hooks", "hk-link": ".git/hooks",
                "hk-dangling": ".git/hooks", "hp-dir": ".githooks", "hp-file": ".githooks", "hp-ci": CI, "hp-gh": ".github"}
LABEL_KEYS = ("architecture", "index", "reviews", "specs", "plans", "context")
HARDENING = {"pc-link": "link-file-in", "pc-dir": "dir", "pc-fifo": "fifo"}
HOOK_STATES = ("st-stale", "st-missing", "st-shim")
# By hand: what each producer's object is on disk (``shape_label``): a regular file, a directory, a FIFO, a link (to a directory or dangling).
OBJECT_KIND = {"pc": "file", "pp": "file", "hk-file": "file", "hk-fifo": "fifo", "hk-link": "link", "hk-dangling": "link",
               "hp-dir": "dir", "hp-file": "file", "hp-ci": "fifo", "hp-gh": "file", "pc-link": "link", "pc-dir": "dir",
               "pc-fifo": "fifo"}
# By hand: 10 producers x 6 keys x (equal, below) x 2 spellings = 240 (the 32 cells ``pre_named`` filtered before F-20261213-usck are in:
# context below 9 x 2, context equal 5 x 2, hk-link architecture and index equal 2 x 2); above 7 x 6 = 42; unrelated 8; ci 2 x 2 = 4;
# hardening 3 x 5 = 15; hook states 3; git_hooks false 2.
LABEL_COUNT = 240 + 42 + 8 + 4 + 15 + 3 + 2
# F-20261213-usck (the rule of F-20261211-y6iv held for a plan step beside a label line: the step that runs first in ``_build`` keeps its
# line, the later one gets none, so the output has one line per object): the state keys (``STATE_KEYS``) equal to or below the object of every
# producer, ``label_members``' 10 and ``HARDENING``'s 3, in both spellings. ``_dir_plan`` (it looks at each component with ``lstat``, so a link
# is a conflict too) names the object when it is a file, a FIFO or a link: its line is the only one. A directory is no conflict of
# ``_dir_plan`` (``hp-dir``, ``pc-dir``): the label line stands. A folded spelling names the object only on a file system that folds case
# (``FS``): elsewhere it is another, absent path and the label line is the only one, as for the label members above. The pair cell
# (``skey-pair``, H3): two configured paths at one object, a state key and ``architecture`` both equal to the foreign hook: one line for the
# object and the layout pair line of ``_doctor_layout`` (a pair line, not an object line: it stays). Two cells of the generalisation of
# (c) (``skey-plan-dir``, ``skey-plan-file``): ``core.hooksPath`` at a planned directory (``.claude``) and at a planned file (``CLAUDE.md``),
# the key equal to it, the label line alone. By hand: 13 producers x 6 keys x 2 relations x 2 spellings = 312, the pair cell 1, the two cells 2.
SKEY_PRODUCERS = tuple(LABEL_OBJECT) + tuple(HARDENING)
SKEY_COUNT = 13 * 6 * 2 * 2 + 1 + 2
FS: dict = {}  # "folds": the file system under the sandboxes treats upper and lower case as one name (probed once, ``Cases.setUp``)
# Final review fix round 5 (F-20261213-uyxs, the rule of F-20261211-y6iv held exactly): a label names its own object only. A different
# object below a labelled directory, present and faulting on its own, keeps doctor's line beside the label line (round 4's "or lies
# below" test dropped it). The product (``below_members``) is producer x judged key x state of ``<object>/y`` x spelling of the key.
# Producers (the object a real directory, by hand): ``core.hooksPath`` a directory in the root (``hp-dir``, ``hp-docs``, ``hp-ghdir``,
# ``hp-sd``) and a foreign hook that is a directory (``pc-dir``, ``pp-dir``). Explicit filter (``below_states``): ``hp-dir`` and
# ``pc-dir`` (one of each kind) run every state, the others one faulting state per key (``BELOW_ONE``); the state keys run ``unreadable``
# only (``_dir_plan`` names the other states first, U1 (a)); the context runs a regular file whose text doctor.context refuses (``x``:
# ``top level: must be a mapping``), as managed names a context in any other state before ``_plan_hooks`` (U1 (b)). ``ci``: the workflow
# below ``.github`` (``hp-ghdir``), the hooks path spelled exact or folded. ``at-*``: a key below a labelled link (``at-hp-link``: the hooks
# path a link to a directory in the root; ``at-pc-link``: the foreign hook such a link), whose walk faults in the labelled object itself
# (doctor's ``<link> is a symlink`` on the way) or finds nothing (specs, plans resolve the link): the label line alone; exact only (on a
# case-sensitive file system the folded name is another, real directory).
BELOW_OBJECT = {"hp-dir": ".githooks", "hp-docs": "docs", "hp-ghdir": ".github", "hp-sd": ".strict-delivery", "pc-dir": PC,
                "pp-dir": ".git/hooks/pre-push", "at-hp-link": ".githooks", "at-pc-link": PC}
BELOW_KEYS = ("architecture", "index", "reviews", "specs", "plans", "context")
BELOW_STATES = ("file", "dir", "fifo", "link-dir-in", "link-file-in", "link-dir-out", "link-file-out", *LOCKED)
BELOW_ONE = {"architecture": "dir", "index": "dir", "reviews": "file", "specs": "link-dir-out", "plans": "link-dir-out", "context": "file"}
# By hand: hp-dir, pc-dir 2 x (5 keys x (7 + L) states + context 1 + 5 state keys x L) x 2 spellings = 144 + 40 L; hp-docs, hp-ghdir,
# hp-sd, pp-dir 4 x 6 keys x 2 = 48; ci (7 + L) states x 2 spellings = 14 + 2 L; at-hp-link, at-pc-link 2 x 5 keys x 1 state (dir) = 10.
BELOW_COUNT = 144 + 48 + 14 + 10 + 42 * len(LOCKED)
# Fix round 1 part b2 (F-20261211-4a2u, W, D): the workflow's parents (``ci-gh``: ``.github``, ``ci-ghwf``: ``.github/workflows``)
# are states of the product too; ``doctor._read_bytes`` FAILs on a parent that is a link or no directory (``doctor.extras``). D:
# a generated workflow (its first line the generated-file header) that ``doctor._ci_line`` FAILs on (``doctor.ci``): another pin,
# the right pin and other bytes, no pin line; the current one is the control.
CI_STATES = ("absent", "file", "dir", "fifo", "dangling", "link-file-in", "link-file-out", "link-dir-in", "link-dir-out",
             "nonutf8", *LOCKED, "gen-oldpin", "gen-stale", "gen-nopin", "gen-current")
# Fix round 2 (F-20261212-4gip): ``.strict-delivery/config.yml`` is an object of the product beside the path keys: ``doctor`` reads it
# through its reader (``_parents``, ``_Reader.bytes``, ``_config_reason``: ``doctor.input``), and refuses every state below but the
# regular file. The parent ``.strict-delivery`` is a link to a directory inside or outside the root that holds a valid config.yml,
# a dangling link, or a regular file. One layout (the config is no path key).
CONFIG = ".strict-delivery/config.yml"
CONFIG_STATES = ("absent", "file", "dir", "fifo", "dangling", "link-file-in", "link-file-out", "link-dir-in", "link-dir-out",
                 "nonutf8", "parent-link-in", "parent-link-out", "parent-dangling", "parent-file")
GEN_REASON = {"gen-oldpin": "pin v0.0.9 differs from v0.1.0", "gen-stale": "stale",
              "gen-nopin": "pin not found differs from v0.1.0"}
PARENT_STATES = ("absent", "dir", "file", "fifo", "dangling", "link-file-in", "link-file-out", "link-dir-in", "link-dir-out",
                 "nonutf8", *LOCKED)
PARENT_OBJECTS = ("ci-gh", "ci-ghwf", "ci-on-gh", "ci-on-ghwf")  # ci false, then ci true (W2)
# K2: a hook entry beside a valid shim; the entry states by hand (an absent or stale entry is ``missing`` or ``stale``, no ``foreign``)
HOOK_ENTRY_STATES = ("file", "fifo", "dangling", "dir", "nonutf8", "link-file-in", "int4300", "int4301",
                     *(("unreadable-file",) if CAN_LOCK else ()))
HOOK_NAMES = {"hook-pc": ("pre-commit", "pre-push"), "hook-pp": ("pre-push", "pre-commit")}  # (the entry, the valid shim)
LOCKED_KEYS = ("decisions", "findings", "claims", "plan_state", "programs")  # doctor lists these directories
# By hand, from doctor's text: the doctor checks that FAIL on an unreadable state directory (the stores are read by registers
# and by the index render, claims and programs by registers only).
LOCKED_CHECKS = {"decisions": ("doctor.registers", "doctor.indexes"), "findings": ("doctor.registers", "doctor.indexes"),
                 "claims": ("doctor.registers",), "plan_state": ("doctor.registers", "doctor.indexes"),
                 "programs": ("doctor.registers",)}
UNREADABLE = "cannot read the directory (Permission denied)"
# A4: a mode 000 file key. By hand: ``_read_data``'s open failure ``cannot be read (<strerror>)`` (doctor's own text for the index file,
# ``doctor._read_bytes``: ``cannot be read (Permission denied)``, doctor.registers; ``index._architecture`` says ``cannot be read as a
# UTF-8 regular file (Permission denied)``, doctor.indexes); the context is ``managed``'s own refusal of an unreadable path, ``init.input``.
UNREAD_FILE = "cannot be read (Permission denied)"
UNOPENABLE = "%s cannot be opened as a directory"
HOOKS_STATES = ("absent", "dir", "file", "fifo", "dangling", "link-file-in", "link-dir-in", "link-dir-out", "nonutf8",
                "git-link", *LOCKED)
WT_STATES = ("absent", "dir", "file", "fifo", "dangling", "link-dir-in", *LOCKED)  # the common git directory of a linked worktree
HPCD_STATES = ("absent", "dir", "file", "fifo", "dangling", "link-file-in", "link-dir-in", "link-dir-out", "nonutf8",
               *LOCKED)  # U2: core.hooksPath is ``<common>/myhooks`` of a linked worktree
HP_STATES = ("absent", "dir", "file", "fifo", "link-dir-in")  # core.hooksPath inside the root
CONTROL_STATES = ("absent", "file", "dir", "fifo", "link-dir-in")
SINGLES = ("pair-arch-index", "pair-specs-plans", "pair-hooks-named", "pair-named-parent", "pair-specs-eq-plans",
           "pair-outside-both", "pair-nonascii", "pair-planned-git", "pair-below-hooks", "pair-migrate-link",
           "pair-migrate-ctl", "pair-grandparent-out", "pair-ci-arch", "pair-ci-named", "pc1-4300", "pc1-4301", "pc1-a7c0",
           "pc1-a7c0-state", "healthy-default", "healthy-moved", "healthy-specs-root",
           "hook-ok", "hook-both", "pair-hookentry-named", "pc1-a7c0-hooks")
N_GUARDED = {"architecture": 12 + len(LOCKED), "index": 14 + len(LOCKED), "reviews": 11 + len(LOCKED),
             "specs": 12 + len(LOCKED), "plans": 12 + len(LOCKED), "context": 12 + len(LOCKED)}


def members():
    """Every member ``(object, layout, state)`` of the product, in a fixed order."""
    out = []
    for obj, states in STATES.items():
        for layout in LAYOUTS:
            out.extend((obj, layout, st) for st in states)
    for obj, states in (("hooks-off", HOOKS_STATES), ("hooks-on", HOOKS_STATES), ("wt-hooks", WT_STATES),
                        ("hp-in", HP_STATES), ("hp-out", ("file", "fifo")), ("hp-on", ("file",)),
                        ("hp-dd", ("file",))):
        out.extend((obj, "default", st) for st in states)
    out.extend(("hp-cd", "default", st) for st in HPCD_STATES)
    for obj in HOOK_NAMES:
        out.extend((obj, "default", st) for st in HOOK_ENTRY_STATES)
    out.extend(("ci-off", "default", st) for st in CI_STATES)
    out.extend(("config", "default", st) for st in CONFIG_STATES)
    for obj in PARENT_OBJECTS:
        out.extend((obj, "default", st) for st in PARENT_STATES)
    for key in (*STATE_KEYS, "receipts"):
        out.extend(("ctl-" + key, "default", st) for st in CONTROL_STATES + LOCKED)
    out.extend((s, "moved" if s == "healthy-moved" else "default", "-") for s in SINGLES)
    out.extend(("name-" + site, "default", n) for site in NAME_SITES for n in NAMES)
    out.extend(("collide-" + site, "default", n) for site, n in COLLIDE.items())
    return out + label_members() + below_members() + skey_members()


def skey_members():
    """F-20261213-usck: the members ``("skey-<producer>", "default", "<state key>|<relation>|<spelling>")``, in a fixed order, then the pair
    cell and the two cells of the generalisation of (c). No filter: every member of the product can be built."""
    out = [("skey-" + prod, "default", "%s|%s|%s" % (key, rel, sp)) for prod in SKEY_PRODUCERS for key in STATE_KEYS
           for rel in ("equal", "below") for sp in ("exact", "folded")]
    return out + [("skey-pair", "default", "-"), ("skey-plan-dir", "default", "-"), ("skey-plan-file", "default", "-")]


def label_members():
    """F-20261213-7aw3: the members ``("label-<producer>", "default", "<judged>|<relation>|<spelling>")``, in a fixed order."""
    out = []
    for prod, obj in LABEL_OBJECT.items():
        for key in LABEL_KEYS:
            out.extend(("label-" + prod, "default", "%s|%s|%s" % (key, rel, sp)) for rel in ("equal", "below")
                       for sp in ("exact", "folded"))
            if "/" in obj:
                out.append(("label-" + prod, "default", key + "|above|exact"))
        if prod in ("hp-ci", "hp-gh"):
            rel = "equal" if prod == "hp-ci" else "below"
            out.extend(("label-" + prod, "default", "ci|%s|%s" % (rel, sp)) for sp in ("exact", "folded"))
        else:
            out.append(("label-" + prod, "default", "-|unrelated|exact"))
    for prod in HARDENING:
        out.extend(("label-" + prod, "default", key + "|equal|exact") for key in LABEL_KEYS if key != "context")
    out.extend(("label-" + prod, "default", "context|equal|exact") for prod in HOOK_STATES)
    out.extend(("label-" + prod, "default", "reviews|equal|exact") for prod in ("off", "off-shim"))
    return out


def below_states(prod, key):
    """The explicit filter of ``below_members`` (by hand): the states of ``<object>/y`` run for ``key`` below ``prod``'s object."""
    if key in LOCKED_KEYS:
        return LOCKED if prod in ("hp-dir", "pc-dir") else ()
    if prod.startswith("at-"):
        return () if key == "context" else ("dir",)
    return BELOW_STATES if prod in ("hp-dir", "pc-dir") and key != "context" else (BELOW_ONE[key],)


def below_members():
    """F-20261213-uyxs: the members ``("below-<producer>", "default", "<judged>|<state>|<spelling>")``, in a fixed order."""
    out = []
    for prod in BELOW_OBJECT:
        for key in BELOW_KEYS + LOCKED_KEYS:
            out.extend(("below-" + prod, "default", "%s|%s|%s" % (key, st, sp)) for st in below_states(prod, key)
                       for sp in (("exact",) if prod.startswith("at-") else ("exact", "folded")))
    out.extend(("below-hp-ghdir", "default", "ci|%s|%s" % (st, sp)) for st in BELOW_STATES for sp in ("exact", "folded"))
    return out


# By hand (L = 1 unless root): guarded keys 24 + 28 + 2 (11 + L) + 2 (12 + L) + 2 (12 + L) + 24 = 146 + 6 L; hooks (10 + L) + (10 + L) +
# (6 + L) + 5 + 2 + 1 + 1 = 35 + 3 L; the hooks path in a linked worktree's common directory (U2) 9 + L; the hook entries 2 (8 + L)
# = 16 + 2 L; the workflow's parents 4 (10 + L) = 40 + 4 L; controls 7 (5 + L) = 35 + 7 L; the workflow 12 + L (8 + L, and the four
# generated texts of D); singles 21 + 4 (``hook-ok``, ``hook-both``, ``pair-hookentry-named``, ``pc1-a7c0-hooks``) = 25.
# 259 (245 as root) before this round: 318 + 24 L. Fix round 2: the workflow's two link-to-directory states (12 + 2 = 14), and the 14
# states of ``config.yml``: 318 + 2 + 14 = 334 + 24 L. Final review fix round 1: A4 adds the state ``unreadable`` to the three file
# keys at two layouts (6 L, so the guarded keys are 146 + 12 L), A3 the names x sites product 2 x 4 = 8: 342 + 30 L.
# Fix round 2: D1 and D2 make it 3 names x 5 sites = 15, and the 4 members of COLLIDE: 8 + 11 = 19, so 353 + 30 L.
# Final review fix round 4: the label product, LABEL_COUNT = 282, so 635 + 30 L. Fix round 5: the below product, BELOW_COUNT = 216 + 42 L,
# so 851 + 72 L. F-20261213-usck: the 32 cells ``pre_named`` filtered join the label product (LABEL_COUNT = 314) and the state-key product
# adds SKEY_COUNT = 315, so 851 + 32 + 315 = 1198 + 72 L.
MEMBER_COUNT = 146 + 35 + 9 + 16 + 40 + 35 + 14 + 14 + 25 + 19 + LABEL_COUNT + BELOW_COUNT + SKEY_COUNT + 30 * len(LOCKED)


def snapshot(root):
    out = []
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for n in sorted(dirs + files):
            p = os.path.join(d, n)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                out.append((p, "link", os.readlink(p)))
            elif stat.S_ISREG(st.st_mode):
                try:
                    with open(p, "rb") as fh:
                        out.append((p, st.st_mode, fh.read()))
                except PermissionError:  # a mode 000 file: its mode is the snapshot
                    out.append((p, st.st_mode, None))
            else:
                out.append((p, st.st_mode, None))
    return out


# --- the hand oracle -------------------------------------------------------------------------------------------------------
SYM = "%s is a symlink; directories must be real directories"
NOTDIR = "%s is not a directory"


def key_line(path, keys, reason, checks):
    return "%s (%s): %s; doctor refuses this repository state (%s)" % (
        path, ", ".join("paths." + k for k in keys), reason, ", ".join(checks))


def parent_of(path):
    return path.rsplit("/", 1)[0]


DS = "docs/strict-delivery"  # by hand: the one line of a link on the parent the five default paths share (F-20261211-ijdr F5)
SHARED_PARENT = {
    "parent-link-in": "%s (paths.architecture, paths.reviews): %s is a symlink; directories must be real directories; doctor "
                      "refuses this repository state (doctor.indexes, doctor.registers)" % (DS, DS),
    "parent-link-out": "%s (paths.architecture, paths.reviews, paths.specs, paths.plans): %s is a symlink; directories must be "
                       "real directories; resolves outside the repository; doctor refuses this repository state "
                       "(doctor.indexes, doctor.registers)" % (DS, DS)}
SHARED_PARENT_INDEX = {  # F-20261212-mnwe: the same parent when a valid INDEX.md lies behind the link (doctor.registers reads it)
    "parent-link-in": "%s (paths.architecture, paths.index, paths.reviews): %s is a symlink; directories must be real "
                      "directories; parent %s is a symlink; doctor refuses this repository state (doctor.indexes, doctor.registers)"
                      % (DS, DS, DS),
    "parent-link-out": "%s (paths.architecture, paths.index, paths.reviews, paths.specs, paths.plans): %s is a symlink; "
                       "directories must be real directories; parent %s is a symlink; resolves outside the repository; doctor "
                       "refuses this repository state (doctor.indexes, doctor.registers)" % (DS, DS, DS)}
MIGRATE_LINE ="docs/strict-delivery/specs/a.md: parent docs/strict-delivery/specs is not a directory"


def expected_key(key, layout, state, path=None):
    """By hand: ``None`` (accepted: doctor does not FAIL) or the one conflict line (doctor FAILs), for ``key`` of ``layout`` (or at
    ``path``)."""
    path = LAYOUTS[layout][key] if path is None else path
    check = CHECK.get(key)
    if key == "architecture":
        reason = {"dir": "is not a regular file", "fifo": "is not a regular file", "dangling": "is not a regular file",
                  "link-file-in": "is not a regular file", "link-file-out": "is not a regular file",
                  "link-dir-in": "is not a regular file", "link-dir-out": "is not a regular file",
                  "nonutf8": "is not valid UTF-8", "parent-link-in": SYM % parent_of(path),
                  "parent-link-out": SYM % parent_of(path), "unreadable": UNREAD_FILE}.get(state)
    elif key == "index":  # doctor reads it through its reader (Task 4d.4 A2): every link, dangling or not, is `is a symlink`
        reason = {"dir": "is not a regular file", "fifo": "is not a regular file", "link-file-in": "is a symlink",
                  "link-file-out": "is a symlink", "link-dir-in": "is a symlink", "link-dir-out": "is a symlink",
                  "dangling": "is a symlink", "nonutf8": "is not valid UTF-8", "unreadable": UNREAD_FILE,
                  # a linked parent that holds the INDEX.md: the reader refuses the first link on the way (F-20261212-mnwe)
                  "parent-link-in": "parent %s is a symlink" % parent_of(path),
                  "parent-link-out": "parent %s is a symlink" % parent_of(path)}.get(state)
    elif key == "reviews":
        reason = {"file": NOTDIR % path, "fifo": NOTDIR % path, "dangling": SYM % path, "link-file-in": SYM % path,
                  "link-file-out": SYM % path, "link-dir-in": SYM % path, "link-dir-out": SYM % path,
                  "parent-link-in": SYM % parent_of(path), "parent-link-out": SYM % parent_of(path),
                  "unreadable": UNREADABLE}.get(state)
    else:  # specs, plans: doctor resolves every link and refuses a directory outside the repository, and lists the directory
        reason = ("resolves outside the repository" if state in ("link-file-out", "link-dir-out", "dangling-out",
                                                                 "parent-link-out") else
                  UNREADABLE if state == "unreadable" else None)
    if state in PARENT:  # F-20261211-ijdr F5: the object is the linked parent, whichever key's path lies below it
        path = parent_of(path)
    return None if reason is None else key_line(path, [key], reason, [check])


def hooks_line(shown, fault):
    return "%s (git hooks directory): %s; doctor refuses this repository state (%s)" % (shown, fault, HOOKS_CHECK)


def expected_hooks(obj, state):
    """By hand: the one new conflict line of a hooks member (git_hooks false, or the linked worktree and hooksPath members), or
    ``None``; ``"old"`` when init's own hooks refusal (git_hooks true: ``exists and is not a directory``) already stands."""
    if obj == "hooks-on" and state in ("file", "fifo", "dangling", "link-file-in", "link-dir-in", "link-dir-out", "nonutf8"):
        return "<D>/r/.git/hooks: exists and is not a directory"  # init's own line (``_hooks_dir_blocked``), and no other
    if obj == "hp-dd":  # a hooks path inside the root whose name starts with two dots is no path outside the root
        return hooks_line("..githooks", NOTDIR % "..githooks")
    if obj == "hp-on":  # core.hooksPath set with git_hooks true: init's own refusal is the one line, ours adds none
        return "core.hooksPath is set (.githooks); unset it to install the hooks"
    if obj == "wt-hooks":
        shown, sub = "<D>/r/.git/hooks", "hooks"
    elif obj == "hp-cd":  # U2: ``doctor._locate`` judges the common git directory as a base, whatever sets the hooks path
        shown, sub = "<D>/r/.git/myhooks", "myhooks"
    elif obj == "hp-in":
        shown, sub = ".githooks", ".githooks"
    else:
        shown, sub = ".git/hooks", ".git/hooks"
    if state == "git-link":
        return hooks_line(shown, SYM % ".git")
    if state == "unreadable":  # (a): ``doctor._dir_safe`` opens every component with O_DIRECTORY, which mode 000 refuses
        if obj == "hooks-on":  # git_hooks true: init's own ``githooks.<name>: foreign`` lines stand, then ours
            return ["githooks.pre-commit: foreign", "githooks.pre-push: foreign", hooks_line(shown, UNOPENABLE % sub)]
        return hooks_line(shown, UNOPENABLE % sub)
    if state in ("file", "fifo", "nonutf8"):
        return hooks_line(shown, NOTDIR % sub)
    if state in ("dangling", "link-file-in", "link-dir-in", "link-dir-out"):
        return hooks_line(shown, SYM % sub)
    return None


def hook_entry_line(name):
    """By hand: the one line of a hook entry that ``githooks.status`` calls ``foreign`` while doctor calls it (K2: git_hooks false, the
    other hook a valid shim, so ``doctor`` runs ``_githooks``)."""
    return ".git/hooks/%s (git hook): not a hook shim of this framework; doctor refuses this repository state " \
           "(doctor.githooks.%s: foreign)" % (name, name)


def expected_parent(obj, state):
    """By hand, from ``doctor._read_bytes``: a parent of the workflow that is a link or no directory FAILs ``doctor.extras`` whatever
    ``ci`` says (W1); ``None`` when it does not. With ``ci`` true init plans the workflow itself, and its own line stands (W2)."""
    rel = ".github" if obj.endswith("-gh") else ".github/workflows"
    if state in ("absent", "dir"):
        return None
    if obj.startswith("ci-on"):  # W2: init plans the workflow itself; ``managed``'s own refusal names it first, and ours adds none
        if state == "unreadable":
            return ("input", "FAIL init.input: %s: cannot read (Permission denied)\n" % CI)
        return [CI + ": parent %s is not a directory" % rel]
    if state == "unreadable":  # lstat of the next component fails: that component is the object
        where = CI if rel == ".github/workflows" else ".github/workflows"
        return [obj_line(where, ["CI workflow"], "%s cannot be read (Permission denied)" % where, ["doctor.extras"])]
    reason = (NOTDIR if state in ("file", "fifo", "nonutf8") else SYM) % rel
    return [obj_line(rel, ["CI workflow"], reason, ["doctor.extras"])]


def obj_line(path, labels, reason, checks):
    return "%s (%s): %s; doctor refuses this repository state (%s)" % (path, ", ".join(labels), reason, ", ".join(checks))


def expected_config(state):
    """By hand, from ``doctor``'s own text (``_parents``, ``_Reader.bytes`` over ``_read_bytes``, ``_config_reason``, ``main``'s
    ``FAIL doctor.input: .strict-delivery/config.yml: <reason>``), never read back from ``init``: ``None`` (doctor reads it) or
    ``("config", reason)``: the reason after the path. A last component that is a link is ``is a symlink`` when it resolves (to a
    file or a directory, inside or outside) and ``cannot read file (<strerror>)`` when it does not (``_config_reason``); a directory
    and a FIFO are ``cannot read file (not a regular file)``; the bytes are ``not valid UTF-8`` (``yamlsub.load_bytes``); a parent that
    is a link, dangling or not, is ``parent .strict-delivery is a symlink`` and one that is no directory ``parent .strict-delivery is
    not a directory`` (``_parents``, before the config is read). A parent that hides the config (a dangling link, a regular file)
    is refused by the conflict lines of ``init``'s own plan (``.strict-delivery`` is the object of a planned directory and of the
    config write): ``"old"``, as ever, and not changed here."""
    if state in ("absent", "file"):
        return None
    if state in ("parent-dangling", "parent-file"):
        return "old"
    reason = {"dir": "cannot read file (not a regular file)", "fifo": "cannot read file (not a regular file)",
              "dangling": "cannot read file (No such file or directory)", "nonutf8": "not valid UTF-8"}.get(state)
    if reason is None:
        reason = "parent .strict-delivery is a symlink" if state.startswith("parent-") else "is a symlink"
    return ("config", reason)


def other_name(n):
    """The second state directory of site ``ctx`` for name ``n`` (``OTHER_NAME``, by hand): ``a: x`` and ``a (x)`` share the head ``a``
    with ``a: b`` and ``a (b)``; for ``a: is a symlink`` it is ``a`` itself, the object whose line (``a: is a symlink``) spells the name."""
    return OTHER_NAME[n]


def planned_name(n):
    """Site ``planned``: the name ``n`` with its leading ``a`` read as ``.claude``, a directory init plans (``.claude/settings.json``)."""
    return ".claude" + n[1:]


def expected_name(site, n):
    """By hand, from ``_dir_plan``'s, ``_doctor_layout``'s and ``managed``'s own texts: the conflict lines of a ``names`` member
    (``site`` of ``NAME_SITES``, name ``n``), each object once and in the order the plan holds them."""
    link = "%s: is a symlink"
    if site == "dup":  # specs and plans are one path, a link out: ``_doctor_layout``'s line names it, ``_doctor_existing`` adds none
        return ["%s/specs (specs) and %s/specs (plans): the same path (exact spelling); doctor refuses this layout (doctor.indexes)"
                % (n, n)]
    if site == "sib":  # decisions is the link ``n``; reviews ``a/rev`` is another object (a link), not named by ``n``: it keeps its line
        return [link % n, key_line("a/rev", ["reviews"], SYM % "a/rev", ["doctor.registers"])]
    if site == "overlap":  # ``CLAUDE.md`` is a directory: managed's line; the state directory below it is ``_dir_plan``'s line
        return [link % ("CLAUDE.md/" + n), "CLAUDE.md: exists and is not framework-managed"]
    if site == "planned":  # D2: decisions is the link ``.claude...``; architecture ``.claude`` is a planned directory, another object
        return [link % planned_name(n), ".claude (paths.architecture) and .claude (planned directory): the same path under the ASCII "
                "case map; doctor refuses this layout (doctor.indexes)"]
    # ctx: the context lies inside the state directory ``n`` (claims); the state directory ``other`` is a link, another object
    return [link % other_name(n), "%s/ctx.yml: inside the state directory %s" % (n, n)]


def expected_collide(site, n):
    """By hand, from ``_dir_plan``'s, ``_doctor_layout``'s and ``managed``'s own texts: the conflict lines of a ``COLLIDE`` member, each
    object once (F-20261211-y6iv). The configured name ``n`` is no object of the plan beside the one whose line it spells."""
    if site == "named":  # decisions ``a/x`` and reviews ``a/rev`` lie below the link ``a``: one object, one line
        return ["a: is a symlink"]
    if site == "overlap":  # the state directory ``CLAUDE.md/x`` lies below the link ``CLAUDE.md``: ``_dir_plan``'s line names it
        return ["CLAUDE.md: is a symlink"]
    if site == "planned":  # architecture ``.claude`` is the link: named by ``_dir_plan``, no ``planned directory`` line for it
        return [".claude: is a symlink", ".claude/settings.json: parent .claude is not a directory",
                ".claude (architecture) and .claude/d (decisions): one lies inside the other under the ASCII case map; "
                "doctor refuses this layout (doctor.indexes)"]
    # managed: the reviews path ``.gitignore`` is the file whose block is malformed: managed's line names it, once
    return [".gitignore: managed block malformed: block: begin marker malformed: line 1"]


def label_value(prod, spell):
    """The object of ``prod`` as spelled: exact, or folded (upper case, the ASCII map's other side)."""
    obj = LABEL_OBJECT.get(prod, PC)
    return obj.upper() if spell == "folded" else obj


def label_line(prod, spell):
    """By hand, from ``_plan_hooks``'s texts: the label line of ``prod`` (``spell``: the spelling of the hooks path)."""
    if prod.startswith("hk-"):
        return "<D>/r/.git/hooks: exists and is not a directory"
    if prod.startswith("hp-"):
        return "core.hooksPath is set (%s); unset it to install the hooks" % label_value(prod, spell)
    return "githooks.%s: foreign" % ("pre-push" if prod == "pp" else "pre-commit")


def expected_label(prod, state):
    """By hand: the conflict lines of a label member. Equal and below: the label line alone (the object is named once). Above: the line
    of the other object (the parent) stands: managed's ``exists and is not framework-managed`` for the context, ``_doctor_planned``'s
    ``planned directory`` line for ``.git`` and ``.git/hooks`` (architecture, index), ``_architecture_fault``'s and ``_overview_fault``'s
    ``is not a regular file`` for the directory ``.github/workflows``. The controls: the planned hook's own line, doctor's lines."""
    key, rel, spell = state.split("|")
    if prod in HOOK_STATES:  # the hook is planned or kept: ``_hook_overlap``'s line, managed's text
        return [PC + ": two writes name the same path"]
    if prod == "off":  # git_hooks false, no valid shim beside: doctor never runs ``githooks.status``; the reviews key keeps its line
        return [key_line(PC, ["reviews"], NOTDIR % PC, ["doctor.registers"])]
    if prod == "off-shim":  # K2: the entry beside a valid shim is ``_hook_entry_faults``'s line, and the key below it adds none
        return [hook_entry_line("pre-commit")]
    line = label_line(prod, spell if key == "ci" else "exact")
    if key == "context" and rel != "above" and managed_context_line(prod, rel, spell) is not None:  # F-20261213-usck (b)
        return [managed_context_line(prod, rel, spell)]
    if rel != "above":
        return [line]
    where = parent_of(LABEL_OBJECT[prod])
    if key == "context":
        return ["%s: exists and is not framework-managed" % where, line]
    if key in ("architecture", "index") and prod == "hp-ci":
        return [line, key_line(where, [key], "is not a regular file", [CHECK[key]])]
    if key in ("architecture", "index"):
        return [line, "%s (paths.%s) and %s (planned directory): the same path under the ASCII case map; doctor refuses this layout (%s)"
                % (where, key, where, CHECK[key])]
    return [line]


def sees(spell):
    """A configured spelling reaches the object: the exact one always, the upper-case one on a file system that folds case only."""
    return spell == "exact" or FS["folds"]


def managed_context_line(prod, rel, spell):
    """By hand, from ``managed._inspect``'s texts: the line of the context write at ``prod``'s object (equal) or below it, or ``None`` where
    managed has none (the object is a directory with the context below it, a regular file with the context equal to it: the text is
    managed's ``text`` state, no write; an upper-case spelling where the file system keeps two names)."""
    value, kind = label_value(prod, spell), OBJECT_KIND[prod]
    if not sees(spell):
        return None
    if rel == "below":
        return None if kind == "dir" else "%s/x: parent %s is not a directory" % (value, value)
    return None if kind == "file" else "%s: %s" % (value, "is a symlink" if kind == "link" else "exists and is not framework-managed")


def expected_skey(prod, state):
    """By hand (F-20261213-usck (a)): one line for the object a state key names. ``_dir_plan`` looks at each component with ``lstat`` and
    stops at the object when it is a file, a FIFO or a link (``<object as configured>: exists and is not a directory`` or ``is a symlink``);
    a directory is no conflict, and the label line stands. An upper-case spelling the file system keeps apart from the object is absent: the
    label line. The pair cell: the line of the object, then the layout pair line of ``_doctor_layout`` (stays). The two plan cells: the label
    line, no ``planned directory`` or ``planned file`` line."""
    if prod == "pair":
        return [PC + ": exists and is not a directory",
                "%s (architecture) and %s (decisions): the same path under the ASCII case map; doctor refuses this layout (doctor.indexes)"
                % (PC, PC)]
    if prod == "plan-dir":
        return ["core.hooksPath is set (.claude); unset it to install the hooks"]
    if prod == "plan-file":
        return ["core.hooksPath is set (CLAUDE.md); unset it to install the hooks"]
    key, rel, spell = state.split("|")
    kind = OBJECT_KIND[prod]
    if kind == "dir" or not sees(spell):
        return [label_line(prod, "exact")]
    return ["%s: %s" % (label_value(prod, spell), "is a symlink" if kind == "link" else "exists and is not a directory")]


def below_value(prod, key, spell):
    """The configured path of ``key`` in a below member: ``<object>/y`` as spelled (folded: upper case)."""
    value = BELOW_OBJECT[prod] + "/y"
    return value.upper() if spell == "folded" else value


def expected_below(prod, state):
    """By hand (F-20261213-uyxs): the label line of ``prod``'s object, then the line doctor's text gives the different object below it
    (``expected_key``'s reasons at that path; ``LOCKED_CHECKS`` for a state directory nobody may list; the context validator's ``top
    level: must be a mapping`` for the text ``x``; the CI workflow's ``ci-off`` reasons), or the label line alone where doctor does not
    FAIL on it or faults in the labelled object itself (``at-*``)."""
    key, st, spell = state.split("|")
    obj = BELOW_OBJECT[prod]
    if prod.endswith("pc-dir") or prod.endswith("pc-link"):
        line = "githooks.pre-commit: foreign"
    elif prod == "pp-dir":
        line = "githooks.pre-push: foreign"
    else:
        line = "core.hooksPath is set (%s); unset it to install the hooks" % (obj.upper() if key == "ci" and spell == "folded" else obj)
    if prod.startswith("at-"):
        return [line]
    if key == "ci":
        return [line] + (expected(("ci-off", "default", st)) or [])
    path = below_value(prod, key, spell)
    if key in LOCKED_KEYS:
        return [line, key_line(path, [key], UNREADABLE, LOCKED_CHECKS[key])]
    if key == "context":
        return [line, key_line(path, [key], "top level: must be a mapping", ["doctor.context"])]
    own = expected_key(key, None, st, path)
    return [line] + ([own] if own else [])


def expected(m):
    """``None`` (accepted), ``"old"`` (an earlier refusal of init stands), ``("content", path, key, check)`` (the line's form: the
    validator's own reason is not copied), or the conflict lines (by hand)."""
    obj, layout, state = m
    if obj.startswith("label-"):  # F-20261213-7aw3: an object a ``_plan_hooks`` line names by a label
        return expected_label(obj[6:], state)
    if obj.startswith("skey-"):  # F-20261213-usck: a state key at an object a ``_plan_hooks`` line labels: one line per object
        return expected_skey(obj[5:], state)
    if obj.startswith("below-"):  # F-20261213-uyxs: a different object below a labelled one keeps its own line
        return expected_below(obj[6:], state)
    if obj == "config":  # F-20261212-4gip: ``doctor.input``
        return expected_config(state)
    if obj.startswith("name-"):  # A3 (U1): a path that holds ": " or " (" is one name; the lines by hand, each object once
        return expected_name(obj[5:], state)
    if obj.startswith("collide-"):  # D1: a configured name that spells another object's whole conflict line
        return expected_collide(obj[8:], state)
    if obj in BAD_TEXT and state in BAD_TEXT[obj]:  # E3: doctor's own validator refuses the bytes
        return ("content", LAYOUTS[layout][obj], obj, "doctor.context" if obj == "context" else "doctor.registers")
    if obj in PARENT_OBJECTS:  # W1, W2
        return expected_parent(obj, state)
    if obj in HOOK_NAMES:  # K2: the entry beside a valid shim
        return [hook_entry_line(HOOK_NAMES[obj][0])]
    if obj in ("hook-ok", "hook-both"):  # both shims valid; neither a shim, so doctor never calls ``githooks.status``
        return None
    if obj == "pair-hookentry-named":  # the state directory ``decisions`` is the entry: ``_dir_plan``'s line names it, ours adds none
        return ".git/hooks/pre-commit: exists and is not a directory"
    if obj == "pc1-a7c0-hooks":  # U+A7C0 in core.hooksPath: one line; ``safe_text`` escapes it where it is not printable (3.9)
        return [hooks_line(".githooksꟀ", NOTDIR % ".githooksꟀ")]
    if obj == "ci-off":  # E2: ``doctor._Ci`` reads the workflow with ``_read_bytes``, whatever ``ci`` says of installing it
        if state in GEN_REASON:  # D: ``doctor._ci_line`` of a generated workflow
            return [obj_line(CI, ["CI workflow"], GEN_REASON[state], ["doctor.ci"])]
        if state in ("absent", "file", "gen-current"):
            return None
        reason = {"nonutf8": "is not valid UTF-8", "unreadable": "cannot be read (Permission denied)",
                  "dangling": "is a symlink", "link-file-in": "is a symlink",  # doctor.extras' text (``_read_bytes``), F-20261212-9vpq
                  "link-file-out": "is a symlink", "link-dir-in": "is a symlink",  # a link to a directory too (F-20261212-itq8)
                  "link-dir-out": "is a symlink"}.get(state, "is not a regular file")
        return [obj_line(CI, ["CI workflow"], reason, ["doctor.extras"])]
    if obj.startswith("ctl-") and state == "unreadable":  # E1: the state directories doctor lists; receipts, playbooks it never reads
        key = obj[4:]
        return [obj_line(STATE_KEYS[key], ["paths." + key], UNREADABLE, LOCKED_CHECKS[key])] if key in LOCKED_KEYS else None
    if obj in LAYOUTS[layout] and obj != "context":
        if state in PARENT and layout == "default":
            # the five default paths share the parent ``docs/strict-delivery``: a link there is one object, one line (F5), naming
            # the keys that fault below it: a link inside the root faults architecture and reviews (a link in a directory
            # path; index follows it, specs and plans resolve inside), a link out also specs and plans
            if obj == "index":  # the INDEX.md behind the link: doctor's reader refuses it too, so ``paths.index`` joins the keys and
                return [SHARED_PARENT_INDEX[state]]  # its reason joins the reasons, in the order of the keys (architecture, index, reviews, ...)
            return [SHARED_PARENT[state]]
        line = expected_key(obj, layout, state)
        return None if line is None else [line]
    if obj == "context":
        if state == "unreadable":  # A4: ``managed._inspect`` raises ``<path>: cannot read (<strerror>)`` for a path it cannot open
            return ("input", "FAIL init.input: %s: cannot read (Permission denied)\n" % LAYOUTS[layout]["context"])
        return None if state in ("absent", "file") else "old"
    if obj in ("hooks-off", "hooks-on", "wt-hooks", "hp-cd", "hp-in", "hp-on", "hp-dd"):
        return expected_hooks(obj, state)
    if obj == "hp-out":
        return None  # doctor never reads a hooks directory outside the root and the common git directory (Note H-2)
    if obj.startswith("ctl-") and obj != "ctl-receipts":
        return None if state in ("absent", "dir") else "old"
    if obj == "ctl-receipts" or obj.startswith("healthy"):
        return None
    if obj == "pair-arch-index":
        return key_line("docs/strict-delivery/shared.md", ["architecture", "index"], "is not a regular file",
                        ["doctor.indexes", "doctor.registers"])
    if obj == "pair-named-parent":  # reviews below the state directory ``claims``, a link: ``_dir_plan``'s line names the parent
        return ".strict-delivery/state/claims: is a symlink"
    if obj == "pair-specs-eq-plans":  # equal spellings: ``_doctor_layout``'s line, and not the one of a link
        return ("docs/strict-delivery/specs (specs) and docs/strict-delivery/specs (plans): the same path (exact spelling); "
                "doctor refuses this layout (doctor.indexes)")
    if obj == "pair-outside-both":  # two links to one outside directory: each key's own line, no third line for the pair
        return [key_line(DEFAULT[k], [k], "resolves outside the repository", ["doctor.indexes"]) for k in ("specs", "plans")]
    if obj == "pair-nonascii":
        return "NON-ASCII"
    if obj == "pair-planned-git":  # F-20261211-y6iv: paths.architecture is ``.git``, a planned directory: its line names it, ours adds none
        return (".git (paths.architecture) and .git (planned directory): the same path under the ASCII case map; "
                "doctor refuses this layout (doctor.indexes)")
    if obj == "pair-below-hooks":  # architecture below the hooks directory, itself a link: the hooks line names ``.git/hooks``
        return hooks_line(".git/hooks", SYM % ".git/hooks")
    if obj == "pair-migrate-link":  # specs a link out: the migrate line names it, ours adds none
        return MIGRATE_LINE
    if obj == "pair-migrate-ctl":  # the control: an unrelated fault (reviews a regular file) is still ours, after the migrate line
        return [MIGRATE_LINE, key_line("docs/strict-delivery/reviews", ["reviews"], NOTDIR % "docs/strict-delivery/reviews",
                                       ["doctor.registers"])]
    if obj == "pair-grandparent-out":  # ``docs`` a link out: one object for every key below it (the first component)
        return ["docs (paths.architecture, paths.reviews, paths.specs, paths.plans): docs is a symlink; directories must be "
                "real directories; resolves outside the repository; doctor refuses this repository state "
                "(doctor.indexes, doctor.registers)"]
    if obj == "pair-ci-arch":  # the architecture file is the workflow, a FIFO: one object, one line naming both keys
        return [obj_line(CI, ["paths.architecture", "CI workflow"], "is not a regular file", ["doctor.indexes", "doctor.extras"])]
    if obj == "pair-ci-named":  # a state directory below the workflow, a FIFO: ``_dir_plan``'s line names it, ours adds none
        return CI + ": exists and is not a directory"
    if obj == "pair-hooks-named":  # the state directory ``decisions`` is the hooks directory: ``_dir_plan``'s line names it
        return ".git/hooks: exists and is not a directory"
    if obj == "pair-specs-plans":
        return ("docs/strict-delivery/specs (paths.specs) and docs/strict-delivery/plans (paths.plans): one directory; "
                "doctor refuses this layout (doctor.indexes)")
    if obj in ("pc1-4300", "pc1-4301"):
        return "OVER-LONG"
    return "CONFIG-REFUSED"  # pc1-a7c0


class Cases(helpers.GitIsolatedTestCase):
    """The fixtures and the one runner of a member."""

    def setUp(self):
        super().setUp()
        self.fw = self.make_fw()
        self.tpl = {}
        self.ans_off = self.put_answers("off", False)
        self.ans_on = self.put_answers("on", True)
        self.ans_mig = self.put_answers("mig", False, migrate=True)
        self.ans_ci = self.put_answers("ci", False, ci=True)  # W2: init plans the workflow itself
        self.locked = []  # the mode 000 paths of the member being run: the mode is restored before its sandbox is removed
        if "folds" not in FS:  # once per process: does the file system under the sandboxes keep ``ab`` and ``AB`` one name?
            with tempfile.TemporaryDirectory(dir=self.tmp) as probe:
                os.mkdir(os.path.join(probe, "ab"))
                FS["folds"] = os.path.isdir(os.path.join(probe, "AB"))

    def put_answers(self, name, hooks, migrate=None, ci=False):
        path = os.path.join(self.tmp, "answers-%s.yml" % name)
        data = {"schema": "init-answers/1", "profile": "standard",
                "models": {"tiers": {"tier1": "haiku", "tier2": "sonnet", "tier3": "opus"}}, "commands": COMMANDS,
                "git_hooks": hooks, "ci": ci, "merge_mode": "host", "subagents": {"depth": 5, "concurrent": 30},
                "protect_base": False, "base_branch": "main"}
        if migrate is not None:
            data["migrate"] = migrate
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(yamlsub.emit(data))
        return path

    def make_fw(self):
        fw = os.path.join(self.tmp, "fw")
        os.makedirs(os.path.join(fw, ".claude-plugin"))
        shutil.copytree(os.path.join(REPO, "profiles"), os.path.join(fw, "profiles"))
        with open(os.path.join(fw, ".claude-plugin", "plugin.json"), "w", encoding="utf-8") as fh:
            json.dump({"name": "x", "version": "0.1.0", "repository": "https://github.com/o/r"}, fh)
        return fw

    def template(self, layout, paths=None):
        key = (layout, tuple(sorted((paths or {}).items())))
        if key not in self.tpl:
            t = os.path.join(self.tmp, "tpl-%d" % len(self.tpl))
            os.mkdir(t)
            cfg = {"schema": "config/2", "framework_version": "0.1.0", "profile": "standard", "commands": COMMANDS}
            over = dict(paths) if paths is not None else ({k: v for k, v in MOVED.items()} if layout == "moved" else {})
            if over:
                cfg["paths"] = over
            helpers.make_repo(t, cfg)
            git(t, "rm", "-q", "--", ".strict-delivery/context.yml")  # init writes the context (CX1) unless a member puts one
            git(t, "commit", "-q", "-m", "no context.yml")
            self.tpl[key] = t
        return self.tpl[key]

    def migrate_template(self):
        """An uninitialised repository (no config, no context) that tracks one superpowers spec: ``init`` plans its migration."""
        if "migrate" not in self.tpl:
            t = os.path.join(self.tmp, "tpl-migrate")
            os.mkdir(t)
            helpers.make_repo(t, {"schema": "config/2", "framework_version": "0.1.0", "profile": "standard",
                                  "commands": COMMANDS})
            git(t, "rm", "-q", "-r", "--", ".strict-delivery")
            os.makedirs(os.path.join(t, "docs", "superpowers", "specs"))
            self.write(os.path.join(t, "docs", "superpowers", "specs", "a.md"), "spec a\n")
            git(t, "add", "-A")
            git(t, "commit", "-q", "-m", "tracked superpowers spec")
            self.tpl["migrate"] = t
        return self.tpl["migrate"]

    def init(self, sub, root, answers):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(plugin, "framework_dir", return_value=self.fw), \
                mock.patch.object(init.gitinfo, "head_sha", side_effect=init.GitNotFound("no git")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = init.main([sub, "--root", root, "--answers", answers])
        return code, out.getvalue()

    # -- shaping one object -------------------------------------------------------------------------------------------------
    def shape(self, d, root, path, state, text, below="file"):
        """Make ``path`` (absolute) of ``state``; what is there moves aside to ``<path>.old``; ``text`` is a valid file. A parent
        link points at a directory that holds a valid object of the key (F-20261212-mnwe): a file with ``text``, or (``below``
        ``"dir"``) a directory, at the name of ``path``, so a plan that judges only the last component of ``path`` goes red."""
        if os.path.lexists(path):
            os.rename(path, path + ".old")
        if state == "absent":
            return
        if state.startswith("parent-link"):
            parent = os.path.dirname(path)
            os.makedirs(os.path.dirname(parent), exist_ok=True)
            target = os.path.join(root if state.endswith("in") else d, "real-parent")
            os.mkdir(target)
            if below == "dir":
                os.mkdir(os.path.join(target, os.path.basename(path)))
            else:
                self.write(os.path.join(target, os.path.basename(path)), text)
            os.symlink(target, parent)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        inside, outside = os.path.join(root, "target"), os.path.join(d, "r-outside")  # named like the root plus a suffix: a string prefix of it, no part of it
        if state == "file":
            self.write(path, text)
        elif state == "dir":
            os.mkdir(path)
        elif state == "fifo":
            os.mkfifo(path)
        elif state == "dangling":
            os.symlink("no-such-object", path)
        elif state == "dangling-out":
            os.symlink(os.path.join(d, "gone", "x"), path)
        elif state in ("link-file-in", "link-file-out"):
            target = inside if state.endswith("in") else outside
            self.write(target, text)
            os.symlink(target, path)
        elif state in ("link-dir-in", "link-dir-out"):
            target = inside if state.endswith("in") else outside
            os.mkdir(target)
            os.symlink(target, path)
        elif state == "unreadable":  # E1: a directory nobody may list
            os.mkdir(path)
            os.chmod(path, 0)
            self.locked.append(path)
        elif state == "unreadable-file":  # E2: a file nobody may read
            self.write(path, text)
            os.chmod(path, 0)
            self.locked.append(path)
        elif state == "nonutf8":
            with open(path, "wb") as fh:
                fh.write(b"\xff\xfe\x00bad\n")
        else:
            raise AssertionError(state)

    def shape_config(self, d, root, state):
        """F-20261212-4gip: ``.strict-delivery/config.yml`` in ``state``. The file states keep a valid config where a link points (a
        file) and an empty directory (a directory); a parent state moves the whole ``.strict-delivery`` directory (it holds a valid
        config.yml) behind a link inside or outside the root, or leaves a dangling link or a regular file in its place."""
        parent = os.path.join(root, ".strict-delivery")
        path = os.path.join(root, *CONFIG.split("/"))
        if not state.startswith("parent-"):
            with open(path, encoding="utf-8") as fh:
                self.shape(d, root, path, state, fh.read())
            return
        if state in ("parent-link-in", "parent-link-out"):
            target = os.path.join(root if state.endswith("in") else d, "real-parent")
            os.rename(parent, target)
            os.symlink(target, parent)
            return
        os.rename(parent, parent + ".old")
        if state == "parent-dangling":
            os.symlink("no-such-dir", parent)
        else:
            self.write(parent, "x\n")

    def shape_name(self, d, root, site, n):
        """A3 (U1): the files of a ``names`` member (``expected_name`` has the lines). ``target`` is a real directory a link may point at."""
        target = os.path.join(root, "target")
        os.mkdir(target)
        if site == "dup":  # ``<n>`` a real directory, ``<n>/specs`` a link to a directory outside the root
            os.makedirs(os.path.join(root, n))
            os.mkdir(os.path.join(d, "r-outside"))
            os.symlink(os.path.join(d, "r-outside"), os.path.join(root, n, "specs"))
        elif site == "sib":  # ``<n>`` a link; ``a`` a real directory holding the link ``rev``
            os.symlink(target, os.path.join(root, n))
            os.mkdir(os.path.join(root, "a"))
            os.symlink(target, os.path.join(root, "a", "rev"))
        elif site == "overlap":  # ``CLAUDE.md`` a directory holding the link ``<n>``
            os.makedirs(os.path.join(root, "CLAUDE.md"))
            os.symlink(target, os.path.join(root, "CLAUDE.md", n))
        elif site == "planned":  # D2: ``<n>`` (decisions) a link whose head starts ``.claude``; architecture ``.claude`` is absent
            os.symlink(target, os.path.join(root, planned_name(n)))
        else:  # ctx: ``other`` a link, ``<n>`` (claims) a real directory
            os.symlink(target, os.path.join(root, other_name(n)))
            os.mkdir(os.path.join(root, n))

    def shape_collide(self, root, site):
        """D1: the files of a ``COLLIDE`` member (``expected_collide`` has the lines). The object whose line the name spells is a link to
        the real directory ``target`` (``named``: ``a``, ``overlap``: ``CLAUDE.md``, ``planned``: ``.claude``), or a file with a
        malformed managed block (``managed``: ``.gitignore``)."""
        target = os.path.join(root, "target")
        os.mkdir(target)
        if site == "managed":
            self.write(os.path.join(root, ".gitignore"), "# strict-delivery:begin x\n")
        else:
            os.symlink(target, os.path.join(root, {"named": "a", "overlap": "CLAUDE.md", "planned": ".claude"}[site]))

    def shape_label(self, d, root, prod, state):
        """F-20261213-7aw3: the producer ``prod`` of a label member (``expected_label`` has the lines); returns the answers file."""
        hooks = os.path.join(root, ".git", "hooks")
        os.makedirs(hooks, exist_ok=True)
        if prod in ("pc", "pp", "off", "off-shim"):
            self.write(os.path.join(hooks, "pre-push" if prod == "pp" else "pre-commit"), FOREIGN)
            if prod == "off-shim":
                self.shim(os.path.join(hooks, "pre-push"), "pre-push")
        elif prod in HARDENING:
            self.shape(d, root, os.path.join(root, PC), HARDENING[prod], FOREIGN)
        elif prod.startswith("hk-"):
            self.shape(d, root, hooks, {"hk-file": "file", "hk-fifo": "fifo", "hk-link": "link-dir-in", "hk-dangling": "dangling"}[prod],
                       "x\n")
        elif prod in ("st-stale", "st-shim"):
            self.shim(os.path.join(root, PC), "pre-commit")
            if prod == "st-stale":
                os.chmod(os.path.join(root, PC), 0o644)
        elif prod.startswith("hp-"):  # the hooks path spelled as the ``ci`` member says; its object made there
            value = label_value(prod, state.split("|")[2] if state.startswith("ci|") else "exact")
            git(root, "config", "core.hooksPath", value)
            path = os.path.join(root, *value.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if prod == "hp-dir":
                os.mkdir(path)
            elif prod == "hp-ci":
                os.mkfifo(path)
            else:
                self.write(path, "x\n")
        return self.ans_off if prod.startswith("off") else self.ans_on

    def shape_below(self, d, root, prod, state):
        """F-20261213-uyxs: ``prod``'s labelled object (a real directory; for ``at-*`` a link to a directory in the root) and, below it,
        the object of ``state`` at the judged key's path (``ci``: the workflow); returns the answers file (git_hooks true, ci false)."""
        key, st, spell = state.split("|")
        obj = BELOW_OBJECT[prod]
        where = os.path.join(root, *obj.split("/"))
        os.makedirs(os.path.join(root, ".git", "hooks"), exist_ok=True)
        if prod.startswith("at-"):
            os.makedirs(os.path.dirname(where), exist_ok=True)
            os.mkdir(os.path.join(root, "linked"))
            os.symlink(os.path.join(root, "linked"), where)
        else:
            os.makedirs(where, exist_ok=True)
        if "hp-" in prod:  # the hooks path as the ``ci`` member spells it, a directory there too
            value = obj.upper() if key == "ci" and spell == "folded" else obj
            git(root, "config", "core.hooksPath", value)
            os.makedirs(os.path.join(root, *value.split("/")), exist_ok=True)
        if key == "ci":
            self.shape(d, root, os.path.join(root, *CI.split("/")), "unreadable-file" if st == "unreadable" else st, "x\n")
        else:
            text = {"architecture": ARCH_TEXT, "index": OVERVIEW}.get(key, "x\n")
            if st == "unreadable" and key in ("architecture", "index"):  # A4: a file nobody may read
                st = "unreadable-file"
            self.shape(d, root, os.path.join(root, *below_value(prod, key, spell).split("/")), st, text,
                       "dir" if key in ("reviews", "specs", "plans") else "file")
        return self.ans_on

    def shim(self, path, name):
        """A valid hook shim at ``path``: what ``githooks.status`` calls ``ok`` (the bytes ``githooks.shim`` gives, mode 0o755)."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(githooks.shim(name, githooks.framework_dir()))
        os.chmod(path, 0o755)

    def generated(self, root, state):
        """D: the CI workflow as the framework generates it, at another pin, changed, without a pin line, or current."""
        if state == "gen-nopin":
            text = "# strict-delivery: generated by the test; do not edit\n"
        else:
            text = templates.ci_workflow(config.load(root), "v0.0.9" if state == "gen-oldpin" else "v0.1.0",
                                         plugin.repository_slug(self.fw))
            text += "# changed\n" if state == "gen-stale" else ""
        path = os.path.join(root, *CI.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.write(path, text)

    @staticmethod
    def write(path, text):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def build(self, d, m):
        """``(root, answers)`` of member ``m`` in the fresh directory ``d``."""
        obj, layout, state = m
        root = os.path.join(d, "r")
        paths = LAYOUTS[layout]
        answers = self.ans_off
        custom = None
        if obj.startswith("pc1") and obj != "pc1-a7c0-hooks":
            long_path = "docs/" + "9" * (4300 if obj.endswith("4300") else 4301) + ".md"
            custom = ({"decisions": "design/Ꟁ/decisions"} if obj == "pc1-a7c0-state" else
                      {"architecture": {"pc1-4300": long_path, "pc1-4301": long_path, "pc1-a7c0": "docs/Ꟁ.md"}[obj]})
        elif obj == "pair-ci-arch":
            custom = {"architecture": CI}
        elif obj == "pair-ci-named":
            custom = {"claims": CI + "/c"}
        elif obj == "pair-hooks-named":
            custom = {"decisions": ".git/hooks"}
        elif obj == "pair-hookentry-named":
            custom = {"decisions": ".git/hooks/pre-commit"}
        elif obj == "pair-named-parent":
            custom = {"reviews": ".strict-delivery/state/claims/rev"}
        elif obj == "pair-specs-eq-plans":
            custom = {"specs": "docs/strict-delivery/specs", "plans": "docs/strict-delivery/specs"}
        elif obj == "pair-nonascii":
            custom = {"architecture": "docs/é.md"}
        elif obj == "pair-arch-index":
            custom = {"architecture": "docs/strict-delivery/shared.md", "index": "docs/strict-delivery/shared.md"}
        elif obj == "pair-planned-git":
            custom = {"architecture": ".git"}
        elif obj == "pair-below-hooks":
            custom = {"architecture": ".git/hooks/x"}
        elif obj.startswith("name-"):  # A3 (U1): the configured paths of the site, ``state`` is the name
            custom = {"dup": {"specs": state + "/specs", "plans": state + "/specs"},
                      "sib": {"decisions": state, "reviews": "a/rev"},
                      "overlap": {"decisions": "CLAUDE.md/" + state},
                      "ctx": {"decisions": other_name(state), "claims": state, "context": state + "/ctx.yml"},
                      "planned": {"decisions": planned_name(state), "architecture": ".claude"}}[obj[5:]]
        elif obj.startswith("label-") and state.split("|")[0] in LABEL_KEYS:  # F-20261213-7aw3: the judged key at its relation
            key, rel, spell = state.split("|")
            value = label_value(obj[6:], spell)
            custom = {key: {"equal": value, "below": value + "/x", "above": parent_of(value)}[rel]}
        elif obj == "skey-pair":  # F-20261213-usck, H3: a state key and ``architecture`` at one object
            custom = {"decisions": PC, "architecture": PC}
        elif obj == "skey-plan-dir":
            custom = {"architecture": ".claude"}
        elif obj == "skey-plan-file":
            custom = {"reviews": "CLAUDE.md"}
        elif obj.startswith("skey-"):  # F-20261213-usck: the state key at the object, or below it
            key, rel, spell = state.split("|")
            value = label_value(obj[5:], spell)
            custom = {key: value if rel == "equal" else value + "/x"}
        elif obj.startswith("below-") and not state.startswith("ci|"):  # F-20261213-uyxs: the judged key at ``<object>/y``
            key, _st, spell = state.split("|")
            custom = {key: below_value(obj[6:], key, spell)}
        elif obj.startswith("collide-"):  # D1: ``state`` is the configured name that spells another object's line
            custom = {"named": {"decisions": "a/x", "claims": state, "reviews": "a/rev"},
                      "overlap": {"decisions": "CLAUDE.md/x", "claims": state},
                      "planned": {"decisions": ".claude/d", "architecture": ".claude", "claims": state},
                      "managed": {"reviews": ".gitignore", "claims": state}}[obj[8:]]
        if obj.startswith("pair-migrate"):
            shutil.copytree(self.migrate_template(), root, symlinks=True)
            answers = self.ans_mig
        else:
            shutil.copytree(self.template(layout, custom), root, symlinks=True)
        if obj in paths:
            text = {"architecture": ARCH_TEXT, "index": OVERVIEW, "context": CONTEXT_TEXT}.get(obj, "x\n")
            if state in BAD_TEXT.get(obj, {}):  # E3: a regular file whose content doctor's validator refuses
                text, state = BAD_TEXT[obj][state], "file"
            if state == "unreadable" and obj in ("architecture", "index", "context"):  # A4: a file nobody may read
                state = "unreadable-file"
            self.shape(d, root, os.path.join(root, paths[obj]), state, text, "dir" if obj in ("reviews", "specs", "plans") else "file")
        elif obj == "config":  # F-20261212-4gip
            self.shape_config(d, root, state)
        elif obj.startswith("name-"):  # A3 (U1)
            self.shape_name(d, root, obj[5:], state)
        elif obj.startswith("collide-"):  # D1
            self.shape_collide(root, obj[8:])
        elif obj == "ci-off" and state.startswith("gen-"):  # D
            self.generated(root, state)
        elif obj == "ci-off":  # E2
            self.shape(d, root, os.path.join(root, *CI.split("/")), "unreadable-file" if state == "unreadable" else state, "x\n")
        elif obj in PARENT_OBJECTS:  # W1, W2: ``.github`` or ``.github/workflows`` in the state, the workflow below it absent
            answers = self.ans_ci if obj.startswith("ci-on") else self.ans_off
            self.shape(d, root, os.path.join(root, *(".github" if obj.endswith("-gh") else ".github/workflows").split("/")),
                       state, "x\n")
        elif obj in HOOK_NAMES:  # K2: the entry in ``state``, the other hook a valid shim
            name, other = HOOK_NAMES[obj]
            hooks = os.path.join(root, ".git", "hooks")
            self.shim(os.path.join(hooks, other), other)
            digits = {"int4300": 4300, "int4301": 4301}  # PC1: a hook file of 4300 and 4301 digits
            self.shape(d, root, os.path.join(hooks, name), "file" if state in digits else state,
                       "9" * digits[state] + "\n" if state in digits else "x\n")
        elif obj in ("hook-ok", "hook-both", "pair-hookentry-named"):
            for name in githooks.NAMES:
                path = os.path.join(root, ".git", "hooks", name)
                if obj == "hook-ok" or (obj == "pair-hookentry-named" and name == "pre-push"):
                    self.shim(path, name)
                else:
                    self.write(path, "x\n")
        elif obj.startswith("label-"):  # F-20261213-7aw3
            answers = self.shape_label(d, root, obj[6:], state)
        elif obj == "skey-pair":  # H3: the foreign hook is the object of both keys
            answers = self.shape_label(d, root, "pc", state)
        elif obj in ("skey-plan-dir", "skey-plan-file"):  # ``core.hooksPath`` at a planned directory, a planned file
            git(root, "config", "core.hooksPath", ".claude" if obj.endswith("dir") else "CLAUDE.md")
            answers = self.ans_on
        elif obj.startswith("skey-"):  # F-20261213-usck: the producer's object, the state key set in ``custom`` above
            answers = self.shape_label(d, root, obj[5:], state)
        elif obj.startswith("below-"):  # F-20261213-uyxs
            answers = self.shape_below(d, root, obj[6:], state)
        elif obj == "pc1-a7c0-hooks":
            git(root, "config", "core.hooksPath", ".githooksꟀ")
            self.shape(d, root, os.path.join(root, ".githooksꟀ"), "fifo", "x\n")
        elif obj == "hp-cd":  # U2: core.hooksPath inside the common git directory of a linked worktree
            git(root, "worktree", "add", "-q", os.path.join(d, "wt"), "-b", "wt")
            git(root, "config", "core.hooksPath", os.path.join(root, ".git", "myhooks"))
            if state != "absent":
                self.shape(d, root, os.path.join(root, ".git", "myhooks"), state, "x\n")
            root = os.path.join(d, "wt")
        elif obj in ("pair-ci-arch", "pair-ci-named"):  # the workflow path is a FIFO
            os.makedirs(os.path.join(root, ".github", "workflows"))
            os.mkfifo(os.path.join(root, *CI.split("/")))
        elif obj in ("hooks-off", "hooks-on"):
            answers = self.ans_on if obj == "hooks-on" else self.ans_off
            hooks = os.path.join(root, ".git", "hooks")
            if state == "git-link":
                os.rename(os.path.join(root, ".git"), os.path.join(root, "gitdir"))
                os.symlink("gitdir", os.path.join(root, ".git"))
            elif state != "dir":
                self.shape(d, root, hooks, state, "x\n")
        elif obj == "wt-hooks":
            git(root, "worktree", "add", "-q", os.path.join(d, "wt"), "-b", "wt")
            if state != "dir":
                self.shape(d, root, os.path.join(root, ".git", "hooks"), state, "x\n")
            root = os.path.join(d, "wt")
        elif obj == "hp-in":
            git(root, "config", "core.hooksPath", ".githooks")
            if state != "absent":
                self.shape(d, root, os.path.join(root, ".githooks"), state, "x\n")
        elif obj == "hp-dd":
            git(root, "config", "core.hooksPath", "..githooks")
            self.shape(d, root, os.path.join(root, "..githooks"), state, "x\n")
        elif obj == "hp-on":
            answers = self.ans_on
            git(root, "config", "core.hooksPath", ".githooks")
            self.shape(d, root, os.path.join(root, ".githooks"), state, "x\n")
        elif obj == "hp-out":
            git(root, "config", "core.hooksPath", os.path.join(d, "hooks-out"))
            self.shape(d, root, os.path.join(d, "hooks-out"), state, "x\n")
        elif obj.startswith("ctl-"):
            key = obj[4:]
            rel = STATE_KEYS.get(key, ".strict-delivery/receipts")
            self.shape(d, root, os.path.join(root, rel), state, "x\n")
        elif obj == "pair-arch-index":
            os.makedirs(os.path.join(root, "docs", "strict-delivery"))
            os.mkfifo(os.path.join(root, "docs", "strict-delivery", "shared.md"))
        elif obj == "pair-hooks-named":
            self.shape(d, root, os.path.join(root, ".git", "hooks"), "fifo", "x\n")
        elif obj == "pair-named-parent":
            os.makedirs(os.path.join(root, ".strict-delivery", "state"))
            os.mkdir(os.path.join(root, "target"))
            os.symlink(os.path.join(root, "target"), os.path.join(root, ".strict-delivery", "state", "claims"))
        elif obj == "pair-specs-eq-plans":
            os.makedirs(os.path.join(root, "docs", "strict-delivery", "specs"))
        elif obj == "pair-outside-both":
            os.mkdir(os.path.join(d, "r-outside"))
            os.makedirs(os.path.join(root, "docs", "strict-delivery"))
            for key in ("specs", "plans"):
                os.symlink(os.path.join(d, "r-outside"), os.path.join(root, DEFAULT[key]))
        elif obj == "pair-nonascii":
            os.makedirs(os.path.join(root, "docs"))
            os.mkfifo(os.path.join(root, "docs", "é.md"))
        elif obj == "pair-below-hooks":  # the hooks directory a link to a directory inside the root
            self.shape(d, root, os.path.join(root, ".git", "hooks"), "link-dir-in", "x\n")
        elif obj in ("pair-migrate-link", "pair-migrate-ctl"):  # specs a link to a directory outside the root
            os.makedirs(os.path.join(root, "docs", "strict-delivery"))
            os.mkdir(os.path.join(d, "r-outside"))
            os.symlink(os.path.join(d, "r-outside"), os.path.join(root, DEFAULT["specs"]))
            if obj == "pair-migrate-ctl":
                self.write(os.path.join(root, DEFAULT["reviews"]), "x\n")  # reviews a regular file
        elif obj == "pair-grandparent-out":  # ``docs`` a link to a directory outside the root
            os.mkdir(os.path.join(d, "r-outside"))
            os.symlink(os.path.join(d, "r-outside"), os.path.join(root, "docs"))
        elif obj == "healthy-specs-root":  # specs is a link to the root itself: inside the repository, doctor accepts it
            os.makedirs(os.path.join(root, "docs", "strict-delivery"))
            os.symlink(root, os.path.join(root, DEFAULT["specs"]))
        elif obj == "pair-specs-plans":
            os.makedirs(os.path.join(root, "docs", "strict-delivery", "plans"))
            os.symlink("plans", os.path.join(root, "docs", "strict-delivery", "specs"))
        elif obj in ("pc1-4300", "pc1-4301"):
            pass  # the path is absent (ENAMETOOLONG at the first lstat)
        elif obj == "pc1-a7c0":
            os.makedirs(os.path.join(root, "docs"))
            os.mkfifo(os.path.join(root, "docs", "Ꟁ.md"))
        return root, answers

    def run_member(self, m):
        """``{"plan": (code, out), "apply": (code, out), "plan_same": bool, "apply_same": bool}`` of member ``m``; cached."""
        if m in RECORDS:
            return RECORDS[m]
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            d = os.path.realpath(d)
            self.locked = []
            try:
                root, answers = self.build(d, m)
                before = snapshot(d)
                plan = self.init("plan", root, answers)
                plan_same = snapshot(d) == before
                applied = self.init("apply", root, answers)
                apply_same = snapshot(d) == before
            finally:
                for path in reversed(self.locked):  # the sandbox must be removable: the mode is restored, whatever happened
                    os.chmod(path, 0o700)
            rec = {"plan": (plan[0], plan[1].replace(d, "<D>")), "apply": (applied[0], applied[1].replace(d, "<D>")),
                   "plan_same": plan_same, "apply_same": apply_same}
        RECORDS[m] = rec
        return rec

    @staticmethod
    def conflicts(out):
        return [ln[len(PREFIX):] for ln in out.splitlines() if ln.startswith(PREFIX)]

    def check(self, m):
        """One member against its hand verdict; every assertion names the member."""
        want = expected(m)
        if type(want) is str and want not in ("old", "OVER-LONG", "CONFIG-REFUSED", "NON-ASCII"):
            want = [want]  # one conflict line
        rec = self.run_member(m)
        (pc, po), (ac, ao) = rec["plan"], rec["apply"]
        with self.subTest(member=m):
            if want is None:
                self.assertEqual(pc, 0, po)
                self.assertEqual(ac, 0, ao)  # plan 0 => apply's doctor holds no FAIL (the invariant)
                self.assertNotIn("FAIL", ao)
                return
            self.assertEqual((pc, ac), (1, 1), (po, ao))
            self.assertEqual(po, ao)
            self.assertTrue(rec["plan_same"] and rec["apply_same"], m)
            lines = self.conflicts(po)
            if want == "old":
                self.assertTrue(lines, po)
            elif want == "OVER-LONG":
                self.assertEqual(len(lines), 1, po)
                self.assertIn("a component holds more than 255 bytes", lines[0])
            elif want == "NON-ASCII":  # D1's line names the spelling; the existing FIFO gets no second line
                self.assertEqual(len(lines), 1, po)
                self.assertIn("holds a character outside ASCII space to '~'", lines[0])
            elif type(want) is tuple and want[0] == "config":  # init.config: doctor's reason after the path, init's own suffix
                self.assertEqual(po, "FAIL init.config: %s: %s; run /strict-delivery:doctor and /strict-delivery:upgrade\n"
                                 % (CONFIG, want[1]))
            elif type(want) is tuple and want[0] == "input":  # init's own input refusal (no conflict line) stands
                self.assertEqual(po, want[1])
            elif type(want) is tuple:  # E3: one line of the right form; the reason is the validator's own
                _kind, path, key, check = want
                head, tail = "%s (paths.%s): " % (path, key), "; doctor refuses this repository state (%s)" % check
                self.assertEqual(len(lines), 1, po)
                self.assertTrue(lines[0].startswith(head) and lines[0].endswith(tail), lines)
                self.assertGreater(len(lines[0]), len(head) + len(tail), lines)
                self.assertFalse(lines[0][len(head):].startswith("cannot be checked"), lines)  # the validator refused: a GateError
            elif want == "CONFIG-REFUSED":  # config.load refuses U+A7C0 (not printable on every Unicode version), before any plan
                self.assertEqual((lines, po.startswith("FAIL init.config: ")), ([], True), po)
                key = "decisions" if m[0] == "pc1-a7c0-state" else "architecture"
                self.assertIn("paths.%s: must be a non-empty normalised repo-relative path of printable characters" % key, po)
            else:
                if m[0] == "pc1-a7c0-hooks":  # PC1: ``safe_text`` escapes U+A7C0 where the Unicode version does not print it
                    lines = [ln.replace("\\ua7c0", "Ꟁ") for ln in lines]
                self.assertEqual(lines, want, po)


RECORDS: dict = {}  # member -> record, filled once per process (the product runs once, whichever test asks first)


class TestMembers(Cases):
    def test_generator(self):  # the product of the dimensions, counted by hand
        ms = members()
        self.assertEqual((len(ms), len(set(ms))), (MEMBER_COUNT, MEMBER_COUNT))
        self.assertEqual(MEMBER_COUNT, 1270 if CAN_LOCK else 1198)
        self.assertEqual(len(label_members()), LABEL_COUNT)
        self.assertEqual(len(skey_members()), SKEY_COUNT)
        self.assertEqual((LABEL_COUNT, SKEY_COUNT), (314, 315))
        self.assertEqual(len(below_members()), BELOW_COUNT)
        self.assertEqual(BELOW_COUNT, 258 if CAN_LOCK else 216)
        for obj, n in N_GUARDED.items():
            self.assertEqual(len(STATES[obj]), n, obj)
        self.assertEqual(sorted(DEFAULT), sorted(MOVED))
        self.assertEqual(len(DEFAULT) + len(STATE_KEYS) + 2, 14)  # the 14 keys of config.DEFAULTS["paths"]: ``state`` and ``receipts`` beside these
        print("seed %d, %d members" % (SEED, len(ms)))

    def group(self, pred):
        ms = [m for m in members() if pred(m)]
        random.Random(SEED).shuffle(ms)
        for m in ms:
            self.check(m)
        return len(ms)

    def test_hooks_git_hooks_false(self):  # G1, K1 (mode 000)
        self.assertEqual(self.group(lambda m: m[0] == "hooks-off"), 10 + len(LOCKED))

    def test_hooks_git_hooks_true(self):  # G2
        self.assertEqual(self.group(lambda m: m[0] == "hooks-on"), 10 + len(LOCKED))

    def test_hooks_elsewhere(self):  # H: a linked worktree's common git directory, core.hooksPath inside and outside the root
        self.assertEqual(self.group(lambda m: m[0] in ("wt-hooks", "hp-in", "hp-out", "hp-on", "hp-dd")), 15 + len(LOCKED))

    def test_hooks_path_in_common_dir(self):  # U2: core.hooksPath is ``<common>/myhooks`` of a linked worktree
        self.assertEqual(self.group(lambda m: m[0] == "hp-cd"), 9 + len(LOCKED))

    def test_hook_entries(self):  # K2: one hook an entry in a state, the other a valid shim; the controls: both valid, neither a shim
        self.assertEqual(self.group(lambda m: m[0] in HOOK_NAMES or m[0] in ("hook-ok", "hook-both")),
                         2 * len(HOOK_ENTRY_STATES) + 2)

    def test_workflow_parents(self):  # W1, W2: ``.github`` and ``.github/workflows`` in each state, ci false and ci true
        self.assertEqual(self.group(lambda m: m[0] in PARENT_OBJECTS), 4 * (10 + len(LOCKED)))

    def test_file_keys(self):  # G3, G4: architecture, index, context, at the default and the moved layout
        self.assertEqual(self.group(lambda m: m[0] in ("architecture", "index", "context")), 76 + 6 * len(LOCKED))  # A4: mode 000

    def test_directory_keys(self):  # G3, G4: reviews, specs, plans
        self.assertEqual(self.group(lambda m: m[0] in ("reviews", "specs", "plans")), 70 + 6 * len(LOCKED))

    def test_controls(self):  # the state directories and receipts: init's earlier verdicts stand
        self.assertEqual(self.group(lambda m: m[0].startswith("ctl-") or m[0].startswith("healthy")), 35 + 7 * len(LOCKED) + 3)

    def test_one_line_per_object(self):  # H: two keys naming one object, one line; two directories that are one
        self.assertEqual(self.group(lambda m: m[0].startswith("pair-")), 15)

    def test_label_named_objects(self):  # F-20261213-7aw3: an object a ``_plan_hooks`` line names by a label gets one line (y6iv)
        self.assertEqual(self.group(lambda m: m[0].startswith("label-")), LABEL_COUNT)

    def test_state_key_label_one_line(self):  # F-20261213-usck: a state key at a labelled object, one line per object, exit 1, nothing written
        self.assertEqual(self.group(lambda m: m[0].startswith("skey-")), SKEY_COUNT)

    def test_below_labelled_objects(self):  # F-20261213-uyxs: a different object below a labelled one keeps its own line (y6iv)
        self.assertEqual(self.group(lambda m: m[0].startswith("below-")), BELOW_COUNT)

    def test_names(self):  # A3, U1: a path that holds ": " or " (" is one name at every site that reads a conflict line's head
        self.assertEqual(self.group(lambda m: m[0].startswith("name-")), len(NAMES) * len(NAME_SITES))

    def test_collisions(self):  # D1: a configured name that spells another object's whole conflict line, at each reader of a line's head
        self.assertEqual(self.group(lambda m: m[0].startswith("collide-")), len(COLLIDE))

    # test_fifo_is_opened_nonblocking moved (not deleted) to tests/test_init_fifo_open.py (fix round 2, D3): a mutant of its open flag
    # blocks every FIFO member of this module, so its planted bug 4d4-b-112 needs a module of its own to be killed without a TIMEOUT.

    def test_unreadable_component(self):  # an lstat error that is neither ENOENT nor ENAMETOOLONG is the fault, in doctor's words
        want = ("docs/strict-delivery/architecture.md (paths.architecture): docs/strict-delivery/architecture.md cannot be "
                "read (Permission denied); doctor refuses this repository state (doctor.indexes)")
        real = os.lstat

        def lstat(path, *args, **kwargs):
            if type(path) is str and path.endswith("/docs/strict-delivery/architecture.md"):
                raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))
            return real(path, *args, **kwargs)
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root = os.path.join(d, "r")
            shutil.copytree(self.template("default"), root, symlinks=True)
            os.makedirs(os.path.join(root, "docs", "strict-delivery"))  # the walk ends at the first absent component
            before = snapshot(d)
            with mock.patch.object(init.os, "lstat", side_effect=lstat):
                results = [self.init(sub, root, self.ans_off) for sub in ("plan", "apply")]
            for code, out in results:
                self.assertEqual((code, self.conflicts(out)), (1, [want]), out)
            self.assertEqual(snapshot(d), before)

    def test_workflow(self):  # E2: the CI workflow with ci false, doctor.extras reads it
        self.assertEqual(self.group(lambda m: m[0] == "ci-off"), 14 + len(LOCKED))  # E2, and D (the four generated texts)

    def test_config(self):  # F-20261212-4gip: ``.strict-delivery/config.yml`` and its parent, doctor.input
        self.assertEqual(self.group(lambda m: m[0] == "config"), len(CONFIG_STATES))

    def test_hook_status_refuses(self):  # K2: a ``githooks.status`` that raises a GateError is init's input refusal (as in ``_plan_hooks``)
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            d = os.path.realpath(d)
            root, answers = self.build(d, ("hook-pc", "default", "file"))
            before = snapshot(d)
            with mock.patch.object(init.githooks, "status", side_effect=GateError("framework refused")):
                results = [self.init(sub, root, answers) for sub in ("plan", "apply")]
            for code, out in results:
                self.assertEqual((code, out), (1, "FAIL init.input: framework refused\n"), out)
            self.assertEqual(snapshot(d), before)

    def test_workflow_check_raises(self):  # D: doctor's ``_guarded``: a GateError is its own reason, any other exception "cannot be checked"
        for exc, reason in ((GateError("no pin to check"), "no pin to check"),
                            (ValueError("boom"), "cannot be checked: ValueError: boom")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory(dir=self.tmp) as d:
                root = os.path.join(d, "r")
                shutil.copytree(self.template("default"), root, symlinks=True)
                self.generated(root, "gen-current")
                before = snapshot(d)
                with mock.patch.object(init.doctor, "_ci_line", side_effect=exc):
                    results = [self.init(sub, root, self.ans_off) for sub in ("plan", "apply")]
                for code, out in results:
                    self.assertEqual((code, self.conflicts(out)), (1, [obj_line(CI, ["CI workflow"], reason, ["doctor.ci"])]), out)
                self.assertEqual(snapshot(d), before)

    def test_generated_workflow_with_ci_true(self):  # D, W2's neighbour: with ci true a generated workflow at another pin is doctor's line (existing)
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root = os.path.join(d, "r")
            shutil.copytree(self.template("default"), root, symlinks=True)
            self.generated(root, "gen-oldpin")
            before = snapshot(d)
            results = [self.init(sub, root, self.ans_ci) for sub in ("plan", "apply")]
            for code, out in results:
                self.assertEqual((code, self.conflicts(out)),
                                 (1, [obj_line(CI, ["CI workflow"], GEN_REASON["gen-oldpin"], ["doctor.ci"])]), out)
            self.assertEqual(snapshot(d), before)

    def test_context_cannot_be_checked(self):  # E3: an exception that is no GateError is doctor's "cannot be checked" FAIL (``_guarded``)
        want = (".strict-delivery/context.yml (paths.context): cannot be checked: ValueError: boom; doctor refuses this "
                "repository state (doctor.context)")
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root = os.path.join(d, "r")
            shutil.copytree(self.template("default"), root, symlinks=True)
            self.write(os.path.join(root, ".strict-delivery", "context.yml"), CONTEXT_TEXT)
            before = snapshot(d)
            with mock.patch.object(init.context, "load_text", side_effect=ValueError("boom")):
                results = [self.init(sub, root, self.ans_off) for sub in ("plan", "apply")]
            for code, out in results:
                self.assertEqual((code, self.conflicts(out)), (1, [want]), out)
            self.assertEqual(snapshot(d), before)

    def test_path_edges(self):  # PC1: 4300 and 4301 digits (a path; a context integer), U+A7C0 (a path, a state directory): one verdict
        self.assertEqual(self.group(lambda m: m[0].startswith("pc1-") or (m[0] in ("context", "hook-pc") and m[2] in ("int4300", "int4301"))), 11)

    def test_invariant_and_nothing_written(self):  # I1, W1: the whole product
        ms = members()
        random.Random(SEED).shuffle(ms)
        refused = accepted = 0
        for m in ms:
            rec = self.run_member(m)
            with self.subTest(member=m):
                if rec["plan"][0] == 0:  # plan accepts: apply's doctor holds no FAIL
                    self.assertEqual(rec["apply"][0], 0, rec["apply"][1])
                    accepted += 1
                else:  # plan refuses: apply says the same, and nothing was written by either
                    self.assertEqual(rec["apply"], rec["plan"])
                    self.assertTrue(rec["plan_same"] and rec["apply_same"])
                    refused += 1
        print("seed %d, %d members: %d accepted, %d refused" % (SEED, len(ms), accepted, refused))
        self.assertEqual(accepted + refused, MEMBER_COUNT)
