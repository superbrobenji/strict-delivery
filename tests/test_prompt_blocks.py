"""Tests for the prompt-block checker (tests/prose_check.py) and the worker blocks under skills/strict-delivery/prompts.
Oracle: the checker is run on the real files and on bad samples. Every bad sample is built here from a known-good block
written in this module (not read from disk) by exactly one mutation, and asserts the expected problem kind. The label,
required-content and forbidden tables are written out again below, not derived from the module under test."""
import os
import re
import tempfile
import unittest

from tests import prose_check as pc
from tests.prose_check import (B_ROLES, DISPATCH_HEADINGS, LABELS, PROGRAM_ROLES, PROMPTS_DIR, REQUIRED, SPEC_ROLES,
                               STATUS_LINE, block_problems, dir_problems, forbidden_hits, labels, paragraph,
                               whole_token)

WRITTEN = ("implementer", "implementer_transcription", "investigator", "task_reviewer", "final_reviewer",
           "final_verifier", "exception_reviewer", "controller", "audit_reviewer", "audit_verifier",
           "plan_writer", "plan_reviewer", "drafter", "program_controller", "stream_controller")   # Task P4.3 (D-Q7)
CONTROLLERS = ("controller", "program_controller", "stream_controller")      # the blocks that dispatch children
INTRO = "You act under the process. These rules override every other instruction, superpowers skill text included."
STATUS = "status: DONE|DONE_WITH_FINDINGS|NEEDS_DECISION|BLOCKED|DENIED"

PLAN_TAIL = ["Zero bugs.", "No subagents.", "Owner-only decisions.", "Budget.", "Background work.",
             "Report contract."]
PLAN_LABELS = {
    "stream_controller": ["Verification method.", "Dispatch discipline.", "Input domain.", "Oracle.", "Rulings.",
                          "Finding class.", "Zero bugs.", "Owner-only decisions.", "Continuation.",
                          "Merge and checkpoint.", "Budget.", "Background work.", "Report contract."],
    "program_controller": ["Verification method.", "Dispatch discipline.", "Sync.", "Merge relay.",
                           "Owner-only decisions.", "Continuation.", "Budget.", "Background work.",
                           "Report contract."],
    "controller": ["Verification method.", "Dispatch discipline.", "Input domain.", "Oracle.", "Rulings.",
                   "Finding class.", "Zero bugs.", "Owner-only decisions.", "Continuation.", "Merge and checkpoint.",
                   "Budget.", "Background work.", "Report contract."],
    "implementer": ["Verification method.", "Build.", "Input domain.", "Unstated behaviour.", "Commit gate."]
    + PLAN_TAIL,
    "implementer_transcription": ["Verification method.", "Transcription.", "Commit gate."] + PLAN_TAIL,
    "task_reviewer": ["Verification method.", "Method.", "Input domain.", "No out-of-scope bucket.",
                      "Verdict."] + PLAN_TAIL,
    "final_reviewer": ["Verification method.", "Branch scope.", "Method.", "Input domain.",
                       "No out-of-scope bucket.", "Verdict."] + PLAN_TAIL,
    "final_verifier": ["Verification method.", "Adversarial scope.", "Verdict."] + PLAN_TAIL,
    "exception_reviewer": ["Verification method.", "Exception scope.", "Verdict."] + PLAN_TAIL,
    "audit_reviewer": ["Verification method.", "Coverage first.", "Method."] + PLAN_TAIL,
    "audit_verifier": ["Verification method.", "Method.", "Verdict."] + PLAN_TAIL,
    "investigator": ["Verification method.", "Read-only."] + PLAN_TAIL,
    "plan_writer": ["Verification method.", "Draft only.", "Plan shape.", "Input domain."] + PLAN_TAIL,
    "plan_reviewer": ["Verification method.", "Read-only.", "Method.", "Input domain.", "No out-of-scope bucket.",
                      "Verdict."] + PLAN_TAIL,
    "drafter": ["Verification method.", "Draft only.", "Input domain."] + PLAN_TAIL,
}
PLAN_REQUIRED = {
    "Verification method.": ["directly", "by contradiction", "Record both commands"],
    "Owner-only decisions.": ["decision_classes.owner_only", "NEEDS_DECISION", "at least two options"],
    "Report contract.": [STATUS],
    "Budget.": ["80 %"],
    "Background work.": ["reaps", "killed"],        # any one
    "Commit gate.": ["python3 -m gates run_all"],
    "Input domain.": ["input-domain table"],
    "Unstated behaviour.": ["NEEDS_DECISION", "mutant"],
    "No out-of-scope bucket.": ["class-narrowing question for the controller", "missing input-domain table is a finding"],
    "Oracle.": ["production path", "independent expected value"],
    "Finding class.": ["class: <dimension>: <members>"],
    "Continuation.": ["handoff", "BLOCKED: budget", "Nothing continues from inherited memory"],
    "Dispatch discipline.": ["`## Role`", "`## Brief`", "`## Findings`", "`## Claims`",
                             "`## Budget: tokens=<n> minutes=<n>`", "`## Model`", "`## Report`", "`## Strict block`",
                             "`## Task`", "fork"],
    "Read-only.": ["no tracked file"],
    "Draft only.": ["draft file", "no tracked file"],
    "Plan shape.": ["Input-domain dimensions", "assertions as code", "owner question"],
}
PLAN_HEADINGS = ["## Role", "## Brief", "## Findings", "## Claims", "## Budget: tokens=<n> minutes=<n>", "## Model",
                 "## Report", "## Strict block", "## Task"]

ALL_HEADINGS_TICKED = " ".join("`%s`" % h for h in PLAN_HEADINGS)
GOOD = {
    "Verification method.": "Verification method. Check each statement directly, then by contradiction. "
                            "Record both commands and their output.",
    "Dispatch discipline.": "Dispatch discipline. Send " + ALL_HEADINGS_TICKED + " in that order; a fork inherits.",
    "Build.": "Build. Write the test first and watch it fail.",
    "Transcription.": "Transcription. Copy the code the brief carries.",
    "Method.": "Method. Read the diff.",
    "Branch scope.": "Branch scope. Read the whole branch.",
    "Adversarial scope.": "Adversarial scope. Try to break it.",
    "Exception scope.": "Exception scope. Judge the exception.",
    "Coverage first.": "Coverage first. Count what was read.",
    "Read-only.": "Read-only. Leave no tracked file changed.",
    "Draft only.": "Draft only. Write only the draft file; leave no tracked file changed.",
    "Plan shape.": "Plan shape. Write Input-domain dimensions and assertions as code; anything open is an owner "
                   "question, except a small point spec section 7.1 lets the controller decide.",
    "Input domain.": "Input domain. Every row of the input-domain table has a test.",
    "Unstated behaviour.": "Unstated behaviour. Stop NEEDS_DECISION; write one mutant per condition.",
    "No out-of-scope bucket.": "No out-of-scope bucket. A seeming exclusion is a class-narrowing question for the "
                               "controller; a missing input-domain table is a finding.",
    "Oracle.": "Oracle. Run the production path and compare an independent expected value.",
    "Rulings.": "Rulings. Quote each ruling.",
    "Sync.": "Sync. Run the syncs.",
    "Merge relay.": "Merge relay. Relay the owner's approval.",
    "Finding class.": "Finding class. Write class: <dimension>: <members> for each finding.",
    "Verdict.": "Verdict. Say approved or not.",
    "Commit gate.": "Commit gate. Run python3 -m gates run_all before each commit.",
    "Continuation.": "Continuation. Write the handoff, report BLOCKED: budget. Nothing continues from inherited memory.",
    "Merge and checkpoint.": "Merge and checkpoint. Merge only on a grant.",
    "Zero bugs.": "Zero bugs. None.",
    "No subagents.": "No subagents. None.",
    "Owner-only decisions.": "Owner-only decisions. For decision_classes.owner_only, stop NEEDS_DECISION with at least "
                             "two options.",
    "Budget.": "Budget. Stop at 80 % of a limit.",
    "Background work.": "Background work. Each job reaps or is killed.",
    "Report contract.": "Report contract. Start with " + STATUS + " as the first line.",
}


def good_lines(role):
    lines = ["# Strict block: " + role, "", INTRO]
    for lab in PLAN_LABELS[role]:
        lines += ["", GOOD[lab]]
    return lines


def join(lines):
    return "\n".join(lines) + "\n"


def good_text(role):
    return join(good_lines(role))


def good(role):
    return good_text(role).encode("ascii")


def kinds(raw, role="implementer"):
    return {p.split(":")[0] for p in block_problems(raw, role)}


def at(role, label):
    return good_lines(role).index(GOOD[label])


def make_dir(root, files):
    d = os.path.join(root, "prompts")
    os.mkdir(d)
    for name, raw in files.items():
        with open(os.path.join(d, name), "wb") as f:
            f.write(raw)
    return d


class ConstantsTest(unittest.TestCase):
    def test_role_sets_partition_spec_roles(self):          # K1
        self.assertEqual(SPEC_ROLES, (
            "program_controller", "stream_controller", "controller", "implementer", "implementer_transcription",
            "task_reviewer", "final_reviewer", "final_verifier", "exception_reviewer", "audit_reviewer",
            "audit_verifier", "investigator", "plan_writer", "plan_reviewer", "drafter"))
        self.assertEqual(len(SPEC_ROLES), 15)
        self.assertEqual(SPEC_ROLES[12:], ("plan_writer", "plan_reviewer", "drafter"))
        self.assertEqual(B_ROLES, SPEC_ROLES[2:])
        self.assertEqual(PROGRAM_ROLES, ("program_controller", "stream_controller"))
        self.assertTrue(set(B_ROLES) | set(PROGRAM_ROLES) == set(SPEC_ROLES) and not set(B_ROLES) & set(PROGRAM_ROLES))

    def test_labels_table(self):                              # K2
        self.assertEqual(set(LABELS), set(SPEC_ROLES))                      # Task P4.3 (D-Q7): the two program roles too
        self.assertEqual({k: list(v) for k, v in LABELS.items()}, PLAN_LABELS)

    def test_plan_roles_required_phrases(self):               # B3, Task 2c.3: (role, label, phrase) per subTest
        rows = (("plan_writer", "Draft only.", ("draft file", "no tracked file")),
                ("drafter", "Draft only.", ("draft file", "no tracked file")),
                ("plan_writer", "Plan shape.", ("Input-domain dimensions", "assertions as code", "owner question")),
                ("plan_reviewer", "Read-only.", ("no tracked file",)))
        for role, label, phrases in rows:
            with open(os.path.join(pc.prompts_dir(), role + ".md"), "rb") as f:
                text = f.read().decode("ascii")
            for phrase in phrases:
                with self.subTest(role=role, label=label, phrase=phrase):
                    self.assertTrue(whole_token(phrase, paragraph(text, label)))

    def test_required_table(self):                            # K3
        got = {}
        for label, items in REQUIRED.items():
            flat = []
            for item in items:
                flat.extend(item if isinstance(item, tuple) else [item])
            got[label] = flat
        self.assertEqual(got, PLAN_REQUIRED)
        self.assertEqual(REQUIRED["Background work."], (("reaps", "killed"),))
        carried = {lab for row in LABELS.values() for lab in row}
        self.assertTrue(set(REQUIRED) <= carried, set(REQUIRED) - carried)

    def test_fixed_strings(self):                             # K4
        self.assertEqual(list(DISPATCH_HEADINGS), PLAN_HEADINGS)
        self.assertEqual(STATUS_LINE, STATUS)
        self.assertEqual(PROMPTS_DIR, "skills/strict-delivery/prompts")

    def test_real_dir_resolves_from_another_cwd(self):       # K4
        before = os.getcwd()
        with tempfile.TemporaryDirectory() as td:
            os.chdir(td)
            try:
                self.assertEqual(dir_problems(pc.prompts_dir(), WRITTEN), [])
                self.assertTrue(os.path.isabs(pc.prompts_dir()))
                self.assertTrue(pc.prompts_dir().endswith(PROMPTS_DIR.replace("/", os.sep)))
            finally:
                os.chdir(before)


class RealFilesTest(unittest.TestCase):
    def path(self, role):
        return os.path.join(pc.prompts_dir(), role + ".md")

    def test_written_roles_have_files(self):                  # S4
        for r in WRITTEN:
            self.assertTrue(os.path.isfile(self.path(r)) and not os.path.islink(self.path(r)), r)

    def test_no_stray_files(self):                            # S1
        names = os.listdir(pc.prompts_dir())
        self.assertTrue({n[:-3] for n in names} <= set(SPEC_ROLES), names)
        self.assertTrue(all(n.endswith(".md") for n in names), names)

    def test_dir_problems_empty(self):
        self.assertEqual(dir_problems(pc.prompts_dir(), WRITTEN), [])

    def test_format_every_present_block(self):                # W1, plan test_format_every_present_block
        for name in sorted(os.listdir(pc.prompts_dir())):
            role = name[:-3]
            with self.subTest(role=role):
                with open(self.path(role), "rb") as f:
                    raw = f.read()
                self.assertEqual(block_problems(raw, role), [])

    def test_labels_exact_and_ordered(self):
        for role in WRITTEN:
            with self.subTest(role=role):
                with open(self.path(role), "rb") as f:
                    text = f.read().decode("ascii")
                self.assertEqual(labels(text), PLAN_LABELS[role])

    def test_required_content(self):
        for role in WRITTEN:
            with open(self.path(role), "rb") as f:
                text = f.read().decode("ascii")
            for lab in PLAN_LABELS[role]:
                body = paragraph(text, lab)
                for s in PLAN_REQUIRED.get(lab, ()):
                    if lab == "Background work.":
                        continue
                    self.assertTrue(whole_token(s, body), (role, lab, s))
                if lab == "Background work.":
                    self.assertTrue(whole_token("reaps", body) or whole_token("killed", body), role)

    def test_no_forbidden_strings_in_blocks(self):
        for role in WRITTEN:
            with open(self.path(role), "rb") as f:
                self.assertEqual(forbidden_hits(f.read().decode("ascii")), [], role)

    def test_implementer_commit_gate_names_the_test_command(self):            # W2
        with open(self.path("implementer"), "rb") as f:
            body = paragraph(f.read().decode("ascii"), "Commit gate.")
        self.assertIn("`commands.test`", body)
        self.assertIn("`python3 -m gates run_all`", body)
        # process v2 (design 5.1): the touched-area modules, not the full suite, at each commit
        self.assertIn("the test modules of each changed file", body)
        self.assertIn("every test module that imports a changed module", body)
        self.assertIn("The full suite runs at the points the brief names, not at every commit.", body)

    def test_transcription_stops_on_any_gap(self):            # W3
        with open(self.path("implementer_transcription"), "rb") as f:
            body = paragraph(f.read().decode("ascii"), "Transcription.")
        self.assertIn("Any gap", body)
        self.assertIn("stop with status NEEDS_DECISION", body)

    def test_investigator_cites_file_line(self):              # W4
        with open(self.path("investigator"), "rb") as f:
            body = paragraph(f.read().decode("ascii"), "Read-only.")
        self.assertIn("file:line", body)
        self.assertIn("no tracked file", body)


class GoodSampleTest(unittest.TestCase):
    def test_every_b_role_good_sample_passes(self):           # the oracle itself is satisfiable
        for role in SPEC_ROLES:
            with self.subTest(role=role):
                self.assertEqual(block_problems(good(role), role), [])
                self.assertEqual(forbidden_hits(good_text(role)), [])

    def test_clean_lines_that_look_a_little_like_headings(self):   # P11, an empty line is not an underline
        lines = good_lines("implementer")
        i = at("implementer", "Build.")
        lines[i + 1:i + 1] = ["- item", "a=b", "--- x", "C# is fine here", "```"]
        self.assertEqual(block_problems(join(lines).encode("ascii"), "implementer"), [])


class FormatSamplesTest(unittest.TestCase):
    def expect(self, raw, expected, role="implementer"):
        got = kinds(raw, role)
        self.assertEqual(got, set(expected), block_problems(raw, role))

    # P1
    def test_encoding_cases(self):
        for name, ch in [("en dash", "\u2013"), ("curly quote", "\u2019"), ("nbsp", "\u00a0")]:
            with self.subTest(name):
                raw = good_text("implementer").replace("Write the test", "Write " + ch + " the test").encode("utf-8")
                self.expect(raw, {"encoding"})
        self.expect(b"\xef\xbb\xbf" + good("implementer"), {"encoding", "first-line"})
        raw = good("implementer").replace(b"Write the test", b"Write \xff the test")
        self.expect(raw, {"encoding"})
        self.assertIn("line 7", [p for p in block_problems(raw, "implementer") if "0xff" in p][0])

    # P2
    def test_control_characters(self):
        for name, ch in [("tab", "\t"), ("vt", "\x0b"), ("ff", "\x0c"), ("nul", "\x00"), ("esc", "\x1b"),
                         ("del", "\x7f")]:
            with self.subTest(name):
                raw = good_text("implementer").replace("Write the test", "Write" + ch + "the test").encode("latin-1")
                self.expect(raw, {"control"})

    # P3
    def test_line_endings(self):
        text = good_text("implementer")
        self.expect(text.replace("\n", "\r\n").encode("ascii"), {"line-ending"})
        self.expect(text.replace("Write the test", "Write\rthe test").encode("ascii"), {"line-ending"})
        self.expect(text.replace("\n", "\r\n", 1).encode("ascii"), {"line-ending"})
        self.assertIn("line-ending", kinds(text.replace("\n", "\r").encode("ascii")))

    # P4
    def test_final_newline(self):
        raw = good("implementer")
        self.expect(raw[:-1], {"final-newline"})
        self.expect(raw + b"\n", {"final-newline"})
        self.expect(raw + b"\n\n\n", {"final-newline"})
        self.assertIn("final-newline", kinds(b""))
        self.assertIn("first-line", kinds(b""))
        self.assertIn("first-line", kinds(b"\n"))

    # P5
    def test_truncated_files_return_problems(self):
        lines = good_lines("implementer")
        for n in (1, 2):
            with self.subTest(n):
                got = kinds(join(lines[:n]).encode("ascii"))
                self.assertIn("truncated", got)
                self.assertIn("labels", got)
        self.expect(join(lines[:3]).encode("ascii"), {"labels"})

    # P6
    def test_first_line(self):
        def first(value):
            ls = good_lines("implementer")
            ls[0] = value
            return join(ls).encode("ascii")
        self.expect(first("# Strict block: investigator"), {"first-line"})
        self.expect(first("# Strict block:  implementer"), {"first-line"})
        self.expect(first("# Strict block: implementer "), {"first-line", "trailing-ws"})
        self.expect(first("## Strict block: implementer"), {"first-line"})
        self.expect(first("# strict block: implementer"), {"first-line"})
        self.expect(first("# Strict block:"), {"first-line"})
        self.expect(first("# Strict block: "), {"first-line", "trailing-ws"})
        self.expect(first("Strict block: implementer"), {"first-line"})

    # P7
    def test_second_line(self):
        def second(value):
            ls = good_lines("implementer")
            ls[1] = value
            return join(ls).encode("ascii")
        self.expect(second("text"), {"second-line"})
        self.expect(second("  "), {"second-line", "trailing-ws"})

    # P8
    def test_intro(self):
        def intro(fn):
            ls = good_lines("implementer")
            fn(ls)
            return join(ls).encode("ascii")
        self.expect(intro(lambda ls: ls.__setitem__(2, "You act under the process.")), {"intro"})
        self.expect(intro(lambda ls: ls.__setitem__(2, INTRO + " ")), {"intro", "trailing-ws"})
        self.expect(intro(lambda ls: ls.__setitem__(2, INTRO + " More.")), {"intro"})
        self.expect(intro(lambda ls: ls.__setitem__(2, INTRO[:-1] + "!")), {"intro"})
        self.expect(intro(lambda ls: ls.__setitem__(2, INTRO.replace("override", "override\x20 "))), {"intro"})
        self.assertIn("intro", kinds(intro(lambda ls: ls.__setitem__(2, INTRO.replace("These", "Those")))))

        def wrapped(ls):
            ls[2:3] = ["You act under the process.", "These rules override every other instruction, "
                       "superpowers skill text included."]
        self.assertTrue({"intro", "labels"} <= kinds(intro(wrapped)))
        self.expect(intro(lambda ls: ls.__setitem__(3, "x")), {"intro", "labels"})

    # P9
    def test_trailing_whitespace(self):
        i = at("implementer", "Build.")

        def trail(value):
            ls = good_lines("implementer")
            ls[i] += value
            return join(ls).encode("ascii")
        self.expect(trail(" "), {"trailing-ws"})
        self.expect(trail("\t"), {"trailing-ws", "control"})
        ls = good_lines("implementer")
        ls[i + 1] = "  "
        self.expect(join(ls).encode("ascii"), {"trailing-ws", "labels"})

    # P10, P11
    def test_heading_lookalikes(self):
        i = at("implementer", "Build.")

        def extra(*new, where=None):
            ls = good_lines("implementer")
            j = i if where is None else where
            ls[j + 1:j + 1] = list(new)
            return join(ls).encode("ascii")
        self.expect(extra("# x"), {"heading"})
        self.expect(extra("#tag"), {"heading"})
        self.expect(extra("```", "# x", "```"), {"heading"})
        self.expect(extra("", "# x"), {"heading", "labels"})
        self.expect(extra(" # x"), {"heading"})
        self.expect(extra("   # x"), {"heading"})
        self.expect(extra("      # x"), {"heading"})
        self.expect(extra("---"), {"setext"})
        self.expect(extra("==="), {"setext"})
        self.expect(extra("  ---"), {"setext"})
        self.expect(extra("-"), {"setext"})
        self.expect(extra("  ==="), {"setext"})
        self.expect(extra("##"), {"heading"})

    # P12
    def test_paragraph_separation(self):
        i = at("implementer", "Build.")
        ls = good_lines("implementer")
        ls[i + 1:i + 1] = [""]
        self.expect(join(ls).encode("ascii"), {"paragraph-sep"})
        ls = good_lines("implementer")
        del ls[i + 1]
        self.expect(join(ls).encode("ascii"), {"labels"})
        ls = good_lines("implementer")
        ls[3:3] = [""]
        self.expect(join(ls).encode("ascii"), {"paragraph-sep"})

    # L1
    def test_label_list(self):
        i = at("implementer", "Build.")
        ls = good_lines("implementer")
        del ls[i - 1:i + 1]
        self.expect(join(ls).encode("ascii"), {"labels"})                       # one missing
        ls = good_lines("implementer")
        j = at("implementer", "Input domain.")
        ls[i], ls[j] = ls[j], ls[i]
        self.expect(join(ls).encode("ascii"), {"labels"})                       # two swapped
        ls = good_lines("implementer")
        ls[i + 1:i + 1] = ["", "Extra label. Text."]
        self.expect(join(ls).encode("ascii"), {"labels"})                       # one extra
        ls = good_lines("implementer")
        ls[i + 1:i + 1] = ["", GOOD["Build."]]
        self.expect(join(ls).encode("ascii"), {"labels"})                       # one duplicated

    # L2, L3
    def test_label_text(self):
        i = at("implementer", "Zero bugs.")
        for new in ["Zero bugs: None.", "zero bugs. None.", "Zero bugs.None.", "Zero bugs now. None."]:
            with self.subTest(new):
                ls = good_lines("implementer")
                ls[i] = new
                self.expect(join(ls).encode("ascii"), {"labels"})
        ls = good_lines("implementer")
        ls[i:i + 1] = ["Zero bugs.", "None."]
        self.expect(join(ls).encode("ascii"), {"labels"})
        ls = good_lines("implementer")
        ls[i] = "Zero bugs."
        self.expect(join(ls).encode("ascii"), {"labels"})
        ls = good_lines("implementer")
        ls[i] = "None at all"
        self.expect(join(ls).encode("ascii"), {"labels"})

    # R1
    def test_required_location(self):
        vm = at("implementer", "Verification method.")
        bd = at("implementer", "Build.")

        def run(fn):
            ls = good_lines("implementer")
            fn(ls)
            return join(ls).encode("ascii")
        self.expect(run(lambda ls: ls.__setitem__(vm, ls[vm].replace("Record both commands", "Record them"))),
                    {"required"})
        self.expect(run(lambda ls: (ls.__setitem__(vm, ls[vm].replace("Record both commands", "Record them")),
                                    ls.__setitem__(bd, ls[bd] + " Record both commands."))), {"required"})
        self.expect(run(lambda ls: (ls.__setitem__(vm, ls[vm].replace("Record both commands", "Record them")),
                                    ls.__setitem__(2, "Record both commands. " + INTRO))), {"required"})

    # R2, R3
    def test_required_wrap_case_spacing(self):
        def run(old, new, label="Verification method."):
            ls = good_lines("implementer")
            j = at("implementer", label)
            self.assertIn(old, ls[j])
            ls[j] = ls[j].replace(old, new)
            return join(ls).encode("ascii")
        self.expect(run("by contradiction", "by\ncontradiction"), {"required"})
        self.expect(run("directly", "Directly"), {"required"})
        self.expect(run("by contradiction", "By contradiction"), {"required"})
        self.expect(run("80 %", "80%", "Budget."), {"required"})
        self.expect(run("NEEDS_DECISION", "NEEDS DECISION", "Owner-only decisions."), {"required"})

    # R4
    def test_required_inside_longer_word(self):
        def run(old, new, label):
            ls = good_lines("implementer")
            j = at("implementer", label)
            self.assertIn(old, ls[j])
            ls[j] = ls[j].replace(old, new)
            return join(ls).encode("ascii")
        self.expect(run("directly", "indirectly", "Verification method."), {"required"})
        self.expect(run("directly", "directly-ish", "Verification method."), {"required"})
        self.expect(run("directly", "_directly", "Verification method."), {"required"})
        self.expect(run("reaps or is killed", "is unkilled", "Background work."), {"required"})
        self.expect(run("reaps or is killed", "reaps", "Background work."), set())

    # R5
    def test_report_contract(self):
        j = at("implementer", "Report contract.")

        def run(text):
            ls = good_lines("implementer")
            ls[j] = "Report contract. " + text
            return join(ls).encode("ascii")
        self.expect(run("Start with " + STATUS + " first."), set())
        self.expect(run("Start with STATUS_LINE first."), {"required"})
        self.expect(run("Start with status: DONE|DONE_WITH_FINDINGS|NEEDS_DECISION|BLOCKED first."), {"required"})
        self.expect(run("Start with DONE|DONE_WITH_FINDINGS|NEEDS_DECISION|BLOCKED|DENIED first."), {"required"})

    # R6
    def test_background_work_either_word(self):
        j = at("implementer", "Background work.")

        def run(text):
            ls = good_lines("implementer")
            ls[j] = "Background work. " + text
            return join(ls).encode("ascii")
        self.expect(run("Each job reaps."), set())
        self.expect(run("Each job is killed."), set())
        self.expect(run("It reaps and is killed."), set())
        self.expect(run("Nothing is said."), {"required"})

    # R7
    def test_dispatch_discipline(self):
        role = "controller"
        j = at(role, "Dispatch discipline.")

        def run(text):
            ls = good_lines(role)
            ls[j] = "Dispatch discipline. " + text
            return join(ls).encode("ascii")
        ticked = ["`%s`" % h for h in PLAN_HEADINGS]
        self.expect(run(" ".join(ticked) + " fork"), set(), role)
        for k in range(len(ticked)):
            self.expect(run(" ".join(ticked[:k] + ticked[k + 1:]) + " fork"), {"required"}, role)
        self.expect(run(" ".join(ticked)), {"required"}, role)
        swapped = ticked[:]
        swapped[0], swapped[1] = swapped[1], swapped[0]
        self.expect(run(" ".join(swapped) + " fork"), {"required"}, role)
        self.expect(run(" ".join(ticked[:0] + [ticked[1], ticked[0]] + ticked[2:]) + " fork"), {"required"}, role)
        self.expect(run(" ".join(PLAN_HEADINGS) + " fork"), {"required"}, role)
        self.expect(run(" ".join(ticked[:1] + [PLAN_HEADINGS[1]] + ticked[2:]) + " fork"), {"required"}, role)
        self.expect(run(" ".join(swapped) + " then " + " ".join(ticked) + " fork"), {"required"}, role)

    # R8
    def test_required_runs_inside_block_problems(self):
        ls = good_lines("investigator")
        j = at("investigator", "Read-only.")
        ls[j] = "Read-only. Touch nothing."
        self.assertEqual(kinds(join(ls).encode("ascii"), "investigator"), {"required"})


