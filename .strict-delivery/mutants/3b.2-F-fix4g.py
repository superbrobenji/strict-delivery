# Task 3b.2-F fix round 4, group G (stream bash, hooks controller 20, implementer hk20-fxg; review 4D1 F1, F2): the planted bugs
# of gates/lib/gitinfo.py's `_empty_root_not_top` (5243b9a): each operand of its one condition, and each of the seven decorator
# lines (a call that raises the refusal: a guard statement under the 21:39 reading). CImut format (tests/ci_mutants.py
# docstring): M, KILL, GUARD (every id). The old text of each id occurs once at 5243b9a and differs from its new text; every id is
# unique across the tables. Killing tests (tests/test_gitinfo.py ExactRootTypeTest): FXG-1 test_ET_other_types (the str subclass
# of ""); FXG-2 every test_ET_<fn>_exact_str; FXG-3..FXG-9 test_ET_<fn>_empty of that function (the text "root must be a
# string" comes back from `_need_root`).
M = {
    "FXG-1": ("gates/lib/gitinfo.py", '        if type(root) is str and root == "":\n', '        if root == "":\n'),
    "FXG-2": ("gates/lib/gitinfo.py", '        if type(root) is str and root == "":\n', '        if type(root) is str:\n'),
    "FXG-3": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef toplevel(", "def toplevel("),
    "FXG-4": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef head_sha(", "def head_sha("),
    "FXG-5": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef tracked_files(", "def tracked_files("),
    "FXG-6": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef user_email(", "def user_email("),
    "FXG-7": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef unstaged_paths(", "def unstaged_paths("),
    "FXG-8": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef flagged_paths(", "def flagged_paths("),
    "FXG-9": ("gates/lib/gitinfo.py", "@_empty_root_not_top\ndef hooks_dir(", "def hooks_dir("),
}
KILL = {
    "FXG-1": ("tests.test_gitinfo",),
    "FXG-2": ("tests.test_gitinfo",),
    "FXG-3": ("tests.test_gitinfo",),
    "FXG-4": ("tests.test_gitinfo",),
    "FXG-5": ("tests.test_gitinfo",),
    "FXG-6": ("tests.test_gitinfo",),
    "FXG-7": ("tests.test_gitinfo",),
    "FXG-8": ("tests.test_gitinfo",),
    "FXG-9": ("tests.test_gitinfo",),
}
GUARD = ("FXG-1", "FXG-2", "FXG-3", "FXG-4", "FXG-5", "FXG-6", "FXG-7", "FXG-8", "FXG-9")
