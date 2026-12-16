# Mutant table of finding F-20261216-i7zq (the context gate regenerates the generated files before use; hooks stream, task
# hk30-i7zq) in the CI3 format (tests/ci_mutants.py; stream-common :73). gates/hooks/pre_agent.py `context_gate` runs
# index.regenerate at the target root before the gate and turns a GateError of it into one `FAIL context.index: <reason>` line.
# One id for the new refusal condition (the `except GateError` clause: a guard) and one for its message (stream-common :84, :100);
# a boundary swap only (:84.2): the clause names another exception class, so a GateError of the regeneration escapes the gate.
# The other lines of the change carry no id of their own: the call and the list concatenation are non-condition statements
# (:100), and the finding has a red-on-parent transcript (:84.5; mutations/hk30-i7zq.md). The refreshed older tables
# (.strict-delivery/mutants/R3.2.py names pre_agent.py's `result.render(False)...` return line, R32-A8) still apply: their old
# text occurs once in the changed file.
# Fix round 1 (hk31-t2a; F-20261216-xtyi, r8by, vuzd, zwj9; planted bugs run locally only, line 121): one id per changed condition
# and per new message of the round. I7ZQ-3 the link refusal of the root (lstat to stat), I7ZQ-4 the directory test of the root,
# I7ZQ-5 the identity compare of the guard (the .git entry left out), I7ZQ-6 no guard given to index.regenerate (its own
# `if guard is not None` in gates/tools/index.py has no id: a table target there needs the mutants workflow's path list, a
# framework wiring file outside this round's files), I7ZQ-7 the
# `except Exception` clause, I7ZQ-8 the new message, I7ZQ-9 the review's RC-5 (the target root with the hook root's config),
# I7ZQ-10 the guard compared with a fresh identity (never refuses).
# Fix round 2 (F-20261216-kviw, 59tm): I7ZQ-20 the `.git` `except OSError` branch of `_root_identity` (59tm). The round's other
# ids (I7ZQ-11..19, the write step's conditions and messages in gates/tools/index.py) are run from a local table only: index.py is
# not a target path of .github/workflows/mutants.yml, and tests/test_ci_mutants.py derives that path list from the committed tables.
M = {
    "I7ZQ-3": ("gates/hooks/pre_agent.py",
               "st = os.lstat(root)",
               "st = os.stat(root)"),
    "I7ZQ-4": ("gates/hooks/pre_agent.py",
               "if not stat.S_ISDIR(st.st_mode):",
               "if stat.S_ISREG(st.st_mode):"),
    "I7ZQ-5": ("gates/hooks/pre_agent.py",
               "if _root_identity(root) != seen:",
               "if _root_identity(root)[:2] != seen[:2]:"),
    "I7ZQ-6": ("gates/hooks/pre_agent.py",
               "guard=lambda: _same_root(root, seen)",
               "guard=None"),
    "I7ZQ-7": ("gates/hooks/pre_agent.py",
               "    except Exception as e:   # never a bare except",
               "    except GateError as e:   # never a bare except"),
    "I7ZQ-8": ("gates/hooks/pre_agent.py",
               '_ROOT_GONE = "%s: the target root is gone or changed"',
               '_ROOT_GONE = "%s: the target root is gone or changedX"'),
    "I7ZQ-9": ("gates/hooks/pre_agent.py",
               "index.regenerate(root, cfg, guard=",
               "index.regenerate(root, receipts_cfg, guard="),
    "I7ZQ-10": ("gates/hooks/pre_agent.py",
                "guard=lambda: _same_root(root, seen)",
                "guard=lambda: _same_root(root, _root_identity(root))"),
    "I7ZQ-20": ("gates/hooks/pre_agent.py",
                "    except OSError:\n        return (st.st_dev, st.st_ino, None)",
                "    except FileExistsError:\n        return (st.st_dev, st.st_ino, None)"),
}
KILL = {
    "I7ZQ-3": ("tests.test_hook_context_gate",),
    "I7ZQ-4": ("tests.test_hook_context_gate",),
    "I7ZQ-5": ("tests.test_hook_context_gate",),
    "I7ZQ-6": ("tests.test_hook_context_gate",),
    "I7ZQ-7": ("tests.test_hook_context_gate",),
    "I7ZQ-8": ("tests.test_hook_context_gate",),
    "I7ZQ-9": ("tests.test_hook_context_gate",),
    "I7ZQ-10": ("tests.test_hook_context_gate",),
    "I7ZQ-20": ("tests.test_hook_context_gate",),
}
GUARD = ("I7ZQ-3", "I7ZQ-4", "I7ZQ-5", "I7ZQ-6", "I7ZQ-7", "I7ZQ-10", "I7ZQ-20")
# dropped I7ZQ-1: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
# dropped I7ZQ-2: proven 3c642407, KILLED on both interpreters (mutations/hk30-i7zq.md); owner Q-CB-D1 (a), line 118
