"""Task 4e.2: the slash command files commands/init.md, commands/doctor.md and commands/upgrade.md, and the rehearsal of
this repository's adoption in a disposable clone (input-domain table rows A1-A23; plan P:4946-5006, program plan
c61-b4-plan.md Task 4e.2).

The command files are markdown. They run the framework in the form measured by M-B4-1 (program ledger L:934):
``cd "${CLAUDE_PLUGIN_ROOT}" && python3 -m gates <cmd> <sub> ... --root "$OLDPWD"``. The tests read the files as text and
check each line's subcommands and flags against each tool's own ``main`` and usage text (``gates.tools.<name>``), never
against ``gates.__main__.COMMANDS`` (Rq-4-2 lands later in the batch).

The rehearsal clones this checkout once per class (``setUpClass``) into a temporary directory under a sandbox git
environment and runs the real command line ``python3 -m gates.tools.upgrade apply --root <clone> --hooks yes --ci no`` as a
subprocess, with this checkout as the working directory and as the framework (the form Rq-4-2 makes ``python3 -m gates
upgrade``): the subprocess runs the ``__main__`` guard and the whole production path, and keeps stdout and stderr apart.
Every rehearsal assertion is relational (block present; notes == plain lines & block lines; workflow bytes equal to the
checkout's), so it holds before and after this repository adopts itself (Rq-4-5), on a shallow or detached CI checkout.
A source that cannot be cloned or rehearsed fails the class with a named reason: nothing here is ever skipped."""
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from gates.lib import config, schema
from gates.lib.managed import HASH, HTML, find_block, is_generated
from gates.tools import doctor, init, upgrade
from tests.helpers import INT_LIMITS, GitIsolatedTestCase, fixture_gitconfig, git, int_limit, make_repo
from tests.prose_check import forbidden_hits

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMANDS_DIR = "commands"
NAMES = ("init", "doctor", "upgrade")
GATES = "python3 -m gates"
ROOT_FLAG = '--root "$OLDPWD"'
PLUGIN_CD = 'cd "${CLAUDE_PLUGIN_ROOT}" && ' + GATES
WORD = re.compile(r"[a-z]+", re.ASCII)
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z-]*", re.ASCII)
ANGLE_SET = re.compile(r"<([a-z]+(?:\|[a-z]+)+)>", re.ASCII)
# F-20261216-6s7y (row A12, S1): every tracked text file outside the history directories (the plan and spec history, and the
# process records and transcripts under .strict-delivery/, which quote old command text) is read for a command name; no list
# of file kinds or trees decides what is read
HISTORY_DIRS = ("docs/strict-delivery/plans/", "docs/strict-delivery/specs/", ".strict-delivery/")
TEXT_SUFFIXES = (".md", ".py", ".yml", ".yaml", ".json", ".txt", ".sh", ".toml", ".cfg", ".ini")  # never allowed to be skipped as binary
SITE = re.compile(r"/strict-delivery:([A-Za-z][A-Za-z0-9_-]*)", re.ASCII)
# F-20261216-isq6 (N1): Claude Code expands $1, $2, ... and $ARGUMENTS (also with braces) from the owner's typed text
PLACEHOLDER = re.compile(r"\$\{?(?:[0-9]|ARGUMENTS)", re.ASCII)
WORKFLOW = ".github/workflows/strict-delivery.yml"
NOTE = re.compile(r"note: \.gitignore:[0-9]+: (.*) duplicates a block entry", re.ASCII)
WORDS_OF_OWNER = "owner's word"
# F-20261216-hz7e: the eleven items of the batch (P:4966), each as the regular expressions one line of the ask list must all
# match; exactly one line of the ask list matches each item, so dropping that line fails that item
BATCH_ITEMS = (
    ("each slot's command with its source", (r"proposal", r"\bsource\b", r"`test`", r"`lint`", r"`build`")),
    ("test_one always", (r"`test_one`", r"always asked", r"never proposed")),
    ("profile", (r"The profile", r"`light`", r"`standard`", r"`strict`", r"`default_profile`")),
    ("model map with its profile default", (r"model map", r"each tier", r"`models`", r"chosen profile")),
    ("hooks", (r"git hooks",)),
    ("CI", (r"\bCI\b", r"GitHub Actions")),
    ("subagent depth", (r"\bdepth\b", r"\.claude/settings\.json")),
    ("subagent concurrency", (r"\bconcurrency\b", r"subagent")),
    ("merge.mode", (r"`merge\.mode`", r"`host`", r"`controller`")),
    ("base-branch protection", (r"base-branch protection", r"administrators", r"merge commits", r"`protect_base: true`")),
    ("migration", (r"migration", r"`superpowers_docs`", r"`migrate: true`")),
)


def read(rel):
    with open(os.path.join(REPO, *rel.split("/")), "rb") as fh:
        return fh.read().decode("utf-8")


def command_text(name):
    return read("%s/%s.md" % (COMMANDS_DIR, name))


def command_files():
    """Every file of commands/, by name, so a file this task did not name is checked as well."""
    base = os.path.join(REPO, COMMANDS_DIR)
    return sorted(n for n in os.listdir(base) if os.path.isfile(os.path.join(base, n)))