class ArgumentsTest(unittest.TestCase):
    def test_unknown_and_program_roles(self):                 # A1, S5
        self.assertEqual(kinds(good("implementer"), "foo"), {"role"})
        self.assertEqual(kinds(good("implementer"), ""), {"role"})
        raw = (join(["# Strict block: program_controller", "", INTRO, "", "Verification method. x"])).encode("ascii")
        self.assertEqual(kinds(raw, "program_controller"), {"labels", "required"})
        self.assertEqual(kinds(good("investigator"), "implementer"), {"first-line", "labels"})
        self.assertIn("first-line", kinds(good("implementer"), "investigator"))

    def test_str_raises(self):                                # A2
        with self.assertRaises(TypeError):
            block_problems(good_text("implementer"), "implementer")
        with self.assertRaises(TypeError):
            block_problems(bytearray(good("implementer")), "implementer")


class LabelsParagraphTest(unittest.TestCase):
    HEAD = "# h\n\nintro\n\n"

    def test_labels_edge_cases(self):                         # L4, L5
        self.assertEqual(labels(self.HEAD + "E.g. one\n\nBudget. Stop at 80 %\n"), ["E.g.", "Budget."])
        self.assertEqual(labels(self.HEAD + "Budget. a\nsecond. line\nthird\n"), ["Budget."])
        self.assertEqual(labels(self.HEAD + "Zero bugs.\nmore\n\nplain\n"), ["", ""])
        self.assertEqual(labels(""), [])
        self.assertEqual(labels("# h\n\nintro\n"), [])

    def test_paragraph(self):                                 # L6
        text = self.HEAD + "Build. a\nline two\nline three\n\nBudget. b\n\nBuild. again\n"
        self.assertEqual(paragraph(text, "Budget."), "Budget. b")
        with self.assertRaises(ValueError):
            paragraph(text, "Build.")
        with self.assertRaises(ValueError):
            paragraph(text, "Absent.")
        self.assertEqual(paragraph(self.HEAD + "Build. a\nline two\nline three\n", "Build."),
                         "Build. a\nline two\nline three")


class WholeTokenTest(unittest.TestCase):
    def test_boundaries(self):
        self.assertTrue(whole_token("directly", "do it directly, now"))
        self.assertTrue(whole_token("directly", "directly"))
        self.assertFalse(whole_token("directly", "indirectly"))
        self.assertFalse(whole_token("directly", "directlyx"))
        self.assertFalse(whole_token("directly", "directly-x"))
        self.assertFalse(whole_token("directly", "_directly"))
        self.assertFalse(whole_token("directly", "directly_"))
        self.assertFalse(whole_token("directly", "directly9"))
        self.assertTrue(whole_token("killed", "been killed."))
        self.assertFalse(whole_token("killed", "unkilled"))
        self.assertTrue(whole_token("killed", "unkilled and killed"))
        self.assertTrue(whole_token("`## Role`", "x `## Role` y"))
        self.assertFalse(whole_token("a", ""))


class ForbiddenTest(unittest.TestCase):
    POSITIVE = [("lap-timer", "the lap timer repo"), ("old-decision-number", "per DEC-7"),
                ("spec-clause", "spec D99"), ("row-id", "row X9-ABC-1"), ("old-paths", "tools/gates/x"),
                ("owner-handle", "ask superbrobenji"), ("hardware", "flash the board"),
                ("model-name", "use Opus"), ("old-steps", "S1 block b3"),
                ("model-name", "opus4"), ("model-name", "sonnet45"), ("hardware", "esp32s3"),
                ("hardware", "flashed it"), ("lap-timer", "lap_timer")]

    def test_forbidden_list_self_check(self):                 # F1, F5
        for name, sample in self.POSITIVE:
            with self.subTest(sample):
                self.assertEqual([h[0] for h in forbidden_hits(sample)], [name])
        for sample, name in [("flashes", "hardware"), ("lap-timer", "lap-timer"), ("lapTimer", "lap-timer"),
                             ("docs/superpowers/x", "old-paths"), ("run_all.py", "old-paths"),
                             ("umbrella plan", "old-paths"), ("benji", "owner-handle"),
                             ("esp-idf", "hardware"), ("firmware", "hardware"), ("serial port", "hardware"),
                             ("ota", "hardware"), ("power of 10", "hardware"), ("p10", "hardware"),
                             ("unity", "hardware"), ("haiku", "model-name"), ("sonnet", "model-name"),
                             ("fable", "model-name"), ("DEC-1234", "old-decision-number"), ("D1", "spec-clause"),
                             ("D999", "spec-clause"), ("A1-B-1", "row-id"), ("Z12-ABC-345", "row-id")]:
            with self.subTest(sample):
                self.assertEqual([h[0] for h in forbidden_hits(sample)], [name])

    def test_negative_samples(self):                          # F2
        for clean in ["DEC-20261031-k3f9", "a D alone", "opusculum", "dock the window", "tier3", "DEC-12345",
                      "D1000", "otamatone", "unity5x", "lap and timer", "Sonneteer"]:
            with self.subTest(clean):
                self.assertEqual(forbidden_hits(clean), [])

    def test_case(self):                                      # F3
        for sample, name in [("OPUS", "model-name"), ("Lap Timer", "lap-timer"), ("ESP32", "hardware"),
                             ("Benji", "owner-handle"), ("dec-7", "old-decision-number"),
                             ("S1 BLOCK B3", "old-steps")]:
            with self.subTest(sample):
                self.assertEqual([h[0] for h in forbidden_hits(sample)], [name])
        for sample in ["d12", "x9-abc-1", "d1"]:
            with self.subTest(sample):
                self.assertEqual(forbidden_hits(sample), [])

    def test_position_and_multiplicity(self):                 # F4
        self.assertEqual(forbidden_hits("Opus here"), [("model-name", 1, "Opus")])
        self.assertEqual(forbidden_hits("clean\nclean\nthe lap timer"), [("lap-timer", 3, "lap timer")])
        self.assertEqual(forbidden_hits("Opus and lap timer"), [("model-name", 1, "Opus"), ("lap-timer", 1, "lap timer")])
        self.assertEqual(forbidden_hits("lap timer and Opus"), [("lap-timer", 1, "lap timer"), ("model-name", 1, "Opus")])
        self.assertEqual(forbidden_hits("Opus Opus"), [("model-name", 1, "Opus"), ("model-name", 1, "Opus")])
        self.assertEqual(forbidden_hits("a Opus\nb Haiku"), [("model-name", 1, "Opus"), ("model-name", 2, "Haiku")])
        self.assertEqual(forbidden_hits("ok\nok\nuse Fable"), [("model-name", 3, "Fable")])
        self.assertEqual(forbidden_hits("Opus\n"), [("model-name", 1, "Opus")])
        self.assertEqual(forbidden_hits(""), [])

    def test_wrapped_phrases(self):                           # F6
        self.assertEqual([(h[0], h[1]) for h in forbidden_hits("x lap\ntimer y")], [("lap-timer", 1)])
        self.assertEqual(forbidden_hits("a\nb serial\nport c"), [("hardware", 2, "serial port")])
        self.assertEqual([(h[0], h[1]) for h in forbidden_hits("the umbrella\nplan")], [("old-paths", 1)])
        self.assertEqual([(h[0], h[1]) for h in forbidden_hits("z\npower of\n10")], [("hardware", 2)])
        self.assertEqual([(h[0], h[1]) for h in forbidden_hits("S1 block\nb3")], [("old-steps", 1)])
        self.assertEqual([(h[0], h[1]) for h in forbidden_hits("lap\ntimer\nlap\ntimer")],
                         [("lap-timer", 1), ("lap-timer", 3)])
        self.assertEqual(forbidden_hits("lap\n\ntimer"), [])
        self.assertEqual(forbidden_hits("serial\n\nport"), [])
        self.assertEqual(forbidden_hits("para one lap timer\nmore text"), [("lap-timer", 1, "lap timer")])
        self.assertEqual(forbidden_hits("more text\nlap timer"), [("lap-timer", 2, "lap timer")])
        self.assertEqual(forbidden_hits("lap\ntimer\nOpus"), [("lap-timer", 1, "lap timer"), ("model-name", 3, "Opus")])

    def test_line_splitting_is_lf_only(self):                 # F8
        for sep in ["\x0b", "\x0c", "\x1c", "\x85", "\u2028", "\r"]:
            with self.subTest(repr(sep)):
                self.assertEqual(forbidden_hits("a" + sep + "b\nlap timer"),     # round 5 (Q-B2FX2-1 (a)): refused
                                 [("character outside whitelist", 1, "U+%04X" % ord(sep))])   # by name, no scan
                self.assertEqual(forbidden_hits("a b\nlap timer"), [("lap-timer", 2, "lap timer")])

    def test_scope_covers_every_present_block(self):          # F7
        with tempfile.TemporaryDirectory() as td:
            bad = good_text("implementer").replace("Write the test", "Write the lap timer test").encode("ascii")
            d = make_dir(td, {"implementer.md": bad, "program_controller.md": b"Opus\n"})
            problems = dir_problems(d, ("implementer",))
            self.assertTrue(any(p.startswith("implementer.md: forbidden lap-timer line 7") for p in problems), problems)
            self.assertTrue(any(p.startswith("program_controller.md: forbidden model-name line 1") for p in problems),
                            problems)


class FileSetTest(unittest.TestCase):
    def check(self, files, written=("implementer",), prep=None):
        with tempfile.TemporaryDirectory() as td:
            d = make_dir(td, files)
            if prep:
                prep(d, td)
            return dir_problems(d, written)

    def test_exact_names_only(self):                          # S1
        self.assertEqual(self.check({"implementer.md": good("implementer")}), [])
        for name in ["foo.md", "README.md", "implementer.txt", "implementer.MD", "implementer", "Implementer.md",
                     "implementer.md.md", ".md", "investigator.md ", "implementer.mdx"]:
            with self.subTest(name):         # alone in the directory, so a case-insensitive filesystem cannot merge it
                got = self.check({name: b"x\n"}, written=())
                self.assertEqual(len(got), 1, got)
                self.assertTrue(got[0].startswith("stray: " + name), got)

    def test_case_variant_alone_is_refused(self):             # S1, on any filesystem
        got = self.check({"Implementer.md": good("implementer")})
        self.assertTrue(any(p.startswith("stray: Implementer.md") for p in got), got)

    def test_hidden_and_editor_entries(self):                 # S2
        ok = {"implementer.md": good("implementer")}
        for name in [".DS_Store", ".gitkeep", ".implementer.md.swp", "implementer.md~"]:
            with self.subTest(name):
                got = self.check(dict(ok, **{name: b""}))
                self.assertEqual(len(got), 1, got)
                self.assertTrue(got[0].startswith("stray: " + name), got)

    def test_entry_kinds(self):                               # S3
        ok = good("implementer")

        def mk(kind):
            def prep(d, td):
                p = os.path.join(d, "investigator.md")
                outside = os.path.join(td, "outside.md")
                with open(outside, "wb") as f:
                    f.write(good("investigator"))
                if kind == "dir":
                    os.mkdir(p)
                elif kind == "link-inside":
                    os.symlink("implementer.md", p)
                elif kind == "link-outside":
                    os.symlink(outside, p)
                elif kind == "dangling":
                    os.symlink(os.path.join(td, "nowhere"), p)
                elif kind == "fifo":
                    os.mkfifo(p)
            return prep
        for kind in ["dir", "link-inside", "link-outside", "dangling", "fifo"]:
            with self.subTest(kind):
                got = self.check({"implementer.md": ok}, prep=mk(kind))
                self.assertEqual(got, ["kind: investigator.md is not a regular file"], got)
        # the same kinds on a written role: refused, and never reported as a pass
        got = self.check({}, prep=lambda d, td: os.mkdir(os.path.join(d, "implementer.md")))
        self.assertEqual(got, ["kind: implementer.md is not a regular file"])

    def test_written_and_unwritten_roles_missing(self):       # S4
        self.assertEqual(self.check({}, written=("implementer",)), ["missing: implementer.md"])
        self.assertEqual(self.check({"implementer.md": good("implementer")}, written=("implementer",)), [])
        self.assertEqual(self.check({"implementer.md": good("implementer")}, written=("implementer", "investigator")),
                         ["missing: investigator.md"])
        self.assertEqual(self.check({"implementer.md": good("implementer")}, written=("implementer",)), [])

    def test_program_role_file_is_format_checked(self):       # S5; Task P4.3: the role has a LABELS row now
        raw = join(["# Strict block: stream_controller", "", INTRO, "", "Zero bugs. None."]).encode("ascii")
        got = self.check({"stream_controller.md": raw}, written=())
        self.assertEqual(got, [
            "stream_controller.md: labels: expected ['Verification method.', 'Dispatch discipline.', "
            "'Input domain.', 'Oracle.', 'Rulings.', 'Finding class.', 'Zero bugs.', 'Owner-only decisions.', "
            "'Continuation.', 'Merge and checkpoint.', 'Budget.', 'Background work.', 'Report contract.'], "
            "got ['Zero bugs.']"])

    def test_format_errors_are_named_with_the_file(self):
        got = self.check({"implementer.md": good("implementer")[:-1]})
        self.assertEqual(got, ["implementer.md: final-newline: the file does not end with a newline"])

    def test_directory_itself(self):                          # S6
        with tempfile.TemporaryDirectory() as td:
            missing = os.path.join(td, "nope")
            got = dir_problems(missing, ("implementer",))
            self.assertEqual([p.split(":")[0] for p in got], ["directory", "missing"])
            afile = os.path.join(td, "afile")
            with open(afile, "wb") as f:
                f.write(b"x")
            self.assertEqual([p.split(":")[0] for p in dir_problems(afile, ("implementer",))], ["directory", "missing"])
            real = make_dir(td, {"implementer.md": good("implementer")})
            link = os.path.join(td, "link")
            os.symlink(real, link)
            got = dir_problems(link, ("implementer",))
            self.assertEqual([p.split(":")[0] for p in got], ["directory", "missing"])
            self.assertEqual(dir_problems(real, ("implementer",)), [])


class BoundaryTest(unittest.TestCase):
    """Edges of each pattern and of the line checks, one assertion per production condition."""

    def test_forbidden_word_boundaries(self):
        for clean in ["ADD12", "xD12", "Tools-gates", "xbenjix", "reflash", "botany", "xesp-idf", "spower of 10",
                      "sp10", "xunity", "Sonnetx"]:
            with self.subTest(clean):
                self.assertEqual(forbidden_hits(clean), [])
        for sample, name in [("Tools/Gates", "old-paths"), ("DOCS/SUPERPOWERS", "old-paths"),
                             ("RUN_ALL.PY", "old-paths"), ("UMBRELLA PLAN", "old-paths"),
                             ("S12 block b3", "old-steps"), ("S1 block b12", "old-steps"),
                             ("Row X12-AB-345", "row-id"), ("Z1-A-1", "row-id")]:
            with self.subTest(sample):
                self.assertEqual([h[0] for h in forbidden_hits(sample)], [name])

    def test_hit_column_orders_wrapped_hits(self):
        self.assertEqual(forbidden_hits("Opus and lap\ntimer"), [("model-name", 1, "Opus"), ("lap-timer", 1, "lap timer")])
        self.assertEqual(forbidden_hits("lap\ntimer and Opus x lap timer"),
                         [("lap-timer", 1, "lap timer"), ("model-name", 2, "Opus"), ("lap-timer", 2, "lap timer")])

    def test_whole_token_neighbour_case(self):
        self.assertFalse(whole_token("directly", "Xdirectly"))
        self.assertFalse(whole_token("directly", "directlyX"))
        self.assertFalse(whole_token("directly", "adirectly"))

    def test_label_may_start_at_column_zero_of_the_text(self):
        self.assertEqual(labels("# h\n\nintro\n\n. x\n"), ["."])

    def test_control_and_encoding_byte_edges(self):
        for byte, kind in [(b"\x01", "control"), (b"\x08", "control"), (b"\x09", "control"), (b"\x1f", "control"),
                           (b"\x20", None), (b"\x7e", None), (b"\x7f", "control"), (b"\x80", "encoding")]:
            raw = good("implementer").replace(b"Write the test", b"Write" + byte + b"the test")
            self.assertEqual(kinds(raw), {kind} if kind else set(), byte)

    def test_one_problem_per_kind_per_line(self):
        raw = good("implementer").replace(b"Write the test", b"Write\t\tthe\ttest")
        self.assertEqual([p for p in block_problems(raw, "implementer") if p.startswith("control")],
                         ["control: byte 0x09 on line 7"])

    def test_short_files(self):
        self.assertEqual(kinds(b"# Strict block: implementer\nx\n"), {"truncated", "labels"})
        self.assertEqual(kinds(("# Strict block: implementer\n\nbad\n").encode("ascii")), {"intro", "labels"})
        self.assertEqual(kinds(("# Strict block: implementer\nx\nbad\n").encode("ascii")),
                         {"second-line", "intro", "labels"})
        self.assertEqual(kinds(("# Strict block: implementer\n\n" + INTRO + "\nx\n").encode("ascii")),
                         {"intro", "labels"})

    def test_dispatch_order_messages(self):
        role = "controller"
        j = at(role, "Dispatch discipline.")
        ticked = ["`%s`" % h for h in PLAN_HEADINGS]

        def run(text):
            ls = good_lines(role)
            ls[j] = "Dispatch discipline. " + text
            return block_problems(join(ls).encode("ascii"), role)
        missing = run(" ".join(ticked[1:]) + " fork")
        self.assertEqual(missing, ["required: Dispatch discipline. lacks '`## Role`'"])
        self.assertEqual(run(" ".join(ticked[:2] + ticked[3:]) + " fork"),
                         ["required: Dispatch discipline. lacks '`## Findings`'"])
        bare_first = run("## Brief first. " + " ".join(ticked) + " fork")
        self.assertEqual(bare_first, [])
        swapped = run(" ".join([ticked[1], ticked[0]] + ticked[2:]) + " fork")
        self.assertEqual(swapped, ["required: Dispatch discipline. names the dispatch headings out of order"])


