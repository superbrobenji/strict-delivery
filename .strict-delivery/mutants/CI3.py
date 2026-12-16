M = {}
KILL = {}
GUARD = ()
# V2-65 trim (CImut T4, owner cuts 1, 2, 4 and 5 and the planted-bug drops list): 2 ids before, 1 kept, 1 dropped, 1 on a guard condition (GUARD)
# dropped ci3-survived: planted-bug-drops.txt: the change is inside a comment: no behaviour reads it (equivalent: tests/ci_shards.py:51)
# dropped ci3-killed: proven e8a238e6, owner 3b / V2-64
