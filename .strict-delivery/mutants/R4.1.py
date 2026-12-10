# Mutant table of Task R4.1 (Rq-6-5: the small re-review reads Rules N and T and the escape-cost value) in the CI3 format
# (tests/ci_mutants.py; stream-common :73). The new reasons ("rule N fired", "rule T not converging", "expected next-round
# cost not below one round") decide whether a small re-review is allowed, so the conditions this task adds are guard
# conditions (owner's fewer-planted-bugs cuts, stream-common :84-90 and :92): per-operand ids on each condition, comparisons by
# their boundary variants only (`is not` for `is`, `>=` for `>`, `<` for `<=`), one id per distinct reason message; every
# other changed line has one hand-picked id. Ids by changed line:
#   gates/lib/dispatch.py `_exact` (the exact-type refusal, owner Q-RS4-1 (A), D-EXACT): R41-EX-1 (the comparison), R41-EX-2
#   (`isinstance`: a subclass and a bool for an int are accepted), R41-EX-3 (the TypeError message), R41-EX-C1..C8 (each of the
#   eight calls removed: line, findings_ids, root, cfg, round, narrowed, plan, task);
#   `_narrowed_ids`: R41-NI-1 (`>=` for the 600-digit cap), R41-NI-2 (`and` for `or`), R41-NI-3 (the match test), R41-NI-4 and
#   R41-NI-5 (the regex `[1-9][0-9]*` loses its first-digit rule or its tail), R41-NI-6 (the ValueError message), R41-NI-7 (the
#   ids stay texts), R41-NI-8 (the item type call removed), R41-NI-9 (small_errors takes no narrowing at all);
#   `_finding_errors` (conditions 6-8): R41-FE-1..4 (the chained round test `1 <= round <= 4`: `1 <`, `0 <=`, `< 4`, `<= 5`),
#   R41-FE-5 (Rule N), R41-FE-6 and R41-FE-7 (Rule T: `is not False`, `is None`), R41-FE-8 and R41-FE-9 (the escape-cost
#   value: `is not False`, `is None`), R41-FE-10 (a GateError of the signals adds no reason), R41-FE-11 to R41-FE-14 (the four
#   distinct messages: `signals: `, `rule N fired`, `rule T not converging`, `expected next-round cost not below one round`),
#   R41-FE-15 to R41-FE-18 (the arguments of small_signals, hand-picked: plan and task swapped, the round less one, no
#   narrowings, no records);
#   gates/gate_dispatch.py: R41-GD-1 (the one reading of the signals is not made), R41-GD-2 (the tier line no longer reads the
#   reasons), R41-GD-3 (the small line prints no reasons); GD-1 and GD-3 decide admission and refusal of the small tier, so they
#   are guard ids (review 1 F2, fix round 1).
# Fix round 1 (review 1 F1, U1): `_line_keys` (small_errors refuses a line whose keys are not small_line's seven): R41-KY-1 and
#   R41-KY-2 (the two key-set tests, boundary variant `in` for `not in`), R41-KY-3 (the first key is not checked), R41-KY-4 and
#   R41-KY-5 (the two distinct messages), R41-KY-6 (the call removed), R41-KY-7 (the key printed without `safe_text`, hand-picked,
#   not a guard condition).
# Dropped as equivalent: `type(value)` for `value.__class__` in `_exact` (the same class for every value; no test can tell them
# apart). The order of the three reason appends is not an id: the generated cells assert the reasons as one joined list in the
# plan's order, so a swap fails them without a planted bug. Lines inside the test modules are not mutated (owner Q-RS9-1; stream-common :74): the strength of the new tests is shown by
# their red run on the parent commit (report).
M = {
    "R41-EX-1": ("gates/lib/dispatch.py", "    if type(value) is not kind:\n", "    if type(value) is kind:\n"),
    "R41-EX-2": ("gates/lib/dispatch.py", "    if type(value) is not kind:\n", "    if not isinstance(value, kind):\n"),
    "R41-EX-3": ("gates/lib/dispatch.py", "\"small_errors: %s must be exactly %s, not %s\"", "\"small_errors: %s must be %s, not %s\""),
    "R41-EX-C1": ("gates/lib/dispatch.py", "    _exact(\"line\", line, dict)\n", "    pass\n"),
    "R41-EX-C2": ("gates/lib/dispatch.py", "    _exact(\"findings_ids\", findings_ids, list)\n", "    pass\n"),
    "R41-EX-C3": ("gates/lib/dispatch.py", "    _exact(\"root\", root, str)\n", "    pass\n"),
    "R41-EX-C4": ("gates/lib/dispatch.py", "    _exact(\"cfg\", cfg, dict)\n", "    pass\n"),
    "R41-EX-C5": ("gates/lib/dispatch.py", "    _exact('line[\"round\"]', line[\"round\"], int)\n", "    pass\n"),
    "R41-EX-C6": ("gates/lib/dispatch.py", "    _exact('line[\"narrowed\"]', line[\"narrowed\"], list)\n", "    pass\n"),
    "R41-EX-C7": ("gates/lib/dispatch.py", "    _exact('line[\"plan\"]', line[\"plan\"], str)\n", "    pass\n"),
    "R41-EX-C8": ("gates/lib/dispatch.py", "    _exact('line[\"task\"]', line[\"task\"], str)\n", "    pass\n"),
    "R41-NI-1": ("gates/lib/dispatch.py", "if len(text) > MAX_DIGITS or", "if len(text) >= MAX_DIGITS or"),
    "R41-NI-2": ("gates/lib/dispatch.py", "MAX_DIGITS or _ID_TEXT.fullmatch(text) is None:", "MAX_DIGITS and _ID_TEXT.fullmatch(text) is None:"),
    "R41-NI-3": ("gates/lib/dispatch.py", "_ID_TEXT.fullmatch(text) is None:", "_ID_TEXT.fullmatch(text) is not None:"),
    "R41-NI-4": ("gates/lib/dispatch.py", "_ID_TEXT = re.compile(r\"[1-9][0-9]*\")", "_ID_TEXT = re.compile(r\"[0-9][0-9]*\")"),
    "R41-NI-5": ("gates/lib/dispatch.py", "_ID_TEXT = re.compile(r\"[1-9][0-9]*\")", "_ID_TEXT = re.compile(r\"[1-9][0-9]\")"),
    "R41-NI-6": ("gates/lib/dispatch.py", "is not a decimal id of 1 to %d digits'", "is not a decimal id of %d digits'"),
    "R41-NI-7": ("gates/lib/dispatch.py", "        out.append(int(text))\n", "        out.append(text)\n"),
    "R41-NI-8": ("gates/lib/dispatch.py", "        _exact('line[\"narrowed\"][%d]' % i, text, str)\n", "        pass\n"),
    "R41-NI-9": ("gates/lib/dispatch.py", "    narrowed = _narrowed_ids(line[\"narrowed\"])\n", "    narrowed = []\n"),
    "R41-FE-1": ("gates/lib/dispatch.py", "if 1 <= line[\"round\"] <= 4:\n        try:", "if 1 < line[\"round\"] <= 4:\n        try:"),
    "R41-FE-2": ("gates/lib/dispatch.py", "if 1 <= line[\"round\"] <= 4:\n        try:", "if 0 <= line[\"round\"] <= 4:\n        try:"),
    "R41-FE-3": ("gates/lib/dispatch.py", "if 1 <= line[\"round\"] <= 4:\n        try:", "if 1 <= line[\"round\"] < 4:\n        try:"),
    "R41-FE-4": ("gates/lib/dispatch.py", "if 1 <= line[\"round\"] <= 4:\n        try:", "if 1 <= line[\"round\"] <= 5:\n        try:"),
    "R41-FE-5": ("gates/lib/dispatch.py", "if signals[\"rule_n\"]:", "if not signals[\"rule_n\"]:"),
    "R41-FE-6": ("gates/lib/dispatch.py", "if signals[\"converging\"] is False:", "if signals[\"converging\"] is not False:"),
    "R41-FE-7": ("gates/lib/dispatch.py", "if signals[\"converging\"] is False:", "if signals[\"converging\"] is None:"),
    "R41-FE-8": ("gates/lib/dispatch.py", "if signals[\"ev_below_one\"] is False:", "if signals[\"ev_below_one\"] is not False:"),
    "R41-FE-9": ("gates/lib/dispatch.py", "if signals[\"ev_below_one\"] is False:", "if signals[\"ev_below_one\"] is None:"),
    "R41-FE-10": ("gates/lib/dispatch.py", "            return out + [\"signals: %s\" % e]\n", "            return out\n"),
    "R41-FE-11": ("gates/lib/dispatch.py", "[\"signals: %s\" % e]", "[\"signal: %s\" % e]"),
    "R41-FE-12": ("gates/lib/dispatch.py", "out.append(\"rule N fired\")", "out.append(\"Rule N fired\")"),
    "R41-FE-13": ("gates/lib/dispatch.py", "out.append(\"rule T not converging\")", "out.append(\"rule T does not converge\")"),
    "R41-FE-14": ("gates/lib/dispatch.py", "out.append(\"expected next-round cost not below one round\")", "out.append(\"expected next-round cost is not below one round\")"),
    "R41-FE-15": ("gates/lib/dispatch.py", "(records, line[\"plan\"], line[\"task\"], line[\"round\"], narrowed, cfg)", "(records, line[\"task\"], line[\"plan\"], line[\"round\"], narrowed, cfg)"),
    "R41-FE-16": ("gates/lib/dispatch.py", "(records, line[\"plan\"], line[\"task\"], line[\"round\"], narrowed, cfg)", "(records, line[\"plan\"], line[\"task\"], line[\"round\"] - 1, narrowed, cfg)"),
    "R41-FE-17": ("gates/lib/dispatch.py", "(records, line[\"plan\"], line[\"task\"], line[\"round\"], narrowed, cfg)", "(records, line[\"plan\"], line[\"task\"], line[\"round\"], [], cfg)"),
    "R41-FE-18": ("gates/lib/dispatch.py", "(records, line[\"plan\"], line[\"task\"], line[\"round\"], narrowed, cfg)", "([], line[\"plan\"], line[\"task\"], line[\"round\"], narrowed, cfg)"),
    "R41-GD-1": ("gates/gate_dispatch.py", "    if line is not None:            # read once", "    if line is None:            # read once"),
    "R41-GD-2": ("gates/gate_dispatch.py", "                  and not small_reasons):", "                  and True):"),
    "R41-GD-3": ("gates/gate_dispatch.py", "_line(res, \"dispatch.small\", small_reasons)", "_line(res, \"dispatch.small\", [])"),
    "R41-KY-1": ("gates/lib/dispatch.py", "        if key not in line:\n", "        if key in line:\n"),
    "R41-KY-2": ("gates/lib/dispatch.py", "        if key not in _KEYS:\n", "        if key in _KEYS:\n"),
    "R41-KY-3": ("gates/lib/dispatch.py", "    for key in _KEYS:\n        if key not in line:\n", "    for key in _KEYS[1:]:\n        if key not in line:\n"),
    "R41-KY-4": ("gates/lib/dispatch.py", "\"small_errors: line lacks key %s\"", "\"small_errors: line lacks the key %s\""),
    "R41-KY-5": ("gates/lib/dispatch.py", "\"small_errors: line has unknown key %s\"", "\"small_errors: line has an unknown key %s\""),
    "R41-KY-6": ("gates/lib/dispatch.py", "    _line_keys(line)\n", "    pass\n"),
    "R41-KY-7": ("gates/lib/dispatch.py", "unknown key %s\" % safe_text(key))", "unknown key %s\" % key)"),
}
KILL = {
    "R41-EX-1": ("tests.test_dispatch_lib",), "R41-EX-2": ("tests.test_dispatch_lib",), "R41-EX-3": ("tests.test_dispatch_lib",),
    "R41-EX-C1": ("tests.test_dispatch_lib",), "R41-EX-C2": ("tests.test_dispatch_lib",),
    "R41-EX-C3": ("tests.test_dispatch_lib",), "R41-EX-C4": ("tests.test_dispatch_lib",),
    "R41-EX-C5": ("tests.test_dispatch_lib",), "R41-EX-C6": ("tests.test_dispatch_lib",),
    "R41-EX-C7": ("tests.test_dispatch_lib",), "R41-EX-C8": ("tests.test_dispatch_lib",),
    "R41-NI-1": ("tests.test_dispatch_lib",), "R41-NI-2": ("tests.test_dispatch_lib",), "R41-NI-3": ("tests.test_dispatch_lib",),
    "R41-NI-4": ("tests.test_dispatch_lib",), "R41-NI-5": ("tests.test_dispatch_lib",), "R41-NI-6": ("tests.test_dispatch_lib",),
    "R41-NI-7": ("tests.test_dispatch_lib",), "R41-NI-8": ("tests.test_dispatch_lib",), "R41-NI-9": ("tests.test_dispatch_lib",),
    "R41-FE-1": ("tests.test_gate_dispatch",), "R41-FE-2": ("tests.test_dispatch_lib",),
    "R41-FE-3": ("tests.test_gate_dispatch",), "R41-FE-4": ("tests.test_gate_dispatch",),
    "R41-FE-5": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-6": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-7": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-8": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-9": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-10": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-11": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-12": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-13": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-14": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-15": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-16": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-FE-17": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"), "R41-FE-18": ("tests.test_dispatch_lib", "tests.test_gate_dispatch"),
    "R41-GD-1": ("tests.test_gate_dispatch",), "R41-GD-2": ("tests.test_gate_dispatch",), "R41-GD-3": ("tests.test_gate_dispatch",),
    "R41-KY-1": ("tests.test_dispatch_lib",), "R41-KY-2": ("tests.test_dispatch_lib",), "R41-KY-3": ("tests.test_dispatch_lib",),
    "R41-KY-4": ("tests.test_dispatch_lib",), "R41-KY-5": ("tests.test_dispatch_lib",), "R41-KY-6": ("tests.test_dispatch_lib",),
    "R41-KY-7": ("tests.test_dispatch_lib",),
}
GUARD = (
    "R41-EX-1", "R41-EX-2", "R41-EX-3",
    "R41-EX-C1", "R41-EX-C2", "R41-EX-C3", "R41-EX-C4", "R41-EX-C5", "R41-EX-C6", "R41-EX-C7", "R41-EX-C8",
    "R41-NI-1", "R41-NI-2", "R41-NI-3", "R41-NI-4", "R41-NI-5", "R41-NI-6", "R41-NI-8", "R41-NI-9",
    "R41-FE-1", "R41-FE-2", "R41-FE-3", "R41-FE-4", "R41-FE-5", "R41-FE-6", "R41-FE-7", "R41-FE-8", "R41-FE-9",
    "R41-FE-10", "R41-FE-11", "R41-FE-12", "R41-FE-13", "R41-FE-14",
    "R41-GD-1", "R41-GD-2", "R41-GD-3",
    "R41-KY-1", "R41-KY-2", "R41-KY-3", "R41-KY-4", "R41-KY-5", "R41-KY-6",
)