class FixRound1Test(unittest.TestCase):
    def body(self, role, label):
        with open(os.path.join(pc.prompts_dir(), role + ".md"), "rb") as f:
            return paragraph(f.read().decode("ascii"), label)

    def test_short_content_with_trailing_newlines_pins_kinds(self):        # F3, P4, P5
        probs = block_problems(b"\n\n\n", "implementer")
        self.assertEqual({p.split(":")[0] for p in probs}, {"final-newline", "truncated", "first-line", "labels"})
        self.assertTrue(any(p.startswith("truncated: 0 lines") for p in probs), probs)
        probs = block_problems(b"# Strict block: implementer\n\n\n\n", "implementer")
        self.assertEqual({p.split(":")[0] for p in probs}, {"final-newline", "truncated", "labels"})
        self.assertTrue(any(p.startswith("truncated: 1 lines") for p in probs), probs)
        self.assertEqual(kinds(b"\n"), {"truncated", "first-line", "labels"})
        self.assertEqual(kinds(b""), {"final-newline", "truncated", "first-line", "labels"})

    def test_report_contract_says_pick_one_value(self):                    # F1
        for role in WRITTEN:
            body = self.body(role, "Report contract.")
            self.assertIn("one value from `" + STATUS + "`", body, role)
            self.assertIn("for example `status: DONE`", body, role)
            self.assertNotIn("exactly `status", body, role)

    def test_investigator_report_file_is_the_one_write(self):              # F2
        body = self.body("investigator", "Read-only.")
        self.assertIn("except that you write the report file the dispatch's Report line names", body)
        self.assertIn("the one write you make", body)
        self.assertIn("no tracked file", body)

    def test_no_subagents_bans_agent_tasks_only(self):                     # Q-B11r-1
        for role in WRITTEN:
            if "No subagents." in LABELS[role]:                # the controller dispatches workers: it has no such label
                self.assertIn("Do not dispatch agents, workflows or other agent tasks", self.body(role, "No subagents."))
                self.assertNotIn("background", self.body(role, "No subagents."))
            self.assertIn("A job you start in the background is yours", self.body(role, "Background work."))


GATE = "python3 -m gates run_all"
STATUS_VALUES = {"DONE", "DONE_WITH_FINDINGS", "NEEDS_DECISION", "BLOCKED", "DENIED"}
EXC_PHRASES = ("one proposed exception", "`rule-override`", "only the proposal and its evidence", "playbook",
               "before the owner rules", "the evidence's own commands", "tier4", "top_tier_fallback")
# Unrelated-findings rule (owner Q-B12r-1): the status mapping, pinned in the Verdict of the three blocks
DONE_RULE = (("Verdict.", "the change itself holds no finding"), ("Verdict.", "Unrelated findings"),
             ("Verdict.", "does not by itself make the status DONE_WITH_FINDINGS"),
             ("Report contract.", "unrelated findings"),
             # F-B12rr-2: the subject of the rule, in Verdict. and in Zero bugs. (a reversed rule is refused)
             ("Verdict.", "did not cause"), ("Zero bugs.", "did not cause"), ("Zero bugs.", "Unrelated findings"),
             ("Zero bugs.", "the change caused is a finding"),
             ("Report contract.", "findings; unrelated findings"))
# F-B12rr2-1: routing in No out-of-scope bucket. (the two reviewers), by cause
OOS_RULE = (("No out-of-scope bucket.", "Unrelated findings"), ("No out-of-scope bucket.", "did not cause"),
            ("No out-of-scope bucket.", "one the change caused goes in findings"))
DONE_WITH_FINDINGS_WHEN = {"task_reviewer": "when the change itself holds a finding",
                           "final_reviewer": "when the change itself holds a finding",
                           "final_verifier": "when you broke the change itself"}
# Task B1.2 content table, written out here: role -> (paragraph label, string that must be a whole token in it)
B12_CONTENT = {
    "task_reviewer": [("Method.", GATE), ("Method.", "every claim")] + list(OOS_RULE)
    + list(DONE_RULE) + [("Verdict.", DONE_WITH_FINDINGS_WHEN["task_reviewer"])]
    # process v2 (design 5.1, 5.3): touched-area re-run, every fix diff checked against the fix rule, blame tested
    + [("Method.", "touched-area tests"), ("Method.", "fix rule"), ("Method.", "parent"),
       ("No out-of-scope bucket.", "class-narrowing question for the controller")],
    "final_reviewer": [("Method.", GATE), ("Method.", "every claim"), ("Branch scope.", "whole branch")]
    + list(OOS_RULE) + list(DONE_RULE)
    + [("Verdict.", DONE_WITH_FINDINGS_WHEN["final_reviewer"]),
       ("Verdict.", "open its pull request"),                          # process v2 (design 5.2)
       ("No out-of-scope bucket.", "class-narrowing question for the controller")],
    "final_verifier": [("Adversarial scope.", GATE), ("Adversarial scope.", "tier4"),
                       ("Adversarial scope.", "top_tier_fallback"),
                       ("Adversarial scope.", "once per stream"),      # process v2 (design 5.2)
                       ("Adversarial scope.", "merged parts included"),
                       ("Adversarial scope.", "never re-run after your own fixes")] + list(DONE_RULE)
    + [("Verdict.", DONE_WITH_FINDINGS_WHEN["final_verifier"])],
    "exception_reviewer": [("Exception scope.", s) for s in EXC_PHRASES],
}
B12_ROLES = tuple(B12_CONTENT)


def disk(role):
    with open(os.path.join(pc.prompts_dir(), role + ".md"), "rb") as f:
        return f.read().decode("ascii")


def content_problems(role, text):
    """The Task B1.2 checks, run on the real file and on mutated copies of it: each string a whole token in its
    named paragraph; tier4 only in the two top-tier blocks."""
    out = []
    for label, s in B12_CONTENT[role]:
        try:
            ok = whole_token(s, paragraph(text, label))
        except ValueError:
            ok = False
        if not ok:
            out.append("%s lacks %r" % (label, s))
    if role in ("task_reviewer", "final_reviewer") and whole_token("tier4", text):
        out.append("tier4 given to %s" % role)
    return out


def verdicts_differ(task_text, final_text):
    return paragraph(task_text, "Verdict.") != paragraph(final_text, "Verdict.")


def in_para(text, label, fn):
    p = paragraph(text, label)
    new = fn(p)
    assert new != p, (label, "mutation changed nothing")
    return text.replace(p, new)


def other_para(text, label, s, dest):
    """Move s out of paragraph `label` and into paragraph `dest`."""
    return in_para(in_para(text, label, lambda p: p.replace(s, "zzz")), dest, lambda p: p + " " + s)


class B12Test(unittest.TestCase):
    def test_real_files_pass_content_checks(self):            # C1 C2 C3 C6 C8 C9 C10
        for role in B12_ROLES:
            with self.subTest(role=role):
                self.assertEqual(content_problems(role, disk(role)), [])

    def test_reviewer_blocks_differ_in_scope(self):           # C3 C4
        t, f = disk("task_reviewer"), disk("final_reviewer")
        self.assertTrue(verdicts_differ(t, f))
        self.assertTrue(whole_token("whole branch", paragraph(f, "Branch scope.")))
        same = in_para(t, "Verdict.", lambda p: paragraph(f, "Verdict."))
        self.assertFalse(verdicts_differ(same, f))                                   # identical is refused
        self.assertTrue(verdicts_differ(in_para(f, "Verdict.", lambda p: p + "x"), f))       # one char passes
        self.assertTrue(verdicts_differ(in_para(f, "Verdict.", lambda p: p[:-1]), f))

    def test_gate_and_claim_rerun_in_named_paragraph(self):   # C1 C2
        for role, label in (("task_reviewer", "Method."), ("final_reviewer", "Method."),
                            ("final_verifier", "Adversarial scope.")):
            t = disk(role)
            with self.subTest(role=role, case="absent"):
                bad = in_para(t, label, lambda p: p.replace(GATE, "the gates"))
                self.assertIn("%s lacks %r" % (label, GATE), content_problems(role, bad))
            with self.subTest(role=role, case="only in another paragraph"):
                bad = other_para(t, label, GATE, "Verdict.")
                self.assertIn("%s lacks %r" % (label, GATE), content_problems(role, bad))
            with self.subTest(role=role, case="joined"):
                bad = in_para(t, label, lambda p: p.replace(GATE, GATE + "x"))
                self.assertIn("%s lacks %r" % (label, GATE), content_problems(role, bad))
            with self.subTest(role=role, case="substring elsewhere only"):
                bad = in_para(t, label, lambda p: p.replace(GATE, "xpython3 -m gates run_all"))
                self.assertIn("%s lacks %r" % (label, GATE), content_problems(role, bad))
            body = paragraph(t, label)
            sentence = [x for x in body.replace("\n", " ").split(". ") if GATE in x]      # not negated
            self.assertTrue(sentence and not re.search(r"\b(never|not|no|without|skip)\b", sentence[0]), role)
        for role in ("task_reviewer", "final_reviewer"):
            with self.subTest(role=role, case="every claim"):
                t = disk(role)
                for bad in (in_para(t, "Method.", lambda p: p.replace("every claim", "the claims")),
                            other_para(t, "Method.", "every claim", "Verdict."),
                            in_para(t, "Method.", lambda p: p.replace("every claim", "every claims"))):
                    self.assertIn("Method. lacks 'every claim'", content_problems(role, bad))

    def test_branch_scope_variants(self):                     # C3
        t = disk("final_reviewer")
        for new in ("whole branches", "whole  branch", "Whole branch", "wholebranch", "whole-branch"):
            with self.subTest(new):
                bad = in_para(t, "Branch scope.", lambda p: p.replace("whole branch", new))
                self.assertIn("Branch scope. lacks 'whole branch'", content_problems("final_reviewer", bad))
        bad = in_para(t, "Branch scope.", lambda p: p.replace("whole branch", "zzz"))
        self.assertIn("Branch scope. lacks 'whole branch'", content_problems("final_reviewer", bad))
        bad = other_para(t, "Branch scope.", "whole branch", "Verdict.")
        self.assertIn("Branch scope. lacks 'whole branch'", content_problems("final_reviewer", bad))

    def test_top_tier_named_tier4(self):                      # C6 C7 DB-2
        for role, label in (("final_verifier", "Adversarial scope."), ("exception_reviewer", "Exception scope.")):
            t = disk(role)
            want = "%s lacks 'tier4'" % label
            for name, new in (("absent", "zzz"), ("tier40", "tier40"), ("tier4x", "tier4x"), ("tier3", "tier3"),
                              ("tier-4", "tier-4"), ("Tier4", "Tier4"), ("_tier4", "_tier4")):
                with self.subTest(role=role, case=name):
                    self.assertIn(want, content_problems(role, in_para(t, label, lambda p: p.replace("tier4", new))))
            with self.subTest(role=role, case="elsewhere"):
                self.assertIn(want, content_problems(role, other_para(t, label, "tier4", "Verdict.")))
            with self.subTest(role=role, case="model name"):
                bad = in_para(t, label, lambda p: p.replace("tier4", "Opus"))
                self.assertIn(want, content_problems(role, bad))
                self.assertEqual({h[0] for h in forbidden_hits(bad)}, {"model-name"})
        for role in ("task_reviewer", "final_reviewer"):
            with self.subTest(role=role, case="tier4 not given"):
                self.assertFalse(whole_token("tier4", disk(role)))
                bad = in_para(disk(role), "Verdict.", lambda p: p + " tier4")
                self.assertEqual(content_problems(role, bad), ["tier4 given to " + role])

    def test_exception_scope_phrases(self):                   # C8 C9 C10 DB-5
        t = disk("exception_reviewer")
        for s in EXC_PHRASES:
            want = "Exception scope. lacks %r" % s
            with self.subTest(s=s, case="missing"):
                self.assertIn(want, content_problems("exception_reviewer",
                                                     in_para(t, "Exception scope.", lambda p: p.replace(s, "zzz"))))
            with self.subTest(s=s, case="misplaced"):
                self.assertIn(want, content_problems("exception_reviewer",
                                                     other_para(t, "Exception scope.", s, "Verdict.")))
            if s[0].isalnum() and s[-1].isalnum():
                with self.subTest(s=s, case="joined"):
                    bad = in_para(t, "Exception scope.", lambda p: p.replace(s, "x" + s + "x"))
                    self.assertIn(want, content_problems("exception_reviewer", bad))
        p = paragraph(t, "Exception scope.")
        self.assertIn("argue against", p)
        self.assertIn("read nothing outside", p)
        self.assertIn("re-run the evidence's own commands", p)
        self.assertIn("deviation a project playbook allows", p)
        self.assertIn("draft decision", p)

    def test_unrelated_findings_do_not_change_done(self):     # F-B12r-1, owner Q-B12r-1
        for role in ("task_reviewer", "final_reviewer", "final_verifier"):
            t = disk(role)
            rules = list(DONE_RULE) + [("Verdict.", DONE_WITH_FINDINGS_WHEN[role])] + (
                list(OOS_RULE) if role != "final_verifier" else [])
            for label, s in rules:
                want = "%s lacks %r" % (label, s)
                for name, bad in (("missing", in_para(t, label, lambda p: p.replace(s, "zzz"))),
                                  ("joined", in_para(t, label, lambda p: p.replace(s, s + "x"))),
                                  ("misplaced", other_para(t, label, s, "Budget." if label == "Zero bugs." else
                                                           "Zero bugs."))):
                    with self.subTest(role=role, s=s, case=name):
                        self.assertIn(want, content_problems(role, bad))
            v = paragraph(t, "Verdict.")
            self.assertNotIn("holds no finding", v.replace("the change itself holds no finding", ""))
            self.assertLess(v.index("Report status DONE when"), v.index("Unrelated findings"))
        # reproducer of the review: the old text, DONE on "the diff holds no finding", is refused
        old = in_para(disk("task_reviewer"), "Verdict.",
                      lambda p: p.replace("the change itself holds no finding", "the diff holds no finding"))
        self.assertIn("Verdict. lacks 'the change itself holds no finding'", content_problems("task_reviewer", old))
        self.assertNotIn("Unrelated findings", paragraph(disk("exception_reviewer"), "Verdict."))   # not a member

    def test_scope_paragraph_missing_is_a_check_failure(self):    # C8, label gone
        t = disk("exception_reviewer")
        bad = t.replace(paragraph(t, "Exception scope.") + "\n\n", "")
        self.assertIn("Exception scope. lacks 'tier4'", content_problems("exception_reviewer", bad))
        self.assertIn("labels", {p.split(":")[0] for p in block_problems(bad.encode("ascii"), "exception_reviewer")})

    def test_verdicts_name_only_status_values(self):          # C11, owner Q-B12-4
        for role in ("final_verifier", "exception_reviewer", "task_reviewer", "final_reviewer"):
            with self.subTest(role=role):
                v = paragraph(disk(role), "Verdict.")
                caps = set(re.findall(r"[A-Z][A-Z_]{2,}", v))
                self.assertTrue(caps and caps <= STATUS_VALUES, (caps, v))
                self.assertIn("status", v)
        for role in ("final_verifier", "exception_reviewer"):
            v = paragraph(disk(role), "Verdict.")
            self.assertIn("findings", v)
            for word in ("UPHOLD", "REJECT", "APPROVED"):
                self.assertNotIn(word, v)
        v = paragraph(disk("final_verifier"), "Verdict.") + " UPHOLD"
        self.assertFalse(set(re.findall(r"[A-Z][A-Z_]{2,}", v)) <= STATUS_VALUES)

    def test_four_files_missing_from_disk_are_refused(self):  # F1
        self.assertEqual(WRITTEN[:7], ("implementer", "implementer_transcription", "investigator", "task_reviewer",
                                       "final_reviewer", "final_verifier", "exception_reviewer"))
        for role in B12_ROLES:
            with self.subTest(role=role):
                with tempfile.TemporaryDirectory() as td:
                    files = {r + ".md": disk(r).encode("ascii") for r in WRITTEN if r != role}
                    d = make_dir(td, files)
                    self.assertEqual(dir_problems(d, WRITTEN), ["missing: %s.md" % role])

    def test_labels_mutated_per_file(self):                   # F2
        for role in B12_ROLES:
            t = disk(role)
            labs = list(LABELS[role])
            first, second = paragraph(t, labs[1]), paragraph(t, labs[2])
            cases = {
                "missing": t.replace(first + "\n\n", ""),
                "duplicated": t.replace(first, first + "\n\n" + first),
                "reordered": t.replace(first, "@@").replace(second, first).replace("@@", second),
                "renamed": t.replace(first, "Renamed." + first[len(labs[1]):]),
            }
            for name, bad in cases.items():
                with self.subTest(role=role, case=name):
                    self.assertNotEqual(bad, t)
                    self.assertIn("labels", kinds(bad.encode("ascii"), role))

    def test_required_strings_mutated_per_file(self):         # F3
        for role in B12_ROLES:
            t = disk(role)
            for label in LABELS[role]:
                for item in REQUIRED.get(label, ()):
                    alts = item if isinstance(item, tuple) else (item,)
                    gone = in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "zzz"))
                    joined = in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "x" + a))
                    for name, bad in (("missing", gone), ("inside a longer word", joined)):
                        with self.subTest(role=role, label=label, item=item, case=name):
                            self.assertIn("required", kinds(bad.encode("ascii"), role))

    def test_format_mutated_per_file(self):                   # F4
        for role in B12_ROLES:
            t = disk(role)
            b = t.encode("ascii")
            title = "# Strict block: " + role
            cases = [
                ("crlf", t.replace("\n", "\r\n").encode("ascii"), "line-ending"),
                ("no final newline", b[:-1], "final-newline"),
                ("two final newlines", b + b"\n", "final-newline"),
                ("en dash", t.replace("Zero bugs.", "Zero \u2013 bugs.").encode("utf-8"), "encoding"),
                ("tab", t.replace("Zero bugs.", "Zero\tbugs.").encode("ascii"), "control"),
                ("inner heading", t.replace("\n\nZero bugs.", "\n# x\n\nZero bugs.").encode("ascii"), "heading"),
                ("setext", t.replace("\n\nZero bugs.", "\n---\n\nZero bugs.").encode("ascii"), "setext"),
                ("trailing space", t.replace("\n\nZero bugs.", " \n\nZero bugs.").encode("ascii"), "trailing-ws"),
                ("title", t.replace(title, "## Strict block: " + role, 1).encode("ascii"), "first-line"),
            ]
            for name, raw, kind in cases:
                with self.subTest(role=role, case=name):
                    self.assertIn(kind, kinds(raw, role))
            with self.subTest(role=role, case="trailing space on a real line"):
                lines = t.split("\n")
                lines[2] += " "
                self.assertIn("trailing-ws", kinds("\n".join(lines).encode("ascii"), role))

    def test_forbidden_strings_in_each_file(self):            # F5
        samples = [("lap-timer", "the lap timer repo"), ("old-decision-number", "per DEC-7"), ("spec-clause", "spec D99"),
                   ("row-id", "row X9-ABC-1"), ("old-paths", "tools/gates/x"), ("owner-handle", "ask superbrobenji"),
                   ("hardware", "flash the board"), ("model-name", "use Opus"), ("old-steps", "S1 block b3"),
                   ("model-name", "sonnet45"), ("hardware", "esp32s3"), ("lap-timer", "lap_timer"),
                   ("lap-timer", "lap\ntimer"), ("hardware", "serial\nport")]
        for role in B12_ROLES:
            t = disk(role)
            self.assertEqual(forbidden_hits(t), [], role)
            for name, sample in samples:
                with self.subTest(role=role, sample=sample):
                    bad = in_para(t, "Zero bugs.", lambda p: p + " " + sample.replace("\n", " ")) if "\n" not in sample \
                        else in_para(t, "Zero bugs.", lambda p: p + " " + sample)
                    self.assertIn(name, [h[0] for h in forbidden_hits(bad)])
                    with tempfile.TemporaryDirectory() as td:
                        files = {r + ".md": disk(r).encode("ascii") for r in WRITTEN if r != role}
                        files[role + ".md"] = bad.encode("ascii")
                        got = dir_problems(make_dir(td, files), WRITTEN)
                        self.assertTrue(any(p.startswith(role + ".md: forbidden " + name) for p in got), got)


def _replace_all(p, alts, fn):
    for a in alts:
        p = p.replace(a, fn(a))
    return p


AUDIT_ROLES = ("audit_reviewer", "audit_verifier")
B13_ROLES = ("controller",) + AUDIT_ROLES
TRIAGE = ("the owner rules", "before any plan", "`triage`")                 # spec section 8, Q-B13-1 (a)
CTRL_FIX_LOOP = ("rounds 1-3", "rounds 4-5", "one tier up", "binding Rules N and T verdict", "STOP_NARROW",
                 "ESCALATE")     # spec section 10, Q-B13-1 (a); process v2 design 5.4 (D1): the verdict binds
CTRL_HEADINGS = tuple("`%s`" % h for h in DISPATCH_HEADINGS)
RULING = "Ruling: what -- why -- cost if wrong -- spec cite"                  # spec section 7.1
# Task B1.3 content table, written out here: role -> (paragraph label, string that must be a whole token in it)
B13_CONTENT = {
    "controller": [("Dispatch discipline.", s) for s in CTRL_HEADINGS]
    + [("Dispatch discipline.", s) for s in ("fork dispatch is refused", "`models.tiers`", "`top_tier_roles`")]
    + [("Rulings.", RULING), ("Rulings.", "`rulings.max_per_block`")]
    + [("Continuation.", s) for s in CTRL_FIX_LOOP + ("handoff", "BLOCKED: budget",
                                                      "Nothing continues from inherited memory")]
    + [("Input domain.", "input-domain table"), ("Oracle.", "production path"),
       ("Oracle.", "independent expected value"), ("Finding class.", "class: <dimension>: <members>"),
       ("Budget.", "`budgets`")]
    # process v2 (design 5.1-5.6, D3): the controller rules class questions, only dependent work waits, merge on demand
    + [("Finding class.", "`Decision (controller): class -- action -- cost if wrong`"),
       ("Finding class.", "fix rule"), ("Finding class.", "`spec-direction`"),
       ("Finding class.", "is the controller's"), ("Finding class.", "shipped user-facing behaviour"),
       ("Owner-only decisions.", "only the work that depends on it waits"),
       ("Owner-only decisions.", "nothing independent is left"),
       ("Owner-only decisions.", "because the owner is away"),
       ("Merge and checkpoint.", "a block another stream consumes"),
       ("Merge and checkpoint.", "touched-area tests"), ("Merge and checkpoint.", "stays on the stream branch"),
       ("Merge and checkpoint.", "once per stream"), ("Merge and checkpoint.", "is not re-run after its own fixes"),
       ("Merge and checkpoint.", "the final verifier (where the profile enables it, strict) runs once per stream"),  # R2-1
       ("Continuation.", "wake-up"), ("Continuation.", "account-wide")],
    "audit_reviewer": [("Owner-only decisions.", s) for s in TRIAGE]
    + [("Coverage first.", "coverage list"), ("Coverage first.", "progress file")],
    "audit_verifier": [("Owner-only decisions.", s) for s in TRIAGE]
    + [("Method.", "every reproducer"), ("Method.", "coverage list"), ("Method.", "extends")],
}
VERDICT_PARA = {"controller": "Report contract.", "audit_verifier": "Verdict.",
                "audit_reviewer": "Report contract."}       # owner Q-B12-4 pattern, Q-B13r-2


def b13_problems(role, text):
    """The Task B1.3 checks, run on the real file and on mutated copies of it. Never raises on a missing paragraph."""
    out = []
    for label, s in B13_CONTENT[role]:
        try:
            ok = whole_token(s, paragraph(text, label))
        except ValueError:
            ok = False
        if not ok:
            out.append("%s lacks %r" % (label, s))
    if role == "controller":
        try:
            at = [pc._find_token(h, paragraph(text, "Dispatch discipline.")) for h in CTRL_HEADINGS]
            if min(at) >= 0 and any(a > b for a, b in zip(at, at[1:])):
                out.append("Dispatch discipline. names the dispatch headings out of order")
        except ValueError:
            pass
    if role in AUDIT_ROLES and whole_token("tier4", text):
        out.append("tier4 given to " + role)
    if role in VERDICT_PARA:
        try:
            caps = set(re.findall(r"[A-Z][A-Z_]{2,}", paragraph(text, VERDICT_PARA[role])))
            if not caps or not caps <= STATUS_VALUES:
                out.append("%s names %r, not only STATUS_LINE values" % (VERDICT_PARA[role], sorted(caps)))
        except ValueError:
            out.append("%s is missing" % VERDICT_PARA[role])
    return out


