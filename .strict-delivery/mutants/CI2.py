# CI2 mutant table (stream-common :70 as narrowed by the owner on 2026-11-28). Per-operand ids only in risky code of
# tests/helpers.py (git, make_repo, cached_history, _make_repo_slow, _fast_path_ok, _private_root and _template_root,
# _overlaps, _umask, the _ISOLATED_GIT_ENV/_REPO_SHAPING env checks), one mutant per distinct message there; elsewhere
# (_exact, _key_ok, the lock objects) one hand-picked mutant per condition. Refuse-more only (SAFETY, stream-common :65).
# Excluded operands (each lets a refused input through), F-20261128-jkth's new lines in git: the `str` type and the
# `k`/`v` value arguments of the two new _exact calls, `env.items()` and the `for` loop over it. The operands excluded
# before this round are listed in task-CI2-table-report.md (SAFETY RULE: operands left out).
# Excluded operands, F-20261128-n9fa's changed lines: in make_repo's `tempfile.mkdtemp(prefix="t", dir=root)` the `dir`
# argument dropped or pointed elsewhere (the template would lie outside the template root, so the overlap refusal no
# longer covers it: a refused target let through); in _fast_path_ok's PATH check the `not`, `all` (for `any`), the `""`
# default (for an absolute text), `os.pathsep` (for another separator) and its `return False` (each lets a PATH whose
# lookup is not in the key through to the fast path). _umask is risky code: its lock keeps ci2-umask-lock-null (not an
# equivalent mutant: UmaskThreadTest kills it).
# Excluded operands, F-20261128-fwtc's lines (each lets a per-user git file through to a fast path): in _fast_path_ok the
# `and` (for `or`) and the `_user_git_files_absent()` call dropped; in _user_git_files_absent the `in` (for `not in`),
# the "XDG_CONFIG_HOME" and "HOME" names, the `not` of the isabs check and its `return False` (for `return True`),
# `home + rel` (for `rel`), `lstat` (for `stat`: a dangling link would read absent), the `return False` of the present
# branch and of the error branch (for `continue`), and `_USER_GIT_FILES[:1]` in the loop. F-20261128-2srf's line in
# _key_ok: `bool` put back in the type set (it would accept a refused key).
# Excluded operands, F-20261128-w5wd's line in GitIsolatedTestCase.setUp: the `os.environ.pop("XDG_CONFIG_HOME", None)`
# call removed and the "XDG_CONFIG_HOME" name misspelled (each lets an inherited XDG_CONFIG_HOME into every test, so
# git reads per-user files outside the private HOME and both fast paths are refused: weakens the isolation; no
# mutant; its strength is red-on-parent, XdgIsolationTest on 022ed41).
# dropped ci2-ch-dest-fn: same message as ci2-ch-dest-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-ch-mkdtemp-prefix: equivalent: no code reads a history directory's name (cached_history reaches it only through the path _HISTORIES holds, by os.listdir and os.path.join), and mkdtemp makes a fresh name whatever the prefix inside the private history root, which holds nothing else
# dropped ci2-exact-msg-actual-type: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-expected-type: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-fn-dropped: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-exact-msg-name-dropped: _exact is not risky code: one hand-picked mutant for its one condition (ci2-exact-raises-valueerror)
# dropped ci2-fast-path-path-default-relative: equivalent: the `""` default for "x" is relative too, so an unset PATH is refused either way
# dropped ci2-git-arg-fn: same message as ci2-git-arg-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-arg-index: same message as ci2-git-arg-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-check-fn: same message as ci2-git-check-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-env-fn: same message as ci2-git-env-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-env-key-fn: same message as ci2-git-env-key-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-env-value-fn: same message as ci2-git-env-value-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-git-root-fn: same message as ci2-git-root-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-history-lock-null: lock objects are not risky code and hold no condition: one hand-picked lock mutant (ci2-template-lock-null)
# dropped ci2-key-ok-bool-dropped: its operand is gone (F-20261128-2srf: bool is no longer in the type set)
# dropped ci2-key-ok-int-dropped: _key_ok is not risky code: its type-set condition keeps ci2-key-ok-str-dropped
# dropped ci2-key-ok-none-dropped: _key_ok is not risky code: its type-set condition keeps ci2-key-ok-str-dropped
# dropped ci2-key-ok-or-and: _key_ok is not risky code: its two conditions keep ci2-key-ok-str-dropped and ci2-key-ok-tuple-only-empty
# dropped ci2-make-repo-config-fn: same message as ci2-make-repo-config-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-make-repo-copy-symlinks: equivalent: a template is made only by _make_repo_slow under the fast path's own conditions (no GIT_TEMPLATE_DIR, no global or system config), and git init plus the two records hold no symlink, so symlinks=True and False copy the same tree
# dropped ci2-make-repo-template-mkdir-dropped: its line is gone (F-20261128-n9fa: the template directory is made by mkdtemp)
# dropped ci2-make-repo-template-mkdtemp-prefix: equivalent: no code reads a template's name, and mkdtemp makes a fresh name whatever the prefix
# dropped ci2-make-repo-template-name: its line is gone (F-20261128-n9fa); the old naming is ci2-make-repo-template-name-reused
# dropped ci2-make-repo-tmp-fn: same message as ci2-make-repo-tmp-name (owner 2026-11-28: one mutant per distinct message in a risky function)
# dropped ci2-private-root-chmod-path: equivalent: for every entry the handler can remove its fn is os.unlink or os.rmdir, which need write permission on the parent only, never on the entry; for an unreadable directory fn is os.open or os.scandir and the handler fails the same way whatever mode it sets (a finding of its own)
# dropped ci2-umask-probe-value: equivalent: the probe value is in force only between the two os.umask calls under _UMASK_LOCK; _umask returns the first call's value and puts it back with the second whatever the probe is, and no helper creates a file inside that window
# dropped ci2-user-files-oserror-dropped: equivalent: an OSError that escapes _user_git_files_absent is caught by _fast_path_ok's `except OSError: return False`, so the slow path is taken either way
# dropped ci2-user-files-valueerror-dropped: never reached: an os.environ value holds no NUL and is surrogate-escaped on POSIX, so lstat of HOME plus a constant raises no ValueError
M = {
    "ci2-ch-always-slow": ("tests/helpers.py", "if not _fast_path_ok(dest, root):\n        return dest, build(dest)", "if True:\n        return dest, build(dest)"),
    "ci2-ch-build-in-dest": ("tests/helpers.py", "hit = (built, build(built))", "hit = (built, build(dest))"),
    "ci2-ch-build-msg-actual": ("tests/helpers.py", "% type(build).__name__)", "% build)"),
    "ci2-ch-build-raise-class": ("tests/helpers.py", "raise TypeError(\"cached_history: build must be callable", "raise ValueError(\"cached_history: build must be callable"),
    "ci2-ch-copy-file-follows": ("tests/helpers.py", "shutil.copy2(src, dst, follow_symlinks=False)", "shutil.copy2(src, dst, follow_symlinks=True)"),
    "ci2-ch-copy-file-times": ("tests/helpers.py", "shutil.copy2(src, dst, follow_symlinks=False)", "shutil.copy(src, dst, follow_symlinks=False)"),
    "ci2-ch-copy-first-name-only": ("tests/helpers.py", "for name in os.listdir(hit[0]):", "for name in os.listdir(hit[0])[:1]:"),
    "ci2-ch-copy-isdir-always": ("tests/helpers.py", "if os.path.isdir(src) and not os.path.islink(src):", "if True and not os.path.islink(src):"),
    "ci2-ch-copy-symlinks": ("tests/helpers.py", "shutil.copytree(src, dst, symlinks=True)", "shutil.copytree(src, dst, symlinks=False)"),
    "ci2-ch-dest-name": ("tests/helpers.py", "_exact(\"cached_history\", \"dest\", dest, str)", "_exact(\"cached_history\", \"des\", dest, str)"),
    "ci2-ch-facts-index": ("tests/helpers.py", "copy.deepcopy(hit[1])", "copy.deepcopy(hit[0])"),
    "ci2-ch-facts-shared": ("tests/helpers.py", "copy.deepcopy(hit[1])", "hit[1]"),
    "ci2-ch-histories-get": ("tests/helpers.py", "_HISTORIES.get(full)", "_HISTORIES.get(key)"),
    "ci2-ch-histories-stored": ("tests/helpers.py", "            _HISTORIES[full] = hit\n", "            pass\n"),
    "ci2-ch-hit-check": ("tests/helpers.py", "if hit is None:", "if True:"),
    "ci2-ch-key-git-dropped": ("tests/helpers.py", "_umask(),\n            tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\"))))\n", "_umask())\n"),
    "ci2-ch-key-git-unsorted": ("tests/helpers.py", "_umask(),\n            tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\"))))\n", "_umask(),\n            tuple((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\")))\n"),
    "ci2-ch-key-git-values-dropped": ("tests/helpers.py", "_umask(),\n            tuple(sorted((k, v) for k, v", "_umask(),\n            tuple(sorted((k, \"\") for k, v"),
    "ci2-ch-key-key-dropped": ("tests/helpers.py", "full = (key, os.environ.get(\"PATH\", \"\"), _umask(),\n", "full = (os.environ.get(\"PATH\", \"\"), _umask(),\n"),
    "ci2-ch-key-msg-actual": ("tests/helpers.py", "% type(key).__name__)", "% key)"),
    "ci2-ch-key-path-dropped": ("tests/helpers.py", "full = (key, os.environ.get(\"PATH\", \"\"), _umask(),\n", "full = (key, _umask(),\n"),
    "ci2-ch-key-raise-class": ("tests/helpers.py", "raise TypeError(\"cached_history: key must be built", "raise ValueError(\"cached_history: key must be built"),
    "ci2-ch-key-umask-dropped": ("tests/helpers.py", "full = (key, os.environ.get(\"PATH\", \"\"), _umask(),\n", "full = (key, os.environ.get(\"PATH\", \"\"),\n"),
    "ci2-ch-mkdtemp-dir": ("tests/helpers.py", "tempfile.mkdtemp(prefix=\"h\", dir=_private_root(_HISTORY_ROOT, \"sd-fixture-history-\"))", "tempfile.mkdtemp(prefix=\"h\")"),
    "ci2-ch-overlap-always": ("tests/helpers.py", "        if _overlaps(real, rroot):\n", "        if True:\n"),
    "ci2-ch-overlap-raise-class": ("tests/helpers.py", "raise ValueError(\"cached_history: %s overlaps", "raise RuntimeError(\"cached_history: %s overlaps"),
    "ci2-ch-slow-facts": ("tests/helpers.py", "        return dest, build(dest)\n", "        return dest, None\n"),
    "ci2-exact-raises-valueerror": ("tests/helpers.py", "raise TypeError(\"%s: %s must be exactly", "raise ValueError(\"%s: %s must be exactly"),
    "ci2-fast-path-dev-always-slow": ("tests/helpers.py", "return os.stat(tmp).st_dev == os.stat(root).st_dev", "return False"),
    "ci2-fast-path-dir-always-slow": ("tests/helpers.py", "if os.path.islink(tmp) or not os.path.isdir(tmp) or os.listdir(tmp):", "if True:"),
    "ci2-fast-path-env-always-slow": ("tests/helpers.py", "if any(os.environ.get(k) != v for k, v in _ISOLATED_GIT_ENV.items()):", "if True:"),
    "ci2-fast-path-oserror-class": ("tests/helpers.py", "    except OSError:\n        return False\n", "    except KeyError:\n        return False\n"),
    "ci2-fast-path-path-always-slow": ("tests/helpers.py", "if not all(os.path.isabs(p) for p in os.environ.get(\"PATH\", \"\").split(os.pathsep)):", "if True:"),
    "ci2-fast-path-path-isabs-arg": ("tests/helpers.py", "all(os.path.isabs(p) for p in os.environ", "all(os.path.isabs(\"\") for p in os.environ"),
    "ci2-fast-path-path-name": ("tests/helpers.py", "os.environ.get(\"PATH\", \"\").split(os.pathsep)", "os.environ.get(\"PATH_\", \"\").split(os.pathsep)"),
    "ci2-fast-path-shaping-always-slow": ("tests/helpers.py", "if names & _REPO_SHAPING or any(k.startswith(\"GIT_CONFIG_KEY_\") or k.startswith(\"GIT_CONFIG_VALUE_\") for k in names):", "if True:"),
    "ci2-git-arg-name": ("tests/helpers.py", "_exact(\"git\", \"argument %d\" % i, a, str)", "_exact(\"git\", \"arg %d\" % i, a, str)"),
    "ci2-git-check-name": ("tests/helpers.py", "_exact(\"git\", \"check\", check, bool)", "_exact(\"git\", \"chec\", check, bool)"),
    "ci2-git-env-key-name": ("tests/helpers.py", "_exact(\"git\", \"env key\", k, str)", "_exact(\"git\", \"env ke\", k, str)"),
    "ci2-git-env-name": ("tests/helpers.py", "_exact(\"git\", \"env\", env, dict)", "_exact(\"git\", \"en\", env, dict)"),
    "ci2-git-env-value-name": ("tests/helpers.py", "_exact(\"git\", \"env value\", v, str)", "_exact(\"git\", \"env valu\", v, str)"),
    "ci2-git-optional-locks-after-env": ("tests/helpers.py", "    full_env[\"GIT_OPTIONAL_LOCKS\"] = \"0\"\n    if env:\n        full_env.update(env)\n", "    if env:\n        full_env.update(env)\n    full_env[\"GIT_OPTIONAL_LOCKS\"] = \"0\"\n"),
    "ci2-git-optional-locks-key": ("tests/helpers.py", "full_env[\"GIT_OPTIONAL_LOCKS\"] = \"0\"", "full_env[\"GIT_OPTIONAL_LOCK\"] = \"0\""),
    "ci2-git-optional-locks-removed": ("tests/helpers.py", "    full_env[\"GIT_OPTIONAL_LOCKS\"] = \"0\"\n", ""),
    "ci2-git-optional-locks-value": ("tests/helpers.py", "full_env[\"GIT_OPTIONAL_LOCKS\"] = \"0\"", "full_env[\"GIT_OPTIONAL_LOCKS\"] = \"1\""),
    "ci2-git-root-name": ("tests/helpers.py", "_exact(\"git\", \"root\", root, str)", "_exact(\"git\", \"roo\", root, str)"),
    "ci2-history-root-initial": ("tests/helpers.py", "_HISTORY_ROOT: list = []", "_HISTORY_ROOT: list = [None]"),
    "ci2-history-root-prefix": ("tests/helpers.py", "os.path.realpath(_private_root(_HISTORY_ROOT, \"sd-fixture-history-\"))", "os.path.realpath(_private_root(_HISTORY_ROOT, \"sd-fixture-histor-\"))"),
    "ci2-isolated-global-key": ("tests/helpers.py", "\"1\", \"GIT_CONFIG_GLOBAL\": \"/dev/null\"}", "\"1\", \"GIT_CONFIG_GLOBA\": \"/dev/null\"}"),
    "ci2-isolated-global-value": ("tests/helpers.py", "\"1\", \"GIT_CONFIG_GLOBAL\": \"/dev/null\"}", "\"1\", \"GIT_CONFIG_GLOBAL\": \"/dev/nul\"}"),
    "ci2-isolated-nosystem-key": ("tests/helpers.py", "_ISOLATED_GIT_ENV = {\"GIT_CONFIG_NOSYSTEM\": \"1\"", "_ISOLATED_GIT_ENV = {\"GIT_CONFIG_NOSYSTE\": \"1\""),
    "ci2-isolated-nosystem-value": ("tests/helpers.py", "_ISOLATED_GIT_ENV = {\"GIT_CONFIG_NOSYSTEM\": \"1\"", "_ISOLATED_GIT_ENV = {\"GIT_CONFIG_NOSYSTEM\": \"11\""),
    "ci2-key-ok-str-dropped": ("tests/helpers.py", "type(key) in (str, int, type(None))", "type(key) in (int, type(None))"),
    "ci2-key-ok-tuple-only-empty": ("tests/helpers.py", "type(key) is tuple and all(_key_ok(k) for k in key)", "type(key) is tuple and not key and all(_key_ok(k) for k in key)"),
    "ci2-make-repo-always-slow": ("tests/helpers.py", "if not _fast_path_ok(tmp, root):\n        return _make_repo_slow(tmp, config)", "if True:\n        return _make_repo_slow(tmp, config)"),
    "ci2-make-repo-config-name": ("tests/helpers.py", "_exact(\"make_repo\", \"config\", config, dict)", "_exact(\"make_repo\", \"confi\", config, dict)"),
    "ci2-make-repo-copy-names": ("tests/helpers.py", "for name in os.listdir(tpl):", "for name in [\".git\"]:"),
    "ci2-make-repo-key-git-dropped": ("tests/helpers.py", "_umask(),\n           tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\"))))\n", "_umask())\n"),
    "ci2-make-repo-key-git-unsorted": ("tests/helpers.py", "_umask(),\n           tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\"))))\n", "_umask(),\n           tuple((k, v) for k, v in os.environ.items() if k.startswith(\"GIT_\")))\n"),
    "ci2-make-repo-key-git-values-dropped": ("tests/helpers.py", "_umask(),\n           tuple(sorted((k, v) for k, v", "_umask(),\n           tuple(sorted((k, \"\") for k, v"),
    "ci2-make-repo-key-path-dropped": ("tests/helpers.py", "key = (text, os.environ.get(\"PATH\", \"\"), _umask(),\n", "key = (text, _umask(),\n"),
    "ci2-make-repo-key-text-dropped": ("tests/helpers.py", "key = (text, os.environ.get(\"PATH\", \"\"), _umask(),\n", "key = (os.environ.get(\"PATH\", \"\"), _umask(),\n"),
    "ci2-make-repo-key-umask-dropped": ("tests/helpers.py", "key = (text, os.environ.get(\"PATH\", \"\"), _umask(),\n", "key = (text, os.environ.get(\"PATH\", \"\"),\n"),
    "ci2-make-repo-overlap-always": ("tests/helpers.py", "if _overlaps(os.path.realpath(tmp), os.path.realpath(root)):", "if True:"),
    "ci2-make-repo-overlap-raise-class": ("tests/helpers.py", "raise ValueError(\"make_repo: %s overlaps", "raise RuntimeError(\"make_repo: %s overlaps"),
    "ci2-make-repo-returns-template": ("tests/helpers.py", "        shutil.copytree(os.path.join(tpl, name), os.path.join(tmp, name), symlinks=True)\n    return tmp\n", "        shutil.copytree(os.path.join(tpl, name), os.path.join(tmp, name), symlinks=True)\n    return tpl\n"),
    "ci2-make-repo-slow-config": ("tests/helpers.py", "return _make_repo_slow(tmp, config)", "return _make_repo_slow(tmp, None)"),
    "ci2-make-repo-template-check": ("tests/helpers.py", "if tpl is None:", "if True:"),
    "ci2-make-repo-template-config": ("tests/helpers.py", "_make_repo_slow(tpl, config)", "_make_repo_slow(tpl, None)"),
    "ci2-make-repo-template-get": ("tests/helpers.py", "_TEMPLATES.get(key)", "_TEMPLATES.get(None)"),
    "ci2-make-repo-template-mkdtemp-dir-missing": ("tests/helpers.py", "tempfile.mkdtemp(prefix=\"t\", dir=root)", "tempfile.mkdtemp(prefix=\"t\", dir=os.path.join(root, \"missing\"))"),
    "ci2-make-repo-template-name-reused": ("tests/helpers.py", "tpl = tempfile.mkdtemp(prefix=\"t\", dir=root)", "tpl = os.path.join(root, \"t%d\" % len(_TEMPLATES)); os.mkdir(tpl)"),
    "ci2-make-repo-template-stored": ("tests/helpers.py", "            _TEMPLATES[key] = tpl\n", "            pass\n"),
    "ci2-make-repo-text-default": ("tests/helpers.py", "emit(config if config is not None else minimal_config())", "emit(config if config is not None else {})"),
    "ci2-make-repo-text-none-case": ("tests/helpers.py", "emit(config if config is not None else minimal_config())", "emit(config if config is None else minimal_config())"),
    "ci2-make-repo-tmp-name": ("tests/helpers.py", "_exact(\"make_repo\", \"tmp\", tmp, str)", "_exact(\"make_repo\", \"tm\", tmp, str)"),
    "ci2-overlaps-above-prefix": ("tests/helpers.py", "root.startswith(real + os.sep)", "root.startswith(real)"),
    "ci2-overlaps-below-prefix": ("tests/helpers.py", "real.startswith(root + os.sep)", "real.startswith(root)"),
    "ci2-overlaps-eq-le": ("tests/helpers.py", "return real == root or", "return real <= root or"),
    "ci2-private-root-atexit-dropped": ("tests/helpers.py", "        atexit.register(_remove)\n", "        pass\n"),
    "ci2-private-root-chmod-dir": ("tests/helpers.py", "os.chmod(os.path.dirname(path), 0o700)", "os.chmod(os.path.dirname(path), 0o500)"),
    "ci2-private-root-first-call": ("tests/helpers.py", "    if not holder:\n", "    if holder:\n"),
    "ci2-private-root-holder-append": ("tests/helpers.py", "        holder.append(root)\n", "        pass\n"),
    "ci2-private-root-prefix-arg": ("tests/helpers.py", "tempfile.mkdtemp(prefix=prefix)", "tempfile.mkdtemp()"),
    "ci2-private-root-realpath-dropped": ("tests/helpers.py", "root = os.path.realpath(tempfile.mkdtemp(prefix=prefix))", "root = tempfile.mkdtemp(prefix=prefix)"),
    "ci2-private-root-rmtree-onerror": ("tests/helpers.py", "shutil.rmtree(root, onerror=_writable)", "shutil.rmtree(root, ignore_errors=True)"),
    "ci2-template-lock-null": ("tests/helpers.py", "_TEMPLATE_LOCK = threading.Lock()", "_TEMPLATE_LOCK = contextlib.nullcontext()"),
    "ci2-template-root-holder": ("tests/helpers.py", "_private_root(_TEMPLATE_ROOT, \"sd-fixture-template-\")", "_private_root(_HISTORY_ROOT, \"sd-fixture-template-\")"),
    "ci2-template-root-initial": ("tests/helpers.py", "_TEMPLATE_ROOT: list = []", "_TEMPLATE_ROOT: list = [None]"),
    "ci2-template-root-prefix": ("tests/helpers.py", "_private_root(_TEMPLATE_ROOT, \"sd-fixture-template-\")", "_private_root(_TEMPLATE_ROOT, \"sd-fixture-templat-\")"),
    "ci2-umask-lock-null": ("tests/helpers.py", "_UMASK_LOCK = threading.Lock()", "_UMASK_LOCK = contextlib.nullcontext()"),
    "ci2-umask-restore-dropped": ("tests/helpers.py", "        os.umask(old)\n", "        pass\n"),
    "ci2-umask-returns-constant": ("tests/helpers.py", "        os.umask(old)\n    return old\n", "        os.umask(old)\n    return 0o022\n"),
    "ci2-user-files-absent-slow": ("tests/helpers.py", "        except FileNotFoundError:\n            continue\n", "        except FileNotFoundError:\n            return False\n"),
    "ci2-user-files-always-slow": ("tests/helpers.py", "and _user_git_files_absent()", "and False"),
    "ci2-user-files-attributes-name": ("tests/helpers.py", "\"/.config/git/attributes\")", "\"\")"),
    "ci2-user-files-final-slow": ("tests/helpers.py", "        return False\n    return True\n\n\ndef commit_all", "        return False\n    return False\n\n\ndef commit_all"),
    "ci2-user-files-home-unset-slow": ("tests/helpers.py", "    if home is None:\n        return True\n", "    if home is None:\n        return False\n"),
    "ci2-user-files-ignore-name": ("tests/helpers.py", "(\"/.config/git/ignore\", ", "(\"\", "),
    "ci2-user-files-isabs-arg": ("tests/helpers.py", "if not os.path.isabs(home):", "if not os.path.isabs(\"\"):"),
    "ci2-user-files-xdg-always": ("tests/helpers.py", "if \"XDG_CONFIG_HOME\" in os.environ:", "if True:"),
}
KILL = {
    "ci2-ch-always-slow": ("tests.test_helpers_fixture",),
    "ci2-ch-build-in-dest": ("tests.test_helpers_fixture",),
    "ci2-ch-build-msg-actual": ("tests.test_helpers_fixture",),
    "ci2-ch-build-raise-class": ("tests.test_helpers_fixture",),
    "ci2-ch-copy-file-follows": ("tests.test_helpers_fixture",),
    "ci2-ch-copy-file-times": ("tests.test_helpers_fixture",),
    "ci2-ch-copy-first-name-only": ("tests.test_helpers_fixture",),
    "ci2-ch-copy-isdir-always": ("tests.test_helpers_fixture",),
    "ci2-ch-copy-symlinks": ("tests.test_helpers_fixture",),
    "ci2-ch-dest-name": ("tests.test_helpers_fixture",),
    "ci2-ch-facts-index": ("tests.test_helpers_fixture",),
    "ci2-ch-facts-shared": ("tests.test_helpers_fixture",),
    "ci2-ch-histories-get": ("tests.test_helpers_fixture",),
    "ci2-ch-histories-stored": ("tests.test_helpers_fixture",),
    "ci2-ch-hit-check": ("tests.test_helpers_fixture",),
    "ci2-ch-key-git-dropped": ("tests.test_helpers_fixture",),
    "ci2-ch-key-git-unsorted": ("tests.test_helpers_fixture",),
    "ci2-ch-key-git-values-dropped": ("tests.test_helpers_fixture",),
    "ci2-ch-key-key-dropped": ("tests.test_helpers_fixture",),
    "ci2-ch-key-msg-actual": ("tests.test_helpers_fixture",),
    "ci2-ch-key-path-dropped": ("tests.test_helpers_fixture",),
    "ci2-ch-key-raise-class": ("tests.test_helpers_fixture",),
    "ci2-ch-key-umask-dropped": ("tests.test_helpers_fixture",),
    "ci2-ch-mkdtemp-dir": ("tests.test_helpers_fixture",),
    "ci2-ch-overlap-always": ("tests.test_helpers_fixture",),
    "ci2-ch-overlap-raise-class": ("tests.test_helpers_fixture",),
    "ci2-ch-slow-facts": ("tests.test_helpers_fixture",),
    "ci2-exact-raises-valueerror": ("tests.test_helpers_fixture",),
    "ci2-fast-path-dev-always-slow": ("tests.test_helpers_fixture",),
    "ci2-fast-path-dir-always-slow": ("tests.test_helpers_fixture",),
    "ci2-fast-path-env-always-slow": ("tests.test_helpers_fixture",),
    "ci2-fast-path-oserror-class": ("tests.test_helpers_fixture",),
    "ci2-fast-path-path-always-slow": ("tests.test_helpers_fixture",),
    "ci2-fast-path-path-isabs-arg": ("tests.test_helpers_fixture",),
    "ci2-fast-path-path-name": ("tests.test_helpers_fixture",),
    "ci2-fast-path-shaping-always-slow": ("tests.test_helpers_fixture",),
    "ci2-git-arg-name": ("tests.test_helpers_fixture",),
    "ci2-git-check-name": ("tests.test_helpers_fixture",),
    "ci2-git-env-key-name": ("tests.test_helpers_fixture",),
    "ci2-git-env-name": ("tests.test_helpers_fixture",),
    "ci2-git-env-value-name": ("tests.test_helpers_fixture",),
    "ci2-git-optional-locks-after-env": ("tests.test_helpers_fixture",),
    "ci2-git-optional-locks-key": ("tests.test_helpers_fixture",),
    "ci2-git-optional-locks-removed": ("tests.test_helpers_fixture",),
    "ci2-git-optional-locks-value": ("tests.test_helpers_fixture",),
    "ci2-git-root-name": ("tests.test_helpers_fixture",),
    "ci2-history-root-initial": ("tests.test_helpers_fixture",),
    "ci2-history-root-prefix": ("tests.test_helpers_fixture",),
    "ci2-isolated-global-key": ("tests.test_helpers_fixture",),
    "ci2-isolated-global-value": ("tests.test_helpers_fixture",),
    "ci2-isolated-nosystem-key": ("tests.test_helpers_fixture",),
    "ci2-isolated-nosystem-value": ("tests.test_helpers_fixture",),
    "ci2-key-ok-str-dropped": ("tests.test_helpers_fixture",),
    "ci2-key-ok-tuple-only-empty": ("tests.test_helpers_fixture",),
    "ci2-make-repo-always-slow": ("tests.test_helpers_fixture",),
    "ci2-make-repo-config-name": ("tests.test_helpers_fixture",),
    "ci2-make-repo-copy-names": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-git-dropped": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-git-unsorted": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-git-values-dropped": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-path-dropped": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-text-dropped": ("tests.test_helpers_fixture",),
    "ci2-make-repo-key-umask-dropped": ("tests.test_helpers_fixture",),
    "ci2-make-repo-overlap-always": ("tests.test_helpers_fixture",),
    "ci2-make-repo-overlap-raise-class": ("tests.test_helpers_fixture",),
    "ci2-make-repo-returns-template": ("tests.test_helpers_fixture",),
    "ci2-make-repo-slow-config": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-check": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-config": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-get": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-mkdtemp-dir-missing": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-name-reused": ("tests.test_helpers_fixture",),
    "ci2-make-repo-template-stored": ("tests.test_helpers_fixture",),
    "ci2-make-repo-text-default": ("tests.test_helpers_fixture",),
    "ci2-make-repo-text-none-case": ("tests.test_helpers_fixture",),
    "ci2-make-repo-tmp-name": ("tests.test_helpers_fixture",),
    "ci2-overlaps-above-prefix": ("tests.test_helpers_fixture",),
    "ci2-overlaps-below-prefix": ("tests.test_helpers_fixture",),
    "ci2-overlaps-eq-le": ("tests.test_helpers_fixture",),
    "ci2-private-root-atexit-dropped": ("tests.test_helpers_fixture",),
    "ci2-private-root-chmod-dir": ("tests.test_helpers_fixture",),
    "ci2-private-root-first-call": ("tests.test_helpers_fixture",),
    "ci2-private-root-holder-append": ("tests.test_helpers_fixture",),
    "ci2-private-root-prefix-arg": ("tests.test_helpers_fixture",),
    "ci2-private-root-realpath-dropped": ("tests.test_helpers_fixture",),
    "ci2-private-root-rmtree-onerror": ("tests.test_helpers_fixture",),
    "ci2-template-lock-null": ("tests.test_helpers_fixture",),
    "ci2-template-root-holder": ("tests.test_helpers_fixture",),
    "ci2-template-root-initial": ("tests.test_helpers_fixture",),
    "ci2-template-root-prefix": ("tests.test_helpers_fixture",),
    "ci2-umask-lock-null": ("tests.test_helpers_fixture",),
    "ci2-umask-restore-dropped": ("tests.test_helpers_fixture",),
    "ci2-umask-returns-constant": ("tests.test_helpers_fixture",),
    "ci2-user-files-absent-slow": ("tests.test_helpers_fixture",),
    "ci2-user-files-always-slow": ("tests.test_helpers_fixture",),
    "ci2-user-files-attributes-name": ("tests.test_helpers_fixture",),
    "ci2-user-files-final-slow": ("tests.test_helpers_fixture",),
    "ci2-user-files-home-unset-slow": ("tests.test_helpers_fixture",),
    "ci2-user-files-ignore-name": ("tests.test_helpers_fixture",),
    "ci2-user-files-isabs-arg": ("tests.test_helpers_fixture",),
    "ci2-user-files-xdg-always": ("tests.test_helpers_fixture",),
}
