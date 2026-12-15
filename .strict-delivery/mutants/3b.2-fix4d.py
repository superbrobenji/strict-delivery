M = {
    # Task 3b.2 fix round 4 part d (review 4d: R4d-1 to R4d-5), gates/lib/bashpolicy.py. One entry per operand of every
    # changed production condition or call (stream-common line 70). The killing test class follows each entry as
    # "K tests.<module>.<Class> (<test>)"; KILL below names the module (CI3 format). The run_gates arity member of R4d-3
    # is not in this commit (NEEDS_DECISION), so it has no entry.
    # --- R4d-5: Policy frozen; F4d-5b: GitCall frozen
    # dropped MD4-1: :84.1 and line 100 (argument at gates/lib/bashpolicy.py:136, not a condition or guard)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_frozen)
    # dropped MD4-2: :84.1 and line 100 (argument at gates/lib/bashpolicy.py:529, not a condition or guard)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_git_call_frozen)
    # --- R4d-2: Policy.agent_key non-empty
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_agent_key_non_empty, test_policy_agent_key_reader_relation)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_agent_key_non_empty)
    # K tests.test_bashpolicy.ExactTypesRound4dTest, tests.test_bashpolicy.ExactTypesPolicyTest (every pol())
    "MD4-6": ("gates/lib/bashpolicy.py", '"Policy.agent_key must be a non-empty str"', '"Policy.agent_key must be a str"'),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_agent_key_non_empty)
    # --- R4d-3: Policy.state_access a Python function or method binding no arguments (ET25, ruling)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_state_access_arity)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_state_access_arity)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_policy_state_access_arity)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (a bound method of a Python function refused)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (a function has no __func__: AttributeError at every pol())
    "MD4-12": ("gates/lib/bashpolicy.py", "    if type(target) is not types.FunctionType:\n", "    if not callable(target):\n"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (the class _Call0, a callable object of no arguments, MethodType(len, 1) accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest, tests.test_bashpolicy.ExactTypesPolicyTest (every pol() refused). The isinstance
    # relaxation is equivalent (types.FunctionType cannot be subclassed), so it has no entry.
    "MD4-14": ("gates/lib/bashpolicy.py", "        inspect.signature(fn).bind()\n", "        inspect.signature(fn)\n"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (lambda x, keyword-only, Recorder().__call__ accepted)
    "MD4-15": ("gates/lib/bashpolicy.py", "        inspect.signature(fn).bind()\n", "        inspect.signature(target).bind()\n"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (_Call0().__call__: its __func__ needs self, refused)
    "MD4-16": ("gates/lib/bashpolicy.py", "        inspect.signature(fn).bind()\n    except (TypeError, ValueError):", "        inspect.signature(fn).bind()\n    except TypeError:"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (the __wrapped__ loop: a raw ValueError)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (lambda x: a raw binding TypeError, another message)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (lambda x accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest, tests.test_bashpolicy.ExactTypesPolicyTest (every pol())
    # K tests.test_bashpolicy.ExactTypesRound4dTest (dict, a callable object accepted)
    # --- R4d-1: GitCall.__post_init__ (row F4d-1c)
    "MD4-21": ("gates/lib/bashpolicy.py", 'for name in ("lines", "args", "expansion_words", "expansions"):', 'for name in ("args", "expansion_words", "expansions"):'),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_git_call_fields_exact_types, field lines)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (field args)
    "MD4-23": ("gates/lib/bashpolicy.py", 'for name in ("lines", "args", "expansion_words", "expansions"):', 'for name in ("lines", "args", "expansions"):'),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (field expansion_words)
    "MD4-24": ("gates/lib/bashpolicy.py", 'for name in ("lines", "args", "expansion_words", "expansions"):', 'for name in ("lines", "args", "expansion_words"):'),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (field expansions)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (_ListSub(), () accepted; None raises a raw TypeError)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (["x", 1], [_StrSub("x")], [b"x"], [None] accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (_ListSub() accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest ([_StrSub("x")] accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (message)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (field argv_C)
    "MD4-31": ("gates/lib/bashpolicy.py", 'for name in ("argv_C", "sub"):', 'for name in ("argv_C",):'),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (field sub)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (argv_C=None and sub=None refused: every git_call without -C)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_git_call_construction_sites: git -C d refused)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (_StrSub("d") accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (message)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (0, 1, None, "yes", [] accepted); isinstance is equivalent (bool has no subclass), no entry
    # K tests.test_bashpolicy.ExactTypesRound4dTest (message)
    # --- R4d-1: shell_alias_texts (F4d-1a) and expansion_c_option (F4d-1b)
    "MD4-38": ("gates/lib/bashpolicy.py", "    if type(call) is not GitCall:   # row F4d-1a (R4d-1)", "    if False:   # row F4d-1a (R4d-1)"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_shell_alias_texts_exact_types)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (the _GitCallSub case)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (_DictSub, mappingproxy, a str-subclass key accepted)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (message)
    "MD4-42": ("gates/lib/bashpolicy.py", "    if type(call) is not GitCall:   # row F4d-1b (R4d-1)", "    if False:   # row F4d-1b (R4d-1)"),
    # K tests.test_bashpolicy.ExactTypesRound4dTest (test_expansion_c_option_exact_types)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (the _GitCallSub case)
    # K tests.test_bashpolicy.ExactTypesRound4dTest (message)
    # --- R4d-3, the run_gates member (row F4d-3r, ch/hk8-3b2-fix4d3.md): _function_of_one_argument and its call. The
    # relaxation hasattr(func, ...) -> hasattr(run, ...) is equivalent (a bound method forwards attribute reads to its
    # __func__), so it has no entry.
    # Equivalent mutants (owner rule 2026-11-28; each fact checked on 3.9.6 and 3.13.18 by probe5.py of ch/hk8-3b2-fix4d3.md):
    # dropped hasattr(func, name) -> hasattr(run, name) in _function_of_one_argument: run is func, or a bound method that forwards the four attribute reads to func, or the first operand already refused it
    # dropped type(run) is types.MethodType -> isinstance(run, types.MethodType) in _function_of_one_argument: types.MethodType cannot be subclassed
    # dropped type(func) is not types.FunctionType -> not isinstance(func, types.FunctionType) in _function_of_one_argument: types.FunctionType cannot be subclassed
    # dropped type(target) is not types.FunctionType -> not isinstance(target, types.FunctionType) in _function_of_no_arguments (part d, noted at MD4-13): types.FunctionType cannot be subclassed
    # dropped type(fn) is types.MethodType -> isinstance(fn, types.MethodType) in _function_of_no_arguments (part d): types.MethodType cannot be subclassed
    # dropped type(self.env_refused) is not bool -> not isinstance(self.env_refused, bool) in GitCall.__post_init__ (part d, noted at its entry): bool cannot be subclassed
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: __signature__ of one parameter on a function of none)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: __wrapped__ of one parameter on a function of none)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: _partialmethod of *a on 3.9, _partialmethod of three on 3.13)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: __partialmethod__ of *a on 3.13, of three on 3.9)
    "MD4-49": ("gates/lib/bashpolicy.py", "    func = run.__func__ if type(run) is types.MethodType else run\n", "    func = run\n"),
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: bound method refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: a function has no __func__, raw AttributeError)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: bound method refused)
    "MD4-52": ("gates/lib/bashpolicy.py", "    if type(func) is not types.FunctionType or any(", "    if False or any("),
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: callable object and partial accepted; print on 3.13)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: callable object of one argument accepted)
    # K tests.test_bashpolicy.RunGatesRound4dTest, tests.test_bashpolicy.CommitRefusalsTest (every accepted run_gates refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: __signature__ / __wrapped__ of one parameter on a function of none)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: callable object accepted)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: callable object, print, len accepted)
    # restored MD4-58, MD4-59, MD4-60 (gates/lib/bashpolicy.py:132, the bind inside the try whose except returns False), old
    # text of cd86ff6^: review 4D1 F3, controller decision 17:47 (the 21:39 reading, as MD4-14 and MD4-15)
    "MD4-58": ("gates/lib/bashpolicy.py", "        inspect.signature(run).bind(None)\n", "        inspect.signature(run).bind()\n"),
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: lambda root refused)
    "MD4-59": ("gates/lib/bashpolicy.py", "        inspect.signature(run).bind(None)\n", "        inspect.signature(run).bind(None, None)\n"),
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: lambda root refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_accepted: bound method, its __func__ needs self, refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: method of a function of no parameter, raw ValueError)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: no parameter, raw binding TypeError)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: no parameter accepted)
    # K tests.test_bashpolicy.RunGatesRound4dTest, tests.test_bashpolicy.CommitRefusalsTest (every accepted run_gates refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest, tests.test_bashpolicy.CommitRefusalsTest (every accepted run_gates refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused)
    # K tests.test_bashpolicy.RunGatesRound4dTest (test_run_gates_refused: message)
    # --- F-20261128-b4pm (row U1, ch/hk9-3b2-fix-b4pm.md): the _SIGNATURE_SOURCES check in _function_of_no_arguments,
    # one entry per operand of the one changed production line (fix commit 91e7b51). No new message: the refusal reuses
    # "Policy.state_access must be a function or method of no arguments" (MD4-9). MD4-45 to MD4-48 (the tuple) now also
    # reach state_access; StateAccessV1Test kills each of them on both interpreters (members __signature__ = None,
    # function __wrapped__ = a no-argument lambda, _partialmethod = 1, __partialmethod__ = 1: each accepted on both without it).
    # dropped hasattr(target, name) -> hasattr(fn, name) in _function_of_no_arguments: fn is target, or a bound method that forwards the four attribute reads to target
    "MD4-69": ("gates/lib/bashpolicy.py", "    if any(hasattr(target, name) for name in _SIGNATURE_SOURCES):   # row U1", "    if False:   # row U1"),
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_signature_sources_refused: 12 members on 3.9, 15 on 3.13 accepted)
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_plain_shapes_accepted), tests.test_bashpolicy.ExactTypesRound4dTest (every plain state_access refused)
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_signature_sources_refused: each member carries one attribute only)
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_signature_sources_refused: __signature__ = None, _partialmethod = 1, __partialmethod__ = 1 accepted)
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_signature_sources_refused)
    # K tests.test_bashpolicy.StateAccessV1Test (test_state_access_signature_sources_refused: every member accepted), tests.test_bashpolicy.ExactTypesRound4dTest (_unreadable_signature, _wrapper_loop accepted)
    # --- Task 3b.2 fix round 7b (review 6a R6a-1, F-20261129-tct4): the operands of the lines of GitCall.__post_init__ that MD4-21..37
    # left without an id (bashpolicy parses user command text: stream-common line 70). Every id is killed by
    # tests.test_bashpolicy.ExactTypesRound4dTest.test_git_call_fields_exact_types (it builds each GitCall field with bad and with
    # accepted values and compares the TypeError text). No operand of these three lines is equivalent: none is dropped.
    # line `if type(value) is not list or any(type(word) is not str for word in value):`
    # K test_git_call_fields_exact_types: lines=["x", 1] is accepted (all() is False at "x"), and every accepted [] raises (all([]) is True)
    # K test_git_call_fields_exact_types: the accepted lines=["FAIL x"] raises
    # K test_git_call_fields_exact_types: the accepted [] raises, and () is accepted
    # K test_git_call_fields_exact_types: _ListSub() (an empty list subclass) is accepted (and any(None) raises another message for None)
    # K test_git_call_fields_exact_types: every accepted list field raises
    # K test_git_call_fields_exact_types: the accepted lines=["FAIL x"] raises (a str word is not bytes)
    # line `if value is not None and type(value) is not str:`
    # K test_git_call_fields_exact_types: the accepted argv_C=None, sub=None raise, and 3 / b"d" / ["d"] are accepted
    # K test_git_call_fields_exact_types: the accepted None raises (None is not a str)
    # K test_git_call_fields_exact_types: the accepted argv_C="d" raises, and _StrSub("d") is accepted
    # K test_git_call_fields_exact_types: the accepted argv_C="d" raises
    # line `if type(self.env_refused) is not bool:`
    # K test_git_call_fields_exact_types: every accepted env_refused (False, True) raises
    # K test_git_call_fields_exact_types: every accepted env_refused raises (type(False) is bool, which is not int)
}
KILL = {
    "MD4-6": ("tests.test_bashpolicy",),
    "MD4-12": ("tests.test_bashpolicy",),
    "MD4-14": ("tests.test_bashpolicy",),
    "MD4-15": ("tests.test_bashpolicy",),
    "MD4-16": ("tests.test_bashpolicy",),
    "MD4-21": ("tests.test_bashpolicy",),
    "MD4-23": ("tests.test_bashpolicy",),
    "MD4-24": ("tests.test_bashpolicy",),
    "MD4-31": ("tests.test_bashpolicy",),
    "MD4-38": ("tests.test_bashpolicy",),
    "MD4-42": ("tests.test_bashpolicy",),
    "MD4-49": ("tests.test_bashpolicy",),
    "MD4-52": ("tests.test_bashpolicy",),
    "MD4-58": ("tests.test_bashpolicy",),
    "MD4-59": ("tests.test_bashpolicy",),
    "MD4-69": ("tests.test_bashpolicy",),
}
GUARD = (
    "MD4-12",
    "MD4-14",
    "MD4-15",
    "MD4-16",
    "MD4-21",
    "MD4-23",
    "MD4-24",
    "MD4-31",
    "MD4-38",
    "MD4-42",
    "MD4-49",
    "MD4-52",
    "MD4-58",
    "MD4-59",
    "MD4-6",
    "MD4-69",
)
# V2-65 trim (hk12-trim, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 86 ids before, 86 kept, 0 dropped, 86 on a guard condition (GUARD)
# dropped MD4-10: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-11: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-13: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-17: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-18: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-19: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-20: proven 7717261c, owner 3b / V2-64
# dropped MD4-22: proven 7717261c, owner 3b / V2-64
# dropped MD4-25: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-26: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-27: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-28: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-29: proven 7717261c, owner 3b / V2-64
# dropped MD4-3: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-30: proven 7717261c, owner 3b / V2-64
# dropped MD4-32: proven 7717261c, owner 3b / V2-64
# dropped MD4-33: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-34: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-35: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-36: proven 7717261c, owner 3b / V2-64
# dropped MD4-37: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-39: proven 7717261c, owner 3b / V2-64
# dropped MD4-4: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-40: proven 7717261c, owner 3b / V2-64
# dropped MD4-41: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-43: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-44: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-45: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-46: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-47: proven 7717261c, owner 3b / V2-64
# dropped MD4-48: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-5: proven 7717261c, owner 3b / V2-64
# dropped MD4-50: proven 7717261c, owner 3b / V2-64
# dropped MD4-51: proven 7717261c, owner 3b / V2-64
# dropped MD4-53: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-54: proven 7717261c, owner 3b / V2-64
# dropped MD4-55: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-56: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-57: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-60: proven 7717261c, owner 3b / V2-64
# dropped MD4-61: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-62: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-63: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-64: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-65: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-66: proven 7717261c, owner 3b / V2-64
# dropped MD4-67: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-68: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-7: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-70: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-71: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-72: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-73: proven 7717261c, owner 3b / V2-64
# dropped MD4-74: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-75: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-76: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-77: proven 7717261c, owner 3b / V2-64
# dropped MD4-78: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-79: proven 7717261c, owner 3b / V2-64
# dropped MD4-8: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-80: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-81: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-82: proven 7717261c, owner 3b / V2-64
# dropped MD4-83: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-84: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-85: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-86: proven 5eaa641b, owner 3b / V2-64
# dropped MD4-9: proven 5eaa641b, owner 3b / V2-64