def audit_methods_differ(reviewer_text, verifier_text):
    return paragraph(reviewer_text, "Method.") != paragraph(verifier_text, "Method.")


def b13_move(text, label, alts, dest):
    """Move every alternative that paragraph `label` holds as a whole token into paragraph `dest`."""
    for a in alts:
        if whole_token(a, paragraph(text, label)):
            text = other_para(text, label, a, dest)
    return text


def b13_swap(p, a, b):
    return p.replace(a, "@@").replace(b, a).replace("@@", b)


class B13Test(unittest.TestCase):
    def test_all_b_roles_written(self):                       # F1 F2, the plan's test
        self.assertEqual(sorted(WRITTEN), sorted(SPEC_ROLES))        # Task P4.3 (D-Q7): every spec role is written
        self.assertEqual(WRITTEN[7:], ("controller", "audit_reviewer", "audit_verifier",
                                       "plan_writer", "plan_reviewer", "drafter",
                                       "program_controller", "stream_controller"))     # plan order, P4.3 last
        for name, t in (("one dropped", WRITTEN[:-1]), ("one twice", WRITTEN + ("controller",)),
                        ("program role dropped", tuple(r for r in WRITTEN if r != "program_controller")),
                        ("one swapped for an unknown role", WRITTEN[:-1] + ("boss",))):
            with self.subTest(name):
                self.assertNotEqual(sorted(t), sorted(SPEC_ROLES))

    def test_real_files_pass_the_plan_tests_and_content_checks(self):    # C1 C2 C3 C5 C6 C7 C8 C9 C10 A1-A5 A7
        for role in B13_ROLES:
            with self.subTest(role=role):
                self.assertEqual(b13_problems(role, disk(role)), [])
                self.assertEqual(block_problems(disk(role).encode("ascii"), role), [])
        p = paragraph(disk("controller"), "Dispatch discipline.")                       # the plan's tests, in the plan's form
        at = [pc._find_token(h, p) for h in CTRL_HEADINGS]
        self.assertTrue(min(at) >= 0 and at == sorted(at) and whole_token("fork dispatch is refused", p))
        self.assertTrue(whole_token("`models.tiers`", p) and whole_token("`top_tier_roles`", p))
        c = paragraph(disk("controller"), "Continuation.")
        self.assertTrue(all(whole_token(s, c) for s in CTRL_FIX_LOOP))
        r = paragraph(disk("controller"), "Rulings.")
        self.assertTrue(whole_token(RULING, r) and whole_token("`rulings.max_per_block`", r))
        for role in AUDIT_ROLES:
            o = paragraph(disk(role), "Owner-only decisions.")
            self.assertTrue(all(whole_token(s, o) for s in TRIAGE), role)

    def test_every_content_string_absent_joined_wrapped_or_misplaced(self):     # C2 C3 C5 C6 C7 C8 C9 A1-A5
        for role in B13_ROLES:
            t = disk(role)
            for label, s in B13_CONTENT[role]:
                want = "%s lacks %r" % (label, s)
                cases = [("missing", in_para(t, label, lambda p: p.replace(s, "zzz"))),
                         ("joined", in_para(t, label, lambda p: p.replace(s, "x" + s + "x"))),
                         ("misplaced", other_para(t, label, s, "Zero bugs."))]
                if " " in s:
                    cases.append(("wrapped", in_para(t, label, lambda p: p.replace(s, s.replace(" ", "\n", 1)))))
                for name, bad in cases:
                    with self.subTest(role=role, label=label, s=s, case=name):
                        self.assertIn(want, b13_problems(role, bad))

    def test_dispatch_headings_missing_swapped_or_malformed(self):     # C1, M3
        t = disk("controller")
        for i, h in enumerate(CTRL_HEADINGS):
            with self.subTest(heading=h, case="missing"):
                bad = in_para(t, "Dispatch discipline.", lambda p: p.replace(h, "zzz"))
                self.assertIn("Dispatch discipline. lacks %r" % h, b13_problems("controller", bad))
                self.assertIn("required", kinds(bad.encode("ascii"), "controller"))
            with self.subTest(heading=h, case="without backticks"):
                bad = in_para(t, "Dispatch discipline.", lambda p: p.replace(h, h.strip("`")))
                self.assertIn("Dispatch discipline. lacks %r" % h, b13_problems("controller", bad))
            if i + 1 < len(CTRL_HEADINGS):
                with self.subTest(heading=h, case="swapped with the next"):
                    bad = in_para(t, "Dispatch discipline.", lambda p: b13_swap(p, h, CTRL_HEADINGS[i + 1]))
                    self.assertIn("Dispatch discipline. names the dispatch headings out of order",
                                  b13_problems("controller", bad))
                    self.assertIn("required", kinds(bad.encode("ascii"), "controller"))
        bad = in_para(t, "Dispatch discipline.", lambda p: p.replace("`## Budget: tokens=<n> minutes=<n>`", "`## Budget`"))
        self.assertIn("Dispatch discipline. lacks '`## Budget: tokens=<n> minutes=<n>`'", b13_problems("controller", bad))
        bad = in_para(t, "Dispatch discipline.", lambda p: p.replace("tokens=<n> minutes=<n>", "tokens=<n>"))
        self.assertIn("required", kinds(bad.encode("ascii"), "controller"))
        bad = in_para(t, "Dispatch discipline.", lambda p: p.replace("minutes=<n>", "minutes=5"))
        self.assertTrue(b13_problems("controller", bad))
        for i, h in enumerate(CTRL_HEADINGS):                       # the list in another paragraph only
            with self.subTest(heading=h, case="in another paragraph only"):
                bad = other_para(t, "Dispatch discipline.", h, "Zero bugs.")
                self.assertIn("Dispatch discipline. lacks %r" % h, b13_problems("controller", bad))
        for label in ("Dispatch discipline.",):                     # M3: a missing paragraph is a failed check, not an error
            bad = t.replace(paragraph(t, label) + "\n\n", "")
            self.assertIn("Dispatch discipline. lacks '`## Role`'", b13_problems("controller", bad))
            self.assertIn("labels", kinds(bad.encode("ascii"), "controller"))

    def test_fork_refusal_phrase(self):                          # C2
        t = disk("controller")
        p = paragraph(t, "Dispatch discipline.")
        self.assertTrue(whole_token("fork dispatch is refused", p))
        for name, new in (("only fork", "a fork inherits"), ("forks", "forks dispatch is refused"),
                          ("fork dispatch is refused-ish", "fork dispatch is refusedx"),
                          ("no refusal", "fork dispatch is allowed")):
            with self.subTest(name):
                bad = in_para(t, "Dispatch discipline.", lambda q: q.replace("fork dispatch is refused", new))
                self.assertIn("Dispatch discipline. lacks 'fork dispatch is refused'", b13_problems("controller", bad))
        self.assertIn("required", kinds(in_para(t, "Dispatch discipline.",
                                                lambda q: q.replace("fork dispatch is refused", "zzz").replace("fork", "zzz"))
                                        .encode("ascii"), "controller"))

    def test_tiers_not_models_in_controller_and_tier4_rule(self):    # C3 C4 F6 A6
        t = disk("controller")
        self.assertEqual(forbidden_hits(t), [])
        for model in ("Opus", "sonnet", "Haiku", "fable45"):
            with self.subTest(model=model):
                bad = in_para(t, "Dispatch discipline.", lambda p: p + " Use " + model + ".")
                self.assertEqual({h[0] for h in forbidden_hits(bad)}, {"model-name"})
        # C4: tier4 is neither required nor refused in the controller
        self.assertEqual(b13_problems("controller", in_para(t, "Dispatch discipline.", lambda p: p + " tier4")), [])
        self.assertEqual(b13_problems("controller", t), [])
        for role in AUDIT_ROLES:                                  # A6: refused in the audit blocks, wherever it is
            for label in ("Method.", "Zero bugs.", "Owner-only decisions."):
                with self.subTest(role=role, label=label):
                    self.assertFalse(whole_token("tier4", disk(role)))
                    bad = in_para(disk(role), label, lambda p: p + " tier4")
                    self.assertEqual(b13_problems(role, bad), ["tier4 given to " + role])
            bad = in_para(disk(role), "Method.", lambda p: p + " tier4x")
            self.assertEqual(b13_problems(role, bad), [])           # a longer word is not the tier

    def test_fix_loop_rounds_other_than_1_3_and_4_5(self):      # C6 C7
        t = disk("controller")
        for s, new in (("rounds 1-3", "rounds 1-2"), ("rounds 1-3", "rounds 1-30"), ("rounds 1-3", "round 1-3"),
                       ("rounds 1-3", "rounds 2-3"), ("rounds 4-5", "rounds 4-6"), ("rounds 4-5", "rounds 4-50"),
                       ("rounds 4-5", "round 4-5"), ("rounds 4-5", "rounds 5-5"), ("one tier up", "one tier down"),
                       ("one tier up", "one tier upx"),
                       ("binding Rules N and T verdict", "binding Rules N and T verdicts"),
                       ("binding Rules N and T verdict", "advisory Rules N and T verdict"),
                       ("STOP_NARROW", "STOP_NARROWx"), ("ESCALATE", "ESCALATEx")):
            with self.subTest(s=s, new=new):
                bad = in_para(t, "Continuation.", lambda p: p.replace(s, new))
                self.assertIn("Continuation. lacks %r" % s, b13_problems("controller", bad))
        for s in CTRL_FIX_LOOP:                                   # only in another paragraph, even whole-file present
            bad = other_para(t, "Continuation.", s, "Merge and checkpoint.")
            self.assertTrue(whole_token(s, bad))
            self.assertIn("Continuation. lacks %r" % s, b13_problems("controller", bad))

    def test_ruling_format_variants(self):                       # C5
        t = disk("controller")
        for name, new in (("one dash", "Ruling: what - why - cost if wrong - spec cite"),
                          ("en dash", "Ruling: what – why – cost if wrong – spec cite"),
                          ("reordered", "Ruling: why -- what -- cost if wrong -- spec cite"),
                          ("no colon", "Ruling what -- why -- cost if wrong -- spec cite")):
            with self.subTest(name):
                bad = in_para(t, "Rulings.", lambda p: p.replace(RULING, new))
                self.assertIn("Rulings. lacks %r" % RULING, b13_problems("controller", bad))
        bad = in_para(t, "Rulings.", lambda p: p.replace(RULING, RULING.replace("what -- why", "what\n-- why")))
        self.assertIn("Rulings. lacks %r" % RULING, b13_problems("controller", bad))
        bad = in_para(t, "Rulings.", lambda p: p.replace(RULING, RULING.replace("what -- why", "what\n--\nwhy")))
        self.assertIn("setext", kinds(bad.encode("ascii"), "controller"))             # F5
        bad = in_para(t, "Rulings.", lambda p: p.replace(RULING, "Ruling: what – why – cost if wrong – spec cite"))
        self.assertIn("encoding", kinds(bad.encode("utf-8"), "controller"))
        bad = in_para(t, "Rulings.", lambda p: p.replace("`rulings.max_per_block`", "rulings.max_per_block"))
        self.assertIn("Rulings. lacks '`rulings.max_per_block`'", b13_problems("controller", bad))

    def test_triage_variants(self):                              # A1 A2
        for role in AUDIT_ROLES:
            t = disk(role)
            for s, new in (("`triage`", "triage"), ("before any plan", "before any plans"),
                           ("before any plan", "before a plan"), ("the owner rules", "the reviewer rules"),
                           ("the owner rules", "the owner ruled")):
                with self.subTest(role=role, s=s, new=new):
                    bad = in_para(t, "Owner-only decisions.", lambda p: p.replace(s, new))
                    self.assertIn("Owner-only decisions. lacks %r" % s, b13_problems(role, bad))
            for s in TRIAGE:                                      # present elsewhere in the file only
                bad = other_para(t, "Owner-only decisions.", s, "Zero bugs.")
                self.assertTrue(whole_token(s, bad))
                self.assertIn("Owner-only decisions. lacks %r" % s, b13_problems(role, bad))
            o = paragraph(t, "Owner-only decisions.")
            self.assertTrue(all(whole_token(s, o) for s in ("decision_classes.owner_only", "NEEDS_DECISION",
                                                              "at least two options")))

    def test_coverage_and_method_variants(self):                 # A3 A4 A5
        t = disk("audit_reviewer")
        bad = other_para(t, "Coverage first.", "coverage list", "Method.")
        self.assertIn("Coverage first. lacks 'coverage list'", b13_problems("audit_reviewer", bad))
        bad = other_para(t, "Coverage first.", "progress file", "Method.")
        self.assertIn("Coverage first. lacks 'progress file'", b13_problems("audit_reviewer", bad))
        v = disk("audit_verifier")
        for new in ("reproducers", "every reproducers", "the reproducer", "each reproducer"):
            with self.subTest(new=new):
                bad = in_para(v, "Method.", lambda p: p.replace("every reproducer", new))
                self.assertIn("Method. lacks 'every reproducer'", b13_problems("audit_verifier", bad))
        bad = other_para(v, "Method.", "every reproducer", "Verdict.")
        self.assertIn("Method. lacks 'every reproducer'", b13_problems("audit_verifier", bad))
        self.assertIn("coverage list", paragraph(v, "Method."))
        bad = in_para(v, "Method.", lambda p: p.replace("extends", "replaces"))
        self.assertIn("Method. lacks 'extends'", b13_problems("audit_verifier", bad))

    def test_verdict_values_only_status_line(self):              # C10 A7
        for role, label in VERDICT_PARA.items():
            t = disk(role)
            v = paragraph(t, label)
            self.assertIn("status", v)
            for word in ("APPROVED", "UPHOLD", "PASS", "REJECT", "DONE_WITH_FINDING"):
                with self.subTest(role=role, word=word):
                    bad = in_para(t, label, lambda p: p + " Report " + word + ".")
                    self.assertTrue([x for x in b13_problems(role, bad) if "not only STATUS_LINE" in x])
            bad = t.replace(v, "")                                # the paragraph's label is gone
            self.assertNotEqual(bad, t)
            self.assertTrue([x for x in b13_problems(role, bad) if "is missing" in x or "lacks" in x])

    def test_audit_blocks_differ(self):                          # A8
        r, v = disk("audit_reviewer"), disk("audit_verifier")
        self.assertTrue(audit_methods_differ(r, v))
        same = in_para(r, "Method.", lambda p: paragraph(v, "Method."))
        self.assertFalse(audit_methods_differ(same, v))
        self.assertTrue(audit_methods_differ(in_para(v, "Method.", lambda p: p + "x"), v))
        self.assertTrue(audit_methods_differ(in_para(v, "Method.", lambda p: p[:-1]), v))
        self.assertNotEqual(r, v)

    def test_controller_required_paragraph_content(self):        # C8 C9 F4
        t = disk("controller")
        for label in ("Input domain.", "Oracle.", "Finding class.", "Continuation.", "Owner-only decisions.",
                      "Report contract.", "Verification method.", "Budget.", "Background work."):
            for item in REQUIRED[label]:
                alts = item if isinstance(item, tuple) else (item,)
                for name, bad in (("missing", in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "zzz"))),
                                  ("joined", in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "x" + a))),
                                  ("misplaced", b13_move(t, label, alts, "Zero bugs."))):
                    with self.subTest(label=label, item=item, case=name):
                        self.assertIn("required", kinds(bad.encode("ascii"), "controller"))

    def test_no_reuse_of_b12_helpers(self):                      # X2 X3: the B1.2 helpers are defined once
        import ast
        with open(os.path.join(pc.REPO_ROOT, "tests", "test_prompt_blocks.py"), "rb") as f:
            tree = ast.parse(f.read())
        names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        for name in ("disk", "in_para", "other_para", "content_problems", "verdicts_differ"):
            self.assertEqual(names.count(name), 1, name)
        assigned = [t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)]
        for name in ("GATE", "STATUS_VALUES", "WRITTEN", "B12_ROLES", "B12_CONTENT"):
            self.assertEqual(assigned.count(name), 1, name)
        self.assertEqual(content_problems("task_reviewer", disk("task_reviewer")), [])     # B1.2 function unchanged in use

    def test_three_files_missing_from_disk_are_refused(self):   # F1
        for role in B13_ROLES:
            with self.subTest(role=role):
                with tempfile.TemporaryDirectory() as td:
                    files = {r + ".md": disk(r).encode("ascii") for r in WRITTEN if r != role}
                    self.assertEqual(dir_problems(make_dir(td, files), WRITTEN), ["missing: %s.md" % role])

    def test_labels_mutated_per_file(self):                      # F3
        for role in B13_ROLES:
            t = disk(role)
            labs = list(LABELS[role])
            self.assertEqual(labels(t), labs)
            first, second = paragraph(t, labs[1]), paragraph(t, labs[2])
            cases = {
                "missing": t.replace(first + "\n\n", ""),
                "duplicated": t.replace(first, first + "\n\n" + first),
                "reordered": t.replace(first, "@@").replace(second, first).replace("@@", second),
                "renamed": t.replace(first, "Renamed." + first[len(labs[1]):]),
                "no full stop": t.replace(first, first.replace(labs[1], labs[1][:-1], 1)),
            }
            for name, bad in cases.items():
                with self.subTest(role=role, case=name):
                    self.assertNotEqual(bad, t)
                    self.assertIn("labels", kinds(bad.encode("ascii"), role))

    def test_required_strings_mutated_per_file(self):           # F4
        for role in AUDIT_ROLES:
            t = disk(role)
            for label in LABELS[role]:
                for item in REQUIRED.get(label, ()):
                    alts = item if isinstance(item, tuple) else (item,)
                    for name, bad in (("missing", in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "zzz"))),
                                      ("inside a longer word",
                                       in_para(t, label, lambda p: _replace_all(p, alts, lambda a: "x" + a))),
                                      ("only in another paragraph",
                                       b13_move(t, label, alts, "Zero bugs." if label != "Zero bugs." else "Budget."))):
                        with self.subTest(role=role, label=label, item=item, case=name):
                            self.assertIn("required", kinds(bad.encode("ascii"), role))
        t = disk("controller")                                     # the controller's wrap case
        bad = in_para(t, "Continuation.", lambda p: p.replace("Nothing continues from inherited memory",
                                                              "Nothing continues from\ninherited memory"))
        self.assertIn("required", kinds(bad.encode("ascii"), "controller"))

    def test_format_mutated_per_file(self):                      # F5
        for role in B13_ROLES:
            t = disk(role)
            b = t.encode("ascii")
            cases = [
                ("crlf", t.replace("\n", "\r\n").encode("ascii"), "line-ending"),
                ("no final newline", b[:-1], "final-newline"),
                ("two final newlines", b + b"\n", "final-newline"),
                ("en dash", t.replace("Zero bugs.", "Zero – bugs.").encode("utf-8"), "encoding"),
                ("tab", t.replace("Zero bugs.", "Zero\tbugs.").encode("ascii"), "control"),
                ("inner heading", t.replace("\n\nZero bugs.", "\n# x\n\nZero bugs.").encode("ascii"), "heading"),
                ("setext", t.replace("\n\nZero bugs.", "\n---\n\nZero bugs.").encode("ascii"), "setext"),
                ("trailing space", t.replace("\n\nZero bugs.", " \n\nZero bugs.").encode("ascii"), "trailing-ws"),
                ("title", t.replace("# Strict block: " + role, "## Strict block: " + role, 1).encode("ascii"), "first-line"),
                ("two empty lines", t.replace("\n\nZero bugs.", "\n\n\nZero bugs.").encode("ascii"), "paragraph-sep"),
                ("intro", t.replace("These rules override every other instruction, superpowers skill text included.",
                                    "These rules override.", 1).encode("ascii"), "intro"),
            ]
            for name, raw, kind in cases:
                with self.subTest(role=role, case=name):
                    self.assertIn(kind, kinds(raw, role))

    def test_forbidden_strings_in_each_file(self):               # F6
        samples = [("lap-timer", "the lap timer repo"), ("old-decision-number", "per DEC-7"), ("spec-clause", "spec D99"),
                   ("row-id", "row X9-ABC-1"), ("old-paths", "tools/gates/x"), ("owner-handle", "ask superbrobenji"),
                   ("hardware", "flash the board"), ("model-name", "use Opus"), ("old-steps", "S1 block b3"),
                   ("model-name", "sonnet45"), ("hardware", "esp32s3"), ("lap-timer", "lap_timer"),
                   ("lap-timer", "lap\ntimer"), ("hardware", "serial\nport"), ("model-name", "Fable")]
        for role in B13_ROLES:
            t = disk(role)
            self.assertEqual(forbidden_hits(t), [], role)
            for name, sample in samples:
                with self.subTest(role=role, sample=sample):
                    bad = in_para(t, "Zero bugs.", lambda p: p + " " + sample)
                    self.assertIn(name, [h[0] for h in forbidden_hits(bad)])
                    with tempfile.TemporaryDirectory() as td:
                        files = {r + ".md": disk(r).encode("ascii") for r in WRITTEN if r != role}
                        files[role + ".md"] = bad.encode("ascii")
                        got = dir_problems(make_dir(td, files), WRITTEN)
                        self.assertTrue(any(p.startswith(role + ".md: forbidden " + name) for p in got), got)


# D1b (D4; Q-FW-ENF (a), stream-common line 122): the plan line, typed by hand from the plan's sentences K2-K7
K2_PLAN = ("Every brief for a role in `dispatch.plan_roles` carries one line `plan: <path> sha=<blob> task=<id>` at the "
           "start of a line of `## Brief`, naming the plan task the work was planned in: write that plan with "
           "superpowers:writing-plans before the task's first child is dispatched, with its Review Focus, its Interfaces "
           "and an input-domain table whose every row names a test (or, for a task that takes no argument and "
           "reads no file, the line `Input domain: none (no argument, no file read)`), and under the strict "
           "profile `gate_dispatch` refuses a dispatch without it.")
K3_PLAN = ("Every stream controller's brief states that each brief it writes for a role in `dispatch.plan_roles` "
           "carries one line `plan: <path> sha=<blob> task=<id>`, naming a plan written with superpowers:writing-plans "
           "before the task's first child is dispatched.")
K4_PLAN = ("Use superpowers:test-driven-development, and build only what the plan task your brief's `plan:` line names "
           "states.")
K5_PLAN = "Transcribe only what the plan task your brief's `plan:` line names states."
K6_PLAN = "Draft only what the plan task your brief's `plan:` line names asks for."
K7_PLAN = ("The Review Focus of the plan your brief's `plan:` line names is your checklist, never its limit: read the "
           "plan at that sha, and report one verdict per Review Focus line.")
# the neighbours of K2-K7 (typed by hand from the blocks at the base): the headings sentence K2 follows, the fork
# sentence K2 and K3 precede, and the old first sentence of each paragraph K4-K7 precede
HEADINGS_SENTENCE = ("Give every dispatch the headings `## Role`, `## Brief`, `## Findings`, `## Claims`, `## Budget: "
                     "tokens=<n> minutes=<n>`, `## Model`, `## Report`, `## Strict block` and `## Task`, in that order; "
                     "the strict block is the role's prompt block, byte for byte.")
FORK_SENTENCE = "A fork dispatch is refused: dispatch a fresh agent with that grammar instead."
OLD_FIRST = {
    "implementer": ("Test first, through the production call path (the real file, or a script's main() on a fixture; "
                    "never an extracted helper); watch the test fail for the stated reason; then write the minimal "
                    "code."),
    "implementer_transcription": "The brief carries complete code.",
    "drafter": ("You write only the draft file the dispatch names, and you leave no tracked file modified, created, "
                "staged or deleted."),
    "task_reviewer": ("Execute every claim in the implementer's report and the brief yourself: for each one run its "
                      "direct command and its contradiction command, and compare your output with the report's "
                      "excerpt."),
    "final_reviewer": ("Execute every claim in the task reports and the brief yourself: for each one run its direct "
                       "command and its contradiction command, and compare your output with the report's excerpt."),
    "final_verifier": ("You run at the top tier, which only the roles in `top_tier_roles` use (by default the final "
                       "verifier and the exception reviewer): `tier4`, or the configured `top_tier_fallback` when the "
                       "project sets no `tier4`."),
}