def governing_sentences(lines, idx):
    """F-20261216-hidz: the prose that immediately governs the command line ``lines[idx]``: the code fence line and the
    blank lines above it are skipped, then the contiguous paragraph above is returned as one text, without any heading
    line (a heading is never the sentence that governs a command)."""
    i = idx - 1
    if i >= 0 and lines[i].startswith("```"):
        i -= 1
    while i >= 0 and lines[i] == "":
        i -= 1
    out = []
    while i >= 0 and lines[i] != "":
        out.append(lines[i])
        i -= 1
    out.reverse()
    return " ".join(ln for ln in out if not ln.startswith("#"))


def ask_items(name):
    """F-20261216-hz7e: ``(section, items)`` of the file's batch: the lines of the section headed ``## Step 2`` up to the next
    ``## `` heading, and those of them that are numbered items. Nothing outside that section is part of the ask list."""
    lines = command_text(name).split("\n")
    starts = [i for i, ln in enumerate(lines) if ln.startswith("## Step 2")]
    if len(starts) != 1:
        raise AssertionError("commands/%s.md: %d lines open '## Step 2'" % (name, len(starts)))
    end = next((i for i in range(starts[0] + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    section = lines[starts[0]:end]
    return section, [ln for ln in section if re.match(r"[0-9]+\. ", ln)]


def usage_flag_values():
    """F-20261216-isq6: ``{flag: [values]}`` of the flags with a value list that ``upgrade``'s own USAGE line shows, read at call time."""
    return {m.group(1): m.group(2).split("|")
            for m in re.finditer(r"\[(--[a-z]+) ([a-z]+(?:\|[a-z]+)+)\]", upgrade.USAGE, re.ASCII)}


def fenced_lines(text):
    """F-20261216-isq6 (N1): every line inside a code fence of ``text`` (the fence lines themselves left out): the lines Claude
    runs. A fence not closed by the end of the text raises, so a half fence cannot hide lines."""
    out, inside = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            inside = not inside
        elif inside:
            out.append(line)
    if inside:
        raise AssertionError("a code fence is not closed")
    return out


def tracked_text(root):
    """F-20261216-6s7y (S1): ``({path: text}, [binary paths])`` of every tracked file of ``root`` outside the history
    directories. A file is text when its bytes decode as UTF-8; any other is binary and is only listed."""
    texts, binary = {}, []
    for rel in git(root, "ls-files", "-z").split("\0"):
        path = os.path.join(root, *rel.split("/"))
        if rel == "" or rel.startswith(HISTORY_DIRS) or not os.path.isfile(path):
            continue
        with open(path, "rb") as fh:
            raw = fh.read()
        try:
            texts[rel] = raw.decode("utf-8")
        except UnicodeDecodeError:
            binary.append(rel)
    return texts, binary


def gates_lines(text):
    """Every line holding ``python3 -m gates``: the command lines of a file (prose never names the form)."""
    return [line for line in text.split("\n") if GATES in line]


def parse_line(line):
    """``(command, subcommand, flags, tail)`` of one command line. A subcommand is a word of ASCII lowercase letters
    right after the command; any other token (a flag, a digit string of any length) is no subcommand and nothing is
    converted to a number."""
    tail = line.split(GATES, 1)[1].split()
    command = tail[0] if tail else None
    sub = tail[1] if len(tail) > 1 and WORD.fullmatch(tail[1]) else None
    return command, sub, FLAG.findall(line), tail


def usage_of(call):
    """The stderr text ``call`` writes (a tool's ``main`` with an argument list that makes it print its usage)."""
    err, out = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        code = call()
    return code, err.getvalue()


def cli_sets():
    """Row A4: ``{name: (subcommands, flags)}`` read from each tool's own usage output at call time, not copied."""
    out = {}
    for name, call in (("init", lambda: init.main(["--help"])), ("upgrade", lambda: upgrade.main(["--help"])),
                       ("doctor", lambda: doctor.main([]))):  # doctor has no subcommand: its usage is a missing --root
        code, text = usage_of(call)
        if code != 2 or not text.startswith("usage: python3 -m gates"):
            raise AssertionError("%s: usage not printed as expected: exit %r, text %r" % (name, code, text))
        found = ANGLE_SET.findall(text)
        subs = set(found[0].split("|")) if found else set()
        out[name] = (subs, set(FLAG.findall(text)))
    return out


def tracked_hashes(root, env=None):
    """``{path: digest}`` of every tracked file of ``root`` (a link by its target; a missing path as such)."""
    p = subprocess.run(["git", "-C", root, "ls-files", "-z"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=300)
    if p.returncode != 0:
        raise RuntimeError("git ls-files failed in %s: %s" % (root, decode(p.stderr)))
    names = decode(p.stdout).split("\0")
    out = {}
    for rel in names:
        if rel == "":
            continue
        path = os.path.join(root, rel)
        if os.path.islink(path):
            out[rel] = "link:" + os.readlink(path)
        elif os.path.isfile(path):
            with open(path, "rb") as fh:
                out[rel] = hashlib.sha256(fh.read()).hexdigest()
        else:
            out[rel] = "missing"
    return out


def decode(raw):
    return raw.decode("utf-8", "replace")


class CommandFilesTest(GitIsolatedTestCase):
    """Rows A1-A12 and A21-A23: the three files, read as text."""

    def test_command_files_exist(self):
        for name in NAMES:
            self.assertTrue(os.path.isfile(os.path.join(REPO, COMMANDS_DIR, name + ".md")), "commands/%s.md is absent" % name)

    def test_commands_have_front_matter(self):  # the format Claude Code reads for a plugin command: a ``description:`` line
        for name in NAMES:
            lines = command_text(name).split("\n")
            self.assertEqual(lines[0], "---", name)
            self.assertIn("---", lines[1:], name + ": the front matter is not closed")
            head = lines[1:lines.index("---", 1)]
            fields = {}
            for line in head:
                key, sep, value = line.partition(": ")
                self.assertEqual(sep, ": ", "%s: front matter line %r is not 'key: value'" % (name, line))
                fields[key] = value
            self.assertTrue(fields.get("description", "").strip(), name + ": no description")

    def test_commands_name_real_subcommands(self):  # A1, A2, A3
        sets = cli_sets()
        for name in NAMES:
            text = command_text(name)
            lines = gates_lines(text)
            self.assertTrue(lines, "commands/%s.md holds no command line" % name)
            subs, flags = sets[name]
            used = set()
            for line in lines:
                command, sub, line_flags, tail = parse_line(line)
                self.assertEqual(command, name, "commands/%s.md: line names command %r: %s" % (name, command, line))
                if subs:
                    self.assertIn(sub, subs, "commands/%s.md: %r is no subcommand of %s: %s" % (name, sub, name, line))
                    used.add(sub)
                else:  # doctor: no subcommand; the first token after the command is a flag
                    self.assertIsNone(sub, line)
                    self.assertTrue(len(tail) > 1 and tail[1].startswith("--"), line)
                self.assertTrue(set(line_flags) <= flags, "%s: flags %s outside %s" % (line, line_flags, sorted(flags)))
                if name == "init":  # init's own rule: --answers on plan and apply, never on questions
                    self.assertEqual("--answers" in line_flags, sub != "questions", line)
            self.assertEqual(used, subs, "commands/%s.md names %s, the tool accepts %s" % (name, sorted(used), sorted(subs)))
            self.assertTrue(set(FLAG.findall(text)) <= flags, "commands/%s.md: a flag in the prose outside %s" % (name, sorted(flags)))

    def test_subcommand_sets_match_cli_usage(self):  # A4
        sets = cli_sets()
        self.assertEqual({k: sorted(v[0]) for k, v in sets.items()},
                         {"init": sorted(("questions", "plan", "apply")), "upgrade": ["apply", "plan"], "doctor": []})
        self.assertEqual(sets["upgrade"][1], set(upgrade.FLAGS))
        self.assertEqual(sets["doctor"][1], {"--root", "--json"})
        self.assertEqual(sets["init"][1], {"--root", "--answers", "--json"})
        # the usage text is true: each listed subcommand reaches the tool's root check (exit 1), a made-up one is a usage error (2)
        bare = os.path.join(self.tmp, "bare")  # an empty directory that is no repository: every tool refuses it, writing nothing
        os.mkdir(bare)
        answers = os.path.join(self.tmp, "answers.yml")
        with open(answers, "w", encoding="utf-8") as fh:
            fh.write("schema: init-answers/1\n")
        for sub in sorted(sets["init"][0]) + ["bogus"]:
            argv = [sub, "--root", bare] + ([] if sub == "questions" else ["--answers", answers])
            self.assertEqual(usage_of(lambda: init.main(argv))[0], 2 if sub == "bogus" else 1, "init " + sub)
        for sub in sorted(sets["upgrade"][0]) + ["bogus"]:
            self.assertEqual(usage_of(lambda: upgrade.main([sub, "--root", bare]))[0], 2 if sub == "bogus" else 1, "upgrade " + sub)
        for flag, value in (("--profile", "standard"), ("--hooks", "yes"), ("--ci", "no")):
            self.assertIn(flag, sets["upgrade"][1])
            self.assertEqual(usage_of(lambda: upgrade.main(["plan", "--root", bare, flag, value]))[0], 1, flag)
        self.assertEqual(usage_of(lambda: doctor.main(["--root", bare, "--json"]))[0], 1)
        self.assertEqual(usage_of(lambda: doctor.main(["--root", bare, "--bogus"]))[0], 2)

    def test_command_lines_pass_root(self):  # A5
        for name in NAMES:
            for line in gates_lines(command_text(name)):
                self.assertEqual(line.count(ROOT_FLAG), 1, "commands/%s.md: needs %s once: %s" % (name, ROOT_FLAG, line))

    def test_command_lines_use_plugin_root(self):  # A6
        for name in NAMES:
            for line in gates_lines(command_text(name)):
                self.assertTrue(line.startswith(PLUGIN_CD + " "), "commands/%s.md: must start with %s: %s" % (name, PLUGIN_CD, line))

    def test_commands_free_of_forbidden_strings(self):  # A7
        for name in command_files():
            self.assertEqual(forbidden_hits(read("%s/%s" % (COMMANDS_DIR, name))), [], name)

    def test_commands_ascii_only(self):  # A8 (and A22: no Unicode-version-dependent character at all)
        for name in command_files():
            with open(os.path.join(REPO, COMMANDS_DIR, name), "rb") as fh:
                raw = fh.read()
            bad = [i for i, b in enumerate(raw) if b > 127 or (b < 32 and b not in (10,))]
            self.assertEqual(bad, [], "%s: byte offsets outside printable ASCII and newline" % name)

    def test_init_command_steps_in_order(self):  # A9
        text = command_text("init")
        lines = text.split("\n")

        def at(sub):
            hits = [i for i, line in enumerate(lines) if GATES in line and parse_line(line)[1] == sub]
            self.assertEqual(len(hits), 1, "init.md: %d lines run init %s" % (len(hits), sub))
            return hits[0]
        q, p, a = at("questions"), at("plan"), at("apply")
        self.assertTrue(q < p < a, "init.md: questions, plan, apply out of order: %s" % [q, p, a])
        self.assertIn("--json", lines[q])
        before_plan = "\n".join(lines[q:p])
        self.assertIn("mktemp -d", before_plan, "init.md: the answers file is not made in a fresh mktemp -d before init plan")
        self.assertIn("Write tool", before_plan)
        between = "\n".join(lines[p:a])
        self.assertIn("whole", between, "init.md: plan output is not shown whole")
        self.assertIn(WORDS_OF_OWNER, between, "init.md: apply is not tied to the owner's word")
        self.assert_word_gate("init", lines, a)  # Y1
        self.assertEqual(text.count("mktemp"), len(re.findall(r"mktemp -d", text)), "init.md: every mktemp is the -d form")

    def assert_word_gate(self, name, lines, apply_idx):
        """F-20261216-hidz: the sentences that immediately govern the apply command line (never a heading) state the
        owner's word as the only condition and the stop without it."""
        governing = governing_sentences(lines, apply_idx)
        self.assertIn(WORDS_OF_OWNER, governing, "%s.md: the sentences above the apply line do not state the owner's word: %r" % (name, governing))
        self.assertRegex(governing, r"only after", "%s.md: apply is not conditional (only after ...): %r" % (name, governing))
        self.assertRegex(governing, r"[Ss]top", "%s.md: no stop without the owner's word: %r" % (name, governing))

    def test_commands_never_commit(self):  # A9
        for name in command_files():
            text = read("%s/%s" % (COMMANDS_DIR, name))
            for word in ("git commit", "git add", "git push", "git stash", "git reset", "rm -"):
                self.assertNotIn(word, text, "%s: names %r" % (name, word))
        for name in NAMES:  # F-20261216-kw6v, Y7: each file states it, and every sentence naming a commit is one of the two allowed forms
            with self.subTest(file=name):
                text = command_text(name)
                self.assertRegex(text, r"Never commit[^.\n]*\bowner\b[^.\n]*\bcommits?\b", "%s.md: no 'Never commit ... the owner commits' sentence" % name)
                for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
                    if re.search(r"(?<!merge )\bcommit", sentence, re.I | re.ASCII):  # "merge commits" is the protection item's method
                        self.assertRegex(sentence, r"\bNever commit\b|\bowner commits\b", "%s.md: a sentence names a commit: %r" % (name, sentence))

    def test_upgrade_command_applies_only_on_word(self):  # A10
        lines = command_text("upgrade").split("\n")
        plan = [i for i, line in enumerate(lines) if GATES in line and parse_line(line)[1] == "plan"]
        apply = [i for i, line in enumerate(lines) if GATES in line and parse_line(line)[1] == "apply"]
        self.assertEqual((len(plan), len(apply)), (1, 1))
        self.assertLess(plan[0], apply[0])
        between = "\n".join(lines[plan[0]:apply[0]])
        self.assertIn(WORDS_OF_OWNER, between)
        self.assertIn("whole", between)
        body = lines[lines.index("---", 1) + 1:]  # below the front matter
        self.assertNotIn(WORDS_OF_OWNER, "\n".join(body[:plan[0] - (len(lines) - len(body))]),
                         "upgrade.md: the owner's word is named before the plan runs")
        self.assert_word_gate("upgrade", lines, apply[0])  # Y2
        for flag in ("--profile", "--hooks", "--ci"):  # the owner's flags reach both runs
            self.assertIn(flag, "\n".join(lines))

    def test_upgrade_command_restricts_arguments(self):  # F-20261216-isq6, Y4, Y5: accepted tokens read from upgrade's own USAGE
        accepted = usage_flag_values()
        self.assertEqual(sorted(accepted), sorted(set(upgrade.FLAGS) - {"--root"}), "upgrade.USAGE and upgrade.FLAGS disagree")
        text = command_text("upgrade")
        rules = [" ".join(p.split()) for p in text.split("\n\n") if all("`%s`" % flag in p for flag in accepted)]
        self.assertEqual(len(rules), 1, "upgrade.md: %d paragraphs name every accepted flag" % len(rules))
        rule = rules[0]
        clauses = [c.strip() for c in re.split(r"[;.]", rule)]
        for flag, values in sorted(accepted.items()):  # Y4: each flag with exactly its values, no more
            mine = [c for c in clauses if c.startswith("`%s`" % flag)]
            self.assertEqual(len(mine), 1, "upgrade.md: %d clauses open with %s" % (len(mine), flag))
            self.assertEqual(sorted(re.findall(r"`([a-z]+)`", mine[0], re.ASCII)), sorted(values), "upgrade.md: the values of %s" % flag)
        for phrase in ("at most once", "run nothing", "the typed text whole", "ask", "yourself",  # Y5: the refusal, in the same paragraph
                       "another flag", "another value", "a repeated flag", "a shell character", "a second command", "backtick"):
            self.assertIn(phrase, rule, "upgrade.md: the argument rule lacks %r" % phrase)
        for char in (";", "&", "|", "$"):
            self.assertIn("`%s`" % char, rule, "upgrade.md: the argument rule does not name the shell character %s" % char)
        self.assertNotIn("whatever the owner typed", text.lower())

    def test_commands_typed_text_never_reaches_shell(self):  # F-20261216-isq6, Y6
        for name in NAMES:
            with self.subTest(file=name):
                text = command_text(name)
                for line in gates_lines(text):  # a command line holds no placeholder: only the plugin root and the repository root
                    self.assertNotIn("$", line.replace("${CLAUDE_PLUGIN_ROOT}", "").replace("$OLDPWD", ""), line)
                fenced = fenced_lines(text)  # N1: every line of every fence, whatever it runs (the mktemp line included)
                self.assertTrue(fenced, "commands/%s.md: no fenced line found: the extractor is blind" % name)
                for line in fenced:
                    self.assertIsNone(PLACEHOLDER.search(line), "commands/%s.md: a fenced line holds a typed-text placeholder: %s" % (name, line))
                if name != "upgrade":  # these take no typed text: any is shown whole and nothing runs
                    self.assertNotIn("$ARGUMENTS", text)
                    for phrase in ("takes no arguments", "run nothing", "the typed text whole"):
                        self.assertIn(phrase, text, "%s.md: typed text is not refused (%r)" % (name, phrase))
        self.assertEqual(len(re.findall(r"\$ARGUMENTS", command_text("upgrade"))), 1)

    def test_doctor_command_shows_lines_whole(self):
        text = command_text("doctor")
        self.assertEqual(len(gates_lines(text)), 1)
        self.assertIn("whole", text)

    def test_init_command_asks_every_item(self):  # A11, F-20261216-hz7e, Y3: the ask list only, one subTest per item
        lines = command_text("init").split("\n")
        q = [i for i, line in enumerate(lines) if GATES in line and parse_line(line)[1] == "questions"][0]
        p = [i for i, line in enumerate(lines) if GATES in line and parse_line(line)[1] == "plan"][0]
        section, items = ask_items("init")
        self.assertTrue(q < lines.index(section[0]) < p, "init.md: the batch is not between the questions and the plan")
        self.assertIn("one batch", "\n".join(section))
        for label, patterns in BATCH_ITEMS:
            with self.subTest(item=label):
                hits = [ln for ln in items if all(re.search(pat, ln) for pat in patterns)]
                self.assertEqual(len(hits), 1, "init.md: %d numbered items of the ask list state %r (need exactly 1): %s" % (len(hits), label, hits))

    def questions_json(self):
        """``init questions --json`` on a fresh temporary repository, through the tool's own ``main``."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = init.main(["questions", "--json", "--root", make_repo(self.work)])
        self.assertEqual(code, 0, err.getvalue())
        return json.loads(out.getvalue())

    def test_init_command_defaults_match_questions(self):  # F-20261216-j26s, Y8: the defaults come from the tool's output, never a copy
        q = self.questions_json()
        defaults = q["defaults"]
        self.assertEqual(sorted(defaults), ["ci", "git_hooks", "merge_mode", "protect_base"])
        for key in ("git_hooks", "ci", "protect_base"):
            self.assertIs(type(defaults[key]), bool, key)

        def yn(flag):
            return "yes" if flag else "no"
        _section, items = ask_items("init")
        hooks, ci, merge, protect, profile, models = (
            [ln for ln in items if all(re.search(pat, ln) for pat in dict(BATCH_ITEMS)[label])]
            for label in ("hooks", "CI", "merge.mode", "base-branch protection", "profile", "model map with its profile default"))
        for label, found, wanted in (
                ("hooks", hooks, r"git hooks \(default %s\)" % yn(defaults["git_hooks"])),
                ("CI", ci, r"\bCI \(default %s\)" % yn(defaults["ci"])),
                ("merge.mode", merge, r"default `%s`" % defaults["merge_mode"]),
                ("protection", protect, r"protection offer \(default %s\)" % yn(defaults["protect_base"])),
                ("profile", profile, r"`default_profile`"),
                ("model map", models, r"tiers in `models`")):
            with self.subTest(default=label):
                self.assertEqual(len(found), 1, label)
                self.assertRegex(found[0], wanted, "init.md: the %s default is not stated as the questions output gives it" % label)
        self.assertIn(q["default_profile"], [p["name"] for p in q["profiles"]])  # the profile default names a profile the tool lists
        text = command_text("init")
        # J1: the base branch default. The questions output carries no such key: it is read from the output the day it holds one,
        # and otherwise it is the config default, the branch init leaves out of the config it writes
        default_branch = q["base_branch"] if "base_branch" in q else config.DEFAULTS["base_branch"]
        with self.subTest(default="base_branch value"):
            self.assertEqual(default_branch, "main")
        with self.subTest(default="base_branch in item 8"):
            self.assertEqual(len(protect), 1)
            self.assertRegex(protect[0], r"for the base branch \(default `%s`\)" % re.escape(default_branch), "init.md: the base branch default")
        # J2: what is written when the owner keeps the offered default: the write rule follows the default the tool offers
        with self.subTest(default="protection write rule"):
            write_rule = re.findall(r"Write `protect_base: true`[^.]*\.", protect[0])
            self.assertEqual(len(write_rule), 1, protect[0])
            if defaults["protect_base"]:
                self.assertEqual(write_rule[0], "Write `protect_base: true` when the owner keeps the default or says yes, and `protect_base: false` on a no.")
            else:
                self.assertEqual(write_rule[0], "Write `protect_base: true` only when the owner says yes.")
            self.assertEqual(len(re.findall(r"protect_base", protect[0])), 2 if defaults["protect_base"] else 1, protect[0])
        block = text.split("schema: init-answers/1", 1)[1].split("```", 1)[0]  # the answers template's keys of the defaults
        template = dict(m.groups() for m in re.finditer(r"^([a-z_]+): (\S+)$", block, re.M | re.ASCII))
        self.assertEqual((template["profile"], template["git_hooks"], template["ci"], template["merge_mode"], template["protect_base"]),
                         (q["default_profile"], str(defaults["git_hooks"]).lower(), str(defaults["ci"]).lower(),
                          defaults["merge_mode"], str(defaults["protect_base"]).lower()))
        with self.subTest(default="base_branch in the template"):  # J1
            self.assertEqual(template["base_branch"], default_branch, "init.md: the answers template's base_branch")
        for tier in re.findall(r"^    (tier[0-9]): ", block, re.M | re.ASCII):
            self.assertIn(tier, q["models"], tier)

    def test_every_named_command_ships(self):  # A12 (F-20261216-q7df, F-20261216-6s7y): generated from the tree, never a hand list
        texts, binary = tracked_text(REPO)  # S1: every tracked text file outside the history directories, whatever its kind
        for rel in ("README.md", "profiles/light.yml", "gates/gate_index.py", "templates/claude-block.md", ".gitignore"):
            self.assertIn(rel, texts, rel + ": the scan does not read it")  # the top level, a yml, code, a template, a dotfile
        for rel in binary:
            self.assertFalse(rel.endswith(TEXT_SUFFIXES), rel + ": a text file that is not UTF-8 would hide its sites")
        sites = []
        for rel in sorted(texts):
            for m in SITE.finditer(texts[rel]):
                sites.append((rel, m.group(1)))
        found = {name for _rel, name in sites}
        self.assertTrue(sites, "no /strict-delivery:<name> token found: the extractor is blind")
        self.assertTrue(set(NAMES) <= found, "tokens found for %s; expected at least %s" % (sorted(found), list(NAMES)))
        for rel, name in sites:
            self.assertTrue(os.path.isfile(os.path.join(REPO, COMMANDS_DIR, name + ".md")),
                            "%s names /strict-delivery:%s but commands/%s.md does not exist" % (rel, name, name))

    def test_pc1_numeric_word(self):  # A21: a digit word of 4300 and of 4301 digits is no subcommand and nothing converts it
        for digits in (4300, 4301):
            word = "9" * digits
            for limit in INT_LIMITS:
                with int_limit(limit):
                    line = '%s init %s --root "$OLDPWD"' % (PLUGIN_CD, word)
                    command, sub, flags, tail = parse_line(line)
                    self.assertEqual((command, sub, flags), ("init", None, ["--root"]), (digits, limit))
                    self.assertEqual(tail[1], word)
        sub = parse_line('%s init %s --root "$OLDPWD"' % (PLUGIN_CD, "9" * 4301))[1]
        self.assertNotIn(sub, cli_sets()["init"][0])  # so test_commands_name_real_subcommands refuses such a line

    def test_pc1_no_exception_group(self):  # A23: the module names neither the exception group types nor an except-star clause
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("Exception" + "Group", source)
        self.assertNotIn("except" + "*", source)


class AdoptionTest(GitIsolatedTestCase):
    """Rows G5-G9 (Request Rq-4-5, rows D1-D5): this checkout's own adoption, read from the checkout (never a clone)."""

    def test_claude_md_block_matches_plugin_version(self):  # G5, D1
        text = read("CLAUDE.md")
        self.assertEqual(text.count("strict-delivery:begin"), 1, "CLAUDE.md: not exactly one begin marker")
        self.assertEqual(text.count("strict-delivery:end"), 1, "CLAUDE.md: not exactly one end marker")
        block = find_block(text, HTML)
        self.assertIsNotNone(block, "CLAUDE.md holds no html-style block")
        self.assertEqual(block.kind, "claude-block")
        version = json.loads(read(".claude-plugin/plugin.json"))["version"]
        self.assertEqual(block.version, version, "CLAUDE.md block version differs from .claude-plugin/plugin.json")

    def test_gitignore_block_without_duplicates(self):  # G6, D2
        text = read(".gitignore")
        self.assertEqual(text.count("strict-delivery:begin"), 1, ".gitignore: not exactly one begin marker")
        self.assertEqual(text.count("strict-delivery:end"), 1, ".gitignore: not exactly one end marker")
        block = find_block(text, HASH)
        self.assertIsNotNone(block, ".gitignore holds no hash-style block")
        self.assertEqual(block.kind, "gitignore-block")
        entries = RehearsalTest.entries_of(block)
        self.assertTrue(entries)
        lines = text.split("\n")
        plain = [ln for i, ln in enumerate(lines) if not (block.begin <= i <= block.end) and ln != ""]
        self.assertEqual([ln for ln in plain if ln in entries], [], ".gitignore: a plain line duplicates a block entry")
        for kept in (".superpowers/", "__pycache__/"):  # not framework entries: kept as plain lines
            self.assertIn(kept, plain)
            self.assertNotIn(kept, entries)

    def test_workflow_not_managed(self):  # G7, D3: this repository's own workflow has no generated header, so upgrade leaves it
        self.assertFalse(is_generated(read(WORKFLOW)), WORKFLOW + " carries the generated header: the framework would manage it")

    def test_claude_md_has_no_interim_text(self):  # G8, D4
        text = read("CLAUDE.md")
        for phrase in ("Interim process text", "until the framework delivers it", "# This repository", "Invoke two skills, in this order"):
            self.assertNotIn(phrase, text, "CLAUDE.md still holds the interim text: " + phrase)

    def test_ledgers_carry_schema_tag(self):  # G9: every tracked ledger starts with the ledger kind's tag (upgrade apply refuses one without)
        tag = schema.schemas()["ledger"].first_line
        ledgers = [rel for rel in git(REPO, "ls-files", "-z").split("\0") if rel.split("/")[-1] == "ledger.md"]
        self.assertTrue(ledgers, "no tracked ledger.md found: the scan is blind")
        for rel in ledgers:
            with self.subTest(ledger=rel):
                self.assertEqual(read(rel).split("\n")[0], tag, rel)


class RehearsalTest(GitIsolatedTestCase):
    """Rows A13-A20: one clone of this checkout per class, adopted by the real ``upgrade apply``; the facts of every step
    are recorded in ``setUpClass`` and the tests assert on them, so no test depends on another one's order."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(td.cleanup)
        cls.tmp_class = os.path.realpath(td.name)
        home = os.path.join(cls.tmp_class, "home")
        os.mkdir(home)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in ("CLAUDE_PROJECT_DIR", "XDG_CONFIG_HOME")}
        env.update({"HOME": home, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": fixture_gitconfig(home), "LC_ALL": "C",
                    "PYTHONDONTWRITEBYTECODE": "1", "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                    "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"})
        cls.env = env
        cls.source = {
            "shallow": cls.out(["git", "-C", REPO, "rev-parse", "--is-shallow-repository"], REPO).strip(),
            "head": cls.out(["git", "-C", REPO, "rev-parse", "HEAD"], REPO).strip(),
            "branch": cls.out(["git", "-C", REPO, "symbolic-ref", "-q", "--short", "HEAD"], REPO, ok=(0, 1)).strip(),
        }
        cls.before = tracked_hashes(REPO, env)
        cls.clone = os.path.join(cls.tmp_class, "clone")
        # a shallow source cannot be cloned through the local-copy shortcut ("source repository is shallow"): --no-local
        # reads it through the transport, as a CI checkout (fetch-depth 1) needs
        argv = ["git", "clone", "-q"] + (["--no-local"] if cls.source["shallow"] == "true" else []) + [REPO, cls.clone]
        cls.out(argv, cls.tmp_class)
        with open(os.path.join(cls.clone, WORKFLOW), "rb") as fh:
            cls.workflow_before = fh.read()
        p = subprocess.run(["git", "-C", REPO, "show", "HEAD:" + WORKFLOW], env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
        cls.committed_workflow = p.stdout if p.returncode == 0 else None
        with open(os.path.join(cls.clone, ".gitignore"), encoding="utf-8") as fh:
            cls.gitignore_before = fh.read()
        flags = ["--hooks", "yes", "--ci", "no"]
        cls.apply = cls.run_tool("upgrade", ["apply", "--root", cls.clone] + flags)
        cls.gitignore_after = cls.read_clone(".gitignore")
        cls.claude_after = cls.read_clone("CLAUDE.md")
        cls.plan2 = cls.run_tool("upgrade", ["plan", "--root", cls.clone] + flags)
        block = find_block(cls.gitignore_after, HASH)
        if block is None:
            raise RuntimeError("rehearsal: the clone's .gitignore holds no block after upgrade apply (source shallow=%s, head %s): "
                               "exit %d, stdout %r, stderr %r" % ((cls.source["shallow"], cls.source["head"]) + cls.apply))
        entries = cls.entries_of(block)
        lines = cls.gitignore_after.split("\n")
        kept = [ln for i, ln in enumerate(lines) if block.begin <= i <= block.end or ln == "" or ln not in entries]
        cls.removed = [ln for i, ln in enumerate(lines)
                       if not (block.begin <= i <= block.end) and ln != "" and ln in entries]
        with open(os.path.join(cls.clone, ".gitignore"), "w", encoding="utf-8", newline="") as fh:
            fh.write("\n".join(kept))
        cls.doctor = cls.run_tool("doctor", ["--root", cls.clone])

    @classmethod
    def out(cls, argv, cwd, ok=(0,)):
        p = subprocess.run(argv, cwd=cwd, env=cls.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=300)
        if p.returncode not in ok:
            raise RuntimeError("rehearsal cannot start (source shallow=%s, head %s): %s failed with exit %d: %s"
                               % (getattr(cls, "source", {}).get("shallow"), getattr(cls, "source", {}).get("head"),
                                  " ".join(argv), p.returncode, decode(p.stderr)))
        return decode(p.stdout)

    @classmethod
    def run_tool(cls, tool, args):
        """``(exit, stdout, stderr)`` of ``python3 -m gates.tools.<tool> <args>`` with this checkout as cwd and framework."""
        p = subprocess.run([sys.executable, "-m", "gates.tools." + tool] + args, cwd=REPO, env=cls.env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        return p.returncode, decode(p.stdout), decode(p.stderr)

    @classmethod
    def read_clone(cls, rel):
        with open(os.path.join(cls.clone, rel), encoding="utf-8") as fh:
            return fh.read()

    @staticmethod
    def entries_of(block):
        return {line for line in block.body.split("\n") if line != ""}

    def shown(self, result):
        return "exit %d\nstdout:\n%s\nstderr:\n%s" % result

    def test_rehearsal_writes_both_blocks(self):  # A13, A14
        self.assertEqual(self.apply[0], 0, "upgrade apply on the clone:\n" + self.shown(self.apply))
        claude = find_block(self.claude_after, HTML)
        ignore = find_block(self.gitignore_after, HASH)
        self.assertIsNotNone(claude, "CLAUDE.md holds no html-style block after upgrade apply")
        self.assertEqual(claude.kind, "claude-block")
        self.assertIsNotNone(ignore, ".gitignore holds no hash-style block after upgrade apply")
        self.assertEqual(ignore.kind, "gitignore-block")
        self.assertEqual(self.gitignore_after.count("strict-delivery:begin"), 1)
        self.assertEqual(self.claude_after.count("strict-delivery:begin"), 1)

    def test_rehearsal_block_entries_ignored(self):  # A14
        block = find_block(self.gitignore_after, HASH)
        entries = sorted(self.entries_of(block))
        self.assertTrue(entries)
        for entry in entries:  # --no-index: ignored by the rules, whether or not a path is tracked in the clone
            p = subprocess.run(["git", "-C", self.clone, "check-ignore", "--no-index", "-q", "--", entry], env=self.env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(p.returncode, 0, "git check-ignore does not hold for block entry %r: %s" % (entry, decode(p.stderr)))

    def test_rehearsal_notes_list_duplicates(self):  # A15
        block = find_block(self.gitignore_after, HASH)
        entries = self.entries_of(block)
        lines = self.gitignore_after.split("\n")
        plain = [ln for i, ln in enumerate(lines) if not (block.begin <= i <= block.end) and ln != ""]
        expected = sorted(ln for ln in plain if ln in entries)
        noted = sorted(m.group(1) for m in (NOTE.fullmatch(ln) for ln in self.apply[1].split("\n")) if m)
        self.assertEqual(noted, expected, "notes of upgrade apply:\n" + self.apply[1])
        self.assertEqual(sorted(self.removed), expected)
        for kept in (".superpowers/", "__pycache__/"):  # not framework entries: never a duplicate note
            self.assertNotIn(kept, noted)

    def test_rehearsal_workflow_untouched(self):  # A16 (Q-B4plan-7 (a))
        self.assertEqual(self.apply[0], 0, self.shown(self.apply))
        self.assertEqual(self.read_bytes(os.path.join(self.clone, WORKFLOW)), self.workflow_before)  # the bytes the clone had before apply
        self.assertEqual(self.read_bytes(os.path.join(self.clone, WORKFLOW)), self.committed_workflow)  # and the checkout's committed ones

    @staticmethod
    def read_bytes(path):
        with open(path, "rb") as fh:
            return fh.read()

    def test_rehearsal_second_plan_idle(self):  # A17
        code, out, err = self.plan2
        self.assertEqual(code, 0, self.shown(self.plan2))
        self.assertTrue(out.startswith("no changes\n"), "a second upgrade plan:\n" + self.shown(self.plan2))
        self.assertEqual(err, "")

    def test_rehearsal_doctor_after_dedup(self):  # A18
        code, out, err = self.doctor
        lines = out.split("\n")
        self.assertEqual(lines[-1], "", self.shown(self.doctor))
        lines = lines[:-1]
        self.assertTrue(lines, self.shown(self.doctor))
        self.assertEqual(err, "")
        protection = [ln for ln in lines if ln.startswith("PASS doctor.protection")]
        self.assertEqual(protection, ["PASS doctor.protection: not checked: no GitHub remote"], self.shown(self.doctor))
        for ln in lines:
            self.assertTrue(ln.startswith("PASS "), "doctor on the clone after the duplicates are removed:\n" + self.shown(self.doctor))
        self.assertEqual(code, 0)

    def test_rehearsal_leaves_checkout_alone(self):  # A19
        self.assertEqual(tracked_hashes(REPO), self.before)

    def test_rehearsal_clone_source(self):  # A20: a shallow or detached checkout is cloned and rehearsed, or the class fails by name
        self.assertIn(self.source["shallow"], ("true", "false"))
        self.assertEqual(self.cls_out("rev-parse", "HEAD"), self.source["head"], "the clone is not of the checkout's HEAD")
        self.assertNotEqual(os.path.realpath(self.clone), os.path.realpath(REPO))
        self.assertEqual(self.apply[0], 0, "the clone (source shallow=%s, branch=%r, head %s) was not adopted:\n%s"
                         % (self.source["shallow"], self.source["branch"], self.source["head"], self.shown(self.apply)))
        with open(os.path.abspath(__file__), encoding="utf-8") as fh:
            source = fh.read()
        for word in ("skip" + "Test", "skip" + "If", "skip" + "Unless", "unittest." + "skip", "expected" + "Failure"):
            self.assertNotIn(word, source, "this module never skips: a rehearsal that cannot run fails with its reason")

    def cls_out(self, *args):
        return self.out(["git", "-C", self.clone] + list(args), self.clone).strip()


if __name__ == "__main__":
    unittest.main()
