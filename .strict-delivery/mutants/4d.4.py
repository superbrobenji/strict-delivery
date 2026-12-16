# Mutant table of Task 4d.4 part A1 (doctor's per-run read-once reader, config.load_read, the plugin manifest read once and
# non-blocking; stream-common :70, :73, :76, :84, :92, :100). Per-operand ids on every guard condition this part adds (a refusal,
# a type check, a path check), with boundary variants only (an exact-type check also gets the `isinstance` boundary: a subclass
# must be refused); one hand-picked id for every other condition; one id per distinct new message (the changed end of the text,
# so a test that matches the message by its start does not hide it). Calls, constants and arguments that are not conditions
# get no id (:100). Run by CI (tests.ci_mutants), never by hand.
# Part A2 (ids 4d4-a2-*; the optional `read=` reader of gate_schema.check, index.render and Store.load, and the yamlsub helpers
# need_read, read_via and load_read): the same rules. The `read is None` selectors (by path or through the reader) are conditions
# that are not guards: one id each. doctor.py's A2 lines (the reader handed on, `_lib_read`) add no condition.
# Part A3 (ids 4d4-a3-*; the hook files and the architecture file read once through the run's reader: `_Reader.at`, `_hook_read`,
# githooks `_state` and status_result's `read=`, decisions `_regular_file_text`'s `read=`, index `_architecture`'s refusal): the
# same rules. Guard ids: the exact type of `base`, the hooks directory of neither base, the descriptor is a regular file, the exact
# type of the bytes, `read` is None or callable (five operand ids), the reader's refusal; the `read is None` selectors and the
# absent-file condition are conditions that are not guards: one id each. Old ids 4d4-a1-10 and -11 are re-pointed (the memo key
# is now `slot`); 4d.3 d3-dr-255-1 and 4d-mutants d3-dr-514-2 are re-pointed (`_has_header` and `_hooks_installed` take the reader).
# Part C1 (id 4d4-c1-1; the plan folders' handoffs of `index.render` read through the run's reader: `_tree_handoffs`' refusal of
# the reader, F-20261128-76jn; same rules): one guard id, the `YamlError` handler. The `read` passed on (`_specs_and_plans`,
# `_tree_handoffs`, `_regular_file_text`) is an argument, no condition (:100); the `read is None` selector and the exact-type
# checks are 4d4-a2-*/-a3-* (`need_read`, `_regular_file_text`); the handler's message equals the architecture read's (4d4-a3-20
# stands). The ck53 tests (doctor.context rows) add no production code and so no id. No old id changed text (git grep -F on
# index.py and doctor.py in .strict-delivery/mutants/: only 4d4-a2-21 and 4d4-a3-20, both still matching once).
M = {
    # doctor._Reader.bytes: the exact type of rel, the normalised path, the memo
    "4d4-a1-9": ("gates/tools/doctor.py", '"%s: not a normalised relative path"', '"%s: not a normalised relative pathX"'),
    # dropped 4d4-a1-10: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a1-11: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # doctor._Reader.manifest
    "4d4-a1-13": ("gates/tools/doctor.py", '        if type(framework_dir) is not str:', '        if not isinstance(framework_dir, str):'),
    "4d4-a1-15": ("gates/tools/doctor.py", '        ok, value = self._memo[key]\n        if ok:', '        ok, value = self._memo[key]\n        if not ok:'),
    # doctor._config_reason: the texts of the config read at the check
    "4d4-a1-19": ("gates/tools/doctor.py", '"cannot read file (not a regular file)"', '"cannot read file (not a regular file)X"'),
    # config.load_read
    # plugin.manifest: the descriptor is a regular file; plugin._require_dict
    # yamlsub.need_read: read is None or callable (operands, boundary variants), its message
    # yamlsub.read_via: an absent file, the exact type of the bytes, the two messages
    # Store.load, gate_schema: by path or through the reader
    # dropped 4d4-a2-12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-13: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-17: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-18: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-20: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a2-21: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Task 4d.4 part A3: hook files and the architecture file through the run's reader
    '4d4-a3-2': ('gates/tools/doctor.py', '        if type(base) is not str:', '        if not isinstance(base, str):'),
    '4d4-a3-5': ('gates/tools/doctor.py', '"not a hooks directory of the repository"', '"not a hooks directory of the repositoryX"'),
    # dropped 4d4-a3-6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a3-9: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-a3-19: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # Task 4d.4 part C1: the plan folders' handoffs through the run's reader
    # Task 4d.4 LOW commit (reviews 2 and 3): exact types (F-20261212-mycy), the parent text (-pmdf), the reader's bases (-z4da), the hook handler (-68fb)
    # dropped 4d4-low-6: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-low-7: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    # dropped 4d4-low-8: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    '4d4-low-11': ('gates/tools/doctor.py', 'not the root or the git common directory of the root', 'not the root or the git common directory of the rooT'),
    # dropped 4d4-low-12: proven 55de1359, stream-common :118 (Q-CB-N1 (a))
    '4d4-low-13': ('gates/tools/doctor.py', '            raise OSError(errno.EIO, str(e)) from None', '            return None'),
    # round 6 (F-20261212-639t): yamlsub._need_callable, the refusal of a non-callable reader of read_via and load_read
}
KILL = {
    "4d4-a1-9": ("tests.test_doctor_bytes",),
    "4d4-a1-13": ("tests.test_doctor_bytes",),
    "4d4-a1-15": ("tests.test_doctor_bytes",),
    "4d4-a1-19": ("tests.test_doctor_bytes",),
    '4d4-a3-2': ('tests.test_doctor_bytes',),
    '4d4-a3-5': ('tests.test_doctor_bytes',),
    '4d4-low-11': ('tests.test_doctor_bytes',),
    '4d4-low-13': ('tests.test_doctor_path_matrix',),
}
GUARD = (
    "4d4-a1-9",
    "4d4-a1-13",
    "4d4-a1-19",
    '4d4-a3-2',
    '4d4-a3-5',
    '4d4-low-13',
)
# dropped 4d4-a1-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-12: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-17: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-18: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-20: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-21: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-22: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-23: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-24: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-25: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-26: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-27: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-28: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-29: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-30: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-31: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-32: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-6: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a1-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-11: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-6: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a2-9: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-11: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-12: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-13: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-16: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-17: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-18: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-20: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-7: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-a3-8: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-c1-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-1: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-10: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-14: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-15: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-2: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-3: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-4: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-5: proven e8a238e6, owner 3b / V2-64
# dropped 4d4-low-9: proven e8a238e6, owner 3b / V2-64