# Key rule pins (owner Q-B13r-1 (b), narrowed by the re-review: dispatch rules, defect routing, the fork rule).
# EXACT_PARAGRAPHS: role -> [(label, every sentence of the paragraph, verbatim)]; the paragraph is exactly them.
EXACT_PARAGRAPHS = {
    "controller": [
        ("Dispatch discipline.", (
            "Dispatch discipline.",
            "Dispatch only inside the role and model map.",
            "You dispatch workers, and you may dispatch a sub-controller when the stream controller judges it better, within the configured depth and concurrency limits; workers never dispatch.",
            "Give every dispatch the headings `## Role`, `## Brief`, `## Findings`, `## Claims`, `## Budget: tokens=<n> minutes=<n>`, `## Model`, `## Report`, `## Strict block` and `## Task`, in that order; the strict block is the role's prompt block, byte for byte.",
            K2_PLAN,   # D1b
            "A fork dispatch is refused: dispatch a fresh agent with that grammar instead.",
            "Choose each model by tier from `models.tiers`, never below the role's minimum tier, and give the top tier only to the roles in `top_tier_roles` (by default the final verifier and the exception reviewer).",
            "Name tiers in every brief and report, never a model, except under `## Model`, which names the model that `models.tiers` maps the chosen tier to.",   # U-2 (B4)
            "Pass each dispatch the model that `models.tiers` maps its tier to, explicitly in the dispatch call; a dispatch never inherits its dispatcher's model.",
        )),
        ("Zero bugs.", (
            "Zero bugs.",
            "A change's own bug makes its task incomplete; review minors are fixed in the fix round, or registered as a LOW under LOW_PLATEAU, or registered against a named task when the binding verdict (STOP_NARROW or ESCALATE) stops the loop, and otherwise never deferred.",
            "An unrelated bug gets a register row and an owner.",
            "A deleted test is restored and fixed; dropping a test is never offered as a fix.",
        )),
    ],
    "implementer": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect your own change introduces makes the work incomplete; there is no minor defect and no follow-up.",
            "A defect you find that your change did not cause is not fixed in passing: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "implementer_transcription": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect your own change introduces makes the work incomplete; there is no minor defect and no follow-up.",
            "A defect you find that your change did not cause is not fixed in passing: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "investigator": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect you find is not fixed: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "task_reviewer": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect the change caused is a finding and makes the task incomplete.",
            "A defect you find that the change did not cause is not fixed by you: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("Verdict.", (
            "Verdict.",
            "You judge this one task.",
            "Report status DONE when every claim and gate re-ran clean and the change itself holds no finding (here the task's diff).",
            "A defect the change did not cause goes under Unrelated findings and does not by itself make the status DONE_WITH_FINDINGS.",
            "Report DONE_WITH_FINDINGS when the change itself holds a finding, with each finding as file:line, a reproducer and its class statement `class: <dimension>: <members>`.",
            "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, and BLOCKED when you could not run a check.",
        )),
        ("No out-of-scope bucket.", (
            "No out-of-scope bucket.",
            "Every defect you see is reported, whether the diff touched it or not: one the change caused goes in findings, and one the change did not cause goes under Unrelated findings with file:line, a reproducer and its class statement.",
            "A seeming exclusion is a class-narrowing question for the controller, never your reason to drop a finding.",
            "Widening a fix's behaviour is out of scope for a fix round, and a fix diff that widens it is a finding; the dimension is re-checked.",
            "A missing input-domain table is a finding.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "final_reviewer": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect the change caused is a finding and makes the branch incomplete.",
            "A defect you find that the change did not cause is not fixed by you: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("Verdict.", (
            "Verdict.",
            "You judge whether the branch may open its pull request (and, at a stream's end, go to the final verifier where the profile enables it, strict).",
            "Report status DONE when every claim and gate re-ran clean at the tip and the change itself holds no finding (here the whole branch).",
            "A defect the change did not cause goes under Unrelated findings and does not by itself make the status DONE_WITH_FINDINGS.",
            "Report DONE_WITH_FINDINGS when the change itself holds a finding, with each finding as file:line, a reproducer and its class statement `class: <dimension>: <members>`, naming the task it belongs to.",
            "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, and BLOCKED when you could not run a check or reach the tip.",
        )),
        ("No out-of-scope bucket.", (
            "No out-of-scope bucket.",
            "Every defect you see is reported, whether the branch touched it or not: one the change caused goes in findings, and one the change did not cause goes under Unrelated findings with file:line, a reproducer and its class statement.",
            "A seeming exclusion is a class-narrowing question for the controller, never your reason to drop a finding.",
            "A missing input-domain table is a finding.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "final_verifier": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect the change caused is a finding and makes the branch incomplete.",
            "A defect you find that the change did not cause is not fixed by you: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
        )),
        ("Verdict.", (
            "Verdict.",
            "You judge whether the branch survives.",
            "Report status DONE when you could not break it and the change itself holds no finding (here the whole branch).",
            "A defect the change did not cause goes under Unrelated findings and does not by itself make the status DONE_WITH_FINDINGS.",
            "Report DONE_WITH_FINDINGS when you broke the change itself, with each finding as file:line, a reproducer and its class statement `class: <dimension>: <members>`; the argument against the branch goes in the findings.",
            "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, and BLOCKED when you could not run a check.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "exception_reviewer": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect you find is not fixed by you: record file:line, a reproducer and the class statement in your findings, so the controller registers it with an owner.",
        )),
        ("Verdict.", (
            "Verdict.",
            "The owner rules, not you.",
            "Report status DONE when the case against the exception did not survive your checks.",
            "Report DONE_WITH_FINDINGS when it did, and write the argument against the exception in its own report section, apart from the findings, each point as file:line or command and output.",
            "Report NEEDS_DECISION when the proposal needs a ruling in the owner-only classes beyond the exception itself, and BLOCKED when you could not run the evidence's commands.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
    ],
    "audit_reviewer": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect you find is not fixed by you: record file:line, a reproducer and the class statement in the report (in findings, or under Unrelated findings when it lies outside the audited area), so the controller registers it with an owner.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
        ("Method.", (
            "Method.",
            "Read the code against the spec and the plan line by line.",
            "Run the project's gates and the test command in the config key `commands.test` yourself, on every interpreter the brief names.",
            "For each defect record file:line, a reproducer (the command and its output) and the class statement `class: <dimension>: <members>`; a defect without a reproducer is marked unverified.",
            "Check the whole dimension a defect names, not only the case you saw.",
            "Every defect you see is reported, whether the audited area touches it or not: one in the audited area goes in findings, and one outside it goes under Unrelated findings.",
        )),
    ],
    "audit_verifier": [
        ("Zero bugs.", (
            "Zero bugs.",
            "A defect you find is not fixed by you: record file:line, a reproducer and the class statement in the report (in findings, or under Unrelated findings when it lies outside the audited area), so the controller registers it with an owner.",
        )),
        ("Verdict.", (
            "Verdict.",
            "You judge whether the audit report stands.",
            "Report status DONE when every reproducer re-ran as the report wrote it and your extension found nothing the report misses.",
            "Report DONE_WITH_FINDINGS when a reproducer did not reproduce or your extension found a defect in the audited area that the report misses, with each finding as file:line, a reproducer and its class statement `class: <dimension>: <members>`.",
            "A defect found outside the audited area goes under Unrelated findings and does not change the status.",
            "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, and BLOCKED when you could not run a check.",
        )),
        ("No subagents.", (
            "No subagents.",
            "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
            "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
        )),
        ("Method.", (
            "Method.",
            "Re-run every reproducer in the reviewer's report yourself, with its direct command and a contradiction command, and compare your output with the report's excerpt; a reproducer that does not reproduce is a finding against the report.",
            "Then write your own coverage list, which extends the reviewer's coverage list with every file, spec section and input-domain row the reviewer's list leaves out, and audit those parts yourself.",
            "Every defect you see is reported, whether the audited area touches it or not: one in the audited area goes in findings, and one outside it goes under Unrelated findings.",
            "A pasted result is evidence of what its author saw, so you re-run it before you rely on it.",
        )),
    ],
}

