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
    "4d4-a1-10": ("gates/tools/doctor.py", '        if slot not in self._memo:', '        if slot in self._memo:'),
    "4d4-a1-11": ("gates/tools/doctor.py", '        ok, value = self._memo[slot]\n        if ok:', '        ok, value = self._memo[slot]\n        if not ok:'),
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
    "4d4-a2-12": ("gates/lib/store.py", 'yamlsub.load(path, rel) if read is None else yamlsub.load_read(', 'yamlsub.load(path, rel) if read is not None else yamlsub.load_read('),
    "4d4-a2-13": ("gates/gate_schema.py", '    config_bytes = None if read is None else _config_read(read)', '    config_bytes = None if read is not None else _config_read(read)'),
    "4d4-a2-17": ("gates/gate_schema.py", '        if data is None:\n            return yamlsub.load(path', '        if data is not None:\n            return yamlsub.load(path'),
    "4d4-a2-18": ("gates/gate_schema.py", 'cfg = config.load(root) if read is None else config.load_read(', 'cfg = config.load(root) if read is not None else config.load_read('),
    "4d4-a2-19": ("gates/gate_schema.py", '    if read is None:\n        data = yamlsub._read_regular_file(', '    if read is not None:\n        data = yamlsub._read_regular_file('),
    "4d4-a2-20": ("gates/gate_schema.py", 'data = yamlsub.load(full, rel) if read is None else yamlsub.load_read(', 'data = yamlsub.load(full, rel) if read is not None else yamlsub.load_read('),
    "4d4-a2-21": ("gates/tools/index.py", '    records = store.load() if read is None else store.load(read)', '    records = store.load() if read is not None else store.load(read)'),
    # Task 4d.4 part A3: hook files and the architecture file through the run's reader
    '4d4-a3-2': ('gates/tools/doctor.py', '        if type(base) is not str:', '        if not isinstance(base, str):'),
    '4d4-a3-5': ('gates/tools/doctor.py', '"not a hooks directory of the repository"', '"not a hooks directory of the repositoryX"'),
    '4d4-a3-6': ('gates/tools/githooks.py', '        if read is None:\n            with os.fdopen(', '        if read is not None:\n            with os.fdopen('),
    '4d4-a3-9': ('gates/tools/githooks.py', '    if data is None:\n        return "missing"', '    if data is not None:\n        return "missing"'),
    '4d4-a3-19': ('gates/lib/decisions.py', '    if read is not None:\n        return yamlsub.read_via(', '    if read is None:\n        return yamlsub.read_via('),
    # Task 4d.4 part C1: the plan folders' handoffs through the run's reader
    # Task 4d.4 LOW commit (reviews 2 and 3): exact types (F-20261212-mycy), the parent text (-pmdf), the reader's bases (-z4da), the hook handler (-68fb)
    '4d4-low-6': ('gates/lib/config.py', 'root must be of type str', 'root must be of typ str'),
    '4d4-low-7': ('gates/tools/doctor.py', '"symlink" if last else "parent-symlink")', '"symlink" if not last else "parent-symlink")'),
    '4d4-low-8': ('gates/tools/doctor.py', '        if base != self.root and base != os.path.abspath(self.root) and base != self._common():', '        if base == self.root and base != os.path.abspath(self.root) and base != self._common():'),
    '4d4-low-11': ('gates/tools/doctor.py', 'not the root or the git common directory of the root', 'not the root or the git common directory of the rooT'),
    '4d4-low-12': ('gates/tools/doctor.py', '        if self._common_dir_memo is None:', '        if self._common_dir_memo is not None:'),
    '4d4-low-13': ('gates/tools/doctor.py', '            raise OSError(errno.EIO, str(e)) from None', '            return None'),
    # round 6 (F-20261212-639t): yamlsub._need_callable, the refusal of a non-callable reader of read_via and load_read
}
KILL = {
    "4d4-a1-9": ("tests.test_doctor_bytes",),
    "4d4-a1-10": ("tests.test_doctor_bytes",),
    "4d4-a1-11": ("tests.test_doctor_bytes",),
    "4d4-a1-13": ("tests.test_doctor_bytes",),
    "4d4-a1-15": ("tests.test_doctor_bytes",),
    "4d4-a1-19": ("tests.test_doctor_bytes",),
    "4d4-a2-12": ("tests.test_doctor_bytes",),
    "4d4-a2-13": ("tests.test_doctor_bytes",),
    "4d4-a2-17": ("tests.test_doctor_bytes",),
    "4d4-a2-18": ("tests.test_doctor_bytes",),
    "4d4-a2-19": ("tests.test_doctor_bytes",),
    "4d4-a2-20": ("tests.test_doctor_bytes",),
    "4d4-a2-21": ("tests.test_doctor_bytes", "tests.test_index"),
    '4d4-a3-2': ('tests.test_doctor_bytes',),
    '4d4-a3-5': ('tests.test_doctor_bytes',),
    '4d4-a3-6': ('tests.test_doctor_bytes',),
    '4d4-a3-9': ('tests.test_doctor_bytes',),
    '4d4-a3-19': ('tests.test_doctor_bytes',),
    '4d4-low-6': ('tests.test_doctor_bytes',),
    '4d4-low-7': ('tests.test_doctor_bytes',),
    '4d4-low-8': ('tests.test_doctor_bytes',),
    '4d4-low-11': ('tests.test_doctor_bytes',),
    '4d4-low-12': ('tests.test_doctor_bytes',),
    '4d4-low-13': ('tests.test_doctor_path_matrix',),
}
GUARD = (
    "4d4-a1-9",
    "4d4-a1-13",
    "4d4-a1-19",
    '4d4-a3-2',
    '4d4-a3-5',
    '4d4-low-8',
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
