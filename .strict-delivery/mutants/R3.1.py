# R3.1 mutant table (Task R3.1: the PostToolUse Read handler writes read receipts; the SessionStart handler prints the
# required reads). CI table format: exactly the literal assignments M, KILL and GUARD (tests/ci_mutants.py
# _literal_assignments). Stream-common :84-90 and :92 as narrowed by the owner's delegation (controller 13): both handlers
# read paths or write the receipts file, so this is risky code: per-operand ids only on the guard conditions the task adds
# (a refusal, the never-block catch, a path or input check), each comparison by its boundary variants only, one id per
# distinct message; every other changed line one hand-picked id; no per-operand id on an operand the generated path matrix
# (test_path_matrix, rows 21 and 26) already enumerates. No id sits on a line of a test module, none on tests/helpers.py.
# Ids PR-* mutate gates/hooks/post_read.py and are killed by tests.test_hook_entry; ids SS-* mutate
# gates/hooks/session_start.py and are killed by tests.test_hook_session_start. GUARD lists the ids that sit on a refusal,
# the never-block catch or a path or input check.
M = {
    'PR-exact-isinstance': ('gates/hooks/post_read.py', '    if type(ctx) is not HookContext:\n', '    if not isinstance(ctx, HookContext):\n'),
    'PR-exact-off': ('gates/hooks/post_read.py', '    if type(ctx) is not HookContext:\n', '    if False:\n'),
    'PR-exact-msg': ('gates/hooks/post_read.py', '"ctx must be HookContext, got %s"', '"ctx must be a HookContext, got %s"'),
    'PR-config-off': ('gates/hooks/post_read.py', '    if ctx.cfg is None:\n', '    if False:\n'),
    'PR-config-label': ('gates/hooks/post_read.py', '_report("config", ctx.cfg_error)', '_report("input", ctx.cfg_error)'),
    'PR-config-return': ('gates/hooks/post_read.py', '        _report("config", ctx.cfg_error)\n        return Outcome()\n', '        _report("config", ctx.cfg_error)\n'),
    'PR-input-isinstance': ('gates/hooks/post_read.py', '    if type(path) is not str:\n', '    if not isinstance(path, str):\n'),
    'PR-input-off': ('gates/hooks/post_read.py', '    if type(path) is not str:\n', '    if False:\n'),
    'PR-input-dict': ('gates/hooks/post_read.py', 'path = tool_input.get("file_path") if type(tool_input) is dict else None', 'path = tool_input.get("file_path")'),
    'PR-input-msg': ('gates/hooks/post_read.py', 'tool_input.file_path must be a string', 'tool_input.file_path must be text'),
    # dropped PR-input-label: the check name of the one input message, which PR-input-msg already mutates (duplicate message, line 70) (:84.1, line 100)
    'PR-input-return': ('gates/hooks/post_read.py', 'must be a string")\n        return Outcome()\n', 'must be a string")\n'),
    # dropped PR-record-args: swaps the arguments of the receipts.record call; an argument, not a condition (:84.1, line 100)
    # dropped PR-record-agent: replaces an argument of the receipts.record call; an argument, not a condition (:84.1, line 100)
    # dropped PR-record-removed: removes the receipts.record call statement; a call, not a condition (:84.1, line 100)
    'PR-catch-gateerror': ('gates/hooks/post_read.py', '    except Exception as e:\n', '    except GateError as e:\n'),
    'PR-catch-base': ('gates/hooks/post_read.py', '    except Exception as e:\n', '    except BaseException as e:\n'),
    'PR-catch-label': ('gates/hooks/post_read.py', '_report("record", ', '_report("config", '),
    'PR-catch-typed': ('gates/hooks/post_read.py', 'safe_text(e) if isinstance(e, GateError) else safe_text("%s: %s" % (type(e).__name__, e))', 'safe_text("%s: %s" % (type(e).__name__, e))'),
    'PR-catch-escape': ('gates/hooks/post_read.py', '_report("record", safe_text(e) if', '_report("record", str(e) if'),
    'PR-line-newline': ('gates/hooks/post_read.py', '"FAIL hook.post-read.%s: %s\\n"', '"FAIL hook.post-read.%s: %s"'),
    # dropped PR-line-stream: swaps the stream of the one sys.stderr.write call; a call, not a condition (:84.1, line 100)
    'SS-exact-isinstance': ('gates/hooks/session_start.py', '    if type(ctx) is not HookContext:\n', '    if not isinstance(ctx, HookContext):\n'),
    'SS-exact-off': ('gates/hooks/session_start.py', '    if type(ctx) is not HookContext:\n', '    if False:\n'),
    'SS-exact-msg': ('gates/hooks/session_start.py', '"ctx must be HookContext, got %s"', '"ctx must be a HookContext, got %s"'),
    'SS-handoff-reads-guard': ('gates/hooks/session_start.py', '        if not reasons:\n            try:\n                found =', '        if False:\n            try:\n                found ='),
    # dropped SS-handoff-reads-abs: replaces the path argument of the context.handoff_reads call; an argument, not a condition (:84.1, line 100)
    'SS-handoff-reads-except': ('gates/hooks/session_start.py', 'except (GateError, ValueError) as e:', 'except ZeroDivisionError as e:'),
    'SS-handoff-reads-text': ('gates/hooks/session_start.py', 'reasons.append(str(e))', 'reasons.append("")'),
    # dropped SS-handoff-reads-extend: removes the reads.extend(found) call statement; a call, not a condition (:84.1, line 100)
    # removed SS-reads-passed: its line (the _context_lines call) gained the counts argument (line 76); the id was a call argument, not a condition (line 100, :84.1)
    # removed SS-lines-wired: its line (the _context_lines call) gained the counts argument (line 76); the id was a call statement, not a condition (line 100, :84.1)
    'SS-ctx-load-catch': ('gates/hooks/session_start.py', '    except GateError as e:\n        return ["FAIL hook.session-start.context: " + why(e)]', '    except ZeroDivisionError as e:\n        return ["FAIL hook.session-start.context: " + why(e)]'),
    'SS-ctx-load-label': ('gates/hooks/session_start.py', '"FAIL hook.session-start.context: "', '"FAIL hook.session-start.context-file: "'),
    # re-pointed SS-no-kinds-every (line 76): its return value became `out` (the handoff lines, F1)
    'SS-no-kinds-every': ('gates/hooks/session_start.py', '        if not row.get("every"):\n            return out\n', '        if False:\n            return out\n'),
    # dropped SS-every-name: replaces the constant "every" in names = ["every"]; a constant, not a condition (:84.1, line 100)
    # dropped SS-kinds-order: reorders the names comprehension (its filter is unchanged); not a condition (:84.1, line 100)
    'SS-every-kind': ('gates/hooks/session_start.py', 'kind = "plan" if name == "every" else name', 'kind = name'),
    'SS-heading': ('gates/hooks/session_start.py', 'out.append("context %s:" % name)', 'out.append("context %s" % name)'),
    'SS-fail-prefix': ('gates/hooks/session_start.py', '"FAIL hook.session-start.context.%s: " % name', '"FAIL hook.session-start.context: "'),
    'SS-extras-all': ('gates/hooks/session_start.py', 'reads if name in context.HANDOFFS else []', 'reads'),
    # dropped SS-extras-none: the other end of the one condition `name in context.HANDOFFS`, whose id SS-extras-all stays (one id per non-guard condition, line 70 and :84.1)
    # dropped SS-values-empty: replaces the values argument {} of the context.required call; an argument, not a condition (:84.1, line 100)
    'SS-required-catch': ('gates/hooks/session_start.py', '        except Exception as e:\n            out.append(fail + why(e))\n            continue', '        except GateError as e:\n            out.append(fail + why(e))\n            continue'),
    'SS-required-catch-base': ('gates/hooks/session_start.py', '        except Exception as e:\n            out.append(fail + why(e))\n            continue', '        except BaseException as e:\n            out.append(fail + why(e))\n            continue'),
    'SS-unresolved-off': ('gates/hooks/session_start.py', '            if resolved is None:\n', '            if False:\n'),
    'SS-unresolved-text': ('gates/hooks/session_start.py', '"%sunresolved %s: needs {%s}"', '"%sunresolved %s: needs (%s)"'),
    'SS-entry-catch': ('gates/hooks/session_start.py', '            except GateError as e:\n                out.append(fail + why(e))', '            except ZeroDivisionError as e:\n                out.append(fail + why(e))'),
    'SS-read-stat': ('gates/hooks/session_start.py', 'regular = stat.S_ISREG(os.stat(abs_path).st_mode)', 'regular = True'),
    # F5: the catch of that stat (F-20261210-q7cz); no id on the gitinfo.blob_ids call or the os.path.realpath call of session_start.py (calls, not conditions: :84.1, line 100; the blob_ids call is wrapped by SS-blob-catch and SS-blob-msg)
    'SS-read-stat-catch': ('gates/hooks/session_start.py', '    except OSError:\n        regular = False\n', '    except ZeroDivisionError:\n        regular = False\n'),
    'SS-read-regular-off': ('gates/hooks/session_start.py', '    if not regular:\n', '    if False:\n'),
    'SS-read-missing-text': ('gates/hooks/session_start.py', '"missing %s -- %s"', '"missing %s - %s"'),
    'SS-read-symlink-off': ('gates/hooks/session_start.py', 'if stat.S_ISLNK(os.lstat(path).st_mode):', 'if False:'),
    'SS-read-symlink-real': ('gates/hooks/session_start.py', 'os.lstat(path).st_mode', 'os.lstat(abs_path).st_mode'),
    'SS-read-outside-off': ('gates/hooks/session_start.py', '    if not abs_path.startswith(top.rstrip("/") + "/"):\n', '    if False:\n'),
    'SS-read-outside-slash': ('gates/hooks/session_start.py', 'abs_path.startswith(top.rstrip("/") + "/")', 'abs_path.startswith(top.rstrip("/"))'),
    # dropped SS-read-rel: shifts the slice offset of rel = abs_path[...]; a constant in an expression, not a condition (:84.1, line 100)
    'SS-read-form': ('gates/hooks/session_start.py', '"read %s lines %d-%d blob %s -- %s"', '"read %s lines %d-%d sha %s -- %s"'),
    # dropped SS-read-why: replaces an argument of the read-line format; an argument, not a condition (:84.1, line 100)
    # dropped SS-read-lines: replaces the lines argument of the context.split call; an argument, not a condition (:84.1, line 100)
    # fix round 1, child 1 (F1 handoff reads never dropped silently, F7 blob-id line names the entry); F6 removed a line with no id
    'SS-np-off': ('gates/hooks/session_start.py', 'if not any(n in context.HANDOFFS for n in names):', 'if False:'),
    'SS-np-always': ('gates/hooks/session_start.py', 'if not any(n in context.HANDOFFS for n in names):', 'if True:'),
    'SS-np-any': ('gates/hooks/session_start.py', 'if not any(n in context.HANDOFFS for n in names):', 'if not names or not all(n in context.HANDOFFS for n in names):'),   # round 2 (spsr): the `any` operand, killed by a taking + a non-taking kind
    'SS-np-count': ('gates/hooks/session_start.py', 'for rel, n in counts if n > 0]', 'for rel, n in counts if n >= 0]'),
    # round 2 (mrjt): re-pointed, the message says `not added` since controller 23 (a read an `every` or non-taking entry prints is printed)
    'SS-np-msg': ('gates/hooks/session_start.py', '%d required reads not added', '%d required reads dropped'),
    'SS-blob-catch': ('gates/hooks/session_start.py', 'except GateError as e:   # the library texts do not all name the file (review 1 F7)', 'except ZeroDivisionError as e:   # the library texts do not all name the file (review 1 F7)'),
    'SS-blob-msg': ('gates/hooks/session_start.py', 'raise GateError("%s: %s" % (path, e)) from None', 'raise GateError("%s %s" % (path, e)) from None'),
}
KILL = {
    'PR-exact-isinstance': ('tests.test_hook_entry',),
    'PR-exact-off': ('tests.test_hook_entry',),
    'PR-exact-msg': ('tests.test_hook_entry',),
    'PR-config-off': ('tests.test_hook_entry',),
    'PR-config-label': ('tests.test_hook_entry',),
    'PR-config-return': ('tests.test_hook_entry',),
    'PR-input-isinstance': ('tests.test_hook_entry',),
    'PR-input-off': ('tests.test_hook_entry',),
    'PR-input-dict': ('tests.test_hook_entry',),
    'PR-input-msg': ('tests.test_hook_entry',),
    'PR-input-return': ('tests.test_hook_entry',),
    'PR-catch-gateerror': ('tests.test_hook_entry',),
    'PR-catch-base': ('tests.test_hook_entry',),
    'PR-catch-label': ('tests.test_hook_entry',),
    'PR-catch-typed': ('tests.test_hook_entry',),
    'PR-catch-escape': ('tests.test_hook_entry',),
    'PR-line-newline': ('tests.test_hook_entry',),
    'SS-exact-isinstance': ('tests.test_hook_session_start',),
    'SS-exact-off': ('tests.test_hook_session_start',),
    'SS-exact-msg': ('tests.test_hook_session_start',),
    'SS-handoff-reads-guard': ('tests.test_hook_session_start',),
    'SS-handoff-reads-except': ('tests.test_hook_session_start',),
    'SS-handoff-reads-text': ('tests.test_hook_session_start',),
    'SS-ctx-load-catch': ('tests.test_hook_session_start',),
    'SS-ctx-load-label': ('tests.test_hook_session_start',),
    'SS-no-kinds-every': ('tests.test_hook_session_start',),
    'SS-every-kind': ('tests.test_hook_session_start',),
    'SS-heading': ('tests.test_hook_session_start',),
    'SS-fail-prefix': ('tests.test_hook_session_start',),
    'SS-extras-all': ('tests.test_hook_session_start',),
    'SS-required-catch': ('tests.test_hook_session_start',),
    'SS-required-catch-base': ('tests.test_hook_session_start',),
    'SS-unresolved-off': ('tests.test_hook_session_start',),
    'SS-unresolved-text': ('tests.test_hook_session_start',),
    'SS-entry-catch': ('tests.test_hook_session_start',),
    'SS-read-stat': ('tests.test_hook_session_start',),
    'SS-read-stat-catch': ('tests.test_hook_session_start',),
    'SS-read-regular-off': ('tests.test_hook_session_start',),
    'SS-read-missing-text': ('tests.test_hook_session_start',),
    'SS-read-symlink-off': ('tests.test_hook_session_start',),
    'SS-read-symlink-real': ('tests.test_hook_session_start',),
    'SS-read-outside-off': ('tests.test_hook_session_start',),
    'SS-read-outside-slash': ('tests.test_hook_session_start',),
    'SS-read-form': ('tests.test_hook_session_start',),
    'SS-np-off': ('tests.test_hook_session_start',),
    'SS-np-always': ('tests.test_hook_session_start',),
    'SS-np-any': ('tests.test_hook_session_start',),
    'SS-np-count': ('tests.test_hook_session_start',),
    'SS-np-msg': ('tests.test_hook_session_start',),
    'SS-blob-catch': ('tests.test_hook_session_start',),
    'SS-blob-msg': ('tests.test_hook_session_start',),
}
GUARD = (
    'PR-exact-isinstance',
    'PR-exact-off',
    'PR-exact-msg',
    'PR-config-off',
    'PR-config-label',
    'PR-config-return',
    'PR-input-isinstance',
    'PR-input-off',
    'PR-input-dict',
    'PR-input-msg',
    'PR-input-return',
    'PR-catch-gateerror',
    'PR-catch-base',
    'PR-catch-label',
    'PR-catch-typed',
    'PR-catch-escape',
    'SS-exact-isinstance',
    'SS-exact-off',
    'SS-exact-msg',
    'SS-handoff-reads-except',
    'SS-handoff-reads-text',
    'SS-ctx-load-catch',
    'SS-ctx-load-label',
    'SS-no-kinds-every',
    'SS-fail-prefix',
    'SS-required-catch',
    'SS-required-catch-base',
    'SS-unresolved-off',
    'SS-unresolved-text',
    'SS-entry-catch',
    'SS-read-stat-catch',
    'SS-read-regular-off',
    'SS-read-missing-text',
    'SS-read-symlink-off',
    'SS-read-symlink-real',
    'SS-read-outside-off',
    'SS-read-outside-slash',
    'SS-np-off',
    'SS-np-always',
    'SS-np-any',
    'SS-np-count',
    'SS-np-msg',
    'SS-blob-catch',
    'SS-blob-msg',
)
