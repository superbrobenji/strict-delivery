M = {
    # dropped cimut5-parse-workers-key: stream-common 84 rule 1 (same expression as parse-default-workers: one id per condition)
    # dropped cimut5-failure-signal-sign: stream-common 84 rule 1 (same message as failure-signal-message: one id per message)
    # dropped cimut5-workers-env-name: stream-common 84 rule 1 (same line as workers-env-value: one id per condition)
    # dropped cimut5-workers-header-total: stream-common 84 rule 1 (same message as workers-header: one id per message)
    # dropped cimut5-workers-header-join: stream-common 84 rule 1 (same message as workers-header: one id per message)
    # dropped cimut5-workers-newline-or: stream-common 84 rule 1 (non-guard formatting condition: kept workers-newline-empty only)
    # dropped cimut5-workers-newline-end: stream-common 84 rule 1 (non-guard formatting condition: kept workers-newline-empty only)
    # dropped cimut5-workers-failed-stream: stream-common 84 rule 1 (same message as workers-failed-message: one id per message)
    # dropped cimut5-workers-env-unused: stream-common 84 rule 1 (argument of the Popen call: one id per call, kept workers-stderr)
    # dropped cimut5-workers-cwd: stream-common 84 rule 1 (argument of the Popen call: one id per call, kept workers-stderr)
    # dropped cimut5-workers-verbose: stream-common 84 rule 1 (element of the command list: one id per condition, kept workers-module)
    # dropped cimut5-main-workers-weights: stream-common 84 rule 1 (argument of the run_parallel call: one id per call, kept main-workers-min)
    # dropped cimut5-main-parallel-parent: stream-common 84 rule 1 (argument of the run_parallel call: one id per call, kept main-workers-min)
    # dropped cimut5-ran-singular: stream-common 84 rule 1 (one regex, one condition: kept ran-line-start)
    # dropped cimut5-ran-digits: stream-common 84 rule 1 (one regex, one condition: kept ran-line-start)
    # dropped cimut5-main-workers-two: stream-common 84 rule 2 (a comparison keeps only its boundary variant (!= for ==): kept main-workers-one)
    'cimut5-workers-env-copy': ('tests/ci_shards.py', 'env = dict(os.environ)\n', 'env = dict()\n'),
    'cimut5-workers-env-value': ('tests/ci_shards.py', 'env["PYTHONDONTWRITEBYTECODE"] = "1"', 'env["PYTHONDONTWRITEBYTECODE"] = "0"'),
    'cimut5-workers-module': ('tests/ci_shards.py', '["%s.%s" % (package, name) for name in group]', '["%s.%s" % (package, name) for name in group[:1]]'),
    'cimut5-main-workers-one': ('tests/ci_shards.py', '    if workers == 1:\n', '    if workers != 1:\n'),
    'cimut5-main-workers-min': ('tests/ci_shards.py', 'min(workers, len(mine))', 'max(workers, len(mine))'),
    # equivalent, not run: cimut5-main-workers-le: parse() returns at least 1, so `<= 1` and `== 1` select the same runs
    # equivalent, not run: cimut5-failure-exit-gt: a negative code returned two lines above, so `> 0` and `!= 0` select the same codes
}
KILL = {
    'cimut5-workers-env-copy': ('tests.test_ci_shards',),
    'cimut5-workers-env-value': ('tests.test_ci_shards',),
    'cimut5-workers-module': ('tests.test_ci_shards',),
    'cimut5-main-workers-one': ('tests.test_ci_shards',),
    'cimut5-main-workers-min': ('tests.test_ci_shards',),
}
GUARD = ()
# dropped cimut5-bytes-per-second: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-exit: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-exit-message: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-failure-no-ran: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-not-started: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-not-started-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-ran-below-two: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-ran-below-zero: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-ran-first: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-failure-ran-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-ran-or: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-signal-below: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-signal-le: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-failure-signal-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-limit-index: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-limit-shards: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-limit-workers-down: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-limit-workers-up: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-main-root-none: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-main-run-names: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-main-seam-message: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-main-seam-type: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-module-name-dot: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-module-name-prefix: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-number-above-ge: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-above-plus: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-high: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-no-match: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-or: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-number-unknown-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-number-unknown-option: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-options-no-workers: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-parse-default-workers: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-parse-required: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-ran-line-start: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-seam-no-builtin: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-seam-no-function: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-text-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-text-not-str: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-texts-any: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-texts-item-not-str: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-texts-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-texts-not-list: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-texts-or: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-usage: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-weight-checkpoint: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-empty-group: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-failed-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-group-any: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-group-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-group-not-list: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-group-or: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-groups-any: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-groups-message: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-groups-not-list: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-groups-or: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-header: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-name-match: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-newline-empty: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-no-groups: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-no-groups-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-not-started: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-number-from: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-package-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-package-name: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-print-order: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-reason: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-result: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-seek: proven e8a238e6, owner 3b / V2-64
# dropped cimut5-workers-start-message: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-stderr: proven 5eaa641b, owner 3b / V2-64
# dropped cimut5-workers-verdict-stream: proven e8a238e6, owner 3b / V2-64