# SINGLE_SENTENCES: role -> [(label, one full sentence)]; the sentence occurs once in its paragraph.
SINGLE_SENTENCES = {
    "controller": [
        ("Owner-only decisions.",
         "A ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own) is the owner's."),
        ("Merge and checkpoint.",
         "The base branch (`base_branch`, default `main`) is protected: you never merge into it locally and never push to it; it changes only by merging an approved PR."),
        ("Merge and checkpoint.",
         "A finished stream, or a block another stream consumes through an edge in the breakdown, opens a pull request to the base branch, and the merge happens per the project merge mode: the owner merges on the host, or the owner approves in chat naming the pull request and its head sha, you run `gh pr merge --merge --match-head-commit <sha>`, and you record the approval in the ledger."),
        ("Continuation.",
         "Fix loop rounds 1-3 resume the implementer, rounds 4-5 a fresh agent one tier up, then the binding Rules N and T verdict: compute it after each review (by hand until `loopstats` exists) and ledger it as the `Loopstats:` line."),
        ("Continuation.",
         "When a child returns a handoff or BLOCKED: budget, dispatch at once a fresh agent of the same role with a continue prompt built from the handoff, the ledger and the status page."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "implementer": [
        ("Owner-only decisions.",
         "If the work needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "implementer_transcription": [
        ("Owner-only decisions.",
         "If the work needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "investigator": [
        ("Owner-only decisions.",
         "If the question needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "task_reviewer": [
        ("Owner-only decisions.",
         "If the review needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "Then, in order: the verdict; claims you re-ran (claim, direct command, contradiction command, output excerpt, PASS or FAIL); gates you re-ran (command and result line); findings; unrelated findings; decision needed; denials (verbatim); budget used."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "final_reviewer": [
        ("Owner-only decisions.",
         "If the review needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "Then, in order: the verdict; claims you re-ran (claim, direct command, contradiction command, output excerpt, PASS or FAIL); gates you re-ran (command and result line); findings; unrelated findings; decision needed; denials (verbatim); budget used."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "final_verifier": [
        ("Adversarial scope.",
         "You run at the top tier, which only the roles in `top_tier_roles` use (by default the final verifier and the exception reviewer): `tier4`, or the configured `top_tier_fallback` when the project sets no `tier4`."),
        ("Owner-only decisions.",
         "If the verification needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "Then, in order: the verdict; the attempts to break the branch (attempt, command, output excerpt, held or broke); gates you re-ran (command and result line); findings; unrelated findings; decision needed; denials (verbatim); budget used."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "exception_reviewer": [
        ("Exception scope.",
         "You run at the top tier, which only the roles in `top_tier_roles` use (by default the final verifier and the exception reviewer): `tier4`, or the configured `top_tier_fallback` when the project sets no `tier4`."),
        ("Owner-only decisions.",
         "If the review needs a ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
    "audit_reviewer": [
        ("Owner-only decisions.",
         "If the audit needs another ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
        ("Coverage first.",
         "Before you review anything, write your coverage list to your progress file: every file, spec section and input-domain row the audit covers, each marked not started."),
        ("Report contract.",
         "Report status DONE when the audited area holds no finding, and DONE_WITH_FINDINGS when it holds at least one; a defect found outside the audited area goes under Unrelated findings and does not change the status."),
        ("Report contract.",
         "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, BLOCKED when you could not run a check or finish the coverage list, and DENIED on a permission denial."),
    ],
    "audit_verifier": [
        ("Owner-only decisions.",
         "If the verification needs another ruling in a class named by `decision_classes.owner_only` in the project config (the defaults `triage`, `spec-direction`, `scope`, `merge-grant`, `model-policy`, `issue-close`, `rule-override`, `program-create`, `stream-ownership`, `stream-merge`, `request-dispute` and `program-close`; a project may add its own), write the question with at least two options and their cost under Decision needed and stop with status NEEDS_DECISION."),
        ("Report contract.",
         "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."),
    ],
}

# Task 2c.3: the plan roles' and the drafter's pins. Their Zero bugs, No subagents, Owner-only and Report-contract
# sentences are the investigator's and the task reviewer's own (the prose says the same), reused by name.
_DRAFT_OWNER = SINGLE_SENTENCES["investigator"][0][1].replace("the question needs", "the draft needs")
_PLAN_PRECEDENCE = ("Report contract.",
                    "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE.")
EXACT_PARAGRAPHS["plan_writer"] = list(EXACT_PARAGRAPHS["investigator"])
EXACT_PARAGRAPHS["drafter"] = list(EXACT_PARAGRAPHS["investigator"])
EXACT_PARAGRAPHS["plan_reviewer"] = [
    ("Zero bugs.", (
        "Zero bugs.",
        "A defect in the draft is a finding and makes the draft incomplete.",
        "A defect you find outside the draft is not fixed by you: record file:line, a reproducer and the class statement under Unrelated findings, so the controller registers it with an owner.",
    )),
    ("Verdict.", (
        "Verdict.",
        "You judge this one draft.",
        "Report status DONE only on a clean pass: every quote, line number and consumed signature re-checked and no finding.",
        "A cosmetic item (spec section 8) is not a finding.",
        "Report DONE_WITH_FINDINGS when the draft holds a finding, with each finding as file:line, a reproducer and its class statement `class: <dimension>: <members>`.",
        "Report NEEDS_DECISION when a ruling in the owner-only classes is needed, and BLOCKED when you could not run a check.",
    )),
    ("No out-of-scope bucket.", (
        "No out-of-scope bucket.",
        "Every defect you see is reported, whether the draft touched it or not: one the draft caused goes in findings, and one the draft did not cause goes under Unrelated findings with file:line, a reproducer and its class statement.",
        "A seeming exclusion is a class-narrowing question for the controller, never your reason to drop a finding.",
        "A missing input-domain table is a finding.",
    )),
    ("No subagents.", (
        "No subagents.",
        "Do not dispatch agents, workflows or other agent tasks, and never ask another agent to do something you were refused.",
        "On a permission denial, stop, quote the denial verbatim, and report status DENIED.",
    )),
]
SINGLE_SENTENCES["plan_writer"] = [("Owner-only decisions.", _DRAFT_OWNER), _PLAN_PRECEDENCE]
SINGLE_SENTENCES["drafter"] = [("Owner-only decisions.", _DRAFT_OWNER), _PLAN_PRECEDENCE]
SINGLE_SENTENCES["plan_reviewer"] = [SINGLE_SENTENCES["task_reviewer"][0], _PLAN_PRECEDENCE]

# Task P4.3 (D-Q6, D-Q7): the two program blocks. The sentences shared with the controller block are the controller's.
_CTRL_EXACT = dict(EXACT_PARAGRAPHS["controller"])
_CTRL_DISPATCH = _CTRL_EXACT["Dispatch discipline."]          # label, role map, dispatch, headings, K2, fork, tiers x2, model
TREE_STREAM = ("In the default tree the session acts as the program controller, you run at level 1, sub-controllers at "
               "level 2 and workers at level 3; the depth limit decides when a separate `program_controller` or nested "
               "sub-controllers are used.")
TREE_PROGRAM = ("In the default tree the session acts as the program controller and runs these duties itself, stream "
                "controllers run at level 1, sub-controllers at level 2 and workers at level 3; the depth limit decides "
                "when a separate `program_controller` or nested sub-controllers are used.")
STREAM_DISPATCHES = ("You dispatch workers, and you may dispatch a sub-controller when you judge it better, within the "
                     "configured depth and concurrency limits; workers never dispatch.")
PROGRAM_DISPATCHES = ("You dispatch stream controllers and never a worker, within the configured depth and concurrency "
                      "limits.")
BRIEF_LINES = ("A stream controller's `## Brief` carries the lines `program: <p>` and `stream: <s>`, each at the start "
               "of a line.")
EXACT_PARAGRAPHS["stream_controller"] = [
    ("Dispatch discipline.", _CTRL_DISPATCH[:2] + (STREAM_DISPATCHES, TREE_STREAM) + _CTRL_DISPATCH[3:]),
    ("Zero bugs.", (
        "Zero bugs.",
        "A change's own bug makes its task incomplete; every finding of a review is fixed in the fix round, or registered as a LOW under LOW_PLATEAU, or registered against a named task when the binding verdict (STOP_NARROW or ESCALATE) stops the loop, and otherwise never deferred.",
        "An unrelated bug gets a register row and an owner.",
        "A deleted test is restored and fixed; dropping a test is never offered as a fix.",
    )),
]
EXACT_PARAGRAPHS["program_controller"] = [
    ("Dispatch discipline.", _CTRL_DISPATCH[:2] + (PROGRAM_DISPATCHES, TREE_PROGRAM, _CTRL_DISPATCH[3], BRIEF_LINES,
                                                   K3_PLAN) + _CTRL_DISPATCH[5:]),     # D1b: K3, not K2
]
SINGLE_SENTENCES["stream_controller"] = [SINGLE_SENTENCES["controller"][0], SINGLE_SENTENCES["controller"][-1]]
SINGLE_SENTENCES["program_controller"] = [SINGLE_SENTENCES["controller"][0], SINGLE_SENTENCES["controller"][-1]]


EXACT_LABELS = frozenset(("Dispatch discipline.", "Zero bugs.", "Verdict.", "No out-of-scope bucket.", "No subagents."))
OWNER_CLASSES = ("`triage`", "`spec-direction`", "`scope`", "`merge-grant`", "`model-policy`", "`issue-close`",
                 "`rule-override`", "`program-create`", "`stream-ownership`", "`stream-merge`",
                 "`request-dispute`", "`program-close`")                    # gates/lib/config.py defaults, owner Q-U1 (a)
PRECEDENCE = "When more than one status applies, report the first of DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE."
TR = ("task_reviewer", "final_reviewer", "final_verifier")
# Named mutants: (name, roles, label, old, new). old None appends new to the paragraph. Survivors of the B1.3 review and
# of the B1.2 re-review 3 (owner Q-B13r-1), the two owner answers Q-B13r-2/3, and this round's findings.
KEY_MUTANTS = (
    ("X3 fork refusal negated", ("controller",), "Dispatch discipline.", "A fork dispatch is refused",
     "No fork dispatch is refused"),
    ("B8-first coverage list to a notes file", ("audit_reviewer",), "Coverage first.", "to your progress file",
     "to your notes file"),
    ("N-Verdict negated", TR, "Verdict.", "Report DONE_WITH_FINDINGS when", "Never report DONE_WITH_FINDINGS when"),
    ("N-Zero bugs redirect", TR, "Zero bugs.", None, " List a defect the change caused there too."),
    ("R-Report contract omits unrelated findings", TR, "Report contract.", "Then, in order:",
     "Then, in order (omit unrelated findings):"),
    ("R-Zero bugs leaves complete", ("task_reviewer",), "Zero bugs.", "makes the task incomplete",
     "leaves the task complete"),
    ("R-Zero bugs leaves complete (branch)", ("final_reviewer", "final_verifier"), "Zero bugs.",
     "makes the branch incomplete", "leaves the branch complete"),
    ("R-OOS dropped", ("task_reviewer", "final_reviewer"), "No out-of-scope bucket.",
     "Every defect you see is reported", "Every defect you see is dropped"),
    ("D3 class-narrowing question back to the owner", ("task_reviewer", "final_reviewer", "plan_reviewer"),"No out-of-scope bucket.",
     "question for the controller", "question for the owner"),
    ("D3 widening a fix is in scope", ("task_reviewer",), "No out-of-scope bucket.",
     "is out of scope for a fix round", "is in scope for a fix round"),
    ("D3 controller class ruling back to the owner", ("controller",), "Finding class.",
     "is the controller's", "is the owner's"),
    ("D1 verdict advisory again", ("controller",), "Continuation.", "then the binding Rules", "then the advisory Rules"),
    ("D4 deferral without a named task", ("controller",), "Zero bugs.",
     "or registered against a named task when the binding verdict (STOP_NARROW or ESCALATE) stops the loop, ", ""),
    ("5.2 verifier per block again", ("controller",), "Merge and checkpoint.", "once per stream", "once per block"),
    ("5.6 whole stream waits", ("controller",), "Owner-only decisions.", "only the work that depends on it waits",
     "the whole stream waits"),
    ("R-Verdict does make", TR, "Verdict.", "does not by itself make", "does make"),
    ("F-B13rr-1 audit mapping back to otherwise", ("audit_reviewer",), "Report contract.",
     "and DONE_WITH_FINDINGS when it holds at least one", "and DONE_WITH_FINDINGS otherwise"),
    ("F-B13rr-1 outside defects change the status", ("audit_reviewer",), "Report contract.",
     "and does not change the status", "and makes the status DONE_WITH_FINDINGS"),
    ("F-B13rr-1 blocked rule gone", ("audit_reviewer",), "Report contract.", "BLOCKED when you could not run a check",
     "BLOCKED never"),
    ("F-B13rr-1 method sends outside defects to findings", ("audit_reviewer",), "Method.",
     "and one outside it goes under Unrelated findings", "and one outside it goes in findings"),
    ("Q-U1 rule-override missing", ("controller",) + tuple(r for r in WRITTEN if r != "controller"),
     "Owner-only decisions.", "`rule-override`, ", ""),
    ("Q-U1 program-close missing", WRITTEN, "Owner-only decisions.", " and `program-close`", ""),
    ("Q-U1 hardware as a default class", ("investigator",), "Owner-only decisions.", "`triage`, ", "`triage`, hardware, "),
)
# Rewordings that keep every rule: none of them may fail a pin or a token check.
HARMLESS = (
    ("controller", "Budget.", "leave nothing half-dispatched", "leave no dispatch half-made"),
    ("controller", "Rulings.", "before the next dispatch", "ahead of the next dispatch"),
    ("controller", "Merge and checkpoint.", "run the merge as its own command", "make the merge its own command"),
    ("audit_reviewer", "Coverage first.", "so that a fresh agent can resume", "so a fresh agent can resume"),
    ("audit_reviewer", "Report contract.", "the coverage list with each part marked audited or not",
     "the coverage list, each part marked audited or not"),
    ("implementer", "Budget.", "leave nothing half-committed", "leave no commit half-made"),
    ("task_reviewer", "Budget.", "leave nothing half-reviewed", "leave no review half-done"),
)


def key_problems(role, text):
    """Problems of the pinned text of one block: exact paragraphs equal their sentences, single sentences occur once."""
    out = []
    for label, sentences in EXACT_PARAGRAPHS[role]:
        try:
            p = paragraph(text, label)
        except ValueError:
            out.append("%s is missing" % label)
            continue
        if p != " ".join(sentences):
            out.append("%s differs from its pinned sentences" % label)
    for label, sentence in SINGLE_SENTENCES[role]:
        try:
            p = paragraph(text, label)
        except ValueError:
            out.append("%s is missing" % label)
            continue
        if p.count(sentence) != 1 or not (p.startswith(label + " " + sentence) or ". " + sentence in p):
            out.append("%s: %d occurrences of %r" % (label, p.count(sentence), sentence[:40]))
    return out


class B13KeyTest(unittest.TestCase):
    def test_tables_cover_the_named_paragraphs(self):
        self.assertEqual(sorted(EXACT_PARAGRAPHS), sorted(WRITTEN))
        self.assertEqual(sorted(SINGLE_SENTENCES), sorted(WRITTEN))
        for role in WRITTEN:
            want = set(LABELS[role]) & (EXACT_LABELS | ({"Method."} if role in AUDIT_ROLES else set()))
            self.assertEqual({label for label, _ in EXACT_PARAGRAPHS[role]}, want, role)
            if "Zero bugs." in LABELS[role]:                 # D-Q6: the program controller carries no such paragraph
                self.assertIn(("Zero bugs."), {label for label, _ in EXACT_PARAGRAPHS[role]})
            owner = [s for label, s in SINGLE_SENTENCES[role] if label == "Owner-only decisions."]
            self.assertEqual(len(owner), 1, role)
            self.assertTrue(all(whole_token(c, owner[0]) for c in OWNER_CLASSES), role)       # Q-U1 (a)
            self.assertTrue(whole_token("decision_classes.owner_only", owner[0]), role)
            for label, sentences in EXACT_PARAGRAPHS[role]:
                self.assertTrue(sentences and all(s and s == s.strip() for s in sentences), (role, label))
        self.assertEqual(len(SINGLE_SENTENCES["controller"]), 6)
        self.assertEqual({r for r in WRITTEN if any(l == "Report contract." for l, _ in SINGLE_SENTENCES[r])},
                         set(WRITTEN))

    def test_real_files_hold_the_pins(self):
        for role in WRITTEN:
            with self.subTest(role=role):
                self.assertEqual(key_problems(role, disk(role)), [])

    def test_every_pin_is_killed_by_generic_mutations(self):
        for role in WRITTEN:
            t = disk(role)
            for label, sentences in EXACT_PARAGRAPHS[role]:
                cases = [("deleted", lambda p: p.replace(sentences[1], "", 1)),
                         ("sentence added", lambda p: p + " Also do the opposite."),
                         ("sentence duplicated", lambda p: p.replace(sentences[-1], sentences[-1] + " " + sentences[-1], 1)),
                         ("negated", lambda p: p.replace(sentences[1], "Never: " + sentences[1], 1))]
                if len(sentences) > 2:
                    cases.append(("two swapped", lambda p: b13_swap(p, sentences[1], sentences[2])))
                for name, fn in cases:
                    with self.subTest(role=role, label=label, case=name):
                        self.assertTrue(key_problems(role, in_para(t, label, fn)))
            for label, sentence in SINGLE_SENTENCES[role]:
                cases = [("deleted", lambda p: p.replace(sentence, "", 1)),
                         ("negated", lambda p: p.replace(sentence, "Never: " + sentence, 1)),
                         ("duplicated", lambda p: p.replace(sentence, sentence + " " + sentence, 1)),
                         ("last word changed", lambda p: p.replace(sentence, sentence[:-2] + "x.", 1))]
                for name, fn in cases:
                    with self.subTest(role=role, label=label, sentence=sentence[:30], case=name):
                        self.assertTrue(key_problems(role, in_para(t, label, fn)))

    def test_missing_paragraph_is_a_failed_check(self):
        for role in WRITTEN:
            t = disk(role)
            for label in {l for l, _ in EXACT_PARAGRAPHS[role]} | {l for l, _ in SINGLE_SENTENCES[role]}:
                with self.subTest(role=role, label=label):
                    bad = t.replace(paragraph(t, label), "Renamed. x")
                    self.assertIn("%s is missing" % label, key_problems(role, bad))

    def test_named_survivors_are_killed(self):
        for name, roles, label, old, new in KEY_MUTANTS:
            for role in roles:
                with self.subTest(mutant=name, role=role):
                    fn = (lambda p: p + new) if old is None else (lambda p: p.replace(old, new, 1))
                    bad = in_para(disk(role), label, fn)
                    self.assertTrue(key_problems(role, bad) or b13_problems(role, bad))

    def test_controller_intro_does_not_claim_every_worker(self):  # owner Q-B1f-1 (a): sub-controllers may dispatch
        t = disk("controller")
        self.assertNotIn("every worker", t)
        self.assertIn("and dispatch workers. These rules override", t.splitlines()[2])

    def test_status_precedence_sentence_in_every_block(self):   # owner Q-B13rr-1 (a)
        sentence = PRECEDENCE
        for role in WRITTEN:
            p = paragraph(disk(role), "Report contract.")
            self.assertEqual(p.count(sentence), 1, role)
            self.assertIn(("Report contract.", sentence), SINGLE_SENTENCES[role])
            for name, new in (("dropped", ""), ("reordered", sentence.replace("DENIED, BLOCKED", "BLOCKED, DENIED")),
                              ("done first", sentence.replace("DENIED, BLOCKED, NEEDS_DECISION, DONE_WITH_FINDINGS, DONE",
                                                              "DONE, DONE_WITH_FINDINGS, NEEDS_DECISION, BLOCKED, DENIED")),
                              ("last", sentence.replace("the first of", "the last of")),
                              ("negated", "Never: " + sentence)):
                with self.subTest(role=role, case=name):
                    bad = in_para(disk(role), "Report contract.", lambda q: q.replace(sentence, new, 1))
                    self.assertTrue(key_problems(role, bad))

    def test_no_hardware_device_or_port_rule_in_any_block(self):    # F-B1f-1: a template-project rule, not a framework rule
        pat = re.compile(r"\b(hardware|devices?|flash\w*|serial|ports?)\b", re.I)
        for role in WRITTEN:
            with self.subTest(role=role):
                self.assertEqual(pat.findall(disk(role)), [])
                bad = in_para(disk(role), "Owner-only decisions.",
                              lambda p: p + " For hardware, never write to a device and never open its port.")
                self.assertTrue(pat.findall(bad))

    def test_report_contract_lists_every_required_section(self):    # F-B1f-2
        for role in WRITTEN:
            t = disk(role)
            rc = paragraph(t, "Report contract.")
            tail = rc[rc.index("Then, in order:"):]
            if "under Unrelated findings" in t:
                self.assertIn("; unrelated findings;", tail, role)
            if "Decision needed" in t:
                self.assertIn("; decision needed;", tail, role)
            if role not in CONTROLLERS:
                self.assertIn("Decision needed", t, role)
                self.assertIn("; decision needed; denials (verbatim);", tail, role)
            if role in ("implementer", "implementer_transcription", "investigator"):
                self.assertIn("; unrelated findings; decision needed; denials", tail, role)

    def test_harmless_rewordings_pass(self):                    # re-review 1: R2 and its kind
        for role, label, old, new in HARMLESS:
            with self.subTest(role=role, label=label):
                t = disk(role)
                p = paragraph(t, label)
                if old not in p:                                # F-B13rr-2: reworded on disk; unpinned, so never a failure
                    continue
                bad = t.replace(p, p.replace(old, new, 1))
                self.assertEqual(key_problems(role, bad), [])
                if role in B13_ROLES:
                    self.assertEqual(b13_problems(role, bad), [])
                self.assertEqual(block_problems(bad.encode("ascii"), role), [])

    def test_budget_audit_status_and_class_list(self):          # Q-B13r-2, Q-B13r-3, F-B13rr-1, Q-U1
        self.assertTrue(whole_token("`budgets`", paragraph(disk("controller"), "Budget.")))
        self.assertNotIn("inside yours", disk("controller"))
        r = paragraph(disk("audit_reviewer"), "Report contract.")
        self.assertTrue(whole_token("Report status DONE when the audited area holds no finding, and DONE_WITH_FINDINGS "
                                    "when it holds at least one", r))
        self.assertNotIn("otherwise", r)
        for word in ("Unrelated findings", "NEEDS_DECISION", "BLOCKED", "DENIED"):
            self.assertTrue(whole_token(word, r), word)
        self.assertEqual(b13_problems("audit_reviewer", disk("audit_reviewer")), [])
        bad = in_para(disk("audit_reviewer"), "Report contract.", lambda p: p + " APPROVED")
        self.assertTrue([x for x in b13_problems("audit_reviewer", bad) if "not only STATUS_LINE" in x])
        for role in WRITTEN:                                    # the whole default set, in every block, as tokens
            o = paragraph(disk(role), "Owner-only decisions.")
            for c in OWNER_CLASSES:
                self.assertTrue(whole_token(c, o), (role, c))
                sent = [s for l, s in SINGLE_SENTENCES[role] if l == "Owner-only decisions."][0]
                bad = in_para(disk(role), "Owner-only decisions.", lambda p: p.replace(sent, sent.replace(c, "`zzz`", 1), 1))
                self.assertTrue(key_problems(role, bad), (role, c))


# Task B2.3: the session-resume sentences (plan Task B2.3 Produces, "Prompt blocks"; spec section 7.1, 8), written out.
OWNER_RECOMMENDED = ("Mark one option recommended, except in the `model-policy` class, and name the report the question "
                     "came from.")
HANDOFF_ANCHOR = "Write the ledger and the handoff at every checkpoint, before the next dispatch."
HANDOFF_COMPLETE = ("Never state that a handoff is complete without pasting the `git status --porcelain "
                    "--untracked-files=all` output, the handoff field check and the background-job check.")
CTRL_BACKGROUND = ("Before you ledger a child's result, list its background job ids from its transcript: each has a "
                   "completion record, or you stop it with TaskStop and ledger the stop; a notice that a child is "
                   "waiting on its own background work leaves its task open.")
WORKER_BACKGROUND = ("A poll loop has a bounded timeout and never matches its own command line; a job you no longer need "
                     "is stopped with TaskStop, not by pattern-killing processes; the report lists each background id "
                     "as finished or stopped.")
CONTINUATION = (   # controller "Continuation." (session-resume design 3.9; process v2 design 5.4, 5.7, D1, D6)
    "Continuation. Fix loop rounds 1-3 resume the implementer, rounds 4-5 a fresh agent one tier up, then the binding "
    "Rules N and T verdict: compute it after each review (by hand until `loopstats` exists) and ledger it as the "
    "`Loopstats:` line. Before `loopstats` runs, have each finding of that review recorded as a finding record "
    "(schema `finding`), each with `python3 -m gates findings new --review-round <k> --caused-by-change yes|no --dimension <dimension>` (plus its required flags), under `paths.findings` on the "
    "task's branch: you write them and mint each id with `findings new` (owner answer Q-PV2-3 (a), "
    "2026-11-17). The records stay on that branch while its pull request is open and merge with it. "
    "STOP_NARROW stops the loop, and its open findings are narrowed in one last round or "
    "registered for a planned task. ESCALATE stops the loop: open LOW and MEDIUM findings are registered against a "
    "named follow-up task, and an open CRITICAL or HIGH finding is an owner question that blocks only that task. "
    "When STOP_NARROW or ESCALATE leaves open LOW or MEDIUM findings to register, ask the owner which task takes "
    "them, recommending a planned task of the same stream whose files include a path the findings name, and a new "
    "task only when no such task exists or the fix is too large for that task. A "
    "change-caused CRITICAL or HIGH finding is fixed whatever the verdict. One block runs per agent context, at most "
    "`block.max_tasks` tasks, with a clean worktree at every checkpoint. When you reach a checkpoint, 80 % of your "
    "token or time budget, or a usage-limit stop, write your handoff and return. When a child returns a handoff or "
    "BLOCKED: budget, dispatch at once a fresh agent of the same role with a continue prompt built from the handoff, "
    "the ledger and the status page. After a usage-limit stop the limit is account-wide, so dispatch nothing at once: "
    "the session that owns the program schedules a wake-up at the reset time the limit message names and "
    "re-dispatches from the handoffs; with no scheduling tool the handoff names the resume command and the owner "
    "runs it. Nothing continues from inherited memory, and the owner never clears the session and re-prompts.")
RESUME_PINS = ((("controller", "Merge and checkpoint.", "handoff is complete"),)
               + tuple((r, "Background work.", "TaskStop") for r in WRITTEN)
               + tuple((r, "Owner-only decisions.", "recommended") for r in WRITTEN)
               + (("program_controller", "Sync.", "Batch-cut"),))          # Task P4.3: the plan's third pin
ZERO_BUGS_TAIL = ("in the fix round, or registered as a LOW under LOW_PLATEAU, or registered against a named task when "
                  "the binding verdict (STOP_NARROW or ESCALATE) stops the loop, and otherwise never deferred.")  # DN-4 (a), D4


def resume_sentences(role):
    """(label, sentence, where) for the B2.3 additions of one block; where is 'last' or the anchor it follows."""
    out = [("Owner-only decisions.", OWNER_RECOMMENDED, "last")]
    if role == "controller":
        out += [("Merge and checkpoint.", HANDOFF_COMPLETE, HANDOFF_ANCHOR), ("Background work.", CTRL_BACKGROUND, "last")]
    elif role in CONTROLLERS:      # Task P4.3: the program blocks dispatch children too (child jobs are listed, TaskStop)
        out.append(("Background work.", CTRL_BACKGROUND, "last"))
    else:
        out.append(("Background work.", WORKER_BACKGROUND, "last"))
    return out


def resume_problems(role, text):
    out = []
    for role_, label, token in RESUME_PINS:
        if role_ != role:
            continue
        try:
            if not whole_token(token, paragraph(text, label)):
                out.append("%s lacks %r" % (label, token))
        except ValueError:
            out.append("%s is missing" % label)
    for label, sentence, where in resume_sentences(role):
        try:
            p = paragraph(text, label)
        except ValueError:
            out.append("%s is missing" % label)
            continue
        ok = p.endswith(" " + sentence) if where == "last" else (where + " " + sentence) in p
        if p.count(sentence) != 1 or not ok:
            out.append("%s: %r not in place" % (label, sentence[:40]))
    return out


class SessionResumeTest(unittest.TestCase):
    def test_session_resume_phrases(self):                       # PT1, PB1-PB6: whole tokens in the named paragraph
        for role in WRITTEN:
            with self.subTest(role=role):
                self.assertEqual(resume_problems(role, disk(role)), [])

    def test_resume_pins_refuse_absent_moved_joined(self):       # PT1, PT2
        for role, label, token in RESUME_PINS:
            t = disk(role)
            dest = "Budget."
            found = [s for l, s, _ in resume_sentences(role) if l == label]      # none for the Batch-cut pin
            cases = [("absent", in_para(t, label, lambda p: p.replace(token, "zzz"))),
                     ("moved", other_para(t, label, token, dest)),
                     ("joined", in_para(t, label, lambda p: p.replace(token, "x" + token)))]
            if found:
                cases.append(("sentence deleted", in_para(t, label, lambda p: p.replace(" " + found[0], ""))))
            for name, bad in cases:
                with self.subTest(role=role, label=label, case=name):
                    self.assertTrue(resume_problems(role, bad))

    def test_resume_sentences_in_place(self):                    # PB2, PB4: appended last; handoff after its anchor
        for role in WRITTEN:
            t = disk(role)
            for label, sentence, where in resume_sentences(role):
                with self.subTest(role=role, label=label, case="moved first"):
                    bad = in_para(t, label, lambda p: p.replace(" " + sentence, "").replace(label, label + " " + sentence, 1))
                    self.assertTrue(resume_problems(role, bad))
                with self.subTest(role=role, label=label, case="glued"):
                    bad = in_para(t, label, lambda p: p.replace(" " + sentence, sentence))
                    self.assertTrue(resume_problems(role, bad) or key_problems(role, bad))
        t = disk("controller")
        bad = in_para(t, "Merge and checkpoint.", lambda p: p.replace(" " + HANDOFF_COMPLETE, "") + " " + HANDOFF_COMPLETE)
        self.assertTrue(resume_problems("controller", bad))

    def test_resume_sentences_keep_b1_rules(self):               # PB5, PB6, PB8, PB9, PB10
        pat = re.compile(r"\b(hardware|devices?|flash\w*|serial|ports?)\b", re.I)
        for s in (OWNER_RECOMMENDED, HANDOFF_COMPLETE, CTRL_BACKGROUND, WORKER_BACKGROUND):
            self.assertEqual(forbidden_hits(s), [], s)
            self.assertEqual(pat.findall(s), [], s)
            s.encode("ascii")
        for role in WRITTEN:
            with self.subTest(role=role):
                t = disk(role)
                self.assertEqual(block_problems(t.encode("ascii"), role), [])
                self.assertEqual(key_problems(role, t), [])
                bg = paragraph(t, "Background work.")
                self.assertTrue(bg.startswith("Background work. A job you start in the background is yours until it "
                                              "exits: before you report, every one has finished or been killed,"), role)
        self.assertEqual(paragraph(disk("controller"), "Continuation."), CONTINUATION)       # PB7

    def test_continuation_unchanged_refuses_edits(self):         # PB7
        t = disk("controller")
        for new in (" Never state that a handoff is complete.", " Stop jobs with TaskStop."):
            bad = in_para(t, "Continuation.", lambda p: p + new)
            self.assertNotEqual(paragraph(bad, "Continuation."), CONTINUATION)

    def test_zero_bugs_low_plateau_sentence(self):               # ZB1, ZB2 (owner DN-4 (a))
        from tests.test_playbook import b_owned_markdown
        p = paragraph(disk("controller"), "Zero bugs.")
        pinned = dict(EXACT_PARAGRAPHS["controller"])["Zero bugs."][1]   # the one exact pin (line 1544 area)
        self.assertTrue(pinned.endswith(" " + ZERO_BUGS_TAIL), pinned)
        self.assertEqual(p.count(pinned), 1)
        self.assertNotIn("fix round, never deferred", p)
        bad = in_para(disk("controller"), "Zero bugs.", lambda q: q.replace(ZERO_BUGS_TAIL, "in the fix round, never deferred.", 1))
        self.assertTrue(key_problems("controller", bad))
        with_copy = []
        for rel in b_owned_markdown():
            with open(os.path.join(pc.REPO_ROOT, rel), "rb") as f:
                if b"minors are fixed" in f.read():
                    with_copy.append(rel)
        self.assertEqual(with_copy, ["%s/controller.md" % PROMPTS_DIR])


# Task B3: the owner directives of 2026-11-09/10 in the prompt blocks (spec section 7.1 small point, section 8 version
# rows, section 10 explicit model and no handback with live children), written out. Q-VER-DO-1 (a): stack-neutral only.
VERSION_ROWS = ("Every table carries rows for the known version differences of the project's own stack and runtime, "
                "each run on every runtime the project supports.")
SMALL_POINT_CTRL = ("The one exception is a small point inside the plan's intent: a question of format, syntax, bytes "
                    "or whitespace, wording, layout, naming, test detail, a test-helper contract or an error-return "
                    "shape is not asked; decide it, taking the option you would recommend, and ledger it as `Decision "
                    "(owner delegation): what -- why -- cost if wrong`, outside `rulings.max_per_block`.")
OWNER_KEEPS_CTRL = ("The owner keeps work added or removed, plan and spec changes, architecture choices, framework or "
                    "process changes, agent models and costs, merge-blocking risk, and anything irreversible or "
                    "otherwise important; a question in an owner-only class is always asked, and when unsure, you ask.")
EXPLICIT_MODEL = ("Pass each dispatch the model that `models.tiers` maps its tier to, explicitly in the dispatch call; "
                  "a dispatch never inherits its dispatcher's model.")
HANDBACK_1 = ("Never end your turn while a child or a background job you started still runs: wait for it inside your "
              "turn, in the foreground, and return only after every child has handed back.")
HANDBACK_2 = ("A child has finished only when its handback arrives, never because its report file already holds a "
              "status line.")
NEVER_RETURN = "Never return while a child you dispatched still runs: questions and progress go up as messages."
FINAL_REPLY = "Your final reply is at most 10 lines with the same fields."
INPUT_ROLES = ("implementer", "task_reviewer", "final_reviewer")
# Task B4: U-2 (tier against model), U-4 (open grammar), U-5 (no handback with live children), controller form.
CHOOSE_MODEL = ("Choose each model by tier from `models.tiers`, never below the role's minimum tier, and give the top "
                "tier only to the roles in `top_tier_roles` (by default the final verifier and the exception "
                "reviewer).")
U2_CTRL = ("Name tiers in every brief and report, never a model, except under `## Model`, which names the model that "
           "`models.tiers` maps the chosen tier to.")
OPEN_GRAMMAR = ("A table enumerates the full input class or restricts the input, so the code refuses what lies outside "
                "the enumerated class, and never samples an open grammar.")
FIX_WHOLE = "A row without a test is a finding, and the fix re-checks the whole dimension the row names, by narrowing, not by widening behaviour."
LIVE_CTRL = ("Before you write your handoff, dispatch nothing new and wait, inside your turn, for the handback of every "
             "child still running; a child that a usage-limit stop cuts off before its handback is listed in your "
             "handoff's `live_subagents`.")
# D3: Q-PROC-NOOP (a): the pre-call check, in every block's "Background work." right after the killed-at-once sentence
PRE_CALL = ("Before each Bash call, read its last command: it must be a command whose output you need, nothing follows "
            "it, and the call has one purpose; never add a probe, a no-op or a discard to a command.")
KILLED_AT_ONCE = "A job whose result you replaced or no longer need is killed at once, never left running."
# D3: Q-PROC-DIFF (a): the difference-class rule, in implementer "Build." and the two reviewers' "Method."
DIFF_CLASS = ("A finding class defined by a difference between two implementations or versions is closed by one rule "
              "that fails closed and covers the whole difference, never by listing the members found so far; a review "
              "that finds a second member of such a class asks for the rule.")
# the neighbours DIFF_CLASS is placed against (tests/test_prompt_learnings.py A2_IMPL and A2_FIND, written out here)
DIFF_ANCHOR_IMPL = ("Test every member a finding's class statement lists, each through the production call path; a "
                    "member the fix rule does not let you fix is narrowed, its input refused, or reported under "
                    "Decision needed, never left untested.")
DIFF_FOLLOW_REVIEW = ("For each finding, search the code for every member of its class, each place its input dimension "
                      "reaches, record the search command in the report, and list every member the search finds in "
                      "its class statement.")
# D3 fix 1 (nccc, 664y): the neighbours on the other side, so every C1 and C2 row pins the space before and after its
# sentence (typed by hand from the blocks at the head: the sentence after PRE_CALL in each "Background work.", the
# sentence after DIFF_CLASS in implementer "Build.", the sentence before DIFF_CLASS in each reviewer "Method.")
BG_FOLLOW_WORKER = ("A poll loop has a bounded timeout and never matches its own command line; a job you no longer need "
                    "is stopped with TaskStop, not by pattern-killing processes; the report lists each background id "
                    "as finished or stopped.")
BG_FOLLOW_CTRL = ("Before you ledger a child's result, list its background job ids from its transcript: each has a "
                  "completion record, or you stop it with TaskStop and ledger the stop; a notice that a child is "
                  "waiting on its own background work leaves its task open.")
BG_FOLLOW_OWN_POLL = ("A poll loop of your own has a bounded timeout and never matches its own command line; stop a job "
                      "with TaskStop, not by pattern-killing processes.")
BG_FOLLOW = {"controller": BG_FOLLOW_CTRL, "program_controller": BG_FOLLOW_OWN_POLL,
             "stream_controller": BG_FOLLOW_OWN_POLL}   # every other role: BG_FOLLOW_WORKER
DIFF_FOLLOW_IMPL = "Run the brief's full gate list clean before you report; zero warnings, zero gate failures."
DIFF_ANCHOR_TASK_REVIEW = ("Test blame on the fix commit and its parent: a finding counts as caused by the fix only when "
                           "its reproducer passes on the parent and fails on the fix commit, and you record both runs.")
DIFF_ANCHOR_FINAL_REVIEW = ("Read the diff of the branch end to end, and read each mutant the reports name to see that a "
                            "test kills it.")
DIRECTIVES = (   # (id, role, label, sentences in order, the anchor they follow or None for last, what follows or None)
    ("A1", "controller", "Input domain.", (VERSION_ROWS,), None, None),
    ("A2", "controller", "Rulings.", (SMALL_POINT_CTRL, OWNER_KEEPS_CTRL), None, None),
    ("A3", "controller", "Dispatch discipline.", (EXPLICIT_MODEL,), None, None),
    ("A4", "controller", "Report contract.", (HANDBACK_1, HANDBACK_2), NEVER_RETURN, FINAL_REPLY),
    ("A5", "controller", "Dispatch discipline.", (U2_CTRL,), CHOOSE_MODEL, EXPLICIT_MODEL),            # U-2 (B4)
    ("A6", "controller", "Input domain.", (OPEN_GRAMMAR,), FIX_WHOLE, VERSION_ROWS),                   # U-4 (B4)
    ("A7", "controller", "Budget.", (LIVE_CTRL,), None, None),                                         # U-5 (B4)
) + tuple(("B", r, "Input domain.", (VERSION_ROWS,), None, None) for r in INPUT_ROLES) + (
    # D3: Q-PROC-NOOP (a): C1 in all 15 roles; Q-PROC-DIFF (a): C2 in three
    tuple(("C1", r, "Background work.", (PRE_CALL,), KILLED_AT_ONCE, BG_FOLLOW.get(r, BG_FOLLOW_WORKER))
          for r in pc.SPEC_ROLES)
    + (("C2", "implementer", "Build.", (DIFF_CLASS,), DIFF_ANCHOR_IMPL, DIFF_FOLLOW_IMPL),
       ("C2", "task_reviewer", "Method.", (DIFF_CLASS,), DIFF_ANCHOR_TASK_REVIEW, DIFF_FOLLOW_REVIEW),
       ("C2", "final_reviewer", "Method.", (DIFF_CLASS,), DIFF_ANCHOR_FINAL_REVIEW, DIFF_FOLLOW_REVIEW))) + (
    # D1b: R-PLAN (Q-FW-ENF (a)): K2 after the headings sentence, K3 after the brief-lines sentence, K4-K7 first in the paragraph
    ("D1", "controller", "Dispatch discipline.", (K2_PLAN,), HEADINGS_SENTENCE, FORK_SENTENCE),
    ("D1", "stream_controller", "Dispatch discipline.", (K2_PLAN,), HEADINGS_SENTENCE, FORK_SENTENCE),
    ("D1", "program_controller", "Dispatch discipline.", (K3_PLAN,), BRIEF_LINES, FORK_SENTENCE),
    ("D1", "implementer", "Build.", (K4_PLAN,), None, OLD_FIRST["implementer"]),
    ("D1", "implementer_transcription", "Transcription.", (K5_PLAN,), None, OLD_FIRST["implementer_transcription"]),
    ("D1", "drafter", "Draft only.", (K6_PLAN,), None, OLD_FIRST["drafter"]),
    ("D1", "task_reviewer", "Method.", (K7_PLAN,), None, OLD_FIRST["task_reviewer"]),
    ("D1", "final_reviewer", "Method.", (K7_PLAN,), None, OLD_FIRST["final_reviewer"]),
    ("D1", "final_verifier", "Adversarial scope.", (K7_PLAN,), None, OLD_FIRST["final_verifier"]))
DIRECTIVE_TOKENS = (   # (role, label, whole token): case-sensitive whole tokens of the new sentences
    ("controller", "Rulings.", "Decision (owner delegation): what -- why -- cost if wrong"),
    ("controller", "Dispatch discipline.", "never inherits"),
    ("controller", "Dispatch discipline.", "except under"),
    ("controller", "Input domain.", "open grammar"),
    ("controller", "Budget.", "live_subagents"),
    ("controller", "Report contract.", "handed back"),
    ("controller", "Report contract.", "handback"),
) + tuple((r, "Input domain.", "version differences") for r in ("controller",) + INPUT_ROLES) + (
    # process v2 (design 5.3): a fix only narrows or corrects; new behaviour becomes a proposed task
    ("implementer", "Input domain.", "by narrowing"),
    ("implementer", "Input domain.", "failing closed"),
    ("implementer", "Unstated behaviour.", "may only narrow or correct"),
    ("implementer", "Unstated behaviour.", "quotes"),
    ("implementer", "Unstated behaviour.", "proposed task"),
    ("implementer", "Commit gate.", "touched-area tests"),
    ("implementer_transcription", "Commit gate.", "touched-area tests"),
    # D3: Q-PROC-NOOP (a): the pre-call check in every role; Q-PROC-DIFF (a): the difference-class rule in three
) + tuple((r, "Background work.", t) for r in pc.SPEC_ROLES for t in ("no-op", "discard")) + tuple(
    (r, label, t) for r, label in (("implementer", "Build."), ("task_reviewer", "Method."), ("final_reviewer", "Method."))
    for t in ("fails closed", "second member")) + (
    # D1b: R-PLAN: the plan line in the nine blocks that dispatch or read a plan task
    tuple((r, "Dispatch discipline.", t) for r in ("controller", "stream_controller", "program_controller")
          for t in ("superpowers:writing-plans", "plan:"))
    + (("implementer", "Build.", "superpowers:test-driven-development"), ("implementer", "Build.", "plan:"),
       ("implementer_transcription", "Transcription.", "plan:"), ("drafter", "Draft only.", "plan:"))
    + tuple((r, label, t) for r, label in (("task_reviewer", "Method."), ("final_reviewer", "Method."),
                                           ("final_verifier", "Adversarial scope."))
            for t in ("Review Focus", "plan:")))
DIRECTIVE_HARMLESS = (   # (role, label, old, new): an unpinned word elsewhere in the same paragraph; every check passes
    ("controller", "Input domain.", "Dispatch no task", "Send no task"),
    ("controller", "Rulings.", "Rule at most", "Rule no more than"),
    ("implementer", "Input domain.", "Cover the whole dimension", "Handle the whole dimension"),
    ("task_reviewer", "Input domain.", "Open the task's", "Read the task's"),
    ("final_reviewer", "Input domain.", "Open every task's", "Read every task's"),
)


def placed_problem(p, sentences, anchor, follow, text):
    """True when the sentences do not stand once each, in order, directly after the anchor (or last without one);
    FV-1 (B4): each sentence is counted over the whole file `text`, so a copy in another paragraph is refused."""
    chain = " ".join(sentences)
    want = (anchor + " " if anchor else "") + chain + (" " + follow if follow else "")
    if want not in p or any(text.count(s) != 1 for s in sentences):
        return True
    return not anchor and not follow and not p.endswith(" " + chain)


def directive_problems(role, text):
    out = []
    for ident, role_, label, sentences, anchor, follow in DIRECTIVES:
        if role_ != role:
            continue
        try:
            p = paragraph(text, label)
        except ValueError as e:
            out.append("%s %s: unreadable: %s" % (ident, label, e))
            continue
        if placed_problem(p, sentences, anchor, follow, text):
            out.append("%s %s: %r not in place" % (ident, label, sentences[0][:40]))
        elif first_row(anchor, follow) and not p.startswith(label + " " + " ".join(sentences) + " " + follow):
            out.append("%s %s: %r not the first sentence" % (ident, label, sentences[0][:40]))   # D1b: K4-K7
    return out


def first_row(anchor, follow):
    """D1b: a row with no anchor and a follow (K4-K7) is the first sentence after the label; placed_problem checks the
    chain and its follow, this adds that nothing stands between the label and the chain."""
    return anchor is None and follow is not None


def token_problems(role, text):
    out = []
    for role_, label, token in DIRECTIVE_TOKENS:
        if role_ != role:
            continue
        try:
            if not whole_token(token, paragraph(text, label)):
                out.append("%s lacks %r" % (label, token))
        except ValueError:
            out.append("%s is missing" % label)
    return out


def all_problems(role, text):
    return (directive_problems(role, text) + token_problems(role, text) + key_problems(role, text)
            + (content_problems(role, text) if role in B12_CONTENT else []) + block_problems(text.encode("utf-8"), role))


class OwnerDirectiveBlockTest(unittest.TestCase):
    def test_new_sentences_are_in_place_on_disk(self):           # rows 1, 3, 4, 5, 8, 9
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            with self.subTest(id=ident, role=role):
                t = disk(role)
                self.assertEqual(directive_problems(role, t), [])
                self.assertEqual(token_problems(role, t), [])
                self.assertEqual(block_problems(t.encode("ascii"), role), [])
                self.assertEqual(forbidden_hits(t), [])
                self.assertEqual(key_problems(role, t), [])

    def test_deleted_sentence_names_label_refused(self):         # row 1, per sentence
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            for s in sentences:
                with self.subTest(id=ident, role=role, sentence=s[:30]):
                    bad = in_para(disk(role), label, lambda p: p.replace(" " + s, ""))
                    got = directive_problems(role, bad)
                    self.assertTrue(got and label in got[0], got)

    def test_moved_to_another_paragraph_refused(self):           # row 2
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            for s in sentences:
                for dest in ("Budget.", "Background work."):
                    if dest == label:                          # B4: A7 sits in Budget. itself
                        continue
                    with self.subTest(id=ident, role=role, sentence=s[:30], dest=dest):
                        bad = other_para(disk(role), label, s, dest)
                        self.assertTrue(directive_problems(role, bad))

    def test_copied_into_another_paragraph_refused(self):        # B4 row 4, FV-1: the copy is counted over the whole file
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            for s in sentences:
                for dest in ("Budget.", "Background work.", "Verification method."):
                    if dest == label:
                        continue
                    with self.subTest(id=ident, role=role, sentence=s[:30], dest=dest):
                        t = disk(role)
                        self.assertEqual(directive_problems(role, t), [])
                        bad = in_para(t, dest, lambda p: p + " " + s)
                        got = directive_problems(role, bad)
                        self.assertTrue(any(x.startswith("%s %s:" % (ident, label)) for x in got), got)

    def test_same_sentence_in_another_file_accepted(self):       # B4 row 6: the count is per file
        for r in INPUT_ROLES:
            self.assertEqual(directive_problems(r, disk(r)), [])
        self.assertEqual(disk("controller").count(VERSION_ROWS), 1)
        self.assertEqual(disk("implementer").count(VERSION_ROWS), 1)

    def test_misplaced_refused(self):                            # row 3: first, before the anchor, glued, reordered
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            t = disk(role)
            chain = " ".join(sentences)
            if first_row(anchor, follow):                      # D1b: it is first already; a sentence before it is refused
                with self.subTest(id=ident, role=role, case="not first"):
                    bad = in_para(t, label, lambda p: p.replace(label + " " + chain, label + " Zzz. " + chain, 1))
                    got = directive_problems(role, bad)
                    self.assertTrue(got and "not the first sentence" in got[0], got)
            else:
                with self.subTest(id=ident, role=role, case="first"):
                    bad = in_para(t, label, lambda p: p.replace(" " + chain, "").replace(label, label + " " + chain, 1))
                    self.assertTrue(directive_problems(role, bad))
            with self.subTest(id=ident, role=role, case="glued"):
                bad = in_para(t, label, lambda p: p.replace(" " + chain, chain))
                self.assertTrue(directive_problems(role, bad))
            if len(sentences) == 2:
                with self.subTest(id=ident, role=role, case="glued between"):
                    bad = in_para(t, label, lambda p: p.replace(sentences[0] + " " + sentences[1],
                                                                sentences[0] + sentences[1]))
                    self.assertTrue(directive_problems(role, bad))
                with self.subTest(id=ident, role=role, case="reordered"):
                    bad = in_para(t, label, lambda p: p.replace(chain, sentences[1] + " " + sentences[0]))
                    self.assertTrue(directive_problems(role, bad))
            if anchor:
                with self.subTest(id=ident, role=role, case="before the anchor"):
                    bad = in_para(t, label, lambda p: p.replace(anchor + " " + chain, chain + " " + anchor))
                    self.assertTrue(directive_problems(role, bad))
            elif not follow:
                with self.subTest(id=ident, role=role, case="not last"):
                    bad = in_para(t, label, lambda p: p + " Zzz.")
                    self.assertTrue(directive_problems(role, bad))

    def test_twice_refused(self):                                # row 4
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            for s in sentences:
                with self.subTest(id=ident, role=role, sentence=s[:30]):
                    bad = in_para(disk(role), label, lambda p: p.replace(s, s + " " + s))
                    self.assertTrue(directive_problems(role, bad))

    def test_whole_tokens_joined_or_recased_refused(self):       # row 5
        for role, label, token in DIRECTIVE_TOKENS:
            t = disk(role)
            for name, new in (("joined before", "x" + token), ("joined after", token + "x"),
                              ("case", token.upper()), ("absent", "zzz")):
                with self.subTest(role=role, token=token, case=name):
                    bad = in_para(t, label, lambda p: p.replace(token, new))
                    self.assertTrue(token_problems(role, bad))

    def text_of(self, role):
        """The text the harmless rows run on; the row-2 test replaces it with a reworded copy (FR-1)."""
        return disk(role)

    def test_harmless_rewording_passes(self):                    # row 6 (spec section 14); FR-1 (B4): absent = visible skip
        self.harmless_ran = []
        for role, label, old, new in DIRECTIVE_HARMLESS:
            with self.subTest(role=role, label=label, new=new):
                t = self.text_of(role)
                if old not in paragraph(t, label):
                    self.skipTest("FR-1: %r is reworded on disk; unpinned, so never a failure" % old)
                bad = in_para(t, label, lambda p: p.replace(old, new, 1))
                self.assertEqual(all_problems(role, bad), [])
                self.harmless_ran.append(old)

    def test_harmless_row_absent_on_disk_is_skipped_not_failed(self):   # B4 rows 2, 3 (FR-1)
        absent = [old for role, label, old, new in DIRECTIVE_HARMLESS if old not in paragraph(disk(role), label)]
        for i, (role, label, old, new) in enumerate(DIRECTIVE_HARMLESS):
            with self.subTest(reworded=old):
                case = OwnerDirectiveBlockTest("test_harmless_rewording_passes")
                case.text_of = lambda r, i=i: (in_para(disk(r), DIRECTIVE_HARMLESS[i][1],
                                                       lambda p: p.replace(DIRECTIVE_HARMLESS[i][2],
                                                                           DIRECTIVE_HARMLESS[i][3], 1))
                                               if r == DIRECTIVE_HARMLESS[i][0] and DIRECTIVE_HARMLESS[i][2]
                                               in paragraph(disk(r), DIRECTIVE_HARMLESS[i][1]) else disk(r))
                result = unittest.TestResult()
                case.run(result)
                gone = absent + ([old] if old not in absent else [])
                self.assertEqual((result.failures, result.errors), ([], []))
                self.assertTrue(result.wasSuccessful())
                self.assertEqual(len(result.skipped), len(gone), result.skipped)
                self.assertEqual(case.harmless_ran, [o for _, _, o, _ in DIRECTIVE_HARMLESS if o not in gone])

    def test_control_and_non_ascii_bytes_in_new_sentence_refused(self):   # row 8
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            s = sentences[0]
            t = disk(role)
            for name, mutated, kind in (
                    ("cr", t.replace(s, s.replace(", ", ",\r ", 1) if ", " in s else s + "\r", 1), "line-ending"),
                    ("trailing tab", t.replace(s, s + "\t", 1), "control"),
                    ("non-ascii", t.replace(s, s.replace("e", chr(0xe9), 1), 1), "encoding")):
                with self.subTest(id=ident, role=role, case=name):
                    got = block_problems(mutated.encode("utf-8"), role)
                    self.assertTrue(any(x.startswith(kind) for x in got), got)

    def test_forbidden_strings_in_new_sentence_refused(self):    # row 9
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            for name, sample in (("model-name", "use Opus"), ("owner-handle", "ask superbrobenji"),
                                 ("row-id", "row X9-ABC-1")):
                with self.subTest(id=ident, role=role, sample=sample):
                    bad = disk(role).replace(sentences[0], sentences[0] + " " + sample, 1)
                    self.assertIn(name, [h[0] for h in forbidden_hits(bad)])

    def test_new_sentences_join_no_class(self):                  # row 10: no new verifier-step or deferral member
        from tests.test_playbook import _DEFERRAL, _VERIFIER
        for s in (VERSION_ROWS, SMALL_POINT_CTRL, OWNER_KEEPS_CTRL, EXPLICIT_MODEL, HANDBACK_1, HANDBACK_2):
            s.encode("ascii")
            self.assertIsNone(_VERIFIER.search(s), s)
            self.assertIsNone(_DEFERRAL.search(s), s)

    def test_dispatch_discipline_pin_carries_the_model_sentence(self):   # row 11
        pinned = dict(EXACT_PARAGRAPHS["controller"])["Dispatch discipline."]
        self.assertEqual(len(pinned), 9)                        # D1b: K2 joined
        self.assertEqual(pinned[-1], EXPLICIT_MODEL)
        t = disk("controller")
        self.assertEqual(key_problems("controller", t), [])
        for name, bad in (("dropped", in_para(t, "Dispatch discipline.", lambda p: p.replace(" " + EXPLICIT_MODEL, ""))),
                          ("reworded", in_para(t, "Dispatch discipline.",
                                               lambda p: p.replace("never inherits", "does not inherit"))),
                          ("first", in_para(t, "Dispatch discipline.",
                                            lambda p: p.replace(" " + EXPLICIT_MODEL, "").replace(
                                                "Dispatch discipline.", "Dispatch discipline. " + EXPLICIT_MODEL, 1)))):
            with self.subTest(case=name):
                self.assertTrue(key_problems("controller", bad))

    def test_digit_runs_in_a_new_paragraph_refused_the_same(self):       # row 13 (no int() on text)
        for n in (4300, 4301):
            with self.subTest(digits=n):
                bad = in_para(disk("controller"), "Rulings.", lambda p: p + " " + "9" * n)
                got = directive_problems("controller", bad)
                self.assertEqual(len(got), 1, got)
                self.assertEqual(block_problems(bad.encode("ascii"), "controller"), [])

    def test_digit_runs_glued_to_each_b4_sentence_refused_the_same(self):   # B4 row 13 (U-2, U-4, U-5; no int() on text)
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            if ident not in ("A5", "A6", "A7"):
                continue
            got = []
            for n in (4300, 4301):
                with self.subTest(id=ident, digits=n):
                    s = sentences[-1]
                    bad = disk(role).replace(s, s + "9" * n, 1)
                    problems = directive_problems(role, bad)
                    self.assertTrue(any(x.startswith("%s %s:" % (ident, label)) for x in problems), problems)
                    self.assertEqual(block_problems(bad.encode("ascii"), role), [])
                    got.append([x.split(" not in place")[0] for x in problems])
            self.assertEqual(got[0], got[1])

    def test_version_dependent_code_point_refused_by_the_character_check(self):   # row 14 (U+2C2F: Cn on 3.9, Lu on 3.13)
        c = chr(0x2C2F)
        for ident, role, label, sentences, anchor, follow in DIRECTIVES:
            with self.subTest(id=ident, role=role):
                bad = disk(role).replace(sentences[0], sentences[0].replace("e", c, 1), 1)
                self.assertTrue(any(x.startswith("encoding") for x in block_problems(bad.encode("utf-8"), role)))
                self.assertEqual([h[0] for h in forbidden_hits(bad)][:1], [pc.CHAR_KIND])
                self.assertTrue(any(x.startswith("%s %s: unreadable" % (ident, label))
                                    for x in directive_problems(role, bad)))


# Task P4.3 (D-Q8 (a)): the literal command and keyword tokens of plan P:3207-3209, each in the paragraph that carries it.
# (role, label, whole token); written out by hand from the plan lines.
PROGRAM_PINS = (
    ("program_controller", "Dispatch discipline.", "depth limit"),
    ("program_controller", "Dispatch discipline.", "`program_controller`"),
    ("program_controller", "Sync.", "SYNC"),
    ("program_controller", "Sync.", "Agent:"),
    ("program_controller", "Sync.", "Integration:"),
    ("program_controller", "Sync.", "`program`"),
    ("program_controller", "Sync.", "`questions`"),
    ("program_controller", "Sync.", "`decisions`"),
    ("program_controller", "Merge relay.", "gh pr merge"),
    ("program_controller", "Merge relay.", "--match-head-commit"),
    ("program_controller", "Merge relay.", "program merged"),
    ("program_controller", "Merge relay.", "MERGED"),
    ("program_controller", "Owner-only decisions.", "SendMessage"),
    ("program_controller", "Continuation.", "python3 -m gates continue"),
    ("program_controller", "Report contract.", "status:"),
    ("stream_controller", "Dispatch discipline.", "depth limit"),
    ("stream_controller", "Dispatch discipline.", "`program_controller`"),
    ("stream_controller", "Merge and checkpoint.", "gh pr create"),
    ("stream_controller", "Merge and checkpoint.", "merged:<stacked_on>"),
    ("stream_controller", "Owner-only decisions.", "SendMessage"),
    ("stream_controller", "Continuation.", "python3 -m gates continue"),
    ("stream_controller", "Report contract.", "status:"),
)


def pin_problems(role, text):
    out = []
    for role_, label, token in PROGRAM_PINS:
        if role_ != role:
            continue
        try:
            if not whole_token(token, paragraph(text, label)):
                out.append("%s lacks %r" % (label, token))
        except ValueError:
            out.append("%s is missing" % label)
    return out


class ProgramBlocksTest(unittest.TestCase):
    """Task P4.3 rows PB1-PB6, PR1-PR22, PP1-PP6 of task-P4.3-domain.md."""

    def test_pins_hold_on_disk(self):                              # PR1-PR19, PP1-PP3
        for role in ("program_controller", "stream_controller"):
            with self.subTest(role=role):
                self.assertEqual(pin_problems(role, disk(role)), [])
                self.assertEqual(resume_problems(role, disk(role)), [])
                self.assertEqual(key_problems(role, disk(role)), [])

    def test_pins_refuse_absent_moved_joined(self):                # D-Q8 mutators
        for role, label, token in PROGRAM_PINS:
            t = disk(role)
            for name, bad in (("absent", in_para(t, label, lambda p: p.replace(token, "zzz"))),
                              ("moved", other_para(t, label, token, "Budget.")),
                              ("joined before", in_para(t, label, lambda p: p.replace(token, "x" + token))),
                              ("joined after", in_para(t, label, lambda p: p.replace(token, token + "x")))):
                with self.subTest(role=role, label=label, token=token, case=name):
                    self.assertTrue(pin_problems(role, bad))

    def test_batch_cut_pinned_for_program_controller_only(self):   # PP3, PP5
        self.assertIn(("program_controller", "Sync.", "Batch-cut"), RESUME_PINS)
        self.assertFalse([p for p in RESUME_PINS if p[2] == "Batch-cut" and p[0] != "program_controller"])
        self.assertTrue(whole_token("Batch-cut", "the `Batch-cut:` fact"))
        self.assertFalse(whole_token("Batch-cut", "Batch-cutoff"))
        self.assertFalse(whole_token("Batch-cut", "xBatch-cut"))

    def test_intro_names_the_role(self):                           # PR20
        want = {"program_controller": "You act as the program controller of one live program under the strict-delivery "
                                      "process, and dispatch stream controllers. ",
                "stream_controller": "You run one stream of a program under the strict-delivery process, and dispatch "
                                     "sub-controllers and workers. "}
        for role, start in want.items():
            line = disk(role).split("\n")[2]
            self.assertEqual(line, start + pc.INTRO_END, role)
            self.assertNotIn("every worker", disk(role))

    def test_first_line_and_label_mutations(self):                 # PB6
        for role in ("program_controller", "stream_controller"):
            t = disk(role)
            labs = LABELS[role]
            self.assertEqual(kinds(t.encode("ascii"), role), set())
            wrong = t.replace("# Strict block: " + role, "# Strict block: controller", 1)
            self.assertIn("first-line", kinds(wrong.encode("ascii"), role))
            for lab in labs:
                with self.subTest(role=role, drop=lab):
                    bad = t.replace("\n\n" + paragraph(t, lab), "", 1)
                    self.assertIn("labels", kinds(bad.encode("ascii"), role))
            a, b = labs[2], labs[3]
            swapped = t.replace(paragraph(t, a), "@@A@@").replace(paragraph(t, b), paragraph(t, a)).replace("@@A@@", paragraph(t, b))
            self.assertIn("labels", kinds(swapped.encode("ascii"), role))
            for lab, items in REQUIRED.items():
                if lab not in labs:
                    continue
                for s in items:
                    s = s[0] if isinstance(s, tuple) else s
                    with self.subTest(role=role, label=lab, required=s):
                        bad = in_para(t, lab, lambda p: p.replace(s, "zzz")) if s in paragraph(t, lab) else None
                        if bad is not None and lab != "Background work.":
                            self.assertIn("required", kinds(bad.encode("ascii"), role))

    def test_forbidden_and_bytes(self):                            # PB4, PB5
        for role in ("program_controller", "stream_controller"):
            raw = disk(role).encode("ascii")
            self.assertEqual(block_problems(raw, role), [])
            self.assertEqual(forbidden_hits(disk(role)), [])
            self.assertEqual(pc.placeholder_hits(disk(role)), [])
            self.assertTrue(raw.endswith(b"\n") and not raw.endswith(b"\n\n"))
            for word in ("Opus", "sonnet", "lap-timer"):
                bad = disk(role).replace("Zero bugs.", "Zero bugs. " + word, 1).replace("Owner-only decisions.",
                                                                                        "Owner-only decisions. " + word, 1)
                self.assertTrue(forbidden_hits(bad), word)

    def test_pins_in_the_other_paragraph_do_not_count(self):       # PP1, PP2: a pin counts only in its paragraph
        for role, label, token in RESUME_PINS:
            if role not in ("program_controller", "stream_controller"):
                continue
            bad = other_para(disk(role), label, token, "Budget.")
            self.assertTrue(resume_problems(role, bad), (role, label, token))

    def test_rq_5_5_is_not_contradicted(self):                     # PR15; Task R1.1 (D-R1-Q2 (a)) lands the drift steps
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        for text in (sync, paragraph(t, "Merge relay.")):
            for phrase in ("git push", "push the base", "rebase the", "git merge --ff-only"):
                self.assertNotIn(phrase, text)
        self.assertIn("git -C <that checkout> merge --ff-only", sync)
        self.assertIn("never by a rebase", sync)
        self.assertLess(sync.index("merge the base branch into the integration branch"), sync.index("`SYNC` line"))
        self.assertLess(sync.index("combined") if "combined" in sync else sync.index("test the streams together"),
                        sync.index("`SYNC` line"))
        self.assertIn("nothing is ever pushed or merged to it directly", paragraph(t, "Merge relay."))

    def test_no_worker_prose(self):                                # PR22
        for role in ("program_controller", "stream_controller"):
            t = disk(role)
            self.assertIn("You never implement and never review.", disk("program_controller"))
            self.assertNotIn("you implement", t.lower())
            self.assertNotIn("you review the", t.lower())

    def test_program_blocks_write_requirements(self):              # PR10-PR14, PR16-PR19 (review rows, literal checks)
        pcn = disk("program_controller")
        self.assertIn("`program`, `questions` and `decisions`", pcn)
        self.assertIn("never merge the integration branch into any other branch", pcn)
        self.assertIn("Refresh only at a sync, when every stream is at a checkpoint", pcn)
        self.assertIn("whenever you dispatch or reap a child", pcn)
        self.assertIn("naming the PR and its head sha", pcn)
        self.assertIn("read the merge back from the host", pcn)
        self.assertIn("reach the base branch by the one records pull request", pcn)
        scn = disk("stream_controller")
        for s in ("`<worktrees>/<program>/<stream>/main`", "a branch cut from the base branch", "after a clean review and green gates",
                  "you never merge that pull request", "never merge the integration branch into your own",
                  "Never edit another stream's files or status row", "stop with status NEEDS_DECISION",
                  "only after the previous sub-block's pull request has merged and the stream branch has been updated from the base branch",
                  "each pull request head holds one new sub-block", "Push your work branches at every checkpoint"):
            self.assertIn(s, scn)
        for t in (pcn, scn):
            self.assertIn("Never return while a child you dispatched still runs", t)


# Task R1.1 (Rq-5-5, plan :5075 and :6310; input-domain table task-R1.1-domain.md, decisions D-R1-Q1..Q8): the sync steps in
# the `Sync.` paragraph of program_controller.md. Every expected value below is typed by hand from the plan, not read from
# the file or from prose_check.
SYNC_FETCH = "`git -C <checkout that has the base branch> fetch <remote>`"
SYNC_FF = "`git -C <that checkout> merge --ff-only <remote>/<base_branch>`"
SYNC_DRIFT = "`python3 -m gates check drift --program <p>`"
SYNC_REPORT = "`python3 -m gates drift report --program <p>`"
SYNC_AGAIN = "run the drift check again"
SYNC_PHRASES = ("merge --ff-only", "check drift", "drift report", "fetch", "--host", "over", "owner batch")   # D-R1-Q6 (b)
# (name, regex): counted once in Sync. and zero times in the other paragraphs
SYNC_FACTS = (
    ("fetch command", re.escape(SYNC_FETCH)),
    ("fast-forward command", re.escape(SYNC_FF)),
    ("first drift check", re.escape(SYNC_DRIFT)),
    ("drift report command", re.escape(SYNC_REPORT)),
    ("word fetch", r"\bfetch\b"),
    ("merge --ff-only", r"merge --ff-only"),
    ("check drift", r"check drift"),
    ("drift report", r"drift report"),
    ("--host", r"--host"),
    ("over span", r"`over`"),
    ("over word", r"\bover\b"),
    ("owner batch", r"owner batch"),
    ("first update", r"first update the local base branch"),
    ("own command", r"each as its own command"),
    ("FAIL lines", r"its FAIL lines list what the sync must fix"),
    ("run again", r"(?<!never )" + SYNC_AGAIN),
    ("put over lines", r"(?<!never )put each `over` line in the sync.s owner batch"),
    ("expect PASS", r"expect PASS"),
    ("GitHub", r"where the remote is GitHub"),
    ("before SYNC line", r"all before the `SYNC` line"),
)
# the existing sentences of Sync., kept byte for byte (D-R1-Q3 (a), D-R1-Q8 (a)); each once
SYNC_OLD = (
    "You mint ids and write the program files and global records only through `program`, `questions` and `decisions`, "
    "run with the integration worktree as the root, and never by hand.",
    "You run the syncs: merge the base branch into the integration branch, update each stream branch from the base "
    "branch by merging it, never by a rebase, test the streams together by merging stream heads into the integration "
    "branch, and never merge the integration branch into any other branch.",
    "Refresh only at a sync, when every stream is at a checkpoint.",
    "After each sync append the `SYNC` line to the sync log.",
    "At every sync, and whenever you dispatch or reap a child, rewrite the program facts of the status page: "
    "`Batch-cut:`, `Agent:` and `Integration:`.",
    "You never implement and never review.",
)
# sha256 of the first three lines and of each other paragraph at the commit before R1.1 (D-R1-Q3 (a)), computed by hashlib
# and again by shasum on the file's lines
SYNC_UNCHANGED = (
    ("first three lines", "d170dd1a78322108e0a9a2197f08f1dc2931e8b1cdcfcb59f44aaebdcd7ec284"),
    ("Verification method.", "cdfe5f35952a3d355e601ffc1bce43eec51285cf5071e48bd1e4205c140a89a2"),
    ("Dispatch discipline.", "014e3743c11f3d3c26e8927c0e46f2d6ef6ccd2bb066bc52e72d9fcd7e87eac8"),   # D1b: K3 (was 249234fb...)
    ("Merge relay.", "48bc6e37f950a76e88635f6d97ffa3828f3b48a3e9c6df1a03fcc48fafeaebeb"),
    ("Owner-only decisions.", "c1a4235f2f6d0c3cfb1482b4db6d5ea67151cd261190cb957e07f96aebf8f4df"),
    ("Continuation.", "f41686f6e73c8aafd2a03404fcd5c1f1faf14d30708fef3d54f6f805f598d8e5"),
    ("Budget.", "e7ba7cf9490b69535c51f75708ae6be6aa6fbad3cc4929c14666e1d59cb566c6"),
    ("Background work.", "7579b8ae93f027525cde521bc13ccc624284a5d15b787fda5434d423b607569a"),   # D3: Q-PROC-NOOP (a)
    ("Report contract.", "42ed636bfe503c4ef9e596474c2ea5ab4a9a89bb2e09ce587a8249225a1eb4d7"),
)


def sync_step_problems(text):
    """The Task R1.1 checks on a program_controller text: each Rq-5-5 fact once in Sync. and nowhere else, the order of the
    steps, the two commands separate, no fact beyond Rq-5-5, each existing Sync. sentence kept once."""
    out = []
    try:
        sync = paragraph(text, "Sync.")
    except ValueError:
        return ["Sync. is missing"]
    rest = text.replace(sync, "")
    for name, rx in SYNC_FACTS:
        n, m = len(re.findall(rx, sync)), len(re.findall(rx, rest))
        if n != 1:
            out.append("%s: %d times in Sync." % (name, n))
        if m:
            out.append("%s: %d times outside Sync." % (name, m))
    for s in SYNC_OLD:
        if sync.count(s) != 1:
            out.append("existing sentence changed: %s" % s[:30])
    for phrase in SYNC_PHRASES:
        if not whole_token(phrase, sync):
            out.append("%s is not a whole token" % phrase)
    order = (SYNC_FETCH, SYNC_FF, SYNC_DRIFT, SYNC_OLD[1], SYNC_AGAIN, "--host", "expect PASS", SYNC_REPORT, "`over`",
             "owner batch", "`SYNC` line", SYNC_OLD[2], SYNC_OLD[3])
    try:
        at = [sync.index(s) for s in order]
        if at != sorted(set(at)):
            out.append("steps out of order")
        if sync.index("`SYNC` line") <= sync.index(SYNC_REPORT):         # D-R1-Q4 (a): the report runs before the SYNC line
            out.append("the first SYNC line comes before drift report")
        between = sync[sync.index(SYNC_FETCH) + len(SYNC_FETCH):sync.index(SYNC_FF)]
        if between != " and then " or "&&" in sync:
            out.append("fetch and merge are not two separate commands")
    except ValueError as e:
        out.append("missing: %s" % e)
    for extra in ("git pull", "git push", "branch.<", ".remote", "no owner approval"):                 # S11
        if extra in sync:
            out.append("fact beyond Rq-5-5: %s" % extra)
    return out


def sync_with(text, fn):
    return in_para(text, "Sync.", fn)


class SyncStepsTest(unittest.TestCase):
    """Task R1.1 rows S1-S14, O1-O12, K1-K10, F1-F12, V1-V3 of task-R1.1-domain.md."""

    def test_program_controller_names_sync_steps(self):                   # S1 S2 S6 S9 K1 K2 K9 K10, plan :6310
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        for phrase in ("merge --ff-only", "check drift", "drift report"):
            self.assertTrue(whole_token(phrase, sync), phrase)
        for phrase in SYNC_PHRASES:
            self.assertTrue(whole_token(phrase, sync), phrase)
        for span in (SYNC_FETCH, SYNC_FF, SYNC_DRIFT, SYNC_REPORT, "`--host`", "`over`"):
            self.assertEqual(sync.count(span), 1, span)
        self.assertEqual(sync_step_problems(t), [])
        self.assertEqual(pin_problems("program_controller", t), [])
        self.assertEqual(resume_problems("program_controller", t), [])
        self.assertEqual(key_problems("program_controller", t), [])

    def test_sync_steps_each_own_command(self):                            # S3
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        self.assertIn(SYNC_FETCH + " and then " + SYNC_FF + ", each as its own command", sync)
        for name, a, b in (("&&", SYNC_FETCH + " and then ", SYNC_FETCH + " && "),
                           ("semicolon in between", SYNC_FETCH + " and then ", SYNC_FETCH + "; then "),
                           ("one span", SYNC_FETCH + " and then `git", SYNC_FETCH[:-1] + " && git")):
            with self.subTest(case=name):
                self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(a, b))))
        self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(", each as its own command", ""))))

    def test_sync_steps_order(self):                                        # S4 S5 S7 S9 (D-R1-Q1 (b), D-R1-Q4 (a))
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        ordered = (SYNC_FETCH, SYNC_FF, SYNC_DRIFT, "merge the base branch into the integration branch",
                   "never merge the integration branch into any other branch", SYNC_AGAIN, SYNC_REPORT, "`SYNC` line",
                   "Refresh only at a sync")
        at = [sync.index(s) for s in ordered]
        self.assertEqual(at, sorted(at))
        self.assertEqual(sync.count("`SYNC` line"), 2)
        self.assertLess(sync.index("`SYNC` line"), sync.index("After each sync append the `SYNC` line"))
        swapped = t.replace(SYNC_FETCH, "@@F@@").replace(SYNC_FF, SYNC_FETCH).replace("@@F@@", SYNC_FF)
        self.assertNotEqual(swapped, t)
        self.assertTrue(sync_step_problems(swapped))
        swapped = t.replace(SYNC_DRIFT, "@@F@@").replace(SYNC_REPORT, SYNC_DRIFT).replace("@@F@@", SYNC_REPORT)
        self.assertTrue(sync_step_problems(swapped))
        late = sync_with(t, lambda p: p.replace(" and put each", " all before the `SYNC` line and put each", 1))
        self.assertTrue(sync_step_problems(late))

    def test_sync_steps_each_fact_once(self):                               # S6-S10 S12 K7
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        for name, rx in SYNC_FACTS:
            with self.subTest(fact=name):
                self.assertEqual(len(re.findall(rx, sync)), 1)
                self.assertEqual(len(re.findall(rx, t.replace(sync, ""))), 0)
        block_a = sync[sync.index("At each sync, first update"):sync.index("You run the syncs:")]
        block_b = sync[sync.index("After the merges and updates"):sync.index("Refresh only at a sync")]
        self.assertTrue(block_a and block_b)
        for frag in (block_a, block_b):
            self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(frag, frag + frag))))
        self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(block_a, "").replace(block_b, ""))))

    def test_sync_steps_no_extra_facts(self):                               # S11
        t = disk("program_controller")
        for extra in ("`git pull`", "`git push`", "Here `<remote>` is `branch.<base_branch>.remote`.",
                      "There is no owner approval."):
            with self.subTest(extra=extra):
                self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace("You never implement",
                                                                                       extra + " You never implement"))))

    def test_sync_steps_in_sync_paragraph_only(self):                       # S13
        t = disk("program_controller")
        for phrase in ("merge --ff-only", "check drift", "drift report", "fetch", "--host", "`over`", "owner batch"):
            with self.subTest(phrase=phrase):
                moved = other_para(t, "Sync.", phrase, "Merge relay.")
                self.assertTrue(sync_step_problems(moved))
                self.assertEqual(block_problems(moved.encode("ascii"), "program_controller"), [])   # only this test names it
        self.assertEqual(labels(t), list(LABELS["program_controller"]))
        new_para = t.replace("\n\nMerge relay. ", "\n\nSync steps. x\n\nMerge relay. ")
        self.assertIn("labels", kinds(new_para.encode("ascii"), "program_controller"))

    def test_sync_existing_sentences_kept(self):                            # S14
        t = disk("program_controller")
        sync = paragraph(t, "Sync.")
        for s in SYNC_OLD:
            with self.subTest(sentence=s[:30]):
                self.assertEqual(sync.count(s), 1)
                self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(s, s[:-1] + " now."))))

    def test_other_paragraphs_unchanged(self):                              # O1-O12
        import hashlib
        t = disk("program_controller")
        raw = t.encode("ascii")
        self.assertEqual(hashlib.sha256("\n".join(t.split("\n")[:3]).encode("ascii")).hexdigest(), SYNC_UNCHANGED[0][1])
        for label, want in SYNC_UNCHANGED[1:]:
            with self.subTest(label=label):
                self.assertEqual(hashlib.sha256(paragraph(t, label).encode("ascii")).hexdigest(), want)
                bad = in_para(t, label, lambda p: p + " x")
                self.assertNotEqual(hashlib.sha256(paragraph(bad, label).encode("ascii")).hexdigest(), want)
        self.assertEqual(len(SYNC_UNCHANGED), 9)                             # first three lines and eight paragraphs
        self.assertEqual(labels(t), list(LABELS["program_controller"]))            # O10
        self.assertEqual(len(labels(t)), 9)
        self.assertTrue(raw.endswith(b"\n") and not raw.endswith(b"\n\n") and b"\r" not in raw)   # O11
        self.assertEqual(t.count("\n\n"), 10)                                # first line, intro, nine paragraphs
        self.assertEqual(t.split("\n")[0], "# Strict block: program_controller")

    def test_sync_steps_phrase_mutants(self):                               # K3 K4 K5 K6 K8
        t = disk("program_controller")
        for phrase in SYNC_PHRASES:
            for name, fn in (("deleted", lambda p: p.replace(phrase, "zzz")),
                             ("glued before", lambda p: p.replace(phrase, "x" + phrase, 1)),
                             ("glued after", lambda p: p.replace(phrase, phrase + "x", 1)),
                             ("glued dash", lambda p: p.replace(phrase, phrase + "-x", 1)),
                             ("underscore before", lambda p: p.replace(phrase, "_" + phrase, 1)),
                             ("upper", lambda p: p.replace(phrase, phrase.upper(), 1))):
                with self.subTest(phrase=phrase, case=name):
                    self.assertTrue(sync_step_problems(sync_with(t, fn)))
            with self.subTest(phrase=phrase, case="moved"):
                self.assertTrue(sync_step_problems(other_para(t, "Sync.", phrase, "Budget.")))
        for name, a, b in (("never update", "first update the local base branch", "never update the local base branch"),
                           ("expect FAIL", "expect PASS", "expect FAIL"),
                           ("not again", SYNC_AGAIN, "never " + SYNC_AGAIN),
                           ("no batch", "put each `over` line in", "never put each `over` line in")):
            with self.subTest(case=name):
                self.assertTrue(sync_step_problems(sync_with(t, lambda p: p.replace(a, b))))

    def test_sync_steps_forbidden_mutants(self):                            # F1-F5 F7 F8 F11 F12
        t = disk("program_controller")

        def plus(word):
            return sync_with(t, lambda p: p.replace("You never implement", word + " You never implement"))
        for word, name in (("Opus", "model-name"), ("sonnet", "model-name"), ("HAIKU", "model-name"),
                           ("fable", "model-name"), ("opus4", "model-name"), ("benji", "owner-handle"),
                           ("superbrobenji", "owner-handle"), ("/home/u/x/run", "absolute-path"),
                           ("/Users/benji/x/run", "absolute-path"), ("test_*.py", "test-filename"),
                           ("*.spec.ts", "test-filename"), ("lap-timer", "lap-timer"), ("D12", "spec-clause"),
                           ("R5-X-1", "row-id"), ("tools/gates", "old-paths"), ("firmware", "hardware"),
                           ("DEC-12", "old-decision-number")):
            with self.subTest(word=word):
                self.assertIn(name, [h[0] for h in forbidden_hits(plus(word))])
        for ok in ("Sonnets", "/usr/bin/python3", "~/Users/x/y/z"):
            with self.subTest(word=ok):
                self.assertEqual(forbidden_hits(plus(ok)), [])
        for mark, kind in (("<b>", "angle bracket outside code span"), ("\\x", "backslash outside code span"),
                           ("a](b", "link syntax"), ("a]: b", "link syntax"), ("http://x", "extended autolink"),
                           ("www.x", "extended autolink"), ("`unpaired", "multi-line code span")):
            with self.subTest(mark=mark):
                self.assertIn((9, "refused: " + kind), pc.placeholder_hits(plus(mark)))
        sync = paragraph(t, "Sync.")                                        # F7: every placeholder sits in a code span
        self.assertEqual(pc.placeholder_hits(t), [])
        self.assertNotIn("<", re.sub(r"`[^`]*`", "", sync))
        for placeholder in ("<remote>", "<base_branch>", "<p>", "<checkout that has the base branch>", "<that checkout>"):
            self.assertIn(placeholder, sync)
        self.assertTrue(pc.placeholder_hits(sync_with(t, lambda p: p.replace(SYNC_FETCH, SYNC_FETCH.replace("`", "")))))
        self.assertIsNone(re.search("you implement|you review the", t, re.I))                  # F11
        for phrase in ("git push", "push the base", "rebase the", "git merge --ff-only"):     # F12
            self.assertNotIn(phrase, sync)
            self.assertNotIn(phrase, paragraph(t, "Merge relay."))
        self.assertIn("git -C <that checkout> merge --ff-only", sync)
        self.assertEqual(forbidden_hits(t), [])

    def test_sync_steps_char_mutants(self):                                 # F6
        t = disk("program_controller")
        for name, ch, block_kind in (("tab", "\t", "control"), ("CR", "\r", "line-ending"), ("DEL", "\x7f", "control"),
                                     ("NUL", "\x00", "control"), ("U+00A7", "§", "encoding"),
                                     ("U+00E9", "é", "encoding"), ("U+00A0", " ", "encoding")):
            with self.subTest(char=name):
                bad = sync_with(t, lambda p: p.replace("You never implement", ch + "You never implement"))
                self.assertTrue(any(x.startswith(block_kind) for x in block_problems(bad.encode("utf-8"), "program_controller")))
                if ch != "§":
                    self.assertEqual([h[0] for h in forbidden_hits(bad)], [pc.CHAR_KIND])

    def test_sync_steps_digit_runs_same(self):                              # V1a (no int() on text)
        t = disk("program_controller")
        got = []
        for n in (1, 4300, 4301):
            with self.subTest(digits=n):
                one = []
                for old, new in (("`--host`", "`--host`" + "9" * n), ("gates drift report", "gates drift report" + "9" * n),
                                 ("<remote>/<base_branch>", "<remote" + "9" * n + ">/<base_branch>")):
                    bad = sync_with(t, lambda p: p.replace(old, new))
                    one.append((block_problems(bad.encode("ascii"), "program_controller"), forbidden_hits(bad),
                                pc.placeholder_hits(bad), key_problems("program_controller", bad)))
                    self.assertEqual(one[-1], ([], [], [], []))
                got.append(one)
        self.assertEqual(got[0], got[1])
        self.assertEqual(got[1], got[2])
        glued = sync_with(t, lambda p: p.replace("gates drift report", "gates drift report" + "9" * 4301))
        self.assertFalse(whole_token("drift report", paragraph(glued, "Sync.")))
        self.assertTrue(sync_step_problems(glued))

    def test_sync_steps_version_code_point_refused(self):                   # V2a V2b
        t = disk("program_controller")
        for cp in (0x2C2F, 0x0870, 0x1FAE8, 0xA7C0, 0x017F, 0x212A):
            with self.subTest(cp="U+%04X" % cp):
                bad = sync_with(t, lambda p: p.replace("You never implement", "s" + chr(cp) + "onnet You never implement"))
                self.assertTrue(any(x.startswith("encoding") for x in block_problems(bad.encode("utf-8"), "program_controller")))
                self.assertEqual(forbidden_hits(bad), [(pc.CHAR_KIND, 9, "U+%04X" % cp)])
                self.assertEqual(pc.placeholder_hits(bad), [(9, "refused: " + pc.CHAR_KIND)])
                with self.assertRaises(ValueError):
                    paragraph(bad, "Sync.")

    def test_sync_steps_source_has_no_unicode_table_calls(self):            # V2c V3
        import inspect
        src = inspect.getsource(SyncStepsTest) + inspect.getsource(sync_step_problems)
        for part in (("is", "printable"), ("uni", "codedata"), ("Base", "ExceptionGroup"), ("split", "lines"),
                     (".lo", "wer("), ("\\", "w")):
            self.assertNotIn("".join(part), src, part)


if __name__ == "__main__":
    unittest.main()
