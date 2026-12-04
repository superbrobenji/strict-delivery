# Mutant table of the residual task "load rel guard follow-up" (F-20261126-57gh, F-20261126-8g9c, F-20261126-beii) in the
# CI3 format (tests/ci_mutants.py; stream-common :73). gates/lib/context.py `load` reads files and parses config: risky
# code, so one mutant per operand (stream-common :70, narrowed 2026-11-28). The ids are residual/relguard-mutants.py's
# RG-L-01..27 and RG-H1 (the review's hand mutant: the join above the guard) and RG-L-S1 (review 2's spot mutant S1,
# F-20261129-2hi6: `issubclass(type(rel), str)` to `isinstance(rel, str)`) and RG-L-S2, RG-L-S3 (review 3's spot mutant M6
# and its cfg.paths twin, F-20261129-zkxa: `type(cfg).__name__` and `type(paths).__name__` to the `.__class__.__name__`
# spelling, which reads the name an object's `__class__` claims; they are not RG-L-06 or RG-L-13, which take the name from
# another object), each old text anchored once at the head of block/residual-relguard after the update from main 7c37b9f (gates/lib/context.py is the same file as at dc6dd31: main
# did not change it). Every id is killed by tests.test_context_load_text (LoadRelSubclass: test_every_str_subclass_is_refused,
# test_every_str_subclass_is_refused_before_any_read, test_non_str_rel_is_refused_before_any_read,
# test_generated_rel_types_refused_before_any_read, test_load_takes_exact_types; the rest of the module for the mutants that
# break every load). No mutant weakens a guard of tests/helpers.py (none touches it).
# Dropped, same message as the id that stays (owner 2026-11-28: one mutant per distinct message in a risky function; the
# four messages are "cfg must be dict, got %s", "cfg.paths must be dict, got %s", "rel: a str subclass is refused, got %s"
# and "rel must be str, got %s"; the id kept for each is the one that changes the message text):
# dropped RG-L-04: same message as RG-L-05 (the whole text of "cfg must be dict, got %s" replaced by "cfg")
# dropped RG-L-06: same message as RG-L-05 (the type name in "cfg must be dict, got %s" taken from root)
# dropped RG-L-11: same message as RG-L-12 (the whole text of "cfg.paths must be dict, got %s" replaced by "paths")
# dropped RG-L-13: same message as RG-L-12 (the type name in "cfg.paths must be dict, got %s" taken from cfg)
# dropped RG-L-22: same message as RG-L-23 (the whole text of "rel: a str subclass is refused, got %s" replaced by "rel")
# dropped RG-L-24: same message as RG-L-23 (the type name in "rel: a str subclass is refused, got %s" taken from paths)
# dropped RG-L-25: same message as RG-L-26 (the whole text of "rel must be str, got %s" replaced by "rel")
# dropped RG-L-27: same message as RG-L-26 (the type name in "rel must be str, got %s" taken from paths)
# Equivalent mutants among the RG-L ids: none found (each of the 23 ids before CImut T4's trim, 15 kept, changes the
# exception type, text or order that a test of the module asserts). RG-L-S1, RG-L-S2 and RG-L-S3 named above are dropped
# by CImut T4 (V2-65 cut 5: their findings F-20261129-2hi6 and F-20261129-zkxa have transcripts under mutations/).
# Left out, tests/test_gate_evidence.py is a test module and lines inside test modules are never mutated (owner Q-RS9-1,
# 2026-11-28; stream-common :74; a test's strength is shown by red-on-parent or by reading, see
# mutations/F-20261128-kc84.md for the probe of self_adoption_base):
# dropped RG-B-01..24: the 24 operands of self_adoption_base (tests/test_gate_evidence.py lines 1502-1515 at dc6dd31): test module (Q-RS9-1)
# dropped RG-X-01..04: the 4 operands of the X6 line of tests/test_gate_evidence.py (1592 at dc6dd31): test module (Q-RS9-1)
# Of the RG-B ids four are also equivalent mutants (changes no observable behaviour of the probe; the exit code is all the
# helper reads):
# RG-B-14 (`--short` for `--verify`): `--short` is `--verify` with a shortened name (man git-rev-parse, git 2.50.1:
#   "--short[=<length>] Same as --verify but shortens the object name to a unique prefix with at least length characters."),
#   so `rev-parse --short -q <ref>` exits 0 with the short hash for a known ref and 1 for an unknown one, the same exit
#   code as `rev-parse --verify -q <ref>`; the helper reads only `returncode == 0`. (The earlier note "without --verify an
#   unknown ref still exits 128" was imprecise: --short keeps --verify's behaviour; review 1 note N-3.)
# RG-B-15 (`--quiet` for `-q`): the long name of the same flag.
# RG-B-16 (stdout=PIPE for DEVNULL) and RG-B-17 (stderr=PIPE for DEVNULL): the probe's output is never read and is a few
#   bytes, so no pipe fills; the exit code is unchanged.
# The dropped `--verify` of the probe (review 1 F-1, F-20261128-kc84) is a mutant of a test-module line too: never run; its
# strength is shown by reading and by the two forms (v) and (vi) of test_self_adoption_base_forms.
M = {
    "RG-L-01": ("gates/lib/context.py", "    if type(cfg) is not dict:\n", "    if False:\n"),
    "RG-L-02": ("gates/lib/context.py", "if type(cfg) is not dict:", "if type(cfg) is dict:"),
    "RG-L-03": ("gates/lib/context.py", "if type(cfg) is not dict:", "if type(root) is not dict:"),
    "RG-L-05": ("gates/lib/context.py", "\"cfg must be dict, got %s\"", "\"cfg is wrong, got %s\""),
    "RG-L-07": ("gates/lib/context.py", "paths = cfg[\"paths\"]", "paths = cfg[\"path\"]"),
    "RG-L-08": ("gates/lib/context.py", "    if type(paths) is not dict:\n", "    if False:\n"),
    "RG-L-09": ("gates/lib/context.py", "type(paths) is not dict", "type(paths) is dict"),
    "RG-L-10": ("gates/lib/context.py", "if type(paths) is not dict:", "if type(cfg) is not dict:"),
    "RG-L-12": ("gates/lib/context.py", "\"cfg.paths must be dict, got %s\"", "\"cfg.paths is wrong, got %s\""),
    "RG-L-14": ("gates/lib/context.py", "rel = paths[\"context\"]", "rel = paths[\"contexts\"]"),
    "RG-L-15": ("gates/lib/context.py", "    if type(rel) is not str:\n        # exactly", "    if False:\n        # exactly"),
    "RG-L-18": ("gates/lib/context.py", "        if issubclass(type(rel), str):\n", "        if False:\n"),
    "RG-L-23": ("gates/lib/context.py", "\"rel: a str subclass is refused, got %s\"", "\"rel: a str subclass is wrong, got %s\""),
    "RG-L-26": ("gates/lib/context.py", "(\"rel must be str, got %s\" % type(rel).__name__)\n    path", "(\"rel is not str, got %s\" % type(rel).__name__)\n    path"),
    "RG-H1": ("gates/lib/context.py", "    rel = paths[\"context\"]\n    if type(rel) is not str:\n", "    rel = paths[\"context\"]\n    path = os.path.join(root, rel)\n    if type(rel) is not str:\n"),
}
KILL = {
    "RG-L-01": ("tests.test_context_load_text",),
    "RG-L-02": ("tests.test_context_load_text",),
    "RG-L-03": ("tests.test_context_load_text",),
    "RG-L-05": ("tests.test_context_load_text",),
    "RG-L-07": ("tests.test_context_load_text",),
    "RG-L-08": ("tests.test_context_load_text",),
    "RG-L-09": ("tests.test_context_load_text",),
    "RG-L-10": ("tests.test_context_load_text",),
    "RG-L-12": ("tests.test_context_load_text",),
    "RG-L-14": ("tests.test_context_load_text",),
    "RG-L-15": ("tests.test_context_load_text",),
    "RG-L-18": ("tests.test_context_load_text",),
    "RG-L-23": ("tests.test_context_load_text",),
    "RG-L-26": ("tests.test_context_load_text",),
    "RG-H1": ("tests.test_context_load_text",),
}
GUARD = (
    "RG-H1",
    "RG-L-01",
    "RG-L-02",
    "RG-L-03",
    "RG-L-05",
    "RG-L-07",
    "RG-L-08",
    "RG-L-09",
    "RG-L-10",
    "RG-L-12",
    "RG-L-14",
    "RG-L-15",
    "RG-L-18",
    "RG-L-23",
    "RG-L-26",
)
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 23 ids before, 15 kept, 8 dropped, 15 on a guard condition (GUARD)
# dropped RG-L-16: V2-65 cut 4 (operand enumerated by tests.test_context_load_text.LoadRelSubclass.test_generated_rel_types_refused_before_any_read; kept RG-L-15) at gates/lib/context.py:230
# dropped RG-L-17: V2-65 cut 4 (operand enumerated by tests.test_context_load_text.LoadRelSubclass.test_generated_rel_types_refused_before_any_read; kept RG-L-15) at gates/lib/context.py:230
# dropped RG-L-19: V2-65 cut 4 (operand enumerated by tests.test_context_load_text.LoadRelSubclass.test_generated_rel_types_refused_before_any_read; kept RG-L-18) at gates/lib/context.py:233
# dropped RG-L-20: V2-65 cut 4 (operand enumerated by tests.test_context_load_text.LoadRelSubclass.test_generated_rel_types_refused_before_any_read; kept RG-L-18) at gates/lib/context.py:233
# dropped RG-L-21: V2-65 cut 4 (operand enumerated by tests.test_context_load_text.LoadRelSubclass.test_generated_rel_types_refused_before_any_read; kept RG-L-18) at gates/lib/context.py:233
# dropped RG-L-S1: V2-65 cut 5 (F-20261129-2hi6)
# dropped RG-L-S2: V2-65 cut 5 (F-20261129-zkxa)
# dropped RG-L-S3: V2-65 cut 5 (F-20261129-zkxa)
