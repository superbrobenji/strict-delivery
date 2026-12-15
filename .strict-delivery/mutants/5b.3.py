M = {}
KILL = {}
GUARD = ()
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 66 ids before, 58 kept, 8 dropped, 56 on a guard condition (GUARD; 57 since 5b.3-F added 5b.3-fix-5-S15, F-20261204-r549)
# dropped 5b.3-fix-4-P11: planted-bug-drops.txt: mutated file byte-identical to 5b.3.py/5b.3-fix-2-N1, same KILL (dup-mutation: gates/lib/tipread.py:47)
# dropped 5b.3-fix-5-S21: planted-bug-drops.txt: mutated file byte-identical to 5b.3.py/5b.3-fix-4-P1, same KILL (dup-mutation: gates/lib/tipread.py:79)
# dropped 5b.3-fix-5-S8: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-5-S9) at gates/lib/tipread.py:52
# dropped 5b.3-fix-6-T1: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-6-T2) at gates/lib/tipread.py:53
# dropped 5b.3-fix-6-T3: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-6-T2) at gates/lib/tipread.py:53
# dropped 5b.3-fix-6-T4: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-6-T2) at gates/lib/tipread.py:53
# dropped 5b.3-fix-6-T5: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-6-T2) at gates/lib/tipread.py:53
# dropped 5b.3-fix-6b-T6: V2-65 cut 4 (operand enumerated by tests.test_tipread.GeneratedPaths.test_generated_paths; kept 5b.3-fix-6-T2) at gates/lib/tipread.py:53
# dropped 5b.3-fix-1c-F10: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-1c-F11: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-1c-F12a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-1c-F12b: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-1c-F13a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-1c-F13b: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-1c-F14: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-1c-F9: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N1: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N10a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N10b: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N10c: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N11: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N1b: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N5a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N5b: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N6a: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N6b: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N7a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N7b: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N7c: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N7d: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N7e: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N7f: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N8a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N8b: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-2-N9a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-2-N9b: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P1: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-4-P13a: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P13b: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P14: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P15: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-4-P16: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P17: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P18: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P4: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-4-P6: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P8: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-4-P9: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S1: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S13: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S15: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S17: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S18: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S19: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S2: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S20: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S22: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S23: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-5-S24: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S25: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S3: proven e8a238e6, owner 3b / V2-64
# dropped 5b.3-fix-5-S5: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S6: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S7: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-5-S9: proven 78ff3181, owner 3b / V2-64
# dropped 5b.3-fix-6-T2: proven 78ff3181, owner 3b / V2-64
