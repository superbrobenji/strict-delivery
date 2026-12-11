# Measured seconds per test module and interpreter, written by `python -m tests.ci_shards record`.
# Literals only: WEIGHTS is {interpreter: {module: seconds}}; PROVISIONAL is {} right after a record.
# Source: none yet; Task CI30.3b fills this from main's push run with `record`.
WEIGHTS = {
    "3.9": {},
    "3.13": {},
}
PROVISIONAL = {}
