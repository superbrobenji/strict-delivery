"""Tests of the PreToolUse Bash hook through the production entry (``python3 -m gates hook PreToolUse``,
``tests.hookrun.run_hook``): the RULE-A generators' H tier, the stdin-shell rows (R6, R7), the Task 3b.3 push, base and
ref list classes and the Task 3b.2-F part 2a classes, split from tests/test_hook_bash.py by class with no test changed
(Task 3b.3 batch). The expected values are written by hand from the input-domain tables (row ids in the comments)."""
import errno
import inspect
import itertools
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

from gates.hooks import pre_bash as _p2a_pre_bash
from gates.lib import config as _p2a_config
from gates.lib import gitinfo, prbody, session
from gates.lib.hookio import HookContext as _P2aContext
from gates.lib.yamlsub import emit
from gates.tools import githooks
from tests import hookrun
from tests import test_bashpolicy as gl
from tests.helpers import git, make_repo, minimal_config, within
from tests.hook_bash_support import (ActorCase, cpu_seconds, FW, HOOK_BOUND, HookCase, N_FLAG_LINE, NOT_GIT, WAY,
    WLINE, write)


# ---- fix round 3, part C (hooks stream controller 6; table revision 2, draft section 3.2): the generators' H tier, through
# the production hook (tests.hookrun.run_hook), every repository in the test's mkdtemp sandbox. The dimension lists, the
# seed and the L-tier oracle functions are those of tests/test_bashpolicy.py (one definition); the expected-line code
# between the H-ORACLE markers names neither the code under test nor the hook (GeneratorReviewChecksTest).
G1_FAMILIES = (("operator ;",), ("operator &&",), ("operator ||",), ("operator |",), ("operator &",), ("newline",),
               ("subshell", "substitution", "backticks", "group"), ("comment", "redirection", "2>&1", "heredoc"),
               ("$x", "*", "{a,b}", "~", "unbalanced quote", "NUL", "non-ASCII"),
               ("if", "time", "command", "exec", "coproc", "builtin"), gl.G1_WRAPPERS, ("FOO=1", "PATH=x", "SHELL="))
G1_H_CALLS = 36
G1_H_REFERENCE = tuple(w for w in gl.O_WRITES if w != "commit")   # the plain form of each write, subagent at R: 12 calls

# ---- H-ORACLE BEGIN
H_ENV_LINES = {"env -S": "FAIL hook.bash.not-git: env option -S is refused; " + WAY,
               "env FOO=1": "FAIL hook.bash.not-git: env operand FOO is refused; " + WAY}


def h_rule_a(text, dname, env_name, aliases):
    """O1 at the hook: ``(exit, lines)``, or ``"commit"`` for commit text (its own line kept, no second compound line).
    CDP2 order: the U1 env line, the inherited line, the -c line (ruling N1), the compound write line."""
    want = gl.o_rule_a(text, aliases)
    if want:
        env = [H_ENV_LINES[dname]] if dname in H_ENV_LINES and gl.o_scan(text).plain else []
        inherited = ["FAIL hook.bash.target: the hook inherited %s; %s" % (env_name, WAY)] if env_name else []
        return 2, env + inherited + want
    if "commit" in gl.o_effective(text, aliases):
        return "commit"
    if gl.o_git_in(text) and gl.o_c_after_git(text):
        return 2, [gl.O_CLINE]   # ruling N1 on any text holding `git -c`
    return 0, []
# ---- H-ORACLE END


class GeneratedHookCase(ActorCase):
    def answer(self, command, actor, env=None):
        r = self.run_actor(command, actor, env)
        return r.returncode, r.stdout, r.stderr

    def check_lines(self, got, want, why, bad):
        if want == "commit":
            ok = got[0] == 2 and "a git write runs as its own command" not in got[2] and (
                "FAIL hook.bash.compound: git commit runs as its own command" in got[2] or "FAIL hook.bash.not-git" in got[2])
        else:
            ok = got == (want[0], "", "".join(ln + "\n" for ln in want[1]))
        if not ok:
            bad.append("%s want=%r got=%r" % (why, want, got))


class G1RuleAHookGeneratedTest(GeneratedHookCase):
    """G1, H tier: each of the 12 families of D once per actor (36 calls), A, B, C, E drawn by the seed, 3 of the 36 with
    an inherited name; then the second reference: the plain form of each GIT_WRITES name but commit (12 calls)."""

    def test_seeded_hook_calls(self):
        for name, value in gl.G1_ALIASES.items():
            git(self.R, "config", "alias." + name, value)
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        dvals = {"R": self.R, "W": self.W, "X": X, "sub": "sub"}
        rng = random.Random(gl.GEN_SEED)
        inherit = set(rng.sample(range(G1_H_CALLS), 3))
        bad, start, n, classes = [], time.time(), 0, set()
        for fam, actor in [(f, a) for f in G1_FAMILIES for a in self.actors()]:
            while True:
                dname = rng.choice(fam)
                tpls = dict(gl.G1_D)[dname]
                a, b, c = rng.choice(gl.G1_A), rng.choice(gl.G1_B + gl.G1_B_NEG), rng.choice(gl.G1_C)
                word = a or gl.G1_NONE
                k, tpl, e, dv = (rng.randrange(gl.g1_members(c, word)), rng.choice(tpls), rng.choice(gl.G1_E),
                                 rng.choice(gl.G1_DVAL))
                text = gl.g1_text(word, b, c, k, tpl, e, dvals[dv])
                if not gl.o_plain_git(text):
                    break   # one plain git command is G3's, not RULE-A's
            g = rng.choice(gl.G1_G[1:]) if n in inherit else None
            env = dict(self.env, **{g[0]: os.path.join(self.R, ".git") if g[1] else ""}) if g else None
            want = h_rule_a(text, dname, g[0] if g else None, gl.G1_ALIASES)
            classes.add(gl.o1_class(text, dname, gl.o1_lines(text, dname)))   # R5f-3: the oracle class, from O1
            self.check_lines(self.answer(text, actor, env), want, "seed=%d call %d dims=%r actor=%r text=%r" % (
                gl.GEN_SEED, n, (a, b, c, k, dname, tpls.index(tpl), e, dv, g), actor[0], text), bad)
            n += 1
        actor = self.actors()[1]
        for word in G1_H_REFERENCE:   # RULE-A is NP-only: the plain form keeps the target line and no compound line
            r = self.run_actor("git " + word, actor)
            classes.add(gl.o1_class("git " + word, None, gl.o1_lines("git " + word, None)))
            if r.returncode != 2 or self.outside() not in r.stderr or "FAIL hook.bash.compound" in r.stderr:
                bad.append("reference git %s: %r" % (word, (r.returncode, r.stderr)))
        sys.stderr.write("G1 H tier: %d calls in %.1f s\n" % (n + len(G1_H_REFERENCE), time.time() - start))
        self.assertEqual(n, G1_H_CALLS)
        gl.gen_fail(self, "G1 H", gl.GEN_SEED, bad, n + len(G1_H_REFERENCE))
        self.assertEqual(classes, set(gl.G1_CLASSES))   # R5f-3 (F-20261128-4n53): every oracle class of G1 occurs


G2_H_V1 = ("commit", "commit -n", "-c core.hooksPath=x commit", "reset --hard", "branch -D", "checkout -b", "status", "")
G2_H_BODIES = tuple(gl.g2_body("git", "reset", t) for t in gl.G2_V2_TARGET)


def g2_h_class(text, aliases, sub):
    """R5f-3 (F-20261128-4n53): the oracle class of a G2 H call, from O2 (``o_effective``, ``o_rule_a``), as the L tier's
    ``g2_check`` names it; ``sub`` is the alias name of a plain ``git <name>`` (its ``!`` bodies are judged), else None."""
    want_words, want = gl.o_effective(text, aliases), gl.o_rule_a(text, aliases, sub)
    if want:
        return "refused, text" if sub is None else "refused, body"
    return "commit text" if "commit" in want_words else "no indicator"


class G2AliasHookGeneratedTest(GeneratedHookCase):
    """G2, H tier (30 calls): 8 V1 families as a plain alias against the spelled-out command (16), the 5 V2 target tokens
    in a `!` body (5), a `!` body without an indicator against `!echo hi` (2), the 3 V4 forms that are not plain (3), the
    Q-HK5-3 (a) stated limit (1), an inherited GIT_DIR with a body (1), `-c` in a body (1), a quote-split body (1)."""

    def verdict(self, r):
        return (r.returncode, sorted({ln.split(":", 1)[0] for ln in r.stderr.splitlines()}),
                [ln for ln in r.stderr.splitlines() if ln.startswith("FAIL hook.bash.target")])

    def test_seeded_hook_calls(self):
        rng = random.Random(gl.GEN_SEED)
        actors = self.actors()
        bad, start, calls, classes, cfg = [], time.time(), 0, set(), {}
        for i, value in enumerate(G2_H_V1):
            git(self.R, "config", "alias.a", value)
            cfg["a"] = value
            tpl = rng.choice(gl.G2_V4_PLAIN).replace("-C d", "-C " + self.W)
            actor = actors[i % 3]
            spelled = tpl.replace('"@"', "@").replace("@", value).rstrip()   # the expansion's words, unquoted
            got, ref = self.run_actor(tpl.replace("@", "a"), actor), self.run_actor(spelled, actor)
            classes.add(g2_h_class(tpl.replace("@", "a"), dict(cfg), "a"))
            calls += 2
            if self.verdict(got) != self.verdict(ref):
                bad.append("V1 %r form %r actor %r: alias %r spelled out %r" % (value, tpl, actor[0], self.verdict(got),
                                                                               self.verdict(ref)))
        for i, body in enumerate(G2_H_BODIES + ('!git -c a=b reset', '!gi""t tag t')):
            git(self.R, "config", "alias.b", body)
            cfg["b"] = body
            want = ([gl.O_CLINE] if gl.o_c_after_git(body[1:]) else []) + [gl.O_WLINE % gl.O_NOT_GIT]   # the `!` body's text (k8mm)
            classes.add(g2_h_class("git b", dict(cfg), "b"))
            self.check_lines(self.answer("git b", actors[i % 3]), (2, want), "body %r" % body, bad)
            calls += 1
        git(self.R, "config", "alias.c", "!git status")
        git(self.R, "config", "alias.e", "!echo hi")
        cfg.update(c="!git status", e="!echo hi")
        got, ref = self.answer("git c", actors[0]), self.answer("git e", actors[0])
        classes.update(g2_h_class("git " + name, dict(cfg), name) for name in ("c", "e"))
        calls += 2
        if got != ref:
            bad.append("a body without an indicator %r differs from !echo hi %r" % (got, ref))
        git(self.R, "config", "alias.a", "reset --hard")
        cfg["a"] = "reset --hard"
        for i, form in enumerate(("git a; ls", "ls | git A", "GIT a")):
            classes.add(g2_h_class(form, dict(cfg), None))
            self.check_lines(self.answer(form, actors[i]), (2, [gl.O_WLINE % gl.o_reason(form)]), "V4 %r" % form, bad)
            calls += 1
        git(self.R, "config", "alias.b", "!git reset")
        cfg["b"] = "!git reset"
        classes.add(g2_h_class("git b", dict(cfg), "b"))
        env = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))
        self.check_lines(self.answer("git b", actors[1], env),
                         (2, ["FAIL hook.bash.target: the hook inherited GIT_DIR; " + WAY, gl.O_WLINE % gl.O_NOT_GIT]),
                         "inherited GIT_DIR, body", bad)
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        make_repo(X, minimal_config())
        git(X, "config", "alias.zz", "reset --hard")
        self.check_lines(self.answer("git -C %s zz; ls" % X, actors[2]), (0, []), gl.GEN_STATED_LIMIT, bad)
        calls += 2
        sys.stderr.write("G2 H tier: %d calls in %.1f s\n" % (calls, time.time() - start))
        self.assertEqual(calls, 30)
        gl.gen_fail(self, "G2 H", gl.GEN_SEED, bad, calls)
        # R5f-3 (F-20261128-4n53): every oracle class of G2 occurs (the stated-limit call is the limit, not classed)
        self.assertEqual(classes, set(gl.G2_CLASSES))


# R5f-3 (F-20261128-4n53): the oracle classes of G3's H tier (N1's -c line; O3's target matrix, refused or allowed; the -n
# cluster of O_N; the env forms, accepted or refused), each from the oracle value of its call
G3_H_CLASSES = {"N1 -c line", "target refused", "target allowed", "n flag", "env accepted", "env refused"}


class G3GrammarHookGeneratedTest(GeneratedHookCase):
    """G3, H tier (24 calls): ruling N1's -c line for each key family (6), the target matrix for the subagent bound to W
    (4 forms x 3 directories, 12; O3: refused iff the top level is not W), three -n clusters, three env forms."""

    def test_seeded_hook_calls(self):
        actors = self.actors()
        bad, start, calls, classes = [], time.time(), 0, set()
        for i, key in enumerate(gl.G3A_C_KEYS):
            want = (2, [gl.O_CLINE])
            classes.add("N1 -c line" if want[1] == [gl.O_CLINE] else "other")   # R5f-3: the class of the oracle value
            self.check_lines(self.answer("git -c %s=v status" % key, actors[i % 3]), want, "N1 %r" % key, bad)
            calls += 1
        X = os.path.join(self.tmp, "X")
        os.mkdir(X)
        os.mkdir(os.path.join(self.W, "sub"))
        agent = actors[2][2]
        for form in (None, "-C", "cd", "-C and cd"):
            for d in (self.R, self.W, X if form else os.path.join(self.W, "sub")):
                text = {None: "git reset --hard", "-C": "git -C %s reset --hard" % d, "cd": "cd %s && git reset --hard" % d,
                        "-C and cd": "cd %s && git -C %s reset --hard" % (d, d)}[form]
                top = gl.o_toplevel(d)
                refused = form == "-C and cd" or top != os.path.realpath(self.W)
                classes.add("target refused" if refused else "target allowed")
                r = self.B(text, cwd=d if form is None else self.R, timeout=HOOK_BOUND, **agent)
                calls += 1
                if (r.returncode == 2 and "FAIL hook.bash.target" in r.stderr) != refused or (
                        not refused and (r.returncode, r.stderr) != (0, "")):
                    bad.append("matrix form=%r d=%r: refused %r, got %r" % (form, d, refused, (r.returncode, r.stderr)))
        for flags in ("-n", "-an", "-sn"):
            classes.add("n flag" if gl.o_n_flag([flags, "-m", "x"]) else "no n flag")
            self.check_lines(self.answer("git commit %s -m x" % flags, actors[0]), (2, [N_FLAG_LINE.rstrip("\n")]),
                             "n cluster %r" % flags, bad)
            calls += 1
        for text, want in (("env TZ=x git reset --hard", (0, [])),
                           ("env -x git reset --hard", (2, ["FAIL hook.bash.not-git: env option -x is refused; " + WAY,
                                                            gl.O_WLINE % gl.O_NOT_GIT])),
                           ("env -i FOO=1 git reset --hard", (2, ["FAIL hook.bash.not-git: env operand FOO is refused; " + WAY,
                                                                  gl.O_WLINE % gl.O_NOT_GIT]))):
            classes.add("env accepted" if want[0] == 0 else "env refused")
            self.check_lines(self.answer(text, actors[0]), want, "env %r" % text, bad)
            calls += 1
        sys.stderr.write("G3 H tier: %d calls in %.1f s\n" % (calls, time.time() - start))
        self.assertEqual(calls, 24)
        gl.gen_fail(self, "G3 H", gl.GEN_SEED, bad, calls)
        self.assertEqual(classes, G3_H_CLASSES)   # R5f-3 (F-20261128-4n53): every oracle class of G3 H occurs


G4_H_POSITIVE = {"no-verify": gl.G4_NO_VERIFY[:7], "hooks-path": gl.G4_HOOKS[:8], "git-config-env": gl.G4_CONFIG[:7],
                 "home": tuple(f % "HOME" for f in gl.G4_HOME_FORMS), "decide": gl.G4_DECIDE[:8]}


class G4TextTokenHookGeneratedTest(GeneratedHookCase):
    """G4, H tier (24 calls): each id once per actor (15, decide for the session and the subagents), 6 seeded negatives
    and 3 texts holding two ids; O5 at the hook (exit 2 and exactly the id lines, or exit 0 and nothing)."""

    def test_seeded_hook_calls(self):
        rng = random.Random(gl.GEN_SEED)
        actors = self.actors()
        negatives = [s for s in gl.G4_SPELLINGS if not gl.o5_lines(s, "a1") and "git" not in s]   # no git judgment
        texts = [(gl.g4_text(rng.choice(G4_H_POSITIVE[i]), "echo" if i != "decide" else None, rng.choice(gl.G4_QUOTES),
                             None, None), actor) for i in G4_H_POSITIVE for actor in actors]
        texts += [("echo " + gl.g4_quote(rng.choice(negatives), rng.choice(gl.G4_QUOTES)), actors[k % 3]) for k in range(6)]
        texts += [("echo --no-verify core.hooksPath", actors[0]), ("echo GIT_CONFIG_COUNT=1; export HOME=x", actors[1]),
                  ("python3 -m gates decisions decide X --no-verify", actors[2])]
        bad, start, classes = [], time.time(), set()
        for text, actor in texts:
            lines = gl.o5_lines(text, None if actor[0] == "session at R" else "a1")
            classes.update(k for k in gl.G4_LINES if gl.G4_LINES[k] in lines)   # R5f-3: the classes of the O5 value
            classes.update(() if lines else ("no line",))
            self.check_lines(self.answer(text, actor), (2 if lines else 0, lines), "seed=%d actor=%r text=%r" % (
                gl.GEN_SEED, actor[0], text), bad)
        sys.stderr.write("G4 H tier: %d calls in %.1f s\n" % (len(texts), time.time() - start))
        self.assertEqual(len(texts), 24)
        gl.gen_fail(self, "G4 H", gl.GEN_SEED, bad, len(texts))
        # R5f-3 (F-20261128-4n53): every oracle class of G4 (each of the five lines, and no line) occurs in the calls
        self.assertEqual(classes, set(gl.G4_LINES) | {"no line"})


# Task 3b.2 fix round 4 (review 4: R4-2 to R4-5)
# Hook rows F4-1, F4-2, F4-3 and V1 of the round's input-domain table, through the production hook (tests.hookrun.run_hook);
# every repository and directory is in the test's own mkdtemp sandbox (GitIsolatedTestCase). Expected lines hand-written.
F4_ENV_NAMES = ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "LANG", "LC_ALL", "TZ")
F4_ENV_HARMLESS = ("LANG", "LC_ALL", "TZ")
F5_TARGET_LINE = "FAIL hook.bash.target: %s is refused; " + WAY + "\n"   # fix round 5, R5f-2: the line texts by hand
F5_INDEX_LINE = "FAIL hook.bash.index: GIT_INDEX_FILE is refused for a commit; " + WAY + "\n"


class EnvOperandThenOptionHookTest(ActorCase):
    """F4-1 (R4-2, F-20261128-safn; controller decision Q2): ``env NAME=V -i git <sub>`` is judged as git: the hook's answer
    is the answer to the same text without ``-i`` (a write fails closed); for LANG, LC_ALL and TZ a read passes and a
    write of a subagent at cwd R gets the cwd-target line. The operands off the allow-list stay refused."""

    def test_allowed_names_judged_as_git(self):
        # Fix round 5 (R5f-2, F-20261128-ya65): the three actors, and the exact (returncode, stdout, stderr) of the text
        # and of the same text without `-i`, written by hand: a read is not judged (exit 0, nothing); a write gets the
        # operand's target or index line (none for LANG, LC_ALL, TZ), then the actor's cwd-target line (outside() for the
        # subagent bound to W at cwd R, none for the others). Implies round 4's checks (r equal to r0; a harmless write
        # of the subagent at R is (2, "", outside()); a GIT_* write exits 2 with its line).
        for actor in self.actors():
            for name in F4_ENV_NAMES:
                for sub in ("status", "reset --hard"):
                    command, without = "env %s=x -i git %s" % (name, sub), "env %s=x git %s" % (name, sub)
                    line = ("" if name in F4_ENV_HARMLESS else F5_INDEX_LINE if name == "GIT_INDEX_FILE"
                            else F5_TARGET_LINE % name)
                    err = "" if sub == "status" else line + actor[3]
                    want = (2 if err else 0, "", err)
                    with self.subTest(command=command, actor=actor[0]):
                        r, r0 = self.run_actor(command, actor), self.run_actor(without, actor)
                        self.assertEqual((r.returncode, r.stdout, r.stderr), want)
                        self.assertEqual((r0.returncode, r0.stdout, r0.stderr), want)
                        self.assertNotIn("env option", r.stderr)

    def test_operands_off_the_list(self):
        actor = self.actors()[1]
        for name in ("PATH", "GIT_EXEC_PATH", "LD_PRELOAD", "FOO"):
            for form in ("", "-i "):
                with self.subTest(name=name, form=form):
                    r = self.run_actor("env %s=x %sgit reset --hard" % (name, form), actor)
                    self.assertEqual((r.returncode, r.stdout, r.stderr),
                                     (2, "", "FAIL hook.bash.not-git: env operand %s is refused; %s\n" % (name, WAY)
                                      + WLINE % NOT_GIT))
                    self.passes(self.run_actor("env %s=x %sgit status" % (name, form), actor))
        for form in ("", "-i "):   # the non-ASCII operand: the scanner refuses the text, RULE-A's line
            r = self.run_actor("env É=x %sgit reset --hard" % form, actor)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % "character"))
            self.passes(self.run_actor("env É=x %sgit status" % form, actor))

    def test_V1_digits_as_an_env_value(self):   # 4300 and 4301 digits (int() is limited at 4300 from 3.11)
        actor = self.actors()[1]
        for n in (4300, 4301):
            with self.subTest(n=n):
                self.passes(self.run_actor("env LANG=%s -i git status" % ("9" * n), actor))
                r = self.run_actor("env LANG=%s -i git reset --hard" % ("9" * n), actor)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.outside()))


# F4-2 (R4-3, F-20261128-kk36), controller decision Q3 (logged): an alias name with a non-token character is matched as a
# bounded substring (refuse more). git config takes `alias.<subsection>.<key>` (the key part is lowercased) and refuses a
# key with `/`, `=`, `:` or a non-ASCII character without a subsection ('error: invalid key: alias.a/b'), so such a listed
# name is held at the hook as `<name>.x`; `a.b` and `A.B` (held as `A.b`) are held as written.
F4_HOOK_NAMES = ("a.b", "A.B", "a/b.x", "a=b.x", "a:b.x", "é.x", "Ꟁ.x")
F4_HOOK_BOUNDED = ("git @; ls", "echo git @", "ls; git @", "git @.c; ls")
F4_HOOK_NEIGHBOURS = ("git x@; ls", "git @x; ls")


def f4_reason(command):   # the scanner's reason for these forms: the construct at the smallest position
    if command.startswith("ls;"):
        return "operator ;"
    if not command.isascii():
        return "character"
    return NOT_GIT if command.startswith("echo") else "operator ;"


class NonTokenAliasNameHookTest(HookCase):
    def test_each_listed_name(self):
        for name in F4_HOOK_NAMES:
            git(self.R, "config", "alias." + name, "log")
        for name in F4_HOOK_NAMES:
            for tpl in F4_HOOK_BOUNDED + F4_HOOK_NEIGHBOURS:
                command = tpl.replace("@", name)
                with self.subTest(command=command):
                    r = self.B(command, timeout=HOOK_BOUND)
                    if tpl in F4_HOOK_BOUNDED:
                        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", WLINE % f4_reason(command)))
                    else:
                        self.passes(r, command)


# F4-3 (R4-5, F-20261128-q4p5): the empty subcommand reached through an alias whose value is `''` (the expansion's one
# word is empty: bashpolicy.is_git_write raises GateError, pre_bash refuses `hook.bash.git`, as test_empty_git_subcommand
# asserts for `git ''`); in text that is not one plain command RULE-A refuses first (the alias name is an indicator).
EMPTY_SUB_LINE = "FAIL hook.bash.git: an empty git subcommand; " + WAY + "\n"
EMPTY_SUB_MEMBERS = (("alias", "git em"), ("alias_and_args", "git em x y"), ("no_pager", "git --no-pager em"),
                     ("dash_C", "git -C <D> em"), ("chain", "git ea"))


class EmptyAliasSubcommandHookTest(HookCase):
    def setUp(self):
        super().setUp()
        git(self.R, "config", "alias.em", "''")
        git(self.R, "config", "alias.ea", "eb")   # a chain whose last value is the empty word
        git(self.R, "config", "alias.eb", "''")
        self.D = os.path.join(self.R, "sub")
        os.mkdir(self.D)

    def member(self, command, plain):
        self.assertTrue(self.D.startswith(self.tmp + os.sep))   # F4-6: the named directory is inside the sandbox
        command = command.replace("<D>", self.D)
        r = self.B(command if plain else command + "; ls", timeout=HOOK_BOUND)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", EMPTY_SUB_LINE if plain else WLINE % "operator ;"))


def _empty_sub_tests():
    for label, command in EMPTY_SUB_MEMBERS:
        for plain in (True, False):
            def test(self, command=command, plain=plain):
                self.member(command, plain)
            test.__doc__ = "F4-3 %s: %s" % ("plain" if plain else "not plain", command)
            setattr(EmptyAliasSubcommandHookTest, "test_%s_%s" % (label, "plain" if plain else "not_plain"), test)


_empty_sub_tests()


# Task 3b.2 fix round 3 part D: exact-type rows (Q-RS4-1 (A))
class ExactTypesHookTest(HookCase):
    """Row ET34 through the hook. A JSON object always parses to an exact ``dict`` (hookio's ``_pairs``), so a ``dict``
    subclass cannot reach ``pre_bash.handle`` from the hook; a ``null``, list, string or number ``tool_input`` is refused by
    hookio before any handler runs, exit 2 (fail closed). In process (tests/test_bashpolicy.py ExactTypesHandleTest)
    ``handle`` gives the ``hook.bash.input`` line for a subclass, ``None`` and a list."""

    LINE = ("FAIL hook.PreToolUse: hook.input: tool_input must be an object; the strict-delivery hook fails closed; the "
            "human can disable the plugin with /plugin, and !-prefixed commands still run\n")

    def test_exact_types_tool_input_through_the_hook(self):  # ET34
        self.passes(self.B("ls", tool_input={"command": "ls"}))
        for tool_input in (None, [], ["ls"], "ls", 3):
            with self.subTest(tool_input=repr(tool_input)):
                r = hookrun.run_hook("PreToolUse", hookrun.payload("PreToolUse", self.R, tool_input=tool_input), self.env,
                                     FW)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.LINE))

    INPUT_LINE = "FAIL hook.bash.input: command must be a string; " + WAY   # row ET34, ET35 (hand-written from the row)

    def test_input_line_through_the_hook(self):  # ET35: a tool_input object whose command is not a str, the exact line
        for tool_input in ({}, {"command": None}, {"command": 1}, {"command": ["git", "commit"]}, {"command": {}}):
            with self.subTest(tool_input=repr(tool_input)):
                r = self.B("", tool_input=tool_input)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.INPUT_LINE + "\n"))

    def test_input_line_for_a_tool_input_that_is_not_a_dict(self):  # ET34, CV-P168-1 (F-20261209-hpf8)
        # hookio refuses a tool_input that is not an object before any handler runs (the test above), so the line of
        # ``pre_bash.handle`` for such a value is read in process, as tests/test_bashpolicy.py ExactTypesHandleTest does
        from gates.hooks import pre_bash
        from gates.lib import hookio
        raw = {"tool_name": "Bash", "tool_input": {"command": "ls", "description": "d"}, "session_id": "s1", "cwd": self.R}
        c = hookio.context("PreToolUse", raw, {"PATH": os.environ["PATH"]}, githooks.framework_dir())
        self.assertIs(type(c), hookio.HookContext)
        self.assertEqual(pre_bash.handle(c), hookio.Outcome())
        for bad in (None, [], ["ls"], "ls", 3, {"command": "ls"}.items()):
            with self.subTest(tool_input=repr(bad)):
                c.tool_input = bad
                self.assertEqual(pre_bash.handle(c), hookio.Outcome(deny=[self.INPUT_LINE]))


# F-20261215-z6cz (hooks 27; ruling N1, F-20261126-2z9y): a plain scan with no program word (only allowed assignments, such as
# ``LANG='git -c a=b push'``) is "any other text" for the -c line: a whole token ``-c`` after a ``git`` token, either view.
# Plan :3335 lists "`git -c` / `--config-env` before a subcommand" in the bypass list; the G1 hook oracle (h_rule_a above):
# "ruling N1 on any text holding `git -c`". Expected values are written by hand from rows D3 to D5 of the hooks 27 brief.
Z6CZ_NAMES = ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "LANG", "LC_ALL", "TZ")
Z6CZ_SPELLINGS = ("'git -c %s %s'", '"git -c %s %s"', "git,-c,%s,%s")   # the value of the assignment: quoted or comma-joined words
Z6CZ_C = "FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused; " + WAY
Z6CZ_W = "FAIL hook.bash.compound: a git write runs as its own command (the program is not git; run the pipe/redirect in a separate command after the git write); " + WAY


class PlainScanNoProgramWordCOptionHookTest(HookCase):
    """Rows D3 (96 members: 8 assignment names x 3 value spellings x 2 prefixes x 2 words), D3h (through the hook entry), D3c
    (controls), D4 (numeric text at the integer-conversion limit) and D5 (a code point whose Unicode version differs)."""

    def handle(self, command):
        from gates.hooks import pre_bash
        from gates.lib import hookio
        raw = {"tool_name": "Bash", "tool_input": {"command": command, "description": "d"}, "session_id": "s1", "cwd": self.R}
        c = hookio.context("PreToolUse", raw, {"PATH": os.environ["PATH"]}, githooks.framework_dir())
        return pre_bash.handle(c).deny

    def test_D3_generated_product(self):
        seen = 0
        for name in Z6CZ_NAMES:
            for spelling in Z6CZ_SPELLINGS:
                for prefix in ("", "cd %s && " % self.R):
                    for word, want in (("push", [Z6CZ_C, Z6CZ_W]), ("status", [Z6CZ_C])):   # the -c line right before the compound line
                        command = prefix + name + "=" + spelling % ("a=b", word)
                        with self.subTest(command=command):
                            self.assertEqual(self.handle(command), want)
                        seen += 1
        self.assertEqual(seen, 96)

    def test_D3h_through_the_hook_entry(self):
        r = self.B("LANG='git -c a=b push'")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", Z6CZ_C + "\n" + Z6CZ_W + "\n"))

    def test_c_line_reported_forms_pass(self):   # F-20261216-k8mm: -c after the subcommand and in another program is not git's global -c
        for command in ("git grep -c -E x HEAD -- .; echo rc=$?", "git diff --stat | cut -c1-120 | head -5",
                        "git diff --stat | cut -c 1-120 | head -5"):
            with self.subTest(command=command):
                self.assertNotIn(Z6CZ_C, self.handle(command))
                r = self.B(command)
                self.assertNotIn("global-option.-c", r.stderr)
        r = self.B("git log; git -c a=b x")   # control: a second git word with `-c` before its subcommand keeps the line
        self.assertIn(Z6CZ_C, r.stderr)

    def test_construct_keeps_run_open(self):   # F-20261216-s6ch: a shell construct before the subcommand does not hide git's global -c
        for command in ('git -C "$(git rev-parse --show-toplevel)" -c core.pager=x log', "git > out.txt -c core.pager=x log",
                        "git -C 'a b' \"-c\" core.pager=x log", "git $'-c' core.pager=x log"):
            with self.subTest(command=command):
                self.assertIn(Z6CZ_C, self.handle(command))   # through pre_bash.handle
                r = self.B(command)   # and through the hook entry: the refusal line on stderr, exit 2
                self.assertEqual(r.returncode, 2)
                self.assertIn(Z6CZ_C, r.stderr)
        self.assertEqual(self.handle('git -C "$(git rev-parse --show-toplevel)" -c core.pager=x log'), [Z6CZ_C])   # the only line

    def test_path_value_ends_normally(self):   # F-20261216-s6ch's side effect (Task 1b): a path value is no construct
        for command in ("git -C /abs/repo grep -c foo | head", "git --git-dir=/abs/.git grep -c foo"):
            with self.subTest(command=command):
                self.assertEqual(self.handle(command), [])   # through pre_bash.handle: allowed
                r = self.B(command)   # and through the hook entry: no -c line
                self.assertNotIn("global-option.-c", r.stderr)
        for command in ("git -C /abs -c a=b log", "git --git-dir=/a/.git -c a=b log"):
            with self.subTest(command=command):
                self.assertIn(Z6CZ_C, self.handle(command))   # the -c after a path value is still refused
                r = self.B(command)
                self.assertEqual(r.returncode, 2)
                self.assertIn(Z6CZ_C, r.stderr)

    def test_no_value_option_then_value_option(self):   # F-20261216-5w6c (Task 1c, R11): a no-value option consumes nothing
        for command in ("git -p -C a -c core.pager=x log | cat", "git -C /x -p -C a -c core.pager=x log | cat"):
            with self.subTest(command=command):
                self.assertEqual(self.handle(command), [Z6CZ_C])   # through pre_bash.handle: the -c line, the only one
                r = self.B(command)   # and through the hook entry: the refusal line on stderr, exit 2
                self.assertEqual(r.returncode, 2)
                self.assertIn(Z6CZ_C, r.stderr)
        for command in ("git -p log", "git --bare status", "git -p -C a log | cat"):   # no -c anywhere: allowed
            with self.subTest(command=command):
                self.assertEqual(self.handle(command), [])
                self.assertNotIn("global-option.-c", self.B(command).stderr)

    def test_glued_c_token(self):   # F-20261216-e29v (Task 1d, R7'): a -c token inside a comma-glued git word is read whatever the run state
        for command in ("IFS=, ; x='git,-p,-C,--git-dir=/x,-c,core.pager=x,log'; $x", "IFS=, ; x='git,-C,/a/b,-c,core.pager=x,log'; $x"):
            with self.subTest(command=command):
                self.assertIn(Z6CZ_C, self.handle(command))   # through pre_bash.handle: the -c refusal line
                r = self.B(command)   # and through the hook entry: the refusal line on stderr, exit 2
                self.assertEqual(r.returncode, 2)
                self.assertIn(Z6CZ_C, r.stderr)
        for command in ("IFS=, ; x='git,-p,-C,--git-dir=/x,log'; $x", "IFS=, ; x='git,-C,/a/b,log,x'; $x"):   # no -c token: no -c line
            with self.subTest(command=command):
                self.assertNotIn(Z6CZ_C, self.handle(command))
                self.assertNotIn("global-option.-c", self.B(command).stderr)

    def test_c_token_in_construct_word(self):   # F-20261216-8ivh (Task 1e, R12): a -c token inside a construct word of git's option run;
        # F-20261216-asat (R13): a -c in a separate word after a comma-glued git word whose value is cut (IFS holds a comma and a space)
        for command in ("git {-c,core.pager=x} log | cat", 'git ""' + chr(36) + "'-c' core.pager=x log | cat",
                        "IFS=' ,' ; x='git,-C,/a/b -c core.pager=x log'; $x"):
            with self.subTest(command=command):
                self.assertIn(Z6CZ_C, self.handle(command))   # through pre_bash.handle: the -c refusal line
                r = self.B(command)   # and through the hook entry: the refusal line on stderr, exit 2
                self.assertEqual(r.returncode, 2)
                self.assertIn(Z6CZ_C, r.stderr)
        for command in ("git {log,status} | cat", "git -C /abs/repo grep -c foo | head"):   # no -c token in the construct word: no -c line
            with self.subTest(command=command):
                self.assertNotIn(Z6CZ_C, self.handle(command))
                self.assertNotIn("global-option.-c", self.B(command).stderr)

    def test_D3c_controls(self):
        for command, want in (("LANG='git a=b push'", [Z6CZ_W]),   # no -c
                              ("LANG=x", []),   # no git
                              ("LANG='-c git push'", [Z6CZ_W]),   # -c before git
                              ("git -c a=b status", [Z6CZ_C])):   # a plain git call: tests/test_bashpolicy.py:8948, test_hook_bash_actors.py:532
            with self.subTest(command=command):
                self.assertEqual(self.handle(command), want)

    def test_D4_numeric_text(self):   # the integer-conversion limit (4300 digits) on 3.9 and 3.13
        for digits in (1, 4300, 4301):
            command = "LANG='git -c a=%s push'" % ("7" * digits)
            with self.subTest(digits=digits):
                self.assertEqual(self.handle(command), [Z6CZ_C, Z6CZ_W])

    def test_D5_unicode_version(self):   # a code point unassigned in 3.9's Unicode 13 and an uppercase letter in 3.13's Unicode 15
        deny = self.handle("LANG='git -c a=b%s push'" % gl._NEW_CP)
        self.assertEqual(deny.count(Z6CZ_C), 1, deny)
        self.assertTrue(deny[-1].startswith("FAIL hook.bash.compound: a git write runs as its own command ("), deny)


# Task 3b.2 R4-1 (Q-HK6-1 (a)): nested shell -c operands
# F-20261128-pqc4, through the production hook for the three actors (session at R, subagent bound to W at R and at W).
# Owner answer Q-HK6-1 (a): "RULE-A judges each `-c` operand recursively, so a git write inside it is refused as in plain
# text; nothing allowed today becomes allowed." Expected lines written by hand from rows N3, N5-N7, N10 and section 0.
R41_NOT_GIT_LINE = "FAIL hook.bash.not-git: the program is not git; " + WAY + "\n"
R41_COMMIT = "FAIL hook.bash.compound: git commit runs as its own command (%s); " + WAY + "\n"


class R41NestedOperandHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_N3_record_anchors(self):   # refused with the RULE-A line for every actor, as `bash -c 'git push'` is
        for command in ("bash -c 'git p\"\"ush'", "bash -c 'gi\"\"t push'", 'sh -c "git p\\ush"',
                        "bash -c 'g\\it reset --hard'"):
            self.exact(command, lambda actor: WLINE % NOT_GIT)

    def test_N5_past_the_bound(self):   # D2: a depth-4 text holding one more nested text, no git in it
        self.exact(gl.r41_nest("ls", 5), lambda actor: WLINE % NOT_GIT)

    def test_N6_negatives_unchanged(self):   # exit 0, nothing printed, every actor (as at eaf57c0)
        for command in ("bash -c 'git status'", "bash -c 'git log'", "bash -c 'ls'", "bash -c 'echo p\"\"ush'",
                        "bash -c 'echo git'", "bash script.sh", "wc -c f", "python3 -c x"):
            self.passes_all(command)

    def test_N7_commit_family(self):   # the lines the unsplit nested commit gets today, per actor
        for command in ("bash -c 'git co\"\"mmit -m m'", "bash -c 'gi\"\"t commit -m m'", "bash -c 'git commit -m m'"):
            self.exact(command, lambda actor: actor[3] + R41_NOT_GIT_LINE)
        self.exact("bash -c 'git co\"\"mmit -m m'; ls", lambda actor: R41_COMMIT % "operator ;")

    def test_N10_eval_and_env_split_string(self):
        self.exact("eval 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        self.exact('eval git p""ush', lambda actor: WLINE % "quoting")   # refused today: kept
        self.exact("env -S 'git p\"\"ush'",
                   lambda actor: "FAIL hook.bash.not-git: env option -S is refused; " + WAY + "\n" + WLINE % NOT_GIT)

    def test_unstated_a_and_b(self):   # accepted by controller 9, pinned as they are
        # (a) was: no N1 -c line. F-20261216-k8mm R3' reads the split `gi""t` as a git word: `git -c a=b push`, the -c line first
        self.exact("bash -c 'gi\"\"t -c a=b push'", lambda actor: Z6CZ_C + "\n" + WLINE % NOT_GIT)
        git(self.R, "config", "alias.zc", "!bash -c 'git co\"\"mmit -m m'")
        self.exact("git zc", lambda actor: WLINE % NOT_GIT)   # (b): the RULE-A line, not decision R2-2's alias line

    def test_D9_D10_anchors(self):   # controller decisions D9 (ANSI-C nested text), D10 (stdin shell, watch, parallel)
        self.exact("bash -c $'g\\\\it reset --hard'", lambda actor: WLINE % "expansion")
        self.exact("echo 'git p\"\"ush' | bash", lambda actor: WLINE % "operator |")
        self.exact("bash <<< 'git p\"\"ush'", lambda actor: WLINE % "redirection")
        self.exact("watch 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        self.exact("parallel ::: 'git p\"\"ush'", lambda actor: WLINE % NOT_GIT)
        for command in ("echo hi | bash", "ls | sh -c 'wc -l'"):   # today's verdict
            self.passes_all(command)


# Task 3b.2 fix round 6 (hooks stream controller 10): decision D11 (controller 9, 2026-11-29 02:19), "stdin shell after any
# prefix", through the production hook for the three actors. D11: "a simple command in which any word, at any position and
# after any prefix, has a D1 shell basename (`_SHELLS`) or is `$SHELL`/`${SHELL}`, with no `-c`-cluster option and no script
# operand after that word, reads commands from stdin: when the whole text holds a `git` token in any view (nested views
# included), it gets the RULE-A line." Expected lines written by hand from rows S1-S6.
R6_LINE = WLINE % "operator |"


class R6StdinShellHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_S4_accepted_over_refusal(self):   # "Accepted cost (fail closed)": pinned
        self.exact("git log | grep bash", lambda actor: R6_LINE)

    def test_S4_accepted_over_refusal_option_value(self):
        self.exact("git log | grep -e sh", lambda actor: R6_LINE)

    def test_S5_dash_s(self):
        self.exact("echo 'git p\"\"ush' | nice bash -s", lambda actor: R6_LINE)

    def test_S5_option_with_a_value(self):
        self.exact("git log | nice bash -o pipefail", lambda actor: R6_LINE)

    def test_S5_rcfile(self):
        self.exact("printf 'git p\\x75sh' | nice bash --rcfile f", lambda actor: R6_LINE)

    def test_S6_nested_view_pipe(self):
        self.exact("bash -c 'echo \"git p\\\"\\\"ush\" | nice sh'", lambda actor: WLINE % NOT_GIT)

    def test_S6_eval_operand(self):
        self.exact("eval 'echo git | timeout 5 bash'", lambda actor: WLINE % NOT_GIT)

    def test_S3_no_git_token(self):   # the negatives: exit 0, nothing printed, as at 8db0305
        self.passes_all("echo hi | nice bash")

    def test_S3_nice_script(self):
        self.passes_all("nice bash script.sh")

    def test_S3_timeout_script(self):
        self.passes_all("timeout 5 bash script.sh")

    def test_S3_dash_c_operand(self):
        self.passes_all("ls | nice sh -c 'wc -l'")

    def test_S3_script(self):
        self.passes_all("bash script.sh")

    def test_S3_no_prefix_no_git(self):
        self.passes_all("echo hi | bash")

    def test_V1_digits(self):
        for n in (4300, 4301):
            self.exact("echo 'git log' | nice -n %s bash" % ("9" * n), lambda actor: R6_LINE)
            self.passes_all("echo 'git log' | nice -n %s bash script.sh" % ("9" * n))

    def test_V1_code_point(self):   # U+A7C0: category Cn on 3.9, Lu on 3.13; the same verdict on both
        cp = "Ꟁ"
        self.exact("echo 'git log' | /usr/b%sin/bash" % cp, lambda actor: R6_LINE)
        self.exact("echo 'git log' | nice -n %s bash" % cp, lambda actor: R6_LINE)
        self.passes_all("echo 'git log' | b%ssh" % cp)


# Task 3b.2 fix round 7a (hooks stream controller 11): U-1 (F-20261129-yfwb) and U-2 (F-20261129-kdtx) through the production
# hook for the three actors. U-1: a stdin shell fed a text whose `git` token is split inside its quotes is refused with the
# RULE-A line (decisions D10/D11, "text a shell reads"). U-2: after a stdin shell, a file-descriptor redirection and a word that
# only expands at run time are no script operand. Expected lines are written by hand.
class R7StdinShellHookTest(ActorCase):
    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_U1_echo_split_in_single_quotes(self):
        self.exact("echo 'gi\"\"t push' | bash", lambda actor: R6_LINE)

    def test_U1_printf_backslash_split(self):
        self.exact("printf 'g\\it reset --hard' | sh", lambda actor: R6_LINE)

    def test_U1_here_string(self):
        self.exact("bash <<< 'gi\"\"t push'", lambda actor: WLINE % "redirection")

    def test_U1_after_a_prefix(self):
        self.exact("echo 'gi\"\"t push' | nice bash", lambda actor: R6_LINE)

    def test_U1_negatives(self):   # no `git` token after quote removal: exit 0, nothing printed
        self.passes_all("echo 'digit push' | bash")
        self.passes_all("echo 'gi\"\"thub' | bash")

    def test_U2_fd_redirection_to_a_stream(self):
        self.exact("echo 'git p\"\"ush' | bash 2>&1", lambda actor: R6_LINE)

    def test_U2_fd_redirection_to_a_file_after_a_prefix_and_option(self):
        self.exact("git log | nice bash -x 2>/dev/null", lambda actor: R6_LINE)

    def test_U2_expansion_word(self):
        self.exact("echo 'git p\"\"ush' | bash $x", lambda actor: R6_LINE)

    def test_U2_negatives(self):   # a real script operand before the redirection keeps its verdict
        self.passes_all("echo 'git p\"\"ush' | bash x 2>&1")
        self.passes_all("echo hi | bash 2>&1")


# F-20261129-wc8r through the production hook for the three actors: a program that runs a string as a shell command (`tmux`, `screen`,
# `at`, `batch`) is refused when the string holds a git write (`git push`, `git commit -m x`, `git checkout main`) or a gh merge or
# api write; pinned as the hook gives them at c6c97eb3ac41fb954e5306c8c6172facc10e8072 (no production change). The id of the line
# is checked (the subagent at R also gets the cwd-target line).
WC_HOOK_FORMS = (("tmux send-keys '%s' Enter", "not-git", "not-gh"), ("tmux new-session '%s'", "not-git", "not-gh"),
                 ("screen -X stuff '%s'", "not-git", "not-gh"), ("echo '%s' | at now", "compound", "compound"),
                 ("echo '%s' | batch", "compound", "compound"), ("at now <<< '%s'", "compound", "compound"))


class WcProgramsRunningAStringHookTest(ActorCase):
    def test_WC_git_payloads(self):   # `git commit` keeps its own line (T:691): `not-git` for tmux/screen, `compound` after a pipe or here-string
        for template, commit_id, _gh_id in WC_HOOK_FORMS:
            for payload, ident in (("git push", "compound"), ("git commit -m x", commit_id), ("git checkout main", "compound")):
                command = template % payload
                for actor in self.actors():
                    with self.subTest(command=command, actor=actor[0]):
                        self.refused(self.run_actor(command, actor), ident)

    def test_WG_gh_payloads(self):   # R-GH: `not-gh` for another program, `compound` after a pipe or here-string
        for template, _commit_id, gh_id in WC_HOOK_FORMS:
            for payload in ("gh pr merge 7", "gh api -X PUT x"):
                command = template % payload
                for actor in self.actors():
                    with self.subTest(command=command, actor=actor[0]):
                        self.refused(self.run_actor(command, actor), gh_id)


def _r6_prefix_test(prefix):
    def test(self):
        for x, shell in zip(gl.R6_XS * 2, ("bash",) * 3 + ("sh",) * 3):   # the three feeding texts, bash and sh
            # F-20261216-k8mm: `ionice -c 3` is no global -c of `git log` (`log` ends its run): no N1 line. F-20261216-s6ch (R8): a
            # quoted feed (`'git p""ush'`) has a quote after its subcommand, so the raw run stays open and the `-c` is read (fail closed)
            c_line = Z6CZ_C + "\n" if "-c" in prefix.split() and "'" in x else ""
            self.exact("%s | %s %s" % (x, prefix, shell), lambda actor: c_line + R6_LINE)
    return test


for _name, _prefix in gl.R6_PREFIXES:   # S1: one test per prefix of the class (three actors each)
    setattr(R6StdinShellHookTest, "test_S1_" + _name, _r6_prefix_test(_prefix))


# ---- Task 3b.3 part 1 (implementer, hooks stream controller 10): the push, base-checked-out and base-update lists through
# the production hook. Expected stderr is hand-written from the table rows. Part 2 (generators H1-H8) appends after this block.
H_BASE = "FAIL hook.bash.base.push: main is protected; open a pull request\n"
H_SRC = "FAIL hook.bash.push-source: push another branch from a checkout of it\n"
H_OUT = "FAIL hook.bash.base.checked-out: main is checked out; work on a branch and open a pull request\n"
H_UPD = "FAIL hook.bash.base.update: main is protected; do not move it locally, merge a pull request\n"


class Lists3b3HookTest(ActorCase):
    def stderr_of(self, command, cwd=None, agent=None):
        r = self.B(command, cwd=cwd, agent=agent, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def test_push_to_the_base_refused_before_the_gates(self):   # PR1-PR6, PG8, PG15: every actor, the gates never run
        for command, want in (("git push origin HEAD:main", H_BASE), ("git push origin main", H_BASE + H_SRC),
                              ("git push --all", H_BASE), ("git push origin :main", H_BASE),
                              ("git push origin 'refs/heads/*:refs/heads/*'", H_BASE)):
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (2, "", want))
                self.assertFalse(self.gates_ran())
        git(self.R, "checkout", "-q", "main")   # PR18, PL1, BC1: the base checked out
        self.assertEqual(self.stderr_of("git push origin HEAD"), (2, "", H_BASE))
        self.assertEqual(self.stderr_of("git push"), (2, "", H_BASE))
        self.assertEqual(self.stderr_of("git commit -m m"), (2, "", H_OUT))
        self.assertEqual(self.stderr_of("git pull --ff-only"), (0, "", ""))

    def test_feature_push_runs_the_gates_when_hooks_missing_not_when_healthy(self):   # PR16, PG1, PG2, PG4, PG16
        # `pre_push_result` runs the gates of `run_all` (not `commands.test`), so a tracked change is the observable: the
        # `githook.dirty` line appears only when the hook runs them itself (hooks missing), never when git's own pre-push will.
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # clean tree, hooks missing: gates pass
        self.dirty()
        dirty = "FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing\n"
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", dirty))
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push hook runs them
        os.unlink(os.path.join(self.R, ".git", "hooks", "pre-commit"))   # only pre-commit bad: no gate run for a push
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))
        os.unlink(os.path.join(self.R, ".git", "hooks", "pre-push"))   # pre-push missing again: the gates run
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", dirty))

    def test_push_other_source_and_dirty_tree(self):   # PG8, PG16
        self.assertEqual(self.stderr_of("git push origin other:x"), (2, "", H_SRC))
        self.dirty()
        r = self.B("git push origin feat")
        self.refused(r, "gates")
        self.assertIn("FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing", r.stderr)

    def test_base_update_from_a_feature_branch(self):   # BU1-BU7, GP4, GP5
        for command in ("git branch -f main x", "git checkout -B main", "git switch -C main", "git update-ref refs/heads/main x",
                        "git fetch origin main:main", "git rebase feat main", "git symbolic-ref refs/heads/main refs/heads/feat"):
            with self.subTest(command=command):
                code, out, err = self.stderr_of(command)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(H_UPD, err)
        for command in ("git branch -f feature x", "git fetch origin", "git fetch origin main:refs/remotes/origin/main"):
            self.assertEqual(self.stderr_of(command), (0, "", ""), command)

    def test_not_reached_is_the_one_compound_line(self):   # NP1, PU3, PU4, GP6: the line once, no list line
        for command, reason in (("git push origin main; ls", "operator ;"), ("echo git push origin main", NOT_GIT),
                                ("git push origin 'HEAD:ma''in'", "quoting"), ("git fetch origin main:main; ls", "operator ;"),
                                ("git status && git reset --hard", "operator &&"), ("sh -c 'git push origin x'", NOT_GIT)):
            with self.subTest(command=command):
                self.exact(command, lambda actor, reason=reason: WLINE % reason)
        for command in ("g push origin main", "git ${P}ush origin main", "git mypush origin main", "echo push"):   # LM7, LM8
            self.same_as_today(command, write=False)

    def test_index_line_names_the_push(self):   # UF-A, D9
        r = self.B("GIT_INDEX_FILE=x git push origin feat")
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL hook.bash.index: GIT_INDEX_FILE is refused for a git push; " + WAY, r.stderr)
        self.assertNotIn("for a commit", r.stderr)

    def test_subagent_target_refused_has_no_list_line(self):   # PU7: the target line stands alone
        r = self.B("git push origin HEAD:main", agent=self.agent(self.W))
        self.assertEqual(r.stderr, self.outside())


class CommitWordListHookTest(HookCase):
    """MF-3 (F-20261213-7mps): a plain git text that holds the word ``commit`` but whose subcommand is a list write other than
    ``commit`` (``_judged``'s commit return that is not the commit subcommand's) keeps the target root it found, so the push,
    base and ref lists judge it as they judge the same text without the word. Expected lines are typed by hand from the rows
    PR1-PR6 (push to the base) and BU1-BU7 (update of the base), probed through the production hook before the run."""

    def test_commit_word_does_not_hide_the_base_lines(self):   # M1 (push, base.push + push-source) and M2 (branch -f, base.update)
        for command, want in (("git push origin main:main", H_BASE + H_SRC), ("git push origin main:main commit", H_BASE + H_SRC),
                              ("git branch -f main x", H_UPD), ("git branch -f main commit", H_UPD)):
            with self.subTest(command=command):
                r = self.B(command, timeout=HOOK_BOUND)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", want))   # no gates_ran check: a commit-word text runs the commit gates


# ---- Task 3b.3 part 1a, second block (implementer, continuation): the th rows the first block left without a test.
BANGH = "the human can run the command with the ! prefix"
H_NOVERIFY = "FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; " + BANGH + "\n"
H_DIRTY = "FAIL hook.bash.gates: githook.dirty: a.txt: tracked file has a change; commit it before pushing\n"


class Rows3b3HookTest(ActorCase):
    def stderr_of(self, command, cwd=None, agent=None, env=None):
        r = self.B(command, cwd=cwd, agent=agent, env=env, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def commit_base(self, root, base):   # the config of `root` names another base, committed so the tree stays clean
        cfg = dict(minimal_config())
        cfg["base_branch"] = base
        git(self.R, "branch", base, "main")   # the gates read the merge base against it
        write(os.path.join(root, ".strict-delivery", "config.yml"), emit(cfg))
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "base")

    def test_global_options_and_assignments(self):   # PU6, PU8, PU9 (Ruling R3-4), UF-A with a dirty tree (N141)
        for command in ("git --no-pager push origin feat", "git -P push origin feat", "/usr/bin/git push origin feat",
                        "env -i git push origin feat"):
            self.assertEqual(self.stderr_of(command), (0, "", ""), command)   # PU5, PU6
        way = "; " + WAY + "\n"
        self.assertEqual(self.stderr_of("git -c a=b push origin feat"),
                         (2, "", "FAIL hook.bash.global-option.-c: git option -c before the subcommand is refused" + way))
        self.assertEqual(self.stderr_of("git --git-dir=x push origin feat"),
                         (2, "", "FAIL hook.bash.global-option.--git-dir: git option --git-dir before the subcommand is refused" + way))
        self.assertEqual(self.stderr_of("GIT_DIR=x git push origin y"),
                         (2, "", "FAIL hook.bash.target: GIT_DIR is refused" + way + H_SRC))
        self.assertEqual(self.stderr_of("env GIT_DIR=x git push"), (2, "", "FAIL hook.bash.target: GIT_DIR is refused" + way))
        self.dirty()   # N141: a line before the gates (the index line) means no gate run, so no dirty line
        self.assertEqual(self.stderr_of("GIT_INDEX_FILE=x git push origin feat"),
                         (2, "", "FAIL hook.bash.index: GIT_INDEX_FILE is refused for a git push" + way))
        self.assertEqual(self.stderr_of("git push origin feat")[2], H_DIRTY)   # the same push without the assignment runs them

    def test_inherited_env_push(self):   # PU9
        env = dict(self.env, GIT_DIR=os.path.join(self.R, ".git"))
        self.assertEqual(self.stderr_of("git push origin feat", env=env),
                         (2, "", "FAIL hook.bash.target: the hook inherited GIT_DIR; " + WAY + "\n"))
        self.assertEqual(self.stderr_of("ls", env=env), (0, "", ""))

    def test_bypass_words_with_push(self):   # PU10, WH1, WH4
        self.assertEqual(self.stderr_of("git push --no-verify origin feat"), (2, "", H_NOVERIFY))
        self.assertEqual(self.stderr_of("git push --no-verif origin feat"), (2, "", H_NOVERIFY))
        self.assertEqual(self.stderr_of("git push --no-verify origin main"), (2, "", H_NOVERIFY + H_BASE + H_SRC))   # WH1: text, push
        git(self.R, "checkout", "-q", "main")
        self.assertEqual(self.stderr_of("git commit --no-verify -m m"), (2, "", H_NOVERIFY + H_OUT))   # text, commit, base
        self.assertEqual(self.stderr_of("git push --no-verify origin main"), (2, "", H_NOVERIFY + H_BASE))
        git(self.R, "checkout", "-q", "feat")
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "x: [")   # WH4: the bypass line stands without a config
        want = ("FAIL hook.bash.config: .strict-delivery/config.yml: unterminated flow sequence (line 1); no push runs until "
                "the config loads; fix the config file, or " + BANGH + "\n")
        self.assertEqual(self.stderr_of("git push --no-verify origin feat"), (2, "", H_NOVERIFY + want))
        self.assertEqual(self.stderr_of("git push origin main"), (2, "", want))   # Q8 (a): the config line alone
        self.assertEqual(self.stderr_of("git status"), (0, "", ""))

    def test_dry_run(self):   # PU11, PG20 (Q7 (a)): the same checks and gates as the push
        self.assertEqual(self.stderr_of("git push -n origin feat"), (0, "", ""))
        self.assertEqual(self.stderr_of("git push -n origin main"), (2, "", H_BASE + H_SRC))
        self.assertEqual(self.stderr_of("git push -fn origin x"), (2, "", H_SRC))
        self.dirty()
        self.assertEqual(self.stderr_of("git push -n origin feat"), (2, "", H_DIRTY))
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push -n origin feat"), (0, "", ""))   # healthy hooks: git's own hook runs on -n too

    def test_target_checks_for_a_push(self):   # PU7, PG17
        W, W2 = self.W, self.worktree("W2", "-b", "wb2")
        agent = self.agent(W)
        self.same_as_today("git push origin HEAD")   # the session at R, the subagent at R (cwd-target line), the subagent at W
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD" % W, agent=agent), (0, "", ""))
        self.assertEqual(self.stderr_of("cd %s && git push origin HEAD" % W, agent=agent), (0, "", ""))
        for command in ("git -C %s push origin x" % W2, "git -C %s push origin x" % self.tmp):
            r = self.B(command, agent=agent)
            self.refused(r, "target", absent=("base.push", "push-source", "gates"))
        r = self.B("git -C %s push origin HEAD" % W, cwd=W, agent=self.agent(W, record=False))
        self.refused(r, "target", absent=("base.push",))
        self.assertIn("this agent has no bound worktree (", r.stderr)
        self.refused(self.B("git -C %s push origin HEAD" % W), "target")   # the session may not push from another worktree
        self.dirty(W)   # PG17: the gates read the target's tree (R is clean)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD" % W, agent=agent), (2, "", H_DIRTY))
        self.assertEqual(self.stderr_of("git push origin HEAD", cwd=W, agent=agent), (2, "", H_DIRTY))

    def test_push_uses_target_base(self):   # PU15
        self.commit_base(self.W, "trunk")
        agent = self.agent(self.W)
        # Task 3b.3 part 1b: the agent is recorded on `wb`, so `main` is no longer unlisted: the ref line (not base.push) stands
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.W, agent=agent), (2, "", ref_line("wb")))
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:trunk" % self.W, agent=agent),
                         (2, "", "FAIL hook.bash.base.push: trunk is protected; open a pull request\n" + ref_line("wb")))
        self.assertEqual(self.stderr_of("git push origin HEAD:main"), (2, "", H_BASE))   # cwd R: its own base

    def test_base_update_uses_target_base(self):   # N16: `-C` names the repository the base is read from
        self.commit_base(self.W, "trunk")
        trunk = "FAIL hook.bash.base.update: trunk is protected; do not move it locally, merge a pull request\n"
        self.assertEqual(self.stderr_of("git -C %s fetch origin trunk:trunk" % self.W), (2, "", trunk))
        self.assertEqual(self.stderr_of("git -C %s fetch origin main:main" % self.W), (0, "", ""))
        self.assertEqual(self.stderr_of("git fetch origin main:main"), (2, "", H_UPD))

    def test_hooks_missing_foreign_stale_unreadable(self):   # PG3, PG5: the gates run (the dirty line is their observable)
        self.dirty()
        hook = os.path.join(self.R, ".git", "hooks", "pre-push")
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push hook runs them
        with open(hook, "a", encoding="utf-8") as fh:
            fh.write("# edited\n")   # stale: own header, other bytes
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        self.assertEqual(githooks.install(self.R, FW), [])
        os.chmod(hook, 0o644)   # stale: other mode
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        os.unlink(hook)
        write(hook, "#!/bin/sh\nexit 0\n")   # foreign: no framework header
        os.chmod(hook, 0o755)
        self.assertEqual(self.stderr_of("git push origin feat"), (2, "", H_DIRTY))
        os.unlink(hook)
        self.assertEqual(githooks.install(self.R, FW), [])
        env = self.failing_git_env('*"rev-parse --git-path hooks"*) echo boom >&2; exit 3 ;;')   # PG5: status raises
        self.assertEqual(self.stderr_of("git push origin feat", env=env), (2, "", H_DIRTY))

    def test_source_check_with_healthy_hooks(self):   # PG19
        self.assertEqual(githooks.install(self.R, FW), [])
        self.assertEqual(self.stderr_of("git push origin other:x"), (2, "", H_SRC))
        self.assertEqual(self.stderr_of("git push origin nosuch:x"), (2, "", H_SRC))

    def test_detached_head_push(self):   # PG10, PR19
        git(self.R, "checkout", "-q", "--detach")
        self.assertEqual(self.stderr_of("git push origin HEAD:feat"), (0, "", ""))
        self.assertEqual(self.stderr_of("git push origin HEAD"),
                         (2, "", "FAIL hook.bash.base.push: HEAD is detached; name the destination; " + WAY + "\n"))

    def test_f3_detached_head_names_only_head_and_at(self):   # F-20261213-zv8j, rows D1-D3, D5 (decision Q6 (i) (a)), V1, V2
        git(self.R, "commit", "-q", "--allow-empty", "-m", "second")
        git(self.R, "branch", "None", "HEAD~1")   # a branch named None, one commit before the detached HEAD
        git(self.R, "checkout", "-q", "--detach")
        for command in ("git push origin refs/heads/None:feature", "git push origin None:feature", "git push origin None",
                        "git push origin x:feature", "git push origin %s:feature" % ("9" * 4300),
                        "git push origin %s:feature" % ("9" * 4301), "git push origin 'Ꟁ:feature'"):   # D1, D4, V1, V2
            with self.subTest(command=command[:50]):
                self.assertEqual(self.stderr_of(command), (2, "", H_SRC))
        for command in ("git push origin HEAD:feature", "git push origin @:feature"):   # D2
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (0, "", ""))
        git(self.R, "checkout", "-q", "None")   # D3: attached to the branch named None
        for command in ("git push origin None:feature", "git push origin refs/heads/None:feature", "git push origin HEAD:feature"):
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (0, "", ""))

    def test_f3_a_bound_agent_on_a_detached_head(self):   # D5: the source line, then the ref line the agent already got
        git(self.W, "commit", "-q", "--allow-empty", "-m", "second")
        git(self.W, "branch", "None", "HEAD~1")
        git(self.W, "checkout", "-q", "--detach")
        agent = self.agent(self.W)   # a detached worktree: the record falls back to `feat`
        ref = "FAIL hook.bash.ref: this agent works only on feat; " + WAY
        for command, want in (("git push origin refs/heads/None:feature", [H_SRC.rstrip("\n"), ref]),
                              ("git push origin None:feature", [H_SRC.rstrip("\n"), ref]),
                              ("git push origin HEAD:feature", [ref])):
            with self.subTest(command=command):
                self.assertEqual(self.B(command, cwd=self.W, agent=agent, timeout=HOOK_BOUND).stderr.splitlines(), want)

    def test_not_listed_words_pass_without_a_config_read(self):   # WH2, WH6: a failing config read refuses only its words
        env = self.failing_git_env('*"branch.feat.merge"*) echo boom >&2; exit 4 ;;')
        for command in ("ls", "git status", "git log", "git push origin feat", "gh pr view 7", "gh auth status"):
            self.assertEqual(self.stderr_of(command, env=env), (0, "", ""), command)
        self.assertEqual(self.stderr_of("git push", env=env),
                         (2, "", "FAIL hook.bash.base.push: git config --get failed (exit 4); " + WAY + "\n"))

    def test_one_compound_line_for_a_non_plain_push_and_commit(self):   # WH3
        # the text names a commit, so 3b.2's own line (one line, the commit's) stands; no push, base or gate line follows it
        self.exact("git push origin main && git commit -m m",
                   lambda actor: "FAIL hook.bash.compound: git commit runs as its own command (operator &&); " + WAY + "\n")

    def test_agent_vs_session(self):   # WH8: the push, base and base-update lists do not depend on who asks
        agent = self.agent(self.W)
        for command, want in (("git push origin HEAD:main", H_BASE), ("git branch -f main x", H_UPD)):
            with self.subTest(command=command):
                self.assertEqual(self.stderr_of(command), (2, "", want))
                # Task 3b.3 part 1b: the bound agent (recorded `wb`) also gets the ref line, after the list's own (WH1)
                self.assertEqual(self.stderr_of(command, cwd=self.W, agent=agent), (2, "", want + ref_line("wb")))
        for command in ("git branch -f feature x", "git push origin HEAD:other"):
            self.assertEqual(self.stderr_of(command)[0], 0, command)
            self.assertEqual(self.stderr_of(command, cwd=self.W, agent=agent), (2, "", ref_line("wb")), command)

    def snapshot(self, root):
        seen = {}
        for top, _dirs, names in os.walk(root):
            for name in names:
                path = os.path.join(top, name)
                if os.path.islink(path):
                    seen[path] = os.readlink(path)
                else:
                    with open(path, "rb") as fh:
                        seen[path] = fh.read()
        return seen

    def test_listed_commands_leave_the_repository_as_it_was(self):   # WH9 (no oracle pattern of the helpers fixture)
        before = self.snapshot(self.R)
        for command in ("git push origin feat", "git push origin main", "git push origin HEAD:main", "git push",
                        "git branch -f main x", "git fetch origin main:main", "git status", "ls", "git push -n origin feat"):
            self.stderr_of(command)
        self.assertEqual(self.snapshot(self.R), before)
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), "")

    def test_limit_git_alias_passes(self):   # LM8, LM9 (Q-HK4-1 (a)): a pre-session shell alias of git is not recognised
        for command in ("g push origin main", "g pull --ff-only"):
            self.same_as_today(command, write=False)
        self.assertEqual(self.stderr_of("g -C %s push origin main" % self.R, agent=self.agent(self.W)), (0, "", ""))

    def test_hardening_push_symlink_target(self):   # HR1
        W2 = self.worktree("W2", "-b", "wb2")
        good, bad, dangling = (os.path.join(self.tmp, n) for n in ("good", "bad", "dangling"))
        os.symlink(self.W, good)
        os.symlink(W2, bad)
        os.symlink(os.path.join(self.tmp, "gone"), dangling)
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % good, agent=agent), (2, "", H_BASE + ref_line("wb")))
        for link in (bad, dangling):
            r = self.B("git -C %s push origin HEAD:main" % link, agent=agent)
            self.refused(r, "target", absent=("base.push",))

    def test_hardening_push_target_kinds(self):   # HR2
        os.mkdir(os.path.join(self.W, "sub"))
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s/sub push origin HEAD:main" % self.W, agent=agent), (2, "", H_BASE + ref_line("wb")))
        for path in ("%s/.git" % self.W, "%s/missing" % self.W, "''"):
            r = self.B("git -C %s push origin HEAD:main" % path, agent=agent)
            self.refused(r, "target", absent=("base.push",))

    def test_hardening_push_fifo(self):   # HR3
        agent = self.agent(self.W)
        fifo = os.path.join(self.tmp, "fifo")
        os.mkfifo(fifo)
        for command in ("git -C %s push origin HEAD:main" % fifo, "git -C /dev/null push origin HEAD:main"):
            start = cpu_seconds()
            self.refused(self.B(command, agent=agent, timeout=30), "target", absent=("base.push",))
            self.assertLess(cpu_seconds() - start, 5, command)
        os.rename(os.path.join(self.R, ".strict-delivery", "config.yml"), os.path.join(self.tmp, "config.moved"))
        os.mkfifo(os.path.join(self.R, ".strict-delivery", "config.yml"))   # a config that is a FIFO: cfg_error, Q8 (a)
        start = cpu_seconds()
        r = self.B("git push origin feat", timeout=30)
        self.assertLess(cpu_seconds() - start, 5)
        self.assertEqual((r.returncode, r.stderr),
                         (2, "FAIL hook.bash.config: .strict-delivery/config.yml: cannot read file (not a regular file); "
                             "no push runs until the config loads; fix the config file, or " + BANGH + "\n"))

    def test_hardening_push_parent_symlink_and_swap(self):   # HR4: the verdict follows the state at check time
        link = os.path.join(self.tmp, "parentlink")
        os.symlink(self.work, link)
        agent = self.agent(self.W)
        self.assertEqual(self.stderr_of("git -C %s/W push origin HEAD:main" % link, agent=agent), (2, "", H_BASE + ref_line("wb")))
        swap = os.path.join(self.tmp, "swap")
        os.symlink(self.W, swap)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % swap, agent=agent), (2, "", H_BASE + ref_line("wb")))
        os.symlink(self.R, swap + ".new")
        os.replace(swap + ".new", swap)
        self.refused(self.B("git -C %s push origin HEAD:main" % swap, agent=agent), "target", absent=("base.push",))
        self.assertEqual(self.stderr_of("git push"), (0, "", ""))   # a refspec-less push reads the config at check time
        git(self.R, "config", "branch.feat.merge", "refs/heads/main")
        self.assertEqual(self.stderr_of("git push"), (2, "", H_BASE))
        git(self.R, "config", "branch.feat.merge", "refs/heads/feat")
        self.assertEqual(self.stderr_of("git push"), (0, "", ""))

    def test_hardening_push_nested_worktree_and_equal_paths(self):   # HR5
        nested = os.path.join(self.R, "nested")
        git(self.R, "worktree", "add", "-q", "-b", "nb", nested)
        agent = self.agent(nested)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % nested, cwd=nested, agent=agent),
                         (2, "", H_BASE + ref_line("nb")))
        self.assertEqual(self.stderr_of("git push origin HEAD", cwd=nested, agent=agent), (0, "", ""))   # its own branch nb
        self.assertEqual(self.stderr_of("git push origin nb", cwd=nested, agent=agent), (0, "", ""))
        top = self.agent(self.R)
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.R, agent=top), (2, "", H_BASE + ref_line("feat")))
        self.assertEqual(self.stderr_of("git -C %s push origin HEAD:main" % self.R), (2, "", H_BASE))   # the same as the plain form

    def test_hardening_push_outside_root(self):   # HR7
        X = os.path.join(self.work, "X")
        os.mkdir(X)
        make_repo(X)
        agent = self.agent(self.W)
        for target in (X, "/", self.tmp, os.path.join(self.tmp, "nowhere")):
            with self.subTest(target=target):
                self.refused(self.B("git -C %s push origin HEAD:main" % target, agent=agent), "target",
                             absent=("base.push",))
                self.refused(self.B("git -C %s pull" % target, agent=agent), "target")

    def test_digits_in_config(self):   # V1e: 4301 digits where the config holds an integer: cfg_error, on both interpreters
        write(os.path.join(self.R, ".strict-delivery", "config.yml"),
              "schema: config/2\nframework_version: 0.0.0\nprofile: strict\nbase_branch: %s\n" % ("1" * 4301))
        self.assertEqual(self.stderr_of("git push origin feat"),
                         (2, "", "FAIL hook.bash.config: .strict-delivery/config.yml: integer too large (line 4); no push runs "
                                 "until the config loads; fix the config file, or " + BANGH + "\n"))

    def test_raising_stand_in_in_the_gated_push(self):   # V3: a BaseException (BaseExceptionGroup on 3.11+) in the push gates
        import builtins
        import io
        from unittest import mock
        from gates import hook

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is not None:
            raisers.append(group("g", [KeyboardInterrupt()]))
        data = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "git push origin feat", "description": "d"}))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                out, err = io.StringIO(), io.StringIO()
                stdin = mock.Mock()
                stdin.buffer = io.BytesIO(data.encode("utf-8"))
                with mock.patch.object(githooks, "pre_push_result", side_effect=exc), \
                        mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": self.plugin}), \
                        mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
                    code = hook.main(["PreToolUse"])
                self.assertEqual((code, out.getvalue()), (2, ""))
                self.assertRegex(err.getvalue(), r"^FAIL hook\.PreToolUse: ")

    def test_git_behaviour_pins(self):   # V5, PR24, PG20: the git behaviour the lists rely on, measured with git 2.50.1
        bare = os.path.join(self.tmp, "O.git")
        git(self.tmp, "init", "-q", "--bare", "-b", "main", bare)
        git(self.R, "remote", "add", "origin", bare)
        git(self.R, "push", "-q", "origin", "HEAD:refs/heads/main")
        out = git(self.R, "push", "-n", "--porcelain", "origin", "HEAD:heads/main", check=False)   # PR24: DWIM completes `heads/`
        self.assertIn("refs/heads/main", out)
        log = os.path.join(self.tmp, "pre-push.log")
        write(os.path.join(self.R, ".git", "hooks", "pre-push"), "#!/bin/sh\ncat > %s\nexit 0\n" % log)
        os.chmod(os.path.join(self.R, ".git", "hooks", "pre-push"), 0o755)
        git(self.R, "push", "-n", "origin", "HEAD:refs/heads/zz")   # PG20: git runs the pre-push hook on a dry run too
        with open(log, encoding="utf-8") as fh:
            fields = fh.read().split()
        self.assertEqual((fields[0], fields[2]), ("HEAD", "refs/heads/zz"))


# ---- Task 3b.3 part 1b: the bound agent's ref list through the hook (rows RF1-RF34 as anchors, WH1, WH8, NP1, HR, PC1)
def ref_line(branch):
    return "FAIL hook.bash.ref: this agent works only on %s; %s\n" % (branch, WAY)


REF_NONE = "FAIL hook.bash.ref: this agent works only on its recorded branch, and none is recorded; %s\n" % WAY


class RefHookTest(HookCase):
    """``W`` is a worktree on ``p/s/g``; the agent ``a1`` is bound to it with a record of the branch ``rec``."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "p/s/g")

    def ragent(self, worktree, rec, role="implementer"):
        fields = self.agent(worktree, record=False)
        if rec is not None:
            with session.locked(self.env, "sess-1") as st:
                session.add_dispatch(st, session.prompt_sha("brief %d" % self.nproj), role, 1, "session", worktree, rec)
        fields["agent_type"] = role
        return fields

    def lines(self, r):
        """The whole stderr of a hook call as a list of lines (B7: the tests compare it with the row's lines, not by containment)."""
        return r.stderr.splitlines()

    def run_in(self, command, cwd, agent):
        return self.B(command, cwd=cwd, agent=agent, timeout=HOOK_BOUND)

    def test_rf1_session_not_limited(self):   # RF1, WH8
        for command in ("git tag v1", "git switch x", "git branch -f other HEAD", "git update-ref refs/heads/x HEAD",
                        "git worktree add ../x", "git fetch origin a:b"):
            with self.subTest(command):
                self.assertNotIn("hook.bash.ref", self.B(command, timeout=HOOK_BOUND).stderr)

    def test_rf2_own_branch_passes_the_list(self):   # RF2
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git commit -m m", "git merge x", "git reset --hard", "git push origin HEAD:p/s/g", "git push origin p/s/g",
                        "git switch p/s/g", "git checkout -- a.txt", "git branch", "git fetch origin", "git status"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])

    def test_rf3_switched_away_refused_and_commit_after_switch_refused(self):   # RF3 (plan Step 1, F-B3p-20)
        git(self.R, "branch", "other")
        git(self.W, "switch", "-q", "other")
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git commit -m m", "git merge x", "git reset --hard", "git push origin HEAD", "git tag v1"):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                self.assertIn(ref_line("p/s/g"), r.stderr)
        self.assertNotIn("hook.bash.ref", self.run_in("git status", self.W, agent).stderr)

    def test_rf4_rf7_empty_and_missing_record(self):   # RF4, RF7
        r = self.run_in("git commit -m m", self.W, self.ragent(self.W, ""))
        self.assertEqual(self.lines(r), [REF_NONE.rstrip("\n")])
        r = self.run_in("git commit -m m", self.W, self.ragent(self.W, None))   # no record: the target step refuses first
        self.refused(r, "target", absent=("ref",))
        r = self.run_in("git fetch origin a:b", self.W, self.ragent(self.W, None))
        self.assertEqual(self.lines(r), [REF_NONE.rstrip("\n")])

    def test_rf5_detached_bound_worktree(self):   # RF5
        git(self.W, "checkout", "-q", "--detach")
        agent = self.ragent(self.W, "p/s/g")
        detached = "FAIL hook.bash.base.push: HEAD is detached; name the destination; " + WAY   # a push of HEAD names no branch
        for command, want in (("git commit -m m", []), ("git push origin HEAD", [detached]), ("git push origin HEAD:p/s/g", [])):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), want + [ref_line("p/s/g").rstrip("\n")])

    def test_rf9_to_rf22_refused_forms(self):   # RF9-RF10, RF13, RF17, RF21-RF23 through the hook
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git switch p/s2/g", "git checkout -b x", "git branch new", "git branch -D other", "git tag v1",
                        "git update-ref refs/heads/x HEAD", "git fetch origin a:b", "git push origin HEAD:p/s2/g",
                        "git push origin HEAD:refs/tags/v1", "git worktree add ../x", "git rebase main other"):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                upd = ["FAIL hook.bash.base.update: main is protected; do not move it locally, merge a pull request"] if command == "git rebase main other" else []
                self.assertEqual(self.lines(r), upd + [ref_line("p/s/g").rstrip("\n")])

    def test_f2_pull_refspec_and_configured_destination(self):   # hk22-fr F2 (krc9), P1-P6 through the hook (spec :174 "a fetch into a local branch")
        agent = self.ragent(self.W, "p/s/g")
        for command in ("git pull origin main:other", "git pull --rebase origin +main:other", "git pull origin main:refs/heads/other",
                        "git pull --force origin +main:p/s2/g"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [ref_line("p/s/g").rstrip("\n")])
        for command in ("git pull", "git pull origin", "git pull origin main", "git pull origin main:", "git fetch origin"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:refs/heads/other")
        for command in ("git fetch", "git fetch origin", "git pull", "git pull origin", "git remote update"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [ref_line("p/s/g").rstrip("\n")])
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        for command in ("git fetch", "git fetch origin", "git pull", "git pull origin", "git remote update"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:refs/heads/other")
        for command in ("git pull origin main:other", "git pull", "git fetch origin", "git remote update"):   # P6: the session is not limited
            with self.subTest(command=command, actor="session"):
                self.assertNotIn("hook.bash.ref", self.B(command, timeout=HOOK_BOUND).stderr)

    def test_rv1_prune_refmap_and_case_variants(self):   # hk22-rv1 RV1-1 (izr9), RV1-2 (vw5t), RV1-3 (dg9g) through the hook (spec :174 "a fetch into a local branch")
        agent = self.ragent(self.W, "p/s/g")
        want = [ref_line("p/s/g").rstrip("\n")]
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:refs/heads/other")
        for command, lines in (("git remote prune origin", want), ("git remote -v prune origin", want), ("git remote prune origin up", want),
                               ("git remote prune -n origin", []), ("git remote prune --dry-run origin", [])):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), lines)
        self.assertNotIn("hook.bash.ref", self.B("git remote prune origin", timeout=HOOK_BOUND).stderr)   # the session is not limited
        for variant in ("refs/Heads/zed", "refs/HEADS/zed", "Refs/heads/zed"):
            git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:" + variant)
            for command in ("git fetch", "git pull", "git remote update", "git remote prune origin"):
                with self.subTest(variant=variant, command=command):
                    self.assertEqual(self.lines(self.run_in(command, self.W, agent)), want)
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/Remotes/origin/*")
        for command in ("git fetch", "git pull", "git remote update", "git remote prune origin"):
            with self.subTest(command=command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        upd = [H_UPD.rstrip("\n")]   # a pattern destination is also the base list's (hook.bash.base.update), as for a refspec word
        for command, lines in (("git fetch --refmap='refs/heads/*:refs/heads/z/*' origin feat2", upd + want),
                               ("git pull --refmap=main:other origin feat2", want),
                               ("git fetch --refmap 'refs/heads/*:refs/heads/*' origin", upd + want),
                               ("git fetch --refmap=+main:other origin", want)):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), lines)
        for command in ("git fetch --refmap= origin feat2", "git pull --refmap=refs/heads/main origin feat2", "git remote prune origin"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])

    def test_aqp2_rr4v_non_ascii_destination_and_refmap_plain_reading(self):   # hk23-fe (aqp2, rr4v) through the hook (spec :174, :692)
        agent = self.ragent(self.W, "p/s/g")
        want = [ref_line("p/s/g").rstrip("\n")]
        upd = [H_UPD.rstrip("\n")]   # a non-ASCII destination is also a possible base: the base list's line comes first
        for dst in ("refs/headſ/x", "refs/remotes/o/é", "refs/heads/x\U0001fae0"):   # A1, V2 (U+1FAE0): no Unicode table, the same on 3.9 and 3.13
            git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/main:" + dst)
            for command in ("git fetch", "git pull", "git remote update", "git remote prune origin"):
                with self.subTest(dst=ascii(dst), command=command):
                    self.assertEqual(self.lines(self.run_in(command, self.W, agent)), upd + want)
        git(self.W, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")   # A4
        for command in ("git fetch", "git pull", "git remote update", "git remote prune origin",
                        "git fetch --refmap origin", "git pull --refm main main"):   # B2: no destination word passes
            with self.subTest(command=command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), [])
        for command in ("git fetch --refmap origin main:y", "git pull --refm main main:y", "git fetch --refmap '' main:y"):   # B1
            with self.subTest(command=command):
                self.assertEqual(self.lines(self.run_in(command, self.W, agent)), want)

    def test_rf19_refspec_less_push(self):   # RF19
        agent = self.ragent(self.W, "p/s/g")
        git(self.W, "config", "branch.p/s/g.merge", "refs/heads/p/s2/g")
        self.assertEqual(self.lines(self.run_in("git push", self.W, agent)), [ref_line("p/s/g").rstrip("\n")])
        git(self.W, "config", "branch.p/s/g.merge", "refs/heads/p/s/g")
        self.assertEqual(self.lines(self.run_in("git push", self.W, agent)), [])

    def test_rf24_rf26_group_branch(self):   # RF24-RF26, RF29
        sw = self.worktree("SW", "-b", "p/s/main")
        agent = self.ragent(sw, "p/s/main", "stream_controller")
        for command in ("git worktree add -b p/s/g2 ../g2", "git worktree add -b p/s/g2 ../g2 main"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, sw, agent)), [])
        for command in ("git worktree add -b p/s2/g ../g", "git worktree add -B p/s/g2 ../g2", "git worktree add -b p/s/main ../g"):
            with self.subTest(command):
                self.assertEqual(self.lines(self.run_in(command, sw, agent)), [ref_line("p/s/main").rstrip("\n")])
        self.assertEqual(self.lines(self.run_in("git worktree add -b p/s/g3 ../g3", sw, self.ragent(sw, "p/s/main"))), [ref_line("p/s/main").rstrip("\n")])

    def test_rf32_target_forms(self):   # RF32: `-C`, `cd` and the plain form give the same verdicts; `top` is the target
        agent = self.ragent(self.W, "p/s/g")
        for command, cwd in (("git -C %s switch x" % self.W, self.R), ("cd %s && git switch x" % self.W, self.R),
                             ("git switch x", self.W), ("git -C %s tag v1" % self.W, self.W)):
            with self.subTest(command=command, cwd=cwd):
                r = self.run_in(command, cwd, agent)
                self.refused(r, "ref")
                self.assertIn(ref_line("p/s/g"), r.stderr)
        for command, cwd in (("git -C %s switch p/s/g" % self.W, self.R), ("cd %s && git switch p/s/g" % self.W, self.R),
                             ("git -C %s commit -m m" % self.W, self.R)):
            with self.subTest(command=command, cwd=cwd):
                self.assertNotIn("hook.bash.ref", self.run_in(command, cwd, agent).stderr)
        r = self.run_in("git tag v1", self.R, agent)   # a plain write from the main checkout: the target step's, no list line
        self.refused(r, "target", absent=("ref",))

    def test_rf33_aliases(self):   # RF33: the alias words are the command's words
        git(self.R, "config", "alias.sw", "switch")
        git(self.R, "config", "alias.pu", "push origin HEAD:other")
        git(self.R, "config", "alias.mine", "push origin HEAD:p/s/g")
        agent = self.ragent(self.W, "p/s/g")
        more = "FAIL hook.bash.base.push: an alias expands to more than push; name the push explicitly; " + WAY   # Q9 (a)
        for command, want in (("git sw other", []), ("git pu", [more])):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "ref")
                self.assertEqual(self.lines(r), want + [ref_line("p/s/g").rstrip("\n")])
        self.assertEqual(self.lines(self.run_in("git sw p/s/g", self.W, agent)), [])
        self.assertEqual(self.lines(self.run_in("git mine", self.W, agent)), [more])   # the alias line stands; the ref list adds none

    def test_wh1_list_order(self):   # WH1: base-push line first, the ref line after it
        agent = self.ragent(self.W, "p/s/g")
        r = self.run_in("git push origin HEAD:main", self.W, agent)
        self.assertEqual((r.returncode, r.stderr.splitlines()),
                         (2, ["FAIL hook.bash.base.push: main is protected; open a pull request", ref_line("p/s/g").rstrip("\n")]))

    def test_np1_not_plain_ref_words(self):   # NP1 / D6: refused by 3b.2's rule before the lists, no ref line
        agent = self.ragent(self.W, "p/s/g")
        commit = "FAIL hook.bash.compound: git commit runs as its own command (operator &&); " + WAY + "\n"   # the text holds `commit`
        for command, want in (("git switch x && git commit -m m", commit), ("git tag v1; ls", WLINE % "operator ;"),
                              ("echo git update-ref refs/heads/x HEAD", WLINE % NOT_GIT), ("git fetch origin a:b | cat", WLINE % "operator |")):
            with self.subTest(command):
                r = self.run_in(command, self.W, agent)
                self.refused(r, "compound", absent=("ref",))
                self.assertEqual((r.returncode, r.stderr), (2, want))   # Q-HK5-1 (a): the compound line, once, nothing else

    def test_hardening_symlink_outside_and_names(self):   # HR1, HR7, HR6, PC1: the verdict follows the real path; unusual names
        agent = self.ragent(self.W, "p/s/g")
        link = os.path.join(self.tmp, "wlink")
        os.symlink(self.W, link)
        self.assertIn(ref_line("p/s/g"), self.B("git -C %s tag v1" % link, agent=agent, timeout=HOOK_BOUND).stderr)
        r = self.run_in("git -C %s tag v1" % self.R, self.W, agent)
        self.refused(r, "target", absent=("ref",))
        odd = self.worktree("W2", "-b", "p/s/\U0001fae0x")
        agent2 = self.ragent(odd, "p/s/\U0001fae0x")
        self.assertNotIn("hook.bash.ref", self.run_in("git push origin 'HEAD:p/s/\U0001fae0x'", odd, agent2).stderr)
        r = self.run_in("git tag v1", odd, agent2)
        self.refused(r, "ref")


# ---- Task 3b.3 fix round 1: rows without a hook test (review A F2), the base movers (A1), the remote slot (A4), PG3.
class Fix1HookTest(ActorCase):
    def setUp(self):
        super().setUp()
        self.M = os.path.join(self.work, "M")   # a worktree with the base checked out; R is on feat, W on wb
        git(self.R, "worktree", "add", "-q", self.M, "main")
        self.mrec = self.agent(self.M)

    def out(self, command, cwd=None, agent=None, env=None):
        r = self.B(command, cwd=cwd, agent=agent, env=env, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def test_pl14_push_target_branch_decides(self):   # PL14: `git -C W push` with W on main, cwd on feat; and the reverse
        self.assertEqual(self.out("git -C %s push origin HEAD" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_BASE))
        self.assertEqual(self.out("git -C %s push origin HEAD" % self.W, cwd=self.M, agent=self.agent(self.W)), (0, "", ""))

    def test_bc12_fast_forward_target_forms(self):   # BC12: the target forms keep the exception; -c is a global-option refusal
        for command, cwd in (("git -C %s pull --ff-only" % self.M, self.R), ("cd %s && git pull --ff-only" % self.M, self.R),
                             ("git --no-pager pull --ff-only", self.M)):
            with self.subTest(command):
                self.assertEqual(self.out(command, cwd=cwd, agent=self.mrec), (0, "", ""))
        r = self.B("git -c a=b pull --ff-only", cwd=self.M, agent=self.mrec, timeout=HOOK_BOUND)
        self.refused(r, "global-option.-c")
        self.assertEqual(self.out("git -C %s pull" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_OUT))

    def test_bc18_bc20_commit_target_branch_decides(self):   # BC18: cwd on the base, W on feat, and the reverse; BC20: a subdirectory
        self.assertEqual(self.out("git -C %s commit -m m" % self.W, cwd=self.M, agent=self.agent(self.W)), (0, "", ""))
        self.assertEqual(self.out("git -C %s commit -m m" % self.M, cwd=self.R, agent=self.mrec), (2, "", H_OUT))
        os.mkdir(os.path.join(self.M, "sub"))
        os.mkdir(os.path.join(self.W, "sub"))
        self.assertEqual(self.out("git -C %s commit -m m" % os.path.join(self.M, "sub"), cwd=self.R, agent=self.mrec), (2, "", H_OUT))
        self.assertEqual(self.out("git -C %s commit -m m" % os.path.join(self.W, "sub"), cwd=self.R, agent=self.agent(self.W)), (0, "", ""))

    def test_pg3_push_hooks_foreign_and_stale(self):   # PG3: a foreign pre-push, an edited shim, a changed mode, a moved framework path
        self.assertEqual(githooks.install(self.R, FW), [])
        hook = os.path.join(self.R, ".git", "hooks", "pre-push")
        with open(hook, "rb") as fh:
            good = fh.read()
        self.assertIn(FW.encode("utf-8"), good)
        mode = os.stat(hook).st_mode & 0o7777
        self.dirty()   # the tracked change shows only when the hook runs the gates itself
        dirty = (2, "", H_DIRTY)
        self.assertEqual(self.out("git push origin feat"), (0, "", ""))   # healthy: git's own pre-push runs them
        for label, content, new_mode in (("foreign", b"#!/bin/sh\nexit 0\n", mode), ("edited", good + b"# edit\n", mode),
                                         ("mode", good, 0o644), ("moved", good.replace(FW.encode("utf-8"), FW.encode("utf-8") + b"-moved"), mode)):
            with self.subTest(label):
                with open(hook, "wb") as fh:
                    fh.write(content)
                os.chmod(hook, new_mode)
                self.assertEqual(self.out("git push origin feat"), dirty)
                with open(hook, "wb") as fh:
                    fh.write(good)
                os.chmod(hook, mode)
                self.assertEqual(self.out("git push origin feat"), (0, "", ""))

    def test_a1_base_movers_through_the_hook(self):   # U1: one anchor per subcommand, the session at R (feat) and at M (main)
        for command, cwd in (("git update-ref HEAD HEAD", self.M), ("git update-ref -d HEAD", self.M),
                             ("git update-ref --stdin", self.R), ("git update-ref --stdin", self.M),
                             ("git filter-branch -f -- --all", self.R), ("git filter-branch -f -- main", self.R),
                             ("git filter-branch -f -- HEAD", self.M), ("git rebase --update-refs other", self.R),
                             ("git fast-import", self.R), ("git switch --force- main", self.R), ("git branch -m x", self.M)):
            with self.subTest(command=command, cwd=cwd):
                self.assertEqual(self.out(command, cwd=cwd), (2, "", H_UPD))
        for command, cwd in (("git update-ref --no-deref HEAD HEAD", self.M), ("git update-ref HEAD HEAD", self.R),
                             ("git filter-branch -f -- feat", self.R), ("git filter-branch -f -- HEAD", self.R),
                             ("git rebase other", self.R), ("git branch -m x", self.R)):
            with self.subTest(command=command, cwd=cwd):
                self.assertEqual(self.out(command, cwd=cwd), (0, "", ""))
        git(self.R, "config", "rebase.updateRefs", "true")   # the config makes a plain rebase (and a pull) a possible mover
        self.assertEqual(self.out("git rebase other"), (2, "", H_UPD))
        git(self.R, "config", "rebase.updateRefs", "false")
        self.assertEqual(self.out("git rebase other"), (0, "", ""))

    def test_a4_remote_with_a_port(self):   # F4: the remote word's own reason, not the line naming the base
        want = ("FAIL hook.bash.base.push: a remote word with more than one ':' (a URL with a port); push to a configured remote name; "
                + WAY + "\n")
        for remote in ("ssh://git@h:2222/o/r.git", "https://h:8443/o/r.git", "git://[::1]:9418/o/r.git"):
            self.assertEqual(self.out("git push '%s' feat" % remote), (2, "", want), remote)
        self.assertEqual(self.out("git push 'ssh://git@h:2222/o/r.git' HEAD:main"), (2, "", H_BASE))


class Fix2HookTest(ActorCase):
    """Fix round 2 anchors through the production entry (F-20261210-yk69, -c9e9, -s3k4, -qdry): R is on feat, M has main."""

    def setUp(self):
        super().setUp()
        self.M = os.path.join(self.work, "M")
        git(self.R, "worktree", "add", "-q", self.M, "main")
        self.mrec = self.agent(self.M)

    def out(self, command, cwd=None, agent=None):
        r = self.B(command, cwd=cwd, agent=agent, timeout=HOOK_BOUND)
        return r.returncode, r.stdout, r.stderr

    def test_yk69_ff_only_pulls_pass_under_rebase_update_refs(self):   # plan :3779, :3818; BC12 spellings
        git(self.R, "config", "branch.main.remote", "origin")
        for value in ("true", "garbage"):
            git(self.R, "config", "rebase.updateRefs", value)
            for command, cwd in (("git pull --ff-only", self.M), ("git pull --ff-only origin main", self.M),
                                 ("git -C %s pull --ff-only" % self.M, self.R), ("cd %s && git pull --ff-only" % self.M, self.R),
                                 ("git -C %s pull --ff-only origin main" % self.M, self.R)):
                with self.subTest(value=value, command=command):
                    self.assertEqual(self.out(command, cwd=cwd, agent=self.mrec), (0, "", ""))
            for command in ("git pull", "git pull origin main", "git pull --rebase", "git pull --ff-only --rebase"):
                with self.subTest(value=value, command=command):
                    self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))

    def test_c9e9_configured_fetch_refspec_movers(self):
        git(self.R, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/heads/*")
        for command in ("git fetch origin main", "git fetch", "git fetch origin", "git fetch --all", "git pull", "git pull origin",
                        "git pull origin main", "git pull --rebase", "git remote update", "git remote update origin"):
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))
        git(self.R, "config", "branch.main.remote", "origin")
        for command in ("git pull --ff-only", "git pull --ff-only origin main"):   # the plan forms are refused too: fail closed
            with self.subTest(command=command):   # hk22-fr F2 (Ruling 1): the bound agent also gets the ref line (the config writes a local branch)
                self.assertEqual(self.out(command, cwd=self.M, agent=self.mrec), (2, "", H_UPD + ref_line("main")))
        git(self.R, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")   # the default: unchanged
        for command in ("git fetch", "git fetch origin", "git fetch --all", "git remote update", "git pull origin main"):
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (0, "", ""))
        with open(os.path.join(self.R, ".git", "config"), "ab") as fh:   # V1/H: a value that is not UTF-8 is a read error: refused
            fh.write(b"[remote \"origin\"]\n\tfetch = +refs/heads/*:refs/remotes/o/\xff\n")
        self.assertEqual(self.out("git fetch origin", cwd=self.R), (2, "", H_UPD))

    def test_rv1_refmap_base_update(self):   # hk22-rv1 RV1-2 (vw5t): a `--refmap` value whose destination is the base or a pattern is read as a refspec word is
        for command in ("git fetch --refmap=+main:main origin feat2", "git fetch --refmap '+main:main' origin feat2",
                        "git pull --refmap='refs/heads/*:refs/heads/*' origin", "git fetch --refmap 'refs/heads/*:refs/heads/*' origin feat2"):
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))
        for command in ("git fetch --refmap= origin feat2", "git fetch --refmap=main:other origin feat2", "git fetch --refmap=refs/heads/main origin"):
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (0, "", ""))

    def test_aqp2_non_ascii_base_update(self):   # hk23-fe A2 (aqp2): a non-ASCII destination may be the base under the file system's case fold (spec :692: no Unicode table)
        for value in ("+refs/heads/feat:refs/headſ/main", "+refs/heads/feat:refs/remotes/o/é"):
            git(self.R, "config", "--replace-all", "remote.origin.fetch", value)
            for command in ("git fetch", "git pull"):
                with self.subTest(value=ascii(value), command=command):
                    self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))
        git(self.R, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        for command in ("git fetch origin 'feat:refs/headſ/main'", "git pull origin 'feat:refs/headſ/main'",
                        "git fetch --refmap='feat:refs/headſ/main' origin feat", "git pull --refmap 'feat:refs/headſ/main' origin feat"):
            with self.subTest(command=ascii(command)):
                self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))
        for command in ("git fetch origin feat:refs/remotes/o/x", "git fetch --refmap 'feat:refs/remotes/o/x' origin feat"):   # A4: ASCII, unchanged
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (0, "", ""))

    def test_narrow_a_anchors_prune_add_and_fetch_all(self):   # rows RP, RA, FA, one anchor each (F-20261210-jtu6, -fbra, -84kc)
        git(self.R, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/heads/*")
        for cwd in (self.R, self.M):   # RP: refused from the feature branch and from the base; the dry run passes
            self.assertEqual(self.out("git remote prune origin", cwd=cwd), (2, "", H_UPD), cwd)
            self.assertEqual(self.out("git remote prune -n origin", cwd=cwd), (0, "", ""), cwd)
        git(self.R, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        self.assertEqual(self.out("git remote prune origin", cwd=self.R), (0, "", ""))   # the default refspec passes
        for cwd in (self.R, self.M):   # RA: a fetching mirror add is refused from every branch; push mirror and no fetch pass
            self.assertEqual(self.out("git remote add -f --mirror=fetch n3 /x/u.git", cwd=cwd), (2, "", H_UPD), cwd)
            self.assertEqual(self.out("git remote add -f --mirror=push n3 /x/u.git", cwd=cwd), (0, "", ""), cwd)
            self.assertEqual(self.out("git remote add --mirror=fetch n3 /x/u.git", cwd=cwd), (0, "", ""), cwd)
        git(self.R, "remote", "add", "up2", "/nonexistent-up2")   # FA: fetch.all makes a bare fetch read every remote
        git(self.R, "config", "--replace-all", "remote.up2.fetch", "+refs/heads/*:refs/heads/*")
        self.assertEqual(self.out("git fetch", cwd=self.R), (0, "", ""))   # unset: origin only
        git(self.R, "config", "fetch.all", "true")
        for command in ("git fetch", "git pull", "git pull --ff-only", "git pull --rebase"):
            with self.subTest(command=command):
                self.assertEqual(self.out(command, cwd=self.R), (2, "", H_UPD))
        self.assertEqual(self.out("git fetch origin", cwd=self.R), (0, "", ""))   # a named remote ignores fetch.all
        git(self.R, "config", "fetch.all", "false")
        self.assertEqual(self.out("git fetch", cwd=self.R), (0, "", ""))

    def test_s3k4_ascii_case_aliases_of_the_base(self):
        for command in ("git update-ref refs/heads/Main HEAD", "git update-ref refs/heads/MAIN HEAD", "git branch -f Main other",
                        "git checkout -B Main", "git fetch origin other:Main"):
            for cwd in (self.R, self.M):
                with self.subTest(command=command, cwd=cwd):
                    self.assertEqual(self.out(command, cwd=cwd), (2, "", H_UPD))

    def test_qdry_update_ref_delete_head(self):
        for command in ("git update-ref -d --no-deref HEAD", "git update-ref --no-deref -d HEAD", "git update-ref -d HEAD"):
            for cwd in (self.R, self.M):
                with self.subTest(command=command, cwd=cwd):
                    self.assertEqual(self.out(command, cwd=cwd), (2, "", H_UPD))


# ---- Task 3b.2-F part 2a (hooks stream controller 15): hook anchors and the N1 class, through the production entry. Expected
# lines are written by hand from the controller decisions of the dispatch.
P2A_FEED = "echo 'git p\"\"ush'"
P2A_NO_VERIFY_ID = "bypass.no-verify"


class P2aAnchorsTest(ActorCase):
    """One hook anchor per row of the part: P1, K1, E1, W1, D1, each for the three actors."""

    def passes_all(self, command):
        for actor in self.actors():
            with self.subTest(command=command, actor=actor[0]):
                self.passes(self.run_actor(command, actor), command)

    def test_P1_split_commit_feed_keeps_the_rule_a_line(self):
        # Moved pin (F-20261216-s6ch, k8mm R8; plan :3335 "fail closed where the words cannot tell"): the quoted `gi""t` token
        # opens a git option run and `commit'` holds a quote, so the run stays open to the end of the view and bash's own `-c`
        # in the later `bash -c` counts as git's global option. The hook now prints the -c refusal (its line comes first) and
        # keeps the rule-A compound line it printed before; nothing is removed from the expected output.
        self.exact("echo 'gi\"\"t commit' | bash ; bash -c $'echo a\\tb'", lambda actor: Z6CZ_C + "\n" + R6_LINE)

    def test_K1_dev_stdin(self):
        self.exact("%s | bash /dev/stdin" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_proc_self_fd_after_a_prefix(self):
        self.exact("%s | nice sh -x /proc/self/fd/0" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_collapsed_slashes_with_an_argument(self):
        self.exact("%s | bash //dev//fd/0 x" % P2A_FEED, lambda actor: R6_LINE)

    def test_K1_negatives(self):   # a script operand, a relative path, a name that only starts like /dev
        self.passes_all("%s | bash x.sh" % P2A_FEED)
        self.passes_all("%s | bash ./dev/x" % P2A_FEED)
        self.passes_all("%s | bash /devx" % P2A_FEED)

    def test_E1_expansions_only(self):
        self.exact("%s | bash $x$y" % P2A_FEED, lambda actor: R6_LINE)
        self.exact("%s | nice bash ${x}${y}" % P2A_FEED, lambda actor: R6_LINE)
        self.exact("%s | bash $1$2" % P2A_FEED, lambda actor: R6_LINE)

    def test_E1_negatives(self):   # was passes_all: F-20261210-4tcy (row S1) refuses a word that is no literal one
        self.exact("%s | bash $x.sh" % P2A_FEED, lambda actor: R6_LINE)
        self.exact("%s | bash ${x}/run.sh" % P2A_FEED, lambda actor: R6_LINE)

    def test_D1_split_no_verify_in_a_nested_operand(self):   # the no-verify line and the lines the hook gave before
        for command in ("bash -c 'git commit --no\"\"-verify'", "sh -c 'git commit --n\\o-verify'", "eval 'git commit --no-ver\"\"ify'",
                        "echo 'git commit --no\"\"-verify' | bash"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.refused(r, P2A_NO_VERIFY_ID)

    def test_W1_reads_keep_exit_0(self):
        for command in ("git notes list", "git reflog show", "git remote -v", "git log", "bash -c 'git notes list'",
                        "bash -c 'git remote -v'", "bash -c 'git reflog show'", "eval 'git remote show origin'"):
            self.passes_all(command)

    def test_W1_a_plain_action_form_gets_the_target_check(self):   # a write by name or action is a write: the cwd-target line
        for command in ("git notes add -m x", "git remote rename a b", "git symbolic-ref --short HEAD", "git gc"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3]) if actor[3] else (0, "", ""))


def _p2a_w1_anchor(sub, args):
    def test(self):
        self.exact("bash -c 'git %s %s'" % (sub, args), lambda actor: WLINE % NOT_GIT)
    return test


for _sub, _args in gl.P2A_ALWAYS + (gl.P2A_ACTIONS[0], gl.P2A_ACTIONS[8], gl.P2A_ACTIONS[10], gl.P2A_ACTIONS[17], gl.P2A_ACTIONS[-1]):
    setattr(P2aAnchorsTest, "test_W1_anchor_%s_%s" % (_sub.replace("-", "_"), _args.split()[0].replace("-", "_")),
            _p2a_w1_anchor(_sub, _args))


class P2aNulTest(HookCase):
    """Rows N1 and H (F-20261210-uqx2): a NUL in the path of a ``-C`` or ``cd`` word never reaches an os call and never raises.
    Through the hook process, a NUL in the command is a text the scanner calls not plain (reason ``nul character``), and the
    payload ``cwd`` may hold none (hookio): so the class is reached in process, through ``pre_bash.handle`` with a context built by
    hand, and ``pre_bash._named_top`` itself."""

    ROLES = ("-C relative", "-C absolute", "cd absolute", "both")   # a `cd` word is absolute (shellscan), so cwd is no part of its path
    POSITIONS = ("start", "middle", "end", "parent component")

    def ctx(self, command, cwd):
        return _P2aContext(event="PreToolUse", tool_name="Bash", tool_input={"command": command, "description": "d"},
                           session_id="sess-1", agent_id=None, transcript_path=None, cwd=cwd, root=self.R,
                           cfg=_p2a_config.load(self.R), cfg_error=None, framework_dir=FW, env=self.env, raw={})

    def layout(self):
        d = os.path.join(self.tmp, "n1")
        out = os.path.join(self.tmp, "n1out")
        os.mkdir(d)
        os.mkdir(out)
        paths = {"absent": os.path.join(d, "absent"), "regular": os.path.join(d, "regular"), "directory": os.path.join(d, "directory"),
                 "symlink inside": os.path.join(d, "link_in"), "symlink outside": os.path.join(d, "link_out"),
                 "fifo": os.path.join(d, "fifo"), "non-UTF-8 name": os.path.join(d, os.fsdecode(b"n\xffm"))}
        write(paths["regular"], "x")
        os.mkdir(paths["directory"])
        os.symlink(paths["directory"], paths["symlink inside"])
        os.symlink(out, paths["symlink outside"])
        os.mkfifo(paths["fifo"])
        try:
            os.mkdir(paths["non-UTF-8 name"])
        except OSError:   # macOS refuses a name that is not UTF-8: the path string alone is the member there
            pass
        return paths

    def test_N1_generated(self):   # role x NUL position (in cwd) x file state, exhaustive: 4 x 4 x 7 = 112, in a seeded order
        paths = self.layout()
        cases = [(role, position, state) for role in self.ROLES for position in self.POSITIONS for state in gl.R7_STATES]
        random.Random(gl.P2A_SEED).shuffle(cases)
        bad = []
        for role, position, state in cases:
            entity = paths[state]
            at = {"start": 1, "middle": len(entity) // 2, "end": len(entity), "parent component": entity.rindex("/") + 1}[position]
            cwd = entity[:at] + "\0" + entity[at:]
            command, named = {"-C relative": ("git -C sub status", "sub"), "-C absolute": ("git -C %s status" % self.R, None),
                              "cd absolute": ("cd %s && git status" % self.R, None),
                              "both": ("cd %s && git -C sub status" % self.R, "sub")}[role]
            want = [] if named is None else ["FAIL hook.bash.target: %s has no git top level; %s" % (gl._r7_shown(os.path.join(cwd, named)), WAY)]
            try:
                got = _p2a_pre_bash.handle(self.ctx(command, cwd)).deny
            except Exception as exc:   # no exception, whatever the input
                got = "RAISED %s %s" % (type(exc).__name__, exc)
            if got != want:
                bad.append("seed=%d role=%s position=%s state=%s want=%r got=%r" % (gl.P2A_SEED, role, position, state, want, got))
        gl.gen_fail(self, "N1", gl.P2A_SEED, bad, len(cases))

    def test_N1_a_clean_word_keeps_its_verdict(self):   # the control: no NUL, the same commands pass
        for command in ("git -C sub status", "cd sub && git status", "cd sub && git -C sub2 status"):
            self.assertEqual(_p2a_pre_bash.handle(self.ctx(command, self.R)).deny, [], command)

    def test_N1_named_top_with_a_nul_word_makes_no_os_call(self):
        def fail(*args, **kwargs):
            raise AssertionError("an os or git call was made")
        ctx, nul_cwd = self.ctx("git status", self.R), self.ctx("git status", "/r\0y")   # built before the patch: config.load calls git
        with mock.patch.object(os.path, "realpath", fail), mock.patch.object(gitinfo, "toplevel", fail):
            for word in ("\0a", "a\0b", "a\0", "/\0a", "/a\0b", "/a\0", "\0"):
                with self.subTest(word=word):
                    self.assertIsNone(_p2a_pre_bash._named_top(ctx, word))
            self.assertIsNone(_p2a_pre_bash._named_top(nul_cwd, "sub"))

    def test_N1_named_top_with_a_nul_word_does_not_raise(self):   # unpatched: 3.13 raised ValueError, 3.9 returned None
        ctx = self.ctx("git status", self.R)
        for word in ("\0a", "a\0b", "a\0", self.R + "\0", self.R + "/\0x"):
            self.assertIsNone(_p2a_pre_bash._named_top(ctx, word), repr(word))

    def test_N1_named_top_without_a_nul_resolves(self):
        ctx = self.ctx("git status", self.R)
        self.assertEqual(_p2a_pre_bash._named_top(ctx, "."), os.path.realpath(self.R))
        self.assertIsNone(_p2a_pre_bash._named_top(ctx, ""))
        self.assertIsNone(_p2a_pre_bash._named_top(ctx, None))

    def test_N1_through_the_hook_process_a_nul_word_is_not_plain(self):   # the scanner refuses it first: no exception, no os call
        for role, command in (("-C", "git -C a\0b status"), ("cd", "cd a\0b && git status"), ("both", "cd a\0b && git -C c\0d status")):
            with self.subTest(role=role):
                r = self.B(command)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), role)
        r = self.B("git -C a\0b commit")
        self.refused(r, "compound")
        self.assertNotIn("Traceback", r.stderr)

    def test_N1_a_non_ascii_word_in_a_C_option(self):   # V1: U+A7C0 (Cn on 3.9, Lu on 3.13) in a -C word: the same verdict
        r = self.B("git -C 'dirꟀ' status")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_N1_source_has_no_exception_group_and_no_int_conversion(self):   # V1: BaseExceptionGroup is absent on 3.9
        import re as _re
        with open(os.path.join(gl.SRC, "gates/hooks/pre_bash.py"), encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("ExceptionGroup", source)
        self.assertIsNone(_re.search(r"\bint\(", source))


SURROGATE_WORDS = ("/\ud800x", "/x/a\ud800b", "/x/a\ud800", "/x/\ud800\ud800", "/x/\udc80", "/x/a\udcff", "rel/\ud800", "\ud800")


class SurrogateWordTest(HookCase):
    """Rows LS2 and LS4 (CI red of test_cd6, fix round 5): a lone surrogate, high (``\\ud800``, no encoding) or low (``\\udc80``,
    surrogateescape), in a ``-C`` or ``cd`` word names no worktree on any platform and interpreter: no exception, the existing
    named "has no git top level" line. ``os.path.realpath`` raises ``UnicodeEncodeError`` on 3.13 (every platform) and on 3.9 on
    Linux, and returns on 3.9 on macOS; the one verdict is the refusal. The class is ``pre_bash._named_top`` and
    ``bashpolicy.target_root`` (the cd form of ``gh pr merge`` is ``GhMergeCdHookTest``)."""

    def ctx(self, command, cwd):
        return _P2aContext(event="PreToolUse", tool_name="Bash", tool_input={"command": command, "description": "d"},
                           session_id="sess-1", agent_id=None, transcript_path=None, cwd=cwd, root=self.R,
                           cfg=_p2a_config.load(self.R), cfg_error=None, framework_dir=FW, env=self.env, raw={})

    def test_LS4_named_top_with_a_lone_surrogate_word_is_none(self):   # the word joined to cwd; absolute and relative
        ctx = self.ctx("git status", self.R)
        for word in SURROGATE_WORDS:
            with self.subTest(word=ascii(word)):
                self.assertIsNone(_p2a_pre_bash._named_top(ctx, word))
        self.assertIsNone(_p2a_pre_bash._named_top(self.ctx("git status", self.R + "/\ud800"), "sub"))   # a cwd holding one

    def test_LS4_a_realpath_that_raises_unicode_encode_error_gives_none(self):   # the platform-free pin: 3.9 on macOS never raises
        def raises(path):
            raise UnicodeEncodeError("utf-8", path, 0, 1, "surrogates not allowed")
        ctx = self.ctx("git status", self.R)
        with mock.patch.object(os.path, "realpath", raises):
            self.assertIsNone(_p2a_pre_bash._named_top(ctx, "/x/\ud800"))
            self.assertIsNone(_p2a_pre_bash._named_top(ctx, "/x/y"))

    def test_LS4_a_git_write_with_a_lone_surrogate_C_word_gets_the_target_line(self):   # through the hook process, target_root
        for word in ("/x/\ud800", "/x/\udc80", "/x/a\udcffb", "/x/\ud800\ud800", "rel/\ud800", "rel/\udc80"):
            with self.subTest(word=ascii(word)):
                r = self.B("git -C '%s' commit -m m" % word)
                shown = gl._r7_shown(word if word.startswith("/") else os.path.join(self.R, word))
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertIn("FAIL hook.bash.target: %s has no git top level; %s" % (shown, WAY), r.stderr.split("\n"))
                self.assertNotIn("hook.PreToolUse", r.stderr)

    def test_LS4_a_read_with_a_lone_surrogate_C_word_is_unchanged(self):   # no write, no target step: as on 3.9 (macOS) before the fix
        for word in ("/x/\ud800", "/x/\udc80", "rel/\ud800"):
            with self.subTest(word=ascii(word)):
                self.passes(self.B("git -C '%s' status" % word))
                if word.startswith("/"):   # a cd word is absolute (the scanner)
                    self.passes(self.B("cd '%s' && git status" % word))

    def test_LS4_a_git_write_after_a_cd_with_a_lone_surrogate_gets_the_target_line(self):   # the scanner's cd, target_root
        for word in ("/x/\ud800", "/x/\udc80"):
            with self.subTest(word=ascii(word)):
                r = self.B("cd '%s' && git commit -m m" % word)
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertIn("FAIL hook.bash.target: %s has no git top level; %s" % (gl._r7_shown(word), WAY), r.stderr.split("\n"))
                self.assertNotIn("hook.PreToolUse", r.stderr)

    def test_LS5_a_valid_non_ascii_C_word_keeps_its_verdict(self):   # LS5: the same lines as an absent ASCII directory
        r = self.B("git -C '/x/é' commit -m m")
        self.assertIn("FAIL hook.bash.target: /x/é has no git top level; %s" % WAY, r.stderr.split("\n"))
        self.passes(self.B("git -C '/x/é' status"))


if __name__ == "__main__":
    unittest.main()


# ---- Task 3b.2-F part 2c (hooks stream controller 16): hook anchors, one per spelling kind (S1), per member kind (W1) and per
# option (N1), for the three actors, through the production entry. The F-20261210 fast-import and filter-branch anchors are the
# P2aAnchorsTest.test_W1_anchor_* generated ones (gl.P2A_ALWAYS holds both).
class P2cAnchorsTest(ActorCase):
    def test_W1_bisect_custom_term_in_text(self):
        self.exact("bash -c 'git bisect slow HEAD'", lambda actor: WLINE % NOT_GIT)

    def test_W1_refs_migrate_in_text(self):
        self.exact("bash -c 'git refs migrate --ref-format=reftable'", lambda actor: WLINE % NOT_GIT)

    def test_W1_send_pack_and_submodule_update_in_text(self):
        self.exact("bash -c 'git send-pack ../x main'", lambda actor: WLINE % NOT_GIT)
        self.exact("sh -c 'git submodule update --init'", lambda actor: WLINE % NOT_GIT)

    def test_W1_reads_keep_exit_0(self):
        for command in ("bash -c 'git bisect log'", "bash -c 'git refs verify'", "bash -c 'git submodule status'",
                        "bash -c 'git rev-parse refs/heads/main'", "git bisect log", "git refs verify", "git submodule status"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), command)

    def test_W1_plain_forms_get_the_target_check(self):   # a write by the new rules is a write: the cwd-target line of a subagent at R
        for command in ("git bisect slow HEAD", "git refs migrate --ref-format=reftable", "git send-pack x y"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    r = self.run_actor(command, actor)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", actor[3]) if actor[3] else (0, "", ""))

    def test_N1_hooks_path_home_and_config_env_in_a_nested_operand(self):
        for command, ident in (("bash -c 'git config core.hooks\"\"Path /tmp/x'", "bypass.hooks-path"),
                               ("echo 'git config core.hooks\"\"Path /tmp/x' | bash", "bypass.hooks-path"),
                               ("bash -c 'HO\"\"ME=/x git status'", "bypass.home"),
                               ("eval 'XDG_CONFIG_\"\"HOME=/x git status'", "bypass.home"),
                               ("bash -c 'git status --config-\"\"env=a=b'", "bypass.git-config-env")):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.refused(self.run_actor(command, actor), ident)


def _p2c_s1_anchor(kind):
    def test(self):
        self.exact("%s | bash %s" % (P2A_FEED, gl.P2C_SPELLINGS[kind]("/dev/stdin")), lambda actor: R6_LINE)
    return test


for _kind in gl.P2C_SPELLINGS:
    setattr(P2cAnchorsTest, "test_S1_anchor_%s" % _kind.replace("-", "_"), _p2c_s1_anchor(_kind))


# ---- Task 3b.3 part 1c-A (hooks stream controller 18; table revision 2, section 2.2 (R-GH) and 3.5): `gh_refusals` (the
# whole-class rule, the program word, the `cd` form, the option before the subcommand, split words, the config error,
# `gh repo sync`, `gh alias`), its wiring in `pre_bash.handle` (WH1-WH9 as far as the gh list), the stated limits for gh, the
# version rows, and F-20261210-yvhk (the action writes in the bound agent's ref list). Expected lines are written by hand from
# the rows. Part 1c-B narrows `gh pr merge` to the plan's pass shapes (GM1-GM17 and the verdicts of V1a-V1c; GhMergeListTest,
# GhMergeHookTest; its `cd` form GhMergeCdHookTest) and `gh api` (GA1-GA16, V4, HR9): its rows are the classes after GhHookTest
# and the constants GA_* below.
SHA40 = "0123456789abcdef0123456789abcdef01234567"
G_COMPOUND = "FAIL hook.bash.compound: gh runs as its own command (%s); " + WAY
G_NOT_GH = "FAIL hook.bash.not-gh: the program is not gh; " + WAY
G_SHELL = G_COMPOUND % "the program is not gh"   # GT2 `sh -c 'gh api x'`: a shell runs the text, so the compound line (controller decision 2)
G_OPTION = "FAIL hook.bash.not-gh: a gh option before the subcommand is refused; " + WAY
G_SYNC = "FAIL hook.bash.gh-sync: gh repo sync can update the base branch on the host; " + WAY
G_ALIAS = "FAIL hook.bash.gh-alias: gh alias set and gh alias import can hide a pull-request merge; " + WAY
G_MERGE = "FAIL hook.bash.pr-merge: %s; " + WAY   # part 1c-B (plan :3789): the reasons below are hand-written fixed texts
G_HOST = G_MERGE % "merge.mode is host, so an agent may not run gh pr merge"
G_REQUIRED = G_MERGE % "gh pr merge needs --merge (or -m) and --match-head-commit with a 40-character lowercase hex sha, each once"
G_SELECTOR = G_MERGE % "gh pr merge takes at most one pull request selector, and it is not empty"
G_OTHER = G_MERGE % ("gh pr merge allows only --delete-branch, --subject, --body, --body-file and --repo besides its two required "
                     "options, each at most once, with a value for the last four")
G_CONFIG = G_MERGE % "merge.mode cannot be read (%s), so gh pr merge is refused"
CTRL = {"merge": {"mode": "controller"}}   # `merge.agent_may_merge(cfg)` is true
G_MERGE_CMD = "gh pr merge 7 --merge --match-head-commit " + SHA40
# Task L2.2 part A (residual batch 4; process learnings C3): `gh pr create`. Hand-written from the input-domain table, never read from the code.
G_PR = "FAIL hook.bash.pr-create: %s; " + WAY
G_PR_GRAMMAR = G_PR % ("gh pr create allows only --base, --head, --title, --body-file, --repo, --label, --reviewer, --assignee, "
                       "--milestone and --project (each with its next word as the value, or --body-file=<file>), --draft and "
                       "--no-maintainer-edit, and their short forms")
G_PR_COUNT = G_PR % "gh pr create needs exactly one --body-file (or -F)"
G_PR_STDIN = G_PR % "the body file - is standard input, which is not read"
G_PR_READ = G_PR % "the body file is %s"
G_PR_TEXT = G_PR % "the body file fails check pr-body.%s: %s"
G_PR_HIT = G_PR % "the body file fails check pr-body.placeholder.%d: %s"
G_BYPASS = ("FAIL hook.bash.bypass.no-verify: --no-verify and its abbreviations are refused; "
            "the human can run the command with the ! prefix")


def gh(text, **kw):
    """``gh_refusals`` for the policy ``kw`` (defaults of ``gl.pol``); a state read is a failure (the list reads no state, rows
    WH5 and WH6, but in the ``cd <dir> &&`` form of a passing ``gh pr merge``, which reads git and state through
    ``target_root``: ``GhMergeCdHookTest`` runs that form with a policy of its own)."""
    def boom():
        raise AssertionError("state read")
    kw.setdefault("state_access", boom)
    return gl.bp.gh_refusals(text, gl.pol(**kw))


class GhListTest(unittest.TestCase):
    """The library list (tb rows): ``gl.pol`` policies, no repository; ``gitinfo._run`` fails the test when it is reached."""

    def setUp(self):
        patcher = mock.patch.object(gitinfo, "_run", side_effect=AssertionError("git read"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def rows(self, rows, **kw):
        for text, want in rows:
            with self.subTest(text=text[:80]):
                self.assertEqual(gh(text, **kw), want)

    def test_gt1_trigger_forms(self):   # GT1, GM13, GM16, LM2 (the trigger words and what runs the rules)
        self.rows(((G_MERGE_CMD, []), ("gh api x", []), ("gh 'api' x", []), ("gh repo sync", [G_SYNC]),
                   ("gh alias set a b", [G_ALIAS]),
                   ("gh pr  merge 7", [G_REQUIRED]),   # two spaces: plain, the words are equal (GM13); no flags: refused
                   ("gh pr view 7", []), ("gh pr comment 7 -b 'see gh api'", []), ("gh pr list --search merge", []),
                   ("gh repo view", []), ("gh alias list", []), ("gh alias delete a", []), ("gh auth status", []),
                   ("gh alias", []), ("gh", []), ("gh pr", []),
                   ("gh pr view 7 --json number,headRefOid,mergeCommit,mergedAt,mergedBy", []), ("gh pr create", [G_PR_COUNT]),   # L2.2: no body file
                   ("gh pr checks 7", []), ("gh pr close 7", []), ("gh pr ready 7", []), ("gh pr edit 7 --base main", []),
                   ("gh pr review --approve", []), ("gh pr merge-x", []), ("gh pr Merge 7", []), ("gh PR merge 7", []),
                   ("gh API x", []), ("gh Repo sync", []), ("gh ALIAS set a b", []),   # exact case: the words are not the rows' words
                   ("gh pm 7", []), ("gh extension exec x", []), ("gh myext api", [])), cfg=CTRL)   # LM2 and the extension limit (plan :3792)
        # each word of a pair is a word of the group or the action only: a text naming the pair elsewhere runs no rule
        self.rows((("gh pr view 7 merge", []), ("gh repo view sync", []), ("gh repo merge pr", []), ("gh x sync repo", []),
                   ("gh config set alias x", []), ("gh x import alias", []), ("gh pr view 7 && ls", []), ("gh repo view; ls", [])))

    def test_gt2_not_plain(self):   # GT2, GA5, GA15, GS3: the whole text is one command, else the compound line with the scanner's reason
        for text, reason in ((G_MERGE_CMD + " && echo ok", "operator &&"), (G_MERGE_CMD + "; ls", "operator ;"),
                             (G_MERGE_CMD + " | cat", "operator |"), ("gh api repos/o/r | jq .", "operator |"),
                             ("gh api repos/o/r > f", "redirection"), ("gh api repos/o/r/pulls/1/merge && true", "operator &&"),
                             ("gh api repos/o/r/pulls/1/merge?x=1", "expansion"), ("gh repo sync && ls", "operator &&"),
                             ("gh alias set a b; true", "operator ;"), ("gh api x &", "operator &"),
                             ("command gh api", "reserved word"), ("! gh api x", "reserved word"), ("time gh api x", "reserved word"),
                             ("GH_TOKEN=x gh api x", "assignment"), ("FOO=1 gh repo sync", "assignment"),
                             ("gh api $(echo x)", "substitution"), ("(gh api x)", "grouping"), ("\\gh api x", "command word")):
            with self.subTest(text=text):
                self.assertEqual(gh(text), [G_COMPOUND % reason])

    def test_gt3_program_word(self):   # GT3: another program is refused (R-GH), `gh` by basename is not; `env` unwrapped as for git
        self.rows([(text, [G_NOT_GH]) for text in (
            "echo gh api repos/o/r", "nohup gh api x", "xargs gh pr merge 7", "GH api x", "env GH_TOKEN=x gh api x",
            "grep 'gh api' notes.md", "git commit -m 'gh api'",
            "git log --grep='gh alias'",
            "python3 -c \"import os; os.system('gh api x')\"",
            "env -S 'gh api x'",
            "env -i GH_TOKEN=x gh api x", "ghx api x gh", "echo gh pr merge",
            "env a-b=/x/gh api x")])   # GT3x (review 4B F2): a refused env wrapper whose operand-shaped word has basename gh (GH-10)
        self.rows((("sh -c 'gh api x'", [G_SHELL]), ("bash -c 'gh repo sync'", [G_SHELL]), ("env sh -c 'gh api x'", [G_SHELL]),   # GT2 member: a shell
                   ("/bin/zsh -c 'gh alias set a b'", [G_SHELL])))
        self.rows((("/usr/local/bin/gh api x", []), ("./gh repo sync", [G_SYNC]), ("env gh api x", []),
                   ("env -i gh api x", []), ("env -u HOME gh repo sync", [G_SYNC]), ("LANG=C gh alias set a b", [G_ALIAS]),
                   ("env LANG=C gh repo sync", [G_SYNC])))

    def test_gt4_cd_form(self):   # GT4: `cd <dir> &&` is plain; the rules read the command after it (the pass shape of `pr merge`
        # in the cd form also reads the directory's config, Q16 (iii) (b): rows CD1-CD9 in GhMergeCdHookTest)
        self.rows((("cd /w && gh pr merge 7 --merge", [G_REQUIRED]),
                   ("cd /w && gh api repos/o/r", []), ("cd /w && gh repo sync", [G_SYNC]),
                   ("cd /w && gh alias set a b", [G_ALIAS]), ("cd /w && gh pr view 7", []), ("cd /w && echo gh api x", [G_NOT_GH]),
                   ("cd /w; gh api x", [G_COMPOUND % "operator ;"])), cfg=CTRL)

    def test_gt5_option_before_the_subcommand(self):   # GT5 (decision Q16 (i) (a)): an option before the checked word hides it from argv[1:3]
        self.rows((("gh --repo o/r pr merge 7 --merge --match-head-commit " + SHA40, [G_OPTION]), ("gh -R o/r api x", [G_OPTION]),
                   ("gh --help api", [G_OPTION]), ("gh --version", []), ("gh -R o/r pr view 7", []),
                   ("gh pr --repo o/r merge 7", [G_OPTION]), ("gh pr -R o/r merge 7", [G_OPTION]),
                   ("gh repo -R o/r sync", [G_OPTION]), ("gh alias --foo set a b", [G_OPTION]), ("gh pr --help", [])))

    def test_gt6_split_words(self):   # GT6: a quote-split word is read through the quote-removed view and makes the text not plain
        for text, reason in (('gh pr mer""ge 7', "quoting"), ('gh a""pi x', "quoting"), ('gh re""po sync', "quoting"),
                             ('gh al""ias set a b', "quoting"), ('gh p""r merge 7', "quoting"), ('g""h api x', "command word")):
            with self.subTest(text=text):
                self.assertEqual(gh(text), [G_COMPOUND % reason])

    # hk22-fr F1 (record F-20261213-x6r7; hooks stream controller 22, Ruling 2; spec :174 "every `gh api` call ... that is not a read",
    # "The checks are text checks that fail closed"): the gh word is looked for in every text RULE-A reads for git (`_nested_views`).
    # Expected lines are written by hand from the program word of each wrapper (GT2, GT3): a shell and the text of a pipe into a shell
    # are the compound line, any other program (eval, env, watch, parallel) the not-gh line.
    NEST_CALLS = (("api -X PUT repos/o/r/pulls/1/merge", "ap\\i -X PUT repos/o/r/pulls/1/merge"),
                  ("pr merge 1 --admin", "pr mer\\ge 1 --admin"), ("repo sync", "repo syn\\c"),
                  ("alias set pm 'pr merge'", "ali\\as set pm 'pr merge'"))
    NEST_GH = ("gh", "g\\h", 'g""h', "g''h", None)   # None: `gh` plain and the second word split (`ap\i`, `mer\ge`, `syn\c`, `ali\as`)

    DEPTH5_SEEN = ("gh api -X PUT repos/o/r/pulls/1/merge", "gh pr merge 1 --admin", "gh repo sync", "gh alias set pm 'pr merge'",
                   "gh ali\\as set pm 'pr merge'")   # hand-listed: the texts whose plain words `gh` and `pr merge` / `alias` / `api` / `sync` show in the raw top-level view

    @staticmethod
    def sq(text):
        return "'" + text.replace("'", "'\\''") + "'"

    @staticmethod
    def dq(text):
        return '"' + text.replace('"', '\\"') + '"'   # the generated calls hold no `$`, backtick, newline or backslash before a quote

    def nest_texts(self):
        """The 5 x 4 = 20 texts a wrapper holds: the gh word spelled five ways before each call."""
        for plain, split in self.NEST_CALLS:
            for word in self.NEST_GH:
                yield (("gh " + split) if word is None else ("%s %s" % (word, plain))), word, plain

    def test_n1_nested_wrappers_split_gh_words(self):   # N1: 7 wrappers x 5 spellings x 4 calls = 140 members, exhaustive
        wrappers = (("sh -c", lambda t: "sh -c " + self.sq(t), G_SHELL), ("bash -c", lambda t: "bash -c " + self.dq(t), G_SHELL),
                    ("echo | sh", lambda t: "echo %s | sh" % self.sq(t), G_COMPOUND % "operator |"),
                    ("eval", lambda t: "eval " + self.sq(t), G_NOT_GH), ("env -S", lambda t: "env -S " + self.sq(t), G_NOT_GH),
                    ("watch", lambda t: "watch " + self.sq(t), G_NOT_GH), ("parallel", lambda t: "parallel ::: " + self.sq(t), G_NOT_GH))
        n = 0
        for name, render, line in wrappers:
            for text, word, plain in self.nest_texts():
                n += 1
                with self.subTest(wrapper=name, text=text):
                    self.assertEqual(gh(render(text)), [line])
        self.assertEqual(n, 140)

    def test_n2_depth(self):   # N2: depths 1-4 (NESTED_C_DEPTH) read the nested text; depth 5 is read as RULE-A reads it (N5, D2): the gh list adds no line
        n = 0
        for depth in (1, 2, 3, 4, 5):
            for text, word, plain in self.nest_texts():
                n += 1
                with self.subTest(depth=depth, text=text):
                    # depth 5: the nested text is not read; only a plain `gh` word (and `pr merge` as plain words) shows in the outermost views
                    self.assertEqual(gh(gl.r41_nest(text, depth)), [G_SHELL] if depth < 5 or text in self.DEPTH5_SEEN else [])
        self.assertEqual(n, 100)
        self.assertEqual(gh(gl.r41_nest("ls", 4)), [])   # within the bound with no gh: nothing
        self.assertEqual(gh(gl.r41_nest("ls", 5)), [])   # the parent's verdict; RULE-A's line (git N5) refuses it at the hook, see GhHookTest

    def test_n3_nested_reads_and_other_gh_words(self):   # N3: the first five rows keep the parent's verdict ([]); the last three are Ruling 2's cost
        self.rows(((r"sh -c 'g\h pr view 1'", []), (r"sh -c 'g\h repo view'", []), ("sh -c 'echo gh'", []), ("sh -c 'gh pr view 1'", []),
                   (r"sh -c 'echo g\h pr view 1'", []),
                   (r"sh -c 'g\h pr list --search merge'", [G_SHELL]),   # new: the nested view holds gh, pr and merge, as `sh -c 'gh pr list --search merge'` does
                   (r"sh -c 'echo g\h api'", [G_SHELL]),   # new: the nested view names gh and api, as the top-level `echo gh api` does
                   (r"sh -c 'g\h api repos/o/r'", [G_SHELL])))   # new: a nested read is refused like the top-level `sh -c 'gh api repos/o/r'`

    def test_v1_v2_nested_digits_and_code_points(self):   # V1 (4300/4301 digits), V2 (U+1FAE0: unassigned in 3.9, a symbol in 3.13): the same verdicts on both
        for digits in (4300, 4301):
            with self.subTest(digits=digits):
                self.assertEqual(gh("sh -c 'g\\h api %s'" % ("9" * digits)), [G_SHELL])
                self.assertEqual(gh("gh api " + "9" * digits), [])
        self.rows(((u"sh -c 'g\\h api x\U0001fae0'", [G_SHELL]), (u"sh -c 'g\\h\U0001fae0 api x'", [G_SHELL]),
                   (u"sh -c 'g\U0001fae0h api x'", []), (u"sh -c 'g\\h pr view \U0001fae0'", []),
                   (u"gh api x\U0001fae0", [G_COMPOUND % "character"])))   # an unquoted non-ASCII word is the scanner's compound line, as at the parent

    # hk22-fc (record F-20261213-bdzp; Ruling 2; spec :174 "every `gh api` call ... that is not a read", "The checks are text checks that
    # fail closed"): a text that runs a shell reading stdin holds the gh word and the trigger's action word in different views (the
    # feed's words are read one by one, row U1), as RULE-A reads `echo 'g\it' push origin main | sh` (bashpolicy._write_indicated).
    FEEDERS = ("echo", "printf '%s\\n'")
    FEED_GH = ("'g\\h'", "g\\\\h", '"g\\h"', "g''h", "'g'h", "gh")   # six spellings of the gh word as a word of the feed
    FEED_ACTIONS = ("api -X PUT x", "pr merge 1 --admin", "repo sync", "alias set pm x")
    FEED_SHELLS = ("sh", "bash")

    def test_s1_stdin_feed_with_split_gh_word(self):   # S1: 2 feeders x 6 gh words x 4 actions x 2 shells = 96 members, exhaustive, the compound line of a pipe
        n = 0
        for feeder in self.FEEDERS:
            for word in self.FEED_GH:
                for action in self.FEED_ACTIONS:
                    for shell in self.FEED_SHELLS:
                        n += 1
                        text = "%s %s %s | %s" % (feeder, word, action, shell)
                        with self.subTest(text=text):
                            # the scanner's first reason: a word quoted in the middle (`g''h`, `'g'h`) is "quoting", before the pipe is reached
                            reason = "quoting" if word in ("g''h", "'g'h") else "operator |"
                            self.assertEqual(gh(text), [G_COMPOUND % reason])
        self.assertEqual(n, 96)

    def test_s2_stdin_feed_with_split_action_word(self):   # S2: the action word split instead (the gh word plain)
        self.rows(((r"echo gh 'ap\i' -X PUT x | sh", [G_COMPOUND % "operator |"]),
                   (r"echo gh pr 'mer\ge' 1 | sh", [G_COMPOUND % "operator |"]),
                   (r"echo gh 're\po' sync | sh", [G_COMPOUND % "operator |"]),
                   (r"echo gh 'ali\as' set pm x | sh", [G_COMPOUND % "operator |"])))

    def test_s4_stdin_feed_reads_and_other_words(self):   # S4: the parent's verdicts (hand-written): the trigger needs gh and an action word
        self.rows(((r"echo gh pr view | sh", []), (r"echo 'g\h' pr view | sh", []), ("echo gh | sh", []), ("echo api | sh", []),
                   (r"echo 'g\h' repo view | sh", []), (r"echo 'g\h' pr list | sh", []), ("echo pr merge | sh", []),
                   ("echo sync | sh", [])))

    def test_s5_no_stdin_shell(self):   # S5: no shell reads the feed: the parent's verdict, the word is only an argument of echo
        self.rows(((r"echo 'g\h' api -X PUT x", []), (r"echo 'g\h' api -X PUT x | cat", []), (r"echo 'g\h' pr merge 1 | cat", []),
                   (r"echo 'g\h' repo sync > f", [])))

    def test_s6_stdin_feed_inside_a_nested_text(self):   # S6: the feed and its shell are inside a -c operand
        self.rows(((r"""sh -c "echo 'g\h' api -X PUT x | sh" """, [G_SHELL]), (r"""bash -c "echo 'g\h' pr merge 1 | sh" """, [G_SHELL])))

    def test_v1_v2_stdin_feed_digits_and_code_points(self):   # V1 (4300/4301 digits as the endpoint), V2 (U+1FAE0 in the feed): the same on both interpreters
        for digits in (4300, 4301):
            with self.subTest(digits=digits):
                self.assertEqual(gh("echo 'g\\h' api %s | sh" % ("9" * digits)), [G_COMPOUND % "operator |"])
        self.rows(((u"echo 'g\\h' api x\U0001fae0 | sh", [G_COMPOUND % "character"]),   # an unquoted non-ASCII word: the scanner's reason
                   (u"echo 'g\U0001fae0h' api x | sh", []),   # no gh word: the character splits the word
                   (u"echo 'g\\h' pr view \U0001fae0 | sh", [])))

    def test_gt7_config_error_and_no_config(self):   # GT7: only `pr merge` reads the config; the others never do
        for kw, want in ((dict(cfg=None, cfg_error="the config does not load"), [G_CONFIG % "the config does not load"]),
                         (dict(cfg=None), [G_CONFIG % "cfg: merge.mode is missing"]),   # no error text: the GateError of `agent_may_merge`
                         (dict(cfg={"merge": {"mode": "controller"}}), []), (dict(cfg={"merge": {"mode": "host"}}), [G_HOST]),
                         (dict(cfg={}), [G_CONFIG % "cfg: merge.mode is missing"]),
                         (dict(cfg={"merge": {"mode": "bogus"}}), [G_CONFIG % "cfg: merge.mode must be one of host, controller"])):
            with self.subTest(kw=kw):
                self.rows(((G_MERGE_CMD, want), ("gh api repos/o/r", []), ("gh repo sync", [G_SYNC]),
                           ("gh alias import f", [G_ALIAS]), ("gh pr view 7", [])), **kw)

    def test_gs_repo_sync_and_alias(self):   # GS1, GS2
        self.rows((("gh repo sync", [G_SYNC]), ("gh repo sync o/r", [G_SYNC]), ("gh repo sync -b main", [G_SYNC]),
                   ("gh repo sync --force", [G_SYNC]), ("gh  repo  sync", [G_SYNC]), ("gh repo view", []), ("gh repo clone o/r", []),
                   ("cd /w && gh repo sync", [G_SYNC]),
                   ("gh alias set pm 'pr merge'", [G_ALIAS]), ("gh alias set -s x '!git push'", [G_ALIAS]),
                   ("gh alias import f", [G_ALIAS]), ("gh alias import -", [G_ALIAS]), ("gh alias list", []),
                   ("gh alias delete pm", []), ("gh alias", [])))

    def test_every_actor_gets_the_same_lines(self):   # WH8: no agent condition in the list
        for key in ("session", "a1", "a2"):
            for text, want in (("gh repo sync", [G_SYNC]), ("gh alias set a b", [G_ALIAS]), (G_MERGE_CMD, []),
                               ("gh api x", []), ("echo gh api x", [G_NOT_GH]), ("gh pr view 7", [])):
                with self.subTest(key=key, text=text):
                    self.assertEqual(gh(text, agent_key=key, cfg=CTRL), want)

    def test_wh2_texts_without_the_words_pass(self):   # WH2, LM1, LM3, LM4: no `gh` token, or none of the checked words
        self.rows([(text, []) for text in (
            "ls", "git status", "git log", "gh pr view 7", "gh auth status", "echo api", "grep api notes.md", "make alias",
            "curl -X PUT -H 'Authorization: token x' https://api.github.com/repos/o/r/pulls/1/merge", "wget https://api.github.com/x",
            "python3 -c 'import urllib.request'", "sh c.sh", "python3 x.py", "git mypush origin main", "git-push origin main",
            "echo gh", "gh-api x", "ghx api x", "gh_api x", "echo 'gha pi'", "",
            "echo gh pr view 7", "echo gh repo view", "echo pr merge", "echo repo sync")])   # a half pair with `gh`, a pair with no `gh`

    def test_wh5_wh6_the_list_reads_nothing(self):   # WH5, WH6: these texts (no `cd <dir> &&` form) cause no git call and no state read (only `pr merge` reads the config, from the policy)
        for text in ("gh repo sync", "gh alias set a b", G_MERGE_CMD, "gh api x", "echo gh api x", "gh api x; ls", "gh pr view 7"):
            with self.subTest(text=text):
                self.assertIs(type(gh(text, cfg={})), list)

    def test_v1_digits_4300_and_4301(self):   # V1a, V1b, V1c, V1d for `gh pr merge` and the other words: a number is text, never converted
        for count in (4300, 4301):
            digits = "9" * count
            for text, want in (("gh pr merge %s --merge --match-head-commit %s" % (digits, SHA40), []),   # a selector: text, passes (GM9)
                               ("gh pr merge 7 --merge --match-head-commit " + digits, [G_REQUIRED]),   # a sha of digits: refused (GM6)
                               ("gh api repos/o/r/pulls/%s/merge" % digits, [GA_MERGE]), ("gh api repos/o/r/pulls/" + digits, []),
                               ("gh repo sync " + digits, [G_SYNC]), ("gh alias set %s x" % digits, [G_ALIAS]),
                               ("gh pr view " + digits, []), ("gh pr comment 7 -b " + digits, [])):
                with self.subTest(count=count, text=text[:40]):
                    got = gh(text, cfg=CTRL)
                    self.assertEqual(got, want)
                    self.assertFalse(any(digits[:20] in line for line in got))   # the value is never echoed

    def test_v2_code_points_judged_as_ascii_only(self):   # V2a, V2b: U+A7C0 (case mapping differs 3.9/3.13), U+017F, U+212A, U+FB06
        self.rows((("gh repo sync 'Ꟁ'", [G_SYNC]), ("gh alias set 'ꟁ' x", [G_ALIAS]), ("gh api 'repos/Ꟁ/r/pulls/1/merge'", [GA_MERGE]),
                   ("gh repo 'ſync'", []), ("gh alias 'ſet' a b", []), ("gh 'ſapi' x", []), ("gh repo 'sync2'", []),
                   ("gh repo sync 'ﬆ'", [G_SYNC]), ("gh 'ꟀAPI' x", []), ("'ɢH' api x", []), ("gh 'ａpi' x", []),
                   ("gh pr 'merge' 7", [G_REQUIRED]), ("gh pr 'Ꟁmerge' 7", [])), cfg=CTRL)   # the quoted word is `merge`: no flags, refused

    def test_v3_a_base_exception_is_not_swallowed(self):   # V3: a BaseException stand-in (BaseExceptionGroup on 3.11+) propagates
        import builtins

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        if hasattr(builtins, "BaseExceptionGroup"):
            raisers.append(builtins.BaseExceptionGroup("g", [KeyboardInterrupt()]))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(gl.bp.shellscan, "scan", side_effect=exc):
                    with self.assertRaises(type(exc)):
                        gh("gh api x")

    def test_v4_percent_forms(self):   # V4: the nine forms of B13 in the segment before `merge`, decoded until stable (Q18 (a))
        for tail, want in (("%2f", [GA_MERGE]), ("%2F", [GA_MERGE]), ("%252F", [GA_MERGE]), ("%zz", []), ("%", []),
                           ("%ff", [GA_DECODE]), ("%00", [GA_CHARS]), ("%2e%2e", []), ("%41", [])):
            with self.subTest(tail=tail):
                self.assertEqual(gh("gh api 'repos/o/r/pulls/1%smerge'" % tail, cfg={}), want)

    def test_long_input_is_linear(self):   # C4-1 (stream-common): 10**5 words per path of the list
        many = " ".join("w" * 3 for _ in range(10 ** 5))
        for text, want in (("gh pr view 7 " + many, []), ("gh api x " + many, [GA_ENDPOINTS]), ("gh repo sync " + many, [G_SYNC]),
                           ("gh alias set a " + many, [G_ALIAS]), ("echo gh api " + many, [G_NOT_GH]),
                           ("gh api x ; " + many, [G_COMPOUND % "operator ;"]), ("ls " + many, [])):
            with self.subTest(text=text[:20]):
                self.assertEqual(gl.bounded(lambda: gh(text), seconds=60), want)

    def test_et1_text_exact_str(self):   # ET1: refused before any scan or git call
        for bad in (gl._StrSub("gh api x"), b"gh api x", bytearray(b"x"), None, 1, ["gh"], ("gh",)):
            with self.subTest(text=type(bad).__name__):
                with mock.patch.object(gl.bp.shellscan, "scan", side_effect=AssertionError("scan")):
                    with self.assertRaises(TypeError) as cm:
                        gl.bp.gh_refusals(bad, gl.pol())
                self.assertIn("text must be str, not %s" % type(bad).__name__, str(cm.exception))

    def test_et2_p_exact_policy(self):   # ET2: a subclass, a dict, None, a namespace with the fields
        class P2(gl.bp.Policy):
            pass
        good = gl.pol()
        for bad in (None, {}, gl.types_ns(good), object(), P2(**{f.name: getattr(good, f.name) for f in gl.bp.dataclasses.fields(good)})):
            with self.subTest(p=type(bad).__name__):
                with self.assertRaises(TypeError) as cm:
                    gl.bp.gh_refusals("gh api x", bad)
                self.assertIn("p must be Policy, not %s" % type(bad).__name__, str(cm.exception))

    def test_et5_et6_policy_branch_and_base(self):   # ET5, ET6 (the lists' shared check)
        with self.assertRaises(TypeError):
            gl.bp.gh_refusals("gh api x", gl.pol(base=""))
        with self.assertRaises(TypeError):
            gl.bp.gh_refusals("gh api x", gl.pol(branch=""))
        self.assertEqual(gl.bp.gh_refusals("gh repo sync", gl.pol(branch=None)), [G_SYNC])

    def test_et4_result_is_an_exact_list_of_exact_str(self):   # ET4
        for text in ("gh repo sync", "gh alias set a b", G_MERGE_CMD, "gh api x", "echo gh api x", "gh api x; ls", "gh -R o api x", "ls"):
            with self.subTest(text=text):
                got = gh(text)
                self.assertIs(type(got), list)
                self.assertTrue(all(type(line) is str for line in got))


class GhHookTest(ActorCase):
    """The gh list through the production hook (th rows): ``python3 -m gates hook PreToolUse``, each member for the three actors
    where the row says so (WH8), else for the main session at R."""

    def want(self, *lines):
        return "".join(line + "\n" for line in lines)

    def session(self, command, **kw):
        return self.B(command, timeout=HOOK_BOUND, **kw)

    def sees(self, command, *lines, **kw):
        r = self.session(command, **kw)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(*lines)), command[:100])

    def test_gt1_wh8_every_actor_gets_the_same_lines(self):   # GT1, WH8 (no agent condition; no target line: a gh command is no git write)
        for command, lines in ((G_MERGE_CMD, (G_HOST,)), ("gh repo sync", (G_SYNC,)),   # R is in host mode
                               ("gh alias set a b", (G_ALIAS,))):
            self.exact(command, lambda actor, lines=lines: self.want(*lines))
        for command in ("gh api x", "gh pr view 7", "gh pr comment 7 -b 'see gh api'", "gh pr list --search merge", "gh repo view", "gh alias list",
                        "gh alias delete a", "gh auth status", "gh pm 7"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), command)

    def test_gt2_gt3_gt5_gt6_the_refused_shapes(self):   # GT2, GT3, GT5, GT6, GA5, GA15
        for command, lines in (
                (G_MERGE_CMD + " && echo ok", (G_COMPOUND % "operator &&",)), ("gh api repos/o/r | jq .", (G_COMPOUND % "operator |",)),
                ("gh api repos/o/r > f", (G_COMPOUND % "redirection",)), ("gh api repos/o/r/pulls/1/merge?x=1", (G_COMPOUND % "expansion",)),
                ("echo gh api repos/o/r", (G_NOT_GH,)), ("nohup gh api x", (G_NOT_GH,)), ("xargs gh pr merge 7", (G_NOT_GH,)),
                ("GH api x", (G_NOT_GH,)), ("env GH_TOKEN=x gh api x", (G_NOT_GH,)), ("env a-b=/x/gh api x", (G_NOT_GH,)),   # GT3x
                ("sh -c 'gh api x'", (G_SHELL,)), ("bash -c 'gh repo sync'", (G_SHELL,)),
                ("command gh api", (G_COMPOUND % "reserved word",)),
                ("gh --repo o/r pr merge 7 --merge --match-head-commit " + SHA40, (G_OPTION,)), ("gh -R o/r api x", (G_OPTION,)),
                ("gh --help api", (G_OPTION,)), ('gh pr mer""ge 7', (G_COMPOUND % "quoting",)), ('gh a""pi x', (G_COMPOUND % "quoting",))):
            with self.subTest(command=command):
                self.sees(command, *lines)
        for command in ("gh --version", "gh -R o/r pr view 7", "/usr/local/bin/gh api x", "env gh api x", "env -i gh api x"):
            with self.subTest(command=command):
                self.passes(self.session(command), command)

    def test_n1_n2_nested_split_gh_words(self):   # hk22-fr F1 (x6r7), through the hook: one member per wrapper kind, depth 4 and 5, and the reads that stay
        for command, line in ((r"sh -c 'g\h api -X PUT repos/o/r/pulls/1/merge'", G_SHELL),
                              (r'bash -c "g\h pr merge 1 --admin"', G_SHELL),
                              (r"echo 'g\h api -X PUT repos/o/r/pulls/1/merge' | sh", G_COMPOUND % "operator |"),
                              (r"eval 'g\h repo sync'", G_NOT_GH), (r"env -S 'g\h api x'", G_NOT_GH),
                              (r"watch 'g\h alias set pm x'", G_NOT_GH), ("sh -c 'g\"\"h repo sync'", G_SHELL),
                              ('sh -c "gh ap\\i -X PUT x"', G_SHELL), (gl.r41_nest(r"g\h api x", 4), G_SHELL)):
            with self.subTest(command=command[:60]):
                self.sees(command, line)
        self.sees(gl.r41_nest(r"g\h api x", 5), WLINE.rstrip("\n") % NOT_GIT)   # N2, depth 5: RULE-A's line (git N5, D2), for every text; the gh list adds none
        for command in (r"sh -c 'g\h pr view 1'", r"sh -c 'g\h repo view'", "sh -c 'echo gh'", gl.r41_nest("ls", 4)):
            with self.subTest(command=command[:60]):
                self.passes(self.session(command), command)

    def test_s1_s6_stdin_feed_split_gh_words(self):   # hk22-fc F-20261213-bdzp, through the hook: the gh compound line of a pipe; S3 and S4 and S5 keep the parent's verdicts
        for command in (r"echo 'g\h' api -X PUT x | sh", r"echo g\\h api -X PUT x | sh", r"printf '%s\n' 'g\h' pr merge 1 --admin | bash",
                        r"echo gh 'ap\i' -X PUT x | sh", r"echo gh pr 'mer\ge' 1 | sh", r"echo gh 're\po' sync | sh"):
            with self.subTest(command=command):
                self.sees(command, G_COMPOUND % "operator |")
        self.sees(r"echo g''h alias set pm x | sh", G_COMPOUND % "quoting")   # the scanner's first reason for a word that is quoted in the middle
        self.sees(r"""sh -c "echo 'g\h' api -X PUT x | sh" """, G_SHELL)   # S6
        for command in (r"echo 'g\it' push origin main | sh", r"echo g\\it push origin main | sh"):   # S3: the git rule, `_write_indicated` (bashpolicy.py:877)
            with self.subTest(command=command):
                self.sees(command, WLINE.rstrip("\n") % "operator |")
        for command in (r"echo gh pr view | sh", r"echo 'g\h' pr view | sh", "echo gh | sh", "echo api | sh",   # S4
                        r"echo 'g\h' api -X PUT x", r"echo 'g\h' api -X PUT x | cat"):   # S5
            with self.subTest(command=command):
                self.passes(self.session(command), command)

    def test_gt4_cd_form(self):   # GT4
        self.sees("cd %s && gh repo sync" % self.R, G_SYNC)
        self.passes(self.session("cd %s && gh api repos/o/r" % self.R))
        self.passes(self.session("cd %s && gh pr view 7" % self.R))

    def test_gt7_config_error(self):   # GT7: a config that does not load; only `pr merge` needs the config (refused with its reason)
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "schema: [\n")
        for command, lines in (("gh repo sync", (G_SYNC,)), ("gh alias set a b", (G_ALIAS,)),
                               ("echo gh api x", (G_NOT_GH,))):
            with self.subTest(command=command):
                self.sees(command, *lines)
        r = self.session(G_MERGE_CMD)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        head, tail = G_CONFIG.split("%s")   # the config's own text sits between; the line is one line
        self.assertTrue(r.stderr.startswith(head) and r.stderr.endswith(tail + "\n") and r.stderr.count("\n") == 1, r.stderr)
        self.passes(self.session("gh pr view 7"))
        self.passes(self.session("gh api repos/o/r"))

    def test_gs3_sync_and_alias_not_plain(self):   # GS3
        self.sees("gh repo sync && ls", G_COMPOUND % "operator &&")
        self.sees("gh alias set a b; true", G_COMPOUND % "operator ;")

    def test_d6_np1_texts_naming_both_kinds_of_word(self):   # D6, WH1, WH3, GS2: the git rule and the gh rule are independent; each line once
        self.sees("git push origin main; gh api x", WLINE.rstrip("\n") % "operator ;", G_COMPOUND % "operator ;")
        self.sees("bash -c 'git push origin x; gh api y'", WLINE.rstrip("\n") % NOT_GIT, G_SHELL)
        self.sees("gh alias set -s x '!git push'", WLINE.rstrip("\n") % NOT_GIT, G_ALIAS)
        self.sees("echo gh api x; echo gh api y", G_COMPOUND % "operator ;")
        self.sees("git commit -m m && gh api x",
                  "FAIL hook.bash.compound: git commit runs as its own command (operator &&); " + WAY, G_COMPOUND % "operator &&")

    def test_wh1_wh4_text_refusals_come_first_without_a_config(self):   # WH1, WH4
        self.sees("gh repo sync --no-verify", G_BYPASS, G_SYNC)
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), "schema: [\n")
        self.sees("gh alias set a b --no-verify", G_BYPASS, G_ALIAS)

    def test_wh2_wh6_a_failing_git_does_not_touch_a_gh_text(self):   # WH2, WH6: no git call can fail one of these gh commands (none is the `cd <dir> &&` form of a passing `gh pr merge`, where a git error is the config refusal); a git error never hides a gh line
        env = self.failing_git_env('*"--get-regexp"*) echo "fatal: injected" >&2; exit 128 ;;')
        self.passes(self.session("gh pr view 7", env=env))
        self.passes(self.session("gh auth status", env=env))
        r = self.session("gh repo sync", env=env)
        self.assertEqual((r.returncode, r.stderr), (2, self.want(G_SYNC)))
        r = self.session("gh alias set a b", env=env)
        self.assertEqual((r.returncode, r.stderr), (2, self.want(G_ALIAS)))

    def test_lm_stated_limits_pass(self):   # LM1, LM2, LM4 (plan :3792): what names none of the words is not recognised
        for command in ("curl -X PUT -H 'Authorization: token x' https://api.github.com/repos/o/r/pulls/1/merge", "gh pm 7",
                        "gh extension exec x", "sh c.sh", "python3 x.py", "make alias"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), command)

    def test_wh9_leaves_the_repository_as_it_was(self):   # WH9
        before = git(self.R, "status", "--porcelain", "--untracked-files=all")
        refs = git(self.R, "for-each-ref")
        for command in ("gh repo sync", "gh alias set a b", G_MERGE_CMD, "gh api x", "echo gh api x", "gh pr view 7"):
            self.session(command)
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), before)
        self.assertEqual(git(self.R, "for-each-ref"), refs)

    def test_wh7_the_handler_calls_the_list(self):   # WH7: one module, the library function is the one the hook calls
        self.assertIs(_p2a_pre_bash.gh_refusals, gl.bp.gh_refusals)

    def test_v3_a_base_exception_in_the_list_is_the_fail_closed_line(self):   # V3, WH6: BaseException and BaseExceptionGroup stand-ins
        import builtins
        import io
        from gates import hook

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        group = getattr(builtins, "BaseExceptionGroup", None)
        if group is not None:
            raisers.append(group("g", [KeyboardInterrupt()]))
        data = json.dumps(hookrun.payload("PreToolUse", self.R, tool_input={"command": "gh repo sync", "description": "d"}))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                out, err = io.StringIO(), io.StringIO()
                stdin = mock.Mock()
                stdin.buffer = io.BytesIO(data.encode("utf-8"))
                with mock.patch.object(_p2a_pre_bash, "gh_refusals", side_effect=exc), \
                        mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": self.plugin}), \
                        mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
                    code = hook.main(["PreToolUse"])
                self.assertEqual((code, out.getvalue()), (2, ""))
                self.assertRegex(err.getvalue(), r"^FAIL hook\.PreToolUse: ")

    def test_v1_digits_4300_and_4301_through_the_hook(self):   # V1a-V1d in host mode, V4: the same verdict on both interpreters
        for count in (4300, 4301):
            digits = "9" * count
            self.sees("gh pr merge %s --merge --match-head-commit %s" % (digits, SHA40), G_HOST)   # R is in host mode (controller: GhMergeHookTest)
            self.sees("gh api repos/o/r/pulls/%s/merge" % digits, GA_MERGE)
            self.passes(self.session("gh api repos/o/r/pulls/" + digits))
            self.sees("gh repo sync " + digits, G_SYNC)
            self.passes(self.session("gh pr view " + digits))
        self.sees("gh api 'repos/o/r/pulls/1%2Fmerge'", GA_MERGE)


# ---- Task 3b.3 part 1c-B, `gh api` (ruling (3b), oracle O6b; decisions Q17 (a), Q18 (a), Q1 (a)): rows GA1-GA16, HR9, D9, V and
# WH. The expected lines are written by hand from the rows (the reason texts are pinned here, word for word); the generated
# test D9 takes its verdicts from a reference normaliser written below from ruling (3b) and O6b, not from the production helper.
def _ga(reason):
    return "FAIL hook.bash.gh-api: " + reason + "; " + WAY


GA_MERGE = _ga("the pull-request merge endpoint is refused with every method")
GA_METHOD = _ga("a method other than GET is refused")
GA_GQL_METHOD = _ga("a method option is refused with graphql")
GA_TWICE = _ga("a repeated method option is refused")
GA_FIELD = _ga("a field option is refused outside graphql")
GA_INPUT = _ga("an input option is refused")
GA_OPTION = _ga("an option outside the read set is refused")
GA_FLAGVAL = _ga("a flag with a value is refused")
GA_NOVALUE = _ga("an option without its value is refused")
GA_EQSTART = _ga("an option value that starts with = is refused")
GA_ENDPOINTS = _ga("exactly one endpoint is required")
GA_EMPTY = _ga("the endpoint is empty")
GA_DECODE = _ga("the endpoint is not text after percent-decoding")
GA_DEEP = _ga("the endpoint is percent-encoded too deeply")
GA_CHARS = _ga("the endpoint holds a dot segment or a control character after decoding")
GA_NOEQ = _ga("a graphql field without = is refused")
GA_QSRC = _ga("the graphql query must come from -f or --raw-field")
GA_QONE = _ga("exactly one graphql query field is required")
GA_QTOK = _ga("the graphql query holds the token mutation or mergePullRequest")
GA_MERGE_SPELLINGS = ("repos/o/r/pulls/1/merge", "/repos/o/r/pulls/1/merge", "'repos/o/r/pulls/1/merge?x=1'",
                      "https://api.github.com/repos/o/r/pulls/1/merge", "repos/O/R/PULLS/1/MERGE", "repos/o/r/pulls/1%2Fmerge")


def gq(text):
    """A graphql read command with ``text`` as the query (``text`` holds no single quote)."""
    return "gh api graphql -f query='%s'" % text


class GhApiTest(unittest.TestCase):
    """``gh_refusals`` for ``gh api`` (tb rows): no repository, no git call, no state read."""

    def setUp(self):
        patcher = mock.patch.object(gitinfo, "_run", side_effect=AssertionError("git read"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def rows(self, rows, **kw):
        for text, want in rows:
            with self.subTest(text=text[:90]):
                self.assertEqual(gh(text, **kw), want)

    def test_ga1_reads_pass(self):   # GA1
        self.rows([("gh api " + tail, []) for tail in (
            "repos/o/r/pulls/1", "repos/o/r", "-X GET repos/o/r/pulls/1", "--method GET repos/o/r/pulls/1",
            "--method=GET repos/o/r/pulls/1", "-XGET repos/o/r/pulls/1", "user", "repos/o/r/pulls/1 -X GET", "x")])

    def test_ga2_write_methods(self):   # GA2: only the exact `GET` passes
        self.rows([("gh api %s user" % tail, [GA_METHOD]) for tail in (
            "-X POST", "-X PUT", "-X PATCH", "-X DELETE", "--method=PUT", "--method PUT", "-XPUT", "-X get", "-X ''", "-X Get",
            "--method=", "-X 'GET '", "-X GETX")])
        self.rows((("gh api user -X", [GA_NOVALUE]), ("gh api user --method", [GA_NOVALUE]),
                   ("gh api -X GET -X GET user", [GA_TWICE]), ("gh api -X GET -X POST user", [GA_TWICE]),
                   ("gh api -X=GET user", [GA_EQSTART])))

    def test_ga3_fields_and_inputs(self):   # GA3: a field or an input is a write, even with GET
        self.rows([("gh api %s user" % tail, [GA_FIELD]) for tail in (
            "-f x=y", "-F x=y", "--field x=y", "--raw-field x=y", "-fx=y", "-Fx=y", "--field=x=y", "--raw-field=x=y",
            "-X GET -f x=y", "-f x=y -X GET")])
        self.rows([("gh api %s user" % tail, [GA_INPUT]) for tail in ("--input f", "--input -", "--input=f", "-X GET --input f")])
        self.rows((("gh api user -f", [GA_NOVALUE]), ("gh api -f=x=y user", [GA_EQSTART])))

    def test_ga4_merge_endpoint_every_spelling_every_method(self):   # GA4: GET included
        for spelling in GA_MERGE_SPELLINGS:
            for method in ("", "-X GET ", "-X PUT ", "-X POST ", "--method=DELETE ", "-f a=b "):
                with self.subTest(spelling=spelling, method=method):
                    self.assertEqual(gh("gh api %s%s" % (method, spelling)), [GA_MERGE])

    def test_ga5_unquoted_question_mark_is_not_plain(self):   # GA5 (Q1 (a)): the compound line alone, no gh-api line
        for method in ("", "-X GET ", "-X PUT "):
            with self.subTest(method=method):
                self.assertEqual(gh("gh api %srepos/o/r/pulls/1/merge?x=1" % method), [G_COMPOUND % "expansion"])
        self.assertEqual(gh("gh api repos/o/r/pulls/1/merge#f"), [GA_MERGE])   # `#` inside a word is no comment: plain

    def test_ga6_normalisation(self):   # GA6: prefix, query, fragment, repeated and trailing `/`, percent forms, placeholders
        self.rows([("gh api " + endpoint, [GA_MERGE]) for endpoint in (
            "http://h/repos/o/r/pulls/1/merge", "HTTPS://API.GITHUB.COM/repos/o/r/pulls/1/merge", "//repos/o/r/pulls/1/merge",
            "repos//o//r/pulls/1/merge", "repos/o/r/pulls/1/merge/", "'repos/o/r/pulls/1/merge#frag'", "repos/o/r/pulls/1%2fmerge",
            "repos%2Fo%2Fr%2Fpulls%2F1%2Fmerge", "repos/:owner/:repo/pulls/1/merge", "'repos/{owner}/{repo}/pulls/{n}/merge'",
            "'repos/o/r/pulls/1/merge?'", "'repos/o/r/pulls/1/merge/?x=1#f'", "repos/o/r/pulls/1/%6Derge", "repos/o/r/pulls/1/%6derge",
            "'https://api.github.com/repos/o/r/pulls/1/merge?per_page=1'", "ftp://x/repos/o/r/pulls/1/merge")])

    def test_ga7_percent_edge(self):   # GA7 (Q18 (a)): invalid `%` stays literal; decode until stable; bad bytes and controls refused
        self.rows((("gh api 'repos/o/r/pulls/1%zz'", []), ("gh api 'repos/o/r/pulls/1/merge%zz'", []),
                   ("gh api 'repos/o/r/pulls/1/merge%'", []), ("gh api 'repos/o/r/pulls/1/merge%2'", []),
                   ("gh api 'repos/o/r/pulls/1%252Fmerge'", [GA_MERGE]), ("gh api 'repos/o/r/pulls/1%25252Fmerge'", [GA_MERGE]),
                   ("gh api 'repos/o/r/pulls/1%ff'", [GA_DECODE]), ("gh api 'repos/o/r/pulls/1%c3%28'", [GA_DECODE]),
                   ("gh api 'repos/o/r/pulls/1%c3%a9'", []), ("gh api 'repos/o/r/pulls/1/merge%00'", [GA_CHARS]),
                   ("gh api 'repos/o/r/pulls/1%20x'", []), ("gh api 'repos/o/r/pulls/1%c2%a0x'", []),   # space and NBSP are no control characters
                   ("gh api 'repos/o/r/pulls/1%0amerge'", [GA_CHARS]), ("gh api 'repos/o/r/pulls/1%7fmerge'", [GA_CHARS]),
                   ("gh api 'repos/o/r/pulls/1%c2%85'", [GA_CHARS]),
                   ("gh api 'repos/o/r/pulls/1%1f'", [GA_CHARS]), ("gh api 'repos/o/r/pulls/1%c2%80'", [GA_CHARS]),   # CC1, CC4, CC5:
                   ("gh api 'repos/o/r/pulls/1%c2%9f'", [GA_CHARS]),   # the inner ends of [0, 32) and [127, 160) (review 4C F2)
                   ("gh api 'repos/o/r/pulls/1%7e'", []),   # U+007E, the neighbour below 127, is no control character
                   ("gh api 'repos/o/r/pulls/%2e%2e/merge'", [GA_CHARS]), ("gh api 'repos/o/r/pulls/%252e%252e/merge'", [GA_CHARS]),
                   ("gh api 'repos/o/r/pulls/%2E/merge'", [GA_CHARS]), ("gh api 'repos/o/r/pulls/1/merge?%00'", [GA_MERGE])))
        for levels, want in ((16, [GA_MERGE]), (17, [GA_DEEP]), (40, [GA_DEEP])):   # `/` encoded `levels` times: the bound is 16 rounds
            with self.subTest(levels=levels):
                self.assertEqual(gh("gh api 'repos/o/r/pulls/1%%%s2Fmerge'" % ("25" * (levels - 1))), want)

    def test_ga8_pattern_shape(self):   # GA8: exactly six non-empty segments `repos/*/*/pulls/*/merge`
        shapes = ("repos/o/r/pulls/1/merge/x", "repos/o/r/pulls/merge", "repos/o/r/pulls/1/merge-x", "repos/o/r/issues/1/merge",
                  "repos/o/r/pulls//merge", "repositories/1/pulls/1/merge", "api/v3/repos/o/r/pulls/1/merge", "repos/o/r/pulls/1/mergE2",
                  "repos/o/r/pull/1/merge", "repo/o/r/pulls/1/merge")
        self.rows([("gh api " + shape, []) for shape in shapes])
        self.rows([("gh api -X PUT " + shape, [GA_METHOD]) for shape in shapes])
        self.rows((("gh api --hostname h repos/o/r/pulls/1/merge", [GA_MERGE]), ("gh api repos/o/r/pulls/1/merge --hostname h", [GA_MERGE]),
                   ("gh api repos/o/r/pulls/1/merge --zz", [GA_MERGE]), ("gh api --zz repos/o/r/pulls/1/merge", [GA_MERGE]),
                   ("gh api repos/o/r user repos/o/r/pulls/1/merge", [GA_MERGE]), ("gh api --input f repos/o/r/pulls/1/merge", [GA_MERGE])))

    def test_ga9_graphql_reads_pass(self):   # GA9
        self.rows([(command, []) for command in (
            "gh api graphql -f query='query { viewer { login } }'", "gh api graphql --raw-field query='query { viewer { login } }'",
            "gh api /graphql -f query=x", "gh api GRAPHQL -f query=x", "gh api https://api.github.com/graphql -f query=x",
            "gh api -f query=x graphql", "gh api graphql -fquery=x", "gh api graphql --raw-field=query=x", "gh api graphql/ -f query=x",
            "gh api 'graphql?x=1' -f query=x")])

    def test_ga10_graphql_mutation_token(self):   # GA10: the whole token `mutation`, ASCII-folded; a token is a run of [A-Za-z0-9_]
        for text in ("mutation { mergePullRequest(input: {}) { clientMutationId } }", "Mutation { x }", "MUTATION { x }", "mutation{x}",
                     "{mutation}", "# mutation", "query { mutation: viewer { id } }", "mutation-x", "x-mutation", "query {\n mutation { x } }",
                     "a mutation b"):
            with self.subTest(text=text):
                self.assertEqual(gh(gq(text)), [GA_QTOK])
        for text in ("mutations", "submutation", "mutation_x", "x_mutation", "mutation1", "query { viewer { login } }", "", "Mutatio"):
            with self.subTest(text=text):
                self.assertEqual(gh(gq(text)), [])

    def test_ga11_merge_pull_request_token(self):   # GA11
        for text in ("query { mergePullRequest }", "mergepullrequest", "MERGEPULLREQUEST", "mergePullRequest(input: {})",
                     "mergePullRequest-x", "{mergePullRequest}"):
            with self.subTest(text=text):
                self.assertEqual(gh(gq(text)), [GA_QTOK])
        for text in ("x_mergePullRequest", "mergePullRequestX", "merge Pull Request", "mergePullRequest2", "merge_pull_request"):
            with self.subTest(text=text):
                self.assertEqual(gh(gq(text)), [])

    def test_ga12_query_source(self):   # GA12: the query only from `-f`/`--raw-field query=`, exactly one occurrence
        self.rows((("gh api graphql -F query=@file", [GA_QSRC]), ("gh api graphql -F query='query { x }'", [GA_QSRC]),
                   ("gh api graphql -f query=@file", []), ("gh api graphql --field query=x", [GA_QSRC]),
                   ("gh api graphql --input q.json", [GA_INPUT]), ("gh api graphql -f owner=o", [GA_QONE]), ("gh api graphql", [GA_QONE]),
                   ("gh api graphql -f query=", []), ("gh api graphql -f query=a -f query=b", [GA_QONE]),
                   ("gh api graphql -f query=ok -F query=mutation", [GA_QSRC]), ("gh api graphql --raw-field query=x", []),
                   ("gh api graphql --raw-field=query=x", []), ("gh api graphql -f query", [GA_NOEQ]),
                   ("gh api graphql -f query=ok -f query=mutation", [GA_QONE]), ("gh api graphql -f Query=x", [GA_QONE]),
                   ("gh api graphql -f query=mutation", [GA_QTOK]), ("gh api graphql -f owner=mutation -f query=x", []),
                   ("gh api repos/o/r -f query=x", [GA_FIELD])))

    def test_ga13_graphql_beyond_the_query(self):   # GA13 (Q17 (a)): variables pass, no method option, no header
        self.rows((("gh api graphql -f owner=o -f query='query { x }'", []), ("gh api graphql -F n=1 -f query='query { x }'", []),
                   ("gh api graphql -f query=x -X GET", [GA_GQL_METHOD]), ("gh api graphql -f query=x -X POST", [GA_GQL_METHOD]),
                   ("gh api graphql -f query=x -X PUT", [GA_GQL_METHOD]), ("gh api graphql -f query=x --method=GET", [GA_GQL_METHOD]),
                   ("gh api graphql -f query=x -H 'Accept: x'", [GA_OPTION]), ("gh api graphql -f query=x --jq .data", []),
                   ("gh api graphql -f query=x --paginate", []), ("gh api graphql -F n=@f -f query=x", []),
                   ("gh api graphql -f n -f query=x", [GA_NOEQ])))

    def test_ga14_other_options(self):   # GA14 (Q17 (a)): the closed read set; everything else is refused
        self.rows([("gh api repos/o/r " + tail, []) for tail in (
            "--hostname h", "-q .x", "--jq .x", "-t x", "--template x", "--paginate", "--slurp", "-i", "--include", "--silent", "--cache 1h",
            "--verbose", "-q.x", "--jq=.x", "--cache=1h", "--hostname=h", "-q -x")])
        self.rows([("gh api repos/o/r " + tail, [GA_OPTION]) for tail in (
            "-H 'X-HTTP-Method-Override: PUT'", "-H 'Accept: x'", "--header x", "--header=x", "-Hx", "-p x", "--preview x", "--zz", "--",
            "-", "-h", "--help", "--cache-x 1h")])
        self.rows((("gh api repos/o/r --paginate=true", [GA_FLAGVAL]), ("gh api repos/o/r -iq", [GA_FLAGVAL]), ("gh api repos/o/r -ip", [GA_FLAGVAL]),
                   ("gh api repos/o/r -q", [GA_NOVALUE]), ("gh api repos/o/r --hostname", [GA_NOVALUE]),
                   ("gh api repos/o/r -q=.x", [GA_EQSTART]),
                   ("gh api", [GA_ENDPOINTS]), ("gh api repos/o/r user", [GA_ENDPOINTS]), ("gh api --paginate", [GA_ENDPOINTS]),
                   ("gh api ''", [GA_EMPTY]), ("gh api /", [GA_EMPTY]), ("gh api 'https://h'", [GA_EMPTY]), ("gh api '?x=1'", [GA_EMPTY])))

    def test_ga15_not_plain(self):   # GA15, GT2
        self.rows((("gh api repos/o/r/pulls/1/merge && true", [G_COMPOUND % "operator &&"]), ("gh api x | jq .", [G_COMPOUND % "operator |"]),
                   ("gh api x; ls", [G_COMPOUND % "operator ;"]), ("gh api repos/o/r > f", [G_COMPOUND % "redirection"]),
                   ("gh api repos/o/r/pulls/1/merge?x=1", [G_COMPOUND % "expansion"])))

    def test_ga16_line_text(self):   # GA16, CD7: fixed reasons, the endpoint and the values are never echoed
        self.assertEqual(GA_MERGE, "FAIL hook.bash.gh-api: the pull-request merge endpoint is refused with every method; " + WAY)
        marker = "zq9marker"
        for text in ("gh api repos/%s/r/pulls/1/merge" % marker, "gh api -X PUT repos/%s/r" % marker, "gh api -f %s=1 repos/o/r" % marker,
                     "gh api --input %s repos/o/r" % marker, "gh api --%s repos/o/r" % marker, "gh api repos/%s%%00" % marker,
                     "gh api repos/%s/../r" % marker, "gh api repos/%s%%ff" % marker, "gh api repos/o/r %s" % marker,
                     "gh api graphql -f query='mutation %s'" % marker, "gh api graphql -F query=%s" % marker,
                     "gh api graphql -f %s=x" % marker, "gh api repos/o/r -X %s" % marker, "gh api repos/o/r -H %s" % marker):
            with self.subTest(text=text):
                lines = gh(text)
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith("FAIL hook.bash.gh-api: "), lines[0])
                self.assertTrue(lines[0].endswith("; " + WAY), lines[0])
                self.assertNotIn(marker, lines[0])
        reasons = {gh(text)[0] for text in ("gh api -X PUT x", "gh api -f a=b x", "gh api --zz x", "gh api", "gh api x/../y")}
        self.assertEqual(reasons, {GA_METHOD, GA_FIELD, GA_OPTION, GA_ENDPOINTS, GA_CHARS})

    def test_hr9_endpoint_characters(self):   # HR9: dot segments, `%2e%2e`, NUL, invalid UTF-8, a lone `%`, 4096 characters, `./`, `\`
        for endpoint, want in (("repos/o/../pulls/1/merge", [GA_CHARS]), ("repos/o/r/pulls/%2e%2e/merge", [GA_CHARS]),
                               ("'repos/o/r/pulls/1/merge%00'", [GA_CHARS]), ("x" * 4096, []), ("./repos/o/r/pulls/1/merge", [GA_CHARS]),
                               ("'repos\\o\\r\\pulls\\1\\merge'", []), ("'repos/o/r/pulls/1%2Fmerge'", [GA_MERGE]),
                               ("'repos/o/r/pulls/1%252Fmerge'", [GA_MERGE]), ("'repos/o/r/pulls/1%zz'", []),
                               ("'repos/o/r/pulls/1/merge%'", []), ("'%ff'", [GA_DECODE]), ("%", []), ("..", [GA_CHARS]), (".", [GA_CHARS]), ("'x\udc80'", [GA_DECODE]),
                               ("repos/o/r/pulls/1/merge/..", [GA_CHARS]), ("'" + "/" * 4000 + "repos/o/r/pulls/1/merge'", [GA_MERGE]),
                               ("repos/" + "o" * 4096 + "/r/pulls/1/merge", [GA_MERGE]), ("'%" + "00" * 100 + "'", [GA_CHARS])):
            with self.subTest(endpoint=endpoint[:60]):
                self.assertEqual(gl.bounded(lambda: gh("gh api " + endpoint, cfg={}), seconds=30), want)

    def test_hr9_long_percent_runs_are_bounded(self):   # HR9: a long run of `%25` stays linear (the decode is bounded, not repeated per pair)
        self.assertEqual(gl.bounded(lambda: gh("gh api '%" + "25" * 30000 + "'"), seconds=30), [GA_DEEP])   # nested: one level per round
        self.assertEqual(gl.bounded(lambda: gh("gh api '" + "%25" * 30000 + "'"), seconds=30), [])   # side by side: stable after one round
        self.assertEqual(gl.bounded(lambda: gh("gh api '" + "%2f" * 30000 + "x'"), seconds=30), [])
        self.assertEqual(gl.bounded(lambda: gh("gh api '" + "a%zz" * 30000 + "'"), seconds=30), [])

    def test_v1_digits_in_the_pull_number(self):   # V (PC1): 4300 and 4301 digits are text, never converted
        for count in (4300, 4301):
            digits = "9" * count
            with self.subTest(count=count):
                self.assertEqual(gh("gh api repos/o/r/pulls/%s/merge" % digits), [GA_MERGE])
                self.assertEqual(gh("gh api repos/o/r/pulls/%s" % digits), [])
                self.assertEqual(gh("gh api -X PUT repos/o/r/pulls/%s" % digits), [GA_METHOD])
                self.assertEqual(gh(gq("query { pr(number: %s) }" % digits)), [])

    def test_v2_code_points_judged_as_ascii_only(self):   # V: U+017F, U+212A, U+FB06, U+A7C0 (and U+A7C1): the fold is ASCII only
        self.rows((("gh api 'repoſ/o/r/pulls/1/merge'", []), ("gh api 'repos/o/r/pulls/1/Kerge'", []),
                   ("gh api 'repos/o/r/pulﬆ/1/merge'", []), ("gh api 'repos/o/r/pulls/1/mergeꟀ'", []),
                   ("gh api 'repos/K/r/pulls/1/merge'", [GA_MERGE]), ("gh api 'repos/Ꟁ/r/pulls/1/merge'", [GA_MERGE]),
                   ("gh api 'REPOS/ꟁ/r/PULLS/1/MERGE'", [GA_MERGE]),
                   (gq("mergePullRequſt"), []), (gq("mergePullRequeﬆ"), []), (gq("mutatiKon"), []),
                   (gq("ſmutation"), [GA_QTOK]), (gq("ꟀMutationꟁ"), [GA_QTOK]), (gq("mergePullRequestK"), [GA_QTOK]),
                   (gq("KmergePullRequest"), [GA_QTOK]), (gq("ﬆ MUTATION"), [GA_QTOK])))

    def test_v3_a_base_exception_is_not_swallowed(self):   # V: a BaseException stand-in (BaseExceptionGroup on 3.11+) propagates
        import builtins

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in")]
        if hasattr(builtins, "BaseExceptionGroup"):
            raisers.append(builtins.BaseExceptionGroup("g", [KeyboardInterrupt()]))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(gl.bp.urllib.parse, "unquote_to_bytes", side_effect=exc):
                    with self.assertRaises(type(exc)):
                        gh("gh api repos/o/r")

    def test_actor_independent(self):   # WH8 for the api rule: the same lines for every actor key
        for key in ("session", "a1", "a2"):
            with self.subTest(key=key):
                self.assertEqual(gh("gh api repos/o/r/pulls/1/merge", agent_key=key), [GA_MERGE])
                self.assertEqual(gh("gh api repos/o/r/pulls/1", agent_key=key), [])


# D9 (stream-common lines 72 and 79): the endpoint name comparison over the product prefix x case x encoding x suffix x shape x
# method. The traversal order is shuffled with the recorded seed; `D9_REFERENCE` is the reference normaliser, written from ruling
# (3b) and O6b with regular expressions (the production helper is a loop over `urllib.parse.unquote_to_bytes`), ASCII only.
D9_SEED = 20261212
D9_PREFIXES = ("", "/", "//", "http://h/", "https://api.github.com/", "HTTPS://API.GITHUB.COM/")
D9_CASES = ("as is", "upper", "mixed")
D9_ENCODINGS = (("/", None), ("%2F", "%{:02X}"), ("%2f", "%{:02x}"), ("%252F", "%25{:02X}"))   # the form of each `/`, of one letter
D9_SUFFIXES = ("", "/", "?x=1", "#f")
D9_SHAPES = (("repos", "o", "r", "pulls", "1", "merge"), ("repos", "o", "r", "pulls", "merge"),
             ("repos", "o", "r", "pulls", "1", "merge", "x"), ("repos", "o", "r", "pulls", "1", "merge-x"),
             ("repos", "o", "r", "issues", "1", "merge"), ("repos", "o", "", "pulls", "1", "merge"))
D9_METHODS = ("", "-X GET", "-X PUT")
D9_PRODUCT = len(D9_PREFIXES) * len(D9_CASES) * len(D9_ENCODINGS) * len(D9_SUFFIXES) * len(D9_SHAPES) * len(D9_METHODS)


def d9_reference(raw):
    """The merge verdict of ``raw`` by ruling (3b) and O6b: cut at `?` or `#`, drop a ``scheme://host`` prefix, decode ``%XX`` until
    stable, collapse `/`, ASCII-fold; six non-empty segments ``repos/*/*/pulls/*/merge``."""
    text = re.split(r"[?#]", raw, maxsplit=1)[0]
    text = re.sub(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/]*", "", text)
    while True:
        nxt = re.sub(r"%([0-9A-Fa-f]{2})", lambda found: chr(int(found.group(1), 16)), text)
        if nxt == text:
            break
        text = nxt
    segments = [part for part in text.lower().split("/") if part]
    return len(segments) == 6 and segments[0] == "repos" and segments[3] == "pulls" and segments[5] == "merge"


def d9_members():
    """Every member of the product as ``(command, want)``; the unbuildable ones (none: the endpoint is always one single-quoted
    word and no member needs a character the shell cannot carry) are dropped by ``buildable``."""
    rng = random.Random(D9_SEED)
    members = []
    for prefix, case, (slash, letter), suffix, shape, method in itertools.product(
            D9_PREFIXES, D9_CASES, D9_ENCODINGS, D9_SUFFIXES, D9_SHAPES, D9_METHODS):
        segments = list(shape)
        if case == "upper":
            segments = [seg.upper() for seg in segments]
        elif case == "mixed":
            segments = [seg.upper() if rng.random() < 0.5 else seg.lower() for seg in segments]
        if letter is not None:
            segments[-1] = letter.format(ord(segments[-1][0])) + segments[-1][1:]
        endpoint = prefix + slash.join(segments) + suffix
        if not buildable(endpoint):
            continue
        want = [GA_MERGE] if d9_reference(endpoint) else ([GA_METHOD] if method == "-X PUT" else [])
        members.append(("gh api %s'%s'" % (method + " " if method else "", endpoint), want))
    rng.shuffle(members)
    return members


def buildable(endpoint):
    return "'" not in endpoint   # the endpoint is one single-quoted word


class GhApiGeneratedTest(unittest.TestCase):
    """D9: one generated test over the whole product, both interpreters (the runner runs the module on each)."""

    def test_d9_endpoint_name_comparison(self):
        members = d9_members()
        self.assertEqual(D9_PRODUCT, 5184)
        self.assertEqual(len(members), D9_PRODUCT)   # nothing was filtered out
        pol = gl.pol(cfg={})
        wrong = []
        for command, want in members:
            got = gl.bp.gh_refusals(command, pol)
            if got != want:
                wrong.append((command, want, got))
        self.assertEqual(wrong[:5], [])
        for line in (GA_MERGE, GA_METHOD):   # each expected verdict occurs (the oracle is not constant)
            self.assertTrue(any(want == [line] for _command, want in members), line)
        self.assertTrue(any(want == [] for _command, want in members))


class GhApiHookTest(ActorCase):
    """WH: a passing GA1 command and a refused GA4 command through the production hook, each for the three actors."""

    def want(self, *lines):
        return "".join(line + "\n" for line in lines)

    def test_wh_passing_reads_print_no_line(self):   # GA1, GA9, GA12-GA14 members
        for command in ("gh api repos/o/r/pulls/1", "gh api -X GET repos/o/r/pulls/1", "gh api user",
                        "gh api graphql -f query='query { viewer { login } }'", "gh api repos/o/r --jq .name --paginate",
                        "cd %s && gh api repos/o/r" % self.R, "env gh api user"):
            for actor in self.actors():
                with self.subTest(command=command, actor=actor[0]):
                    self.passes(self.run_actor(command, actor), command)

    def test_wh_merge_endpoint_exit_2_for_every_actor(self):   # GA4, GA16: every method, every actor
        for command in ("gh api repos/o/r/pulls/1/merge", "gh api -X GET repos/o/r/pulls/1/merge", "gh api -X PUT repos/o/r/pulls/1/merge",
                        "gh api 'repos/O/R/PULLS/1/MERGE?x=1'", "gh api https://api.github.com/repos/o/r/pulls/1%2Fmerge",
                        "gh api //repos/o/r/pulls/1/merge/"):
            self.exact(command, lambda actor: self.want(GA_MERGE))

    def test_wh_refused_writes_and_mutations(self):   # GA2, GA3, GA10, GA14
        for command, line in (("gh api -X POST repos/o/r/issues/1/comments", GA_METHOD), ("gh api repos/o/r -f body=x", GA_FIELD),
                              ("gh api graphql -f query='mutation { x }'", GA_QTOK), ("gh api repos/o/r -H 'X: y'", GA_OPTION),
                              ("gh api repos/o/r/pulls/../1", GA_CHARS), ("gh api", GA_ENDPOINTS)):
            with self.subTest(command=command):
                self.exact(command, lambda actor, line=line: self.want(line))

    def test_wh_ga5_unquoted_question_mark_gives_the_compound_line_alone(self):   # GA5 (Q1 (a))
        self.exact("gh api repos/o/r/pulls/1/merge?x=1", lambda actor: self.want(G_COMPOUND % "expansion"))

    def test_wh_cc1_cc6_control_range_ends_and_v2(self):   # CC1-CC6 (review 4C F2): both sides of each end of [0, 32) and [127, 160);
        # V2: U+A7C0 and U+061D are unassigned (Cn) in 3.9's Unicode 13.0 and assigned in 3.13's 15.1: no category is read
        for tail, line in (("%1f", GA_CHARS), ("%20", None), ("%7e", None), ("%7f", GA_CHARS), ("%c2%80", GA_CHARS), ("%c2%9f", GA_CHARS),
                           ("%c2%a0", None), ("%ea%9f%80", None), ("%d8%9d", None)):
            with self.subTest(tail=tail):
                r = self.B("gh api 'repos/o/r/pulls/1%s'" % tail, timeout=HOOK_BOUND)
                if line is None:
                    self.passes(r, tail)
                else:
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(line)))
        for text, line in (("gh api 'repos/Ꟁ/r/pulls/1/merge'", GA_MERGE), ("gh api 'repos/o/r/pulls/1/؝merge'", None)):
            with self.subTest(text=text):
                r = self.B(text, timeout=HOOK_BOUND)
                if line is None:
                    self.passes(r, text)
                else:
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(line)))


# ---- F-20261210-yvhk: the bound agent's ref list reaches the action writes of WRITE_ACTIONS (and the two read-unless
# subcommands that are no action write) on a worktree switched away from the recorded branch.
YV_FORMS = tuple((sub, action) for sub, actions in sorted(gl.bp.WRITE_ACTIONS.items()) for action in actions)
YV_COUNT = 34   # by hand from the literal: notes 7, reflog 3, remote 7, bisect 9, maintenance 1, submodule 5, scalar 1, hook 1
YV_UNLESS = (("refs", "migrate"), ("svn", "dcommit"), ("bisect", "slow HEAD"))   # `WRITE_UNLESS` forms: any word that is no read-only one
YV_READS = ("notes list", "reflog show", "remote -v", "bisect log", "submodule status", "refs verify", "svn info", "maintenance",
            "hook", "scalar", "status")


class YvhkHookTest(HookCase):
    """``W`` is a worktree on ``p/s/g``; the agent ``a1`` is bound to it with the record ``p/s/g``; the form is run after the
    worktree was switched to ``other`` (a switch outside the hook)."""

    def setUp(self):
        super().setUp()
        self.W = self.worktree("W", "-b", "p/s/g")
        git(self.R, "branch", "other")

    def ragent(self, worktree, rec):
        fields = self.agent(worktree, record=False)
        with session.locked(self.env, "sess-1") as st:
            session.add_dispatch(st, session.prompt_sha("brief %d" % self.nproj), "implementer", 1, "session", worktree, rec)
        fields["agent_type"] = "implementer"
        return fields

    def away(self, command):
        git(self.W, "switch", "-q", "other")
        return self.B(command, cwd=self.W, agent=self.ragent(self.W, "p/s/g"), timeout=HOOK_BOUND)

    def assert_ref_refused(self, command):
        r = self.away(command)
        self.assertEqual(r.returncode, 2, (command, r.stderr))
        self.assertIn(ref_line("p/s/g"), r.stderr, command)
        self.assertEqual(r.stdout, "")

    def test_yv_the_literal_has_the_counted_forms(self):   # the generator reads WRITE_ACTIONS; the count and the subcommands are pinned by hand
        self.assertEqual(len(YV_FORMS), YV_COUNT)
        self.assertEqual(sorted({sub for sub, _action in YV_FORMS}),
                         ["bisect", "hook", "maintenance", "notes", "reflog", "remote", "scalar", "submodule"])
        self.assertEqual(len(set(YV_FORMS)), YV_COUNT)

    def test_yv_on_the_recorded_branch_no_form_is_refused_by_the_list(self):   # contradiction: only the switch makes the list refuse
        agent = self.ragent(self.W, "p/s/g")
        for sub, action in YV_FORMS + YV_UNLESS:
            with self.subTest(sub=sub, action=action):
                r = self.B("git %s %s" % (sub, action), cwd=self.W, agent=agent, timeout=HOOK_BOUND)
                self.assertNotIn("hook.bash.ref", r.stderr)

    def test_yv_the_session_is_not_limited(self):   # RF1: the main session is not limited by the ref list
        git(self.W, "switch", "-q", "other")
        for sub, action in YV_FORMS[:8] + YV_UNLESS:
            with self.subTest(sub=sub, action=action):
                r = self.B("git %s %s" % (sub, action), cwd=self.W, timeout=HOOK_BOUND)
                self.assertNotIn("hook.bash.ref", r.stderr)

    def test_yv_unless_forms_refused_when_switched_away(self):   # the WRITE_UNLESS subcommands: the same class (a write by `is_git_write`)
        for sub, action in YV_UNLESS:
            with self.subTest(sub=sub, action=action):
                self.assert_ref_refused("git %s %s" % (sub, action))
                git(self.W, "switch", "-q", "p/s/g")   # back for the next member

    def test_yv_reads_pass_the_list_when_switched_away(self):   # a read form of the same subcommands is no write
        git(self.W, "switch", "-q", "other")
        agent = self.ragent(self.W, "p/s/g")
        for command in YV_READS:
            with self.subTest(command=command):
                r = self.B("git " + command, cwd=self.W, agent=agent, timeout=HOOK_BOUND)
                self.assertNotIn("hook.bash.ref", r.stderr)

    def test_yv_recorded_empty_refuses_every_form(self):   # RF4 for an action write: a recorded "" is never the checked-out branch
        agent = self.ragent(self.W, "")
        for sub, action in YV_FORMS[:6]:
            with self.subTest(sub=sub, action=action):
                r = self.B("git %s %s" % (sub, action), cwd=self.W, agent=agent, timeout=HOOK_BOUND)
                self.assertEqual(r.returncode, 2)
                self.assertIn(REF_NONE, r.stderr)


def _yv_test(sub, action):
    def test(self):
        self.assert_ref_refused("git %s %s" % (sub, action))
    test.__doc__ = "F-20261210-yvhk: `git %s %s` by the bound agent on a switched-away worktree" % (sub, action)
    return test


for _sub, _action in YV_FORMS:
    setattr(YvhkHookTest, "test_yv_form_%s_%s" % (_sub, _action.replace("-", "_")), _yv_test(_sub, _action))


class YvhkLibraryTest(gl.RefListCase):
    """The library side of yvhk: ``ref_refusals`` on a policy whose worktree is switched away."""

    def test_forms_refused_when_switched_away_and_passing_when_not(self):
        for sub, action in YV_FORMS + YV_UNLESS:
            text = "git %s %s" % (sub, action)
            with self.subTest(text=text):
                self.on("p/s/g")
                self.assertEqual(self.ref(text, rec="p/s/g"), [])
                self.on("other")
                self.assertEqual(self.ref(text, rec="p/s/g"), [gl.L_REF % "p/s/g"])
                self.assertEqual(self.ref(text, rec=""), [gl.L_REF_NONE])
                self.assertEqual(self.ref(text, agent="session", rec="p/s/g"), [])

    def test_ref_words_hold_every_action_subcommand(self):
        for sub in gl.bp.WRITE_ACTIONS:
            self.assertIn(sub, gl.bp.REF_WORDS)
        for sub in gl.bp.WRITE_UNLESS:
            self.assertIn(sub, gl.bp.REF_WORDS)
        self.assertEqual(len(set(gl.bp.REF_WORDS)), len(gl.bp.REF_WORDS))


# ---- Task 3b.3 part 1c-B, `gh pr merge` (plan :3789, oracle O6a; T3 rows GM1-GM17, GT7, V, WH; R2 section 5). Expected lines are
# written by hand from the rows (the reasons are the constants G_HOST ... G_CONFIG above). The shape: `gh pr merge [<sel>] --merge
# --match-head-commit <SHA40> [--delete-branch|-d] [--subject|-t x] [--body|-b x] [--body-file|-F x] [--repo|-R x]` in
# controller mode, every option at most once, `=` only for the sha, no cluster, exact case, at most one selector.
def mm(*words):
    """A ``gh pr merge`` command with the given words (the two required options are NOT added)."""
    return " ".join(("gh", "pr", "merge") + words)


MM_OK = (" --merge --match-head-commit " + SHA40).strip()   # the required options
SHA_BAD = (   # GM6: each is no 40-character lowercase hex sha (the row's members, written out)
    SHA40[:39], SHA40 + "8", SHA40.upper(), "0123456789ABCDEF0123456789abcdef01234567", SHA40[:39] + "g", SHA40 + SHA40[:24],
    "''", "HEAD", "abc1234", "' " + SHA40[:39] + "'", "'" + SHA40[:39] + " '", "0x" + SHA40[:38], "'" + SHA40 + "\n'",
    "9" * 4300, "9" * 4301, "'" + SHA40[:39] + "K'", "'" + SHA40[:39] + "Ꟁ'", "'" + SHA40[:39] + "ａ'",
    "'" + SHA40[:39] + "١'", "'" + SHA40[:20] + "K" + SHA40[21:] + "'")   # non-ASCII text is plain only inside quotes


class GhMergeListTest(unittest.TestCase):
    """The library list for ``gh pr merge`` (tb rows): ``gl.pol`` policies in controller mode, no repository; a git call, a state
    read is a failure. A refused row's line never holds a word of the command (the values are never echoed)."""

    def setUp(self):
        patcher = mock.patch.object(gitinfo, "_run", side_effect=AssertionError("git read"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def rows(self, rows, **kw):
        kw.setdefault("cfg", CTRL)
        for text, want in rows:
            with self.subTest(text=text[:90]):
                got = gh(text, **kw)
                self.assertEqual(got, want)
                for word in text.split():
                    if len(word) >= 3 and not word.startswith("-") and word not in ("gh", "pr", "merge", "create"):   # L2.2: the `gh pr create` lines name their own command
                        self.assertFalse(any(word.strip("'\"") in line for line in got), word[:30])

    def test_gm1_controller_both_flags(self):   # GM1, GM9 (a selector between options and after all), GT4
        # `#7` as a selector must be quoted: an unquoted `#7` starts a shell comment (the text is not plain: the compound line)
        self.rows(((mm("#7", "--merge", "--match-head-commit", SHA40), [G_COMPOUND % "comment"]),))
        sels = ("7", "'#7'", "https://github.com/o/r/pull/7", "feat-x", "o:feat", "9" * 4300, "9" * 4301)
        self.rows([(mm(*words), []) for words in (
            ("--merge", "--match-head-commit", SHA40), ("--match-head-commit", SHA40, "--merge"),
            ("-m", "--match-head-commit", SHA40), ("--match-head-commit=" + SHA40, "--merge"))])
        self.rows([(mm(s, "--merge", "--match-head-commit", SHA40), []) for s in sels])
        self.rows([(mm("--merge", s, "--match-head-commit", SHA40), []) for s in sels])   # between the options
        self.rows([(mm("--merge", "--match-head-commit", SHA40, s), []) for s in sels])   # after all
        self.rows([(mm("--match-head-commit", SHA40, s, "-m", "-d", "-R", "o/r"), []) for s in sels])

    def test_gm2_host_mode(self):   # GM2: one line, the host one, whatever else the words hold
        host = dict(cfg={"merge": {"mode": "host"}})
        self.rows(((G_MERGE_CMD, [G_HOST]), (mm("--admin"), [G_HOST]), (mm(), [G_HOST]), (mm("7", "8", "--merge", "--merge"), [G_HOST]),
                   (mm("--merge", "--match-head-commit", SHA40[:39]), [G_HOST])), **host)

    def test_gm3_short_merge(self):   # GM3
        self.rows(((mm("7", "-m", "--match-head-commit", SHA40), []), (mm("-m", "--match-head-commit=" + SHA40), []),
                   (mm("7", "-m", "--merge", "--match-head-commit", SHA40), [G_OTHER])))   # `-m --merge`: GM10

    def test_gm4_equals_forms(self):   # GM4: `=` only for the sha
        self.rows(((mm("--merge", "--match-head-commit=" + SHA40), []),
                   (mm("--merge=true", "--match-head-commit", SHA40), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "--subject=x"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "--body=x"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "--repo=o/r"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "--body-file=f"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "--delete-branch=true"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit", SHA40, "-m=true"), [G_OTHER]),
                   (mm("--merge", "--match-head-commit="), [G_REQUIRED]),
                   (mm("--merge", "--match-head-commit=" + SHA40[:39]), [G_REQUIRED]),
                   (mm("--merge", "--match-head-commit=" + SHA40, "--match-head-commit", SHA40), [G_REQUIRED]),
                   (mm("--merge", "--match-head-commitx", SHA40), [G_OTHER])))   # another option that starts with it

    def test_gm5_flags_missing(self):   # GM5
        self.rows(((mm("7"), [G_REQUIRED]), (mm(), [G_REQUIRED]), (mm("7", "--match-head-commit", SHA40), [G_REQUIRED]),
                   (mm("7", "--merge"), [G_REQUIRED]), (mm("7", "-m"), [G_REQUIRED]), (mm("7", "--delete-branch"), [G_REQUIRED]),
                   (mm("7", "--merge", "--match-head-commit"), [G_REQUIRED]),   # the sha flag last with no value
                   (mm("7", "--match-head-commit"), [G_REQUIRED]),
                   (mm("7", "--match-head-commit", "--merge"), [G_REQUIRED]),   # its value is `--merge`: the merge flag is missing too
                   (mm("7", "--merge", "--match-head-commit", "--delete-branch"), [G_REQUIRED])))

    def test_gm6_sha_shapes(self):   # GM6: only 40 lowercase hex passes (a full match, ASCII only); the value is never echoed
        self.rows([(mm("7", "--merge", "--match-head-commit", sha), [G_REQUIRED]) for sha in SHA_BAD])
        self.rows([(mm("7", "--merge", "--match-head-commit=" + sha), [G_REQUIRED]) for sha in SHA_BAD if " " not in sha])
        self.rows(((mm("7", "--merge", "--match-head-commit", "0" * 40), []), (mm("7", "--merge", "--match-head-commit", "f" * 40), []),
                   (mm("7", "--merge", "--match-head-commit", "'" + SHA40 + "'"), [])))   # quotes are removed by the scan

    def test_gm7_extra_options(self):   # GM7
        for extra in (("--admin",), ("--auto",), ("--squash",), ("-s",), ("--rebase",), ("-r",), ("--disable-auto",),
                      ("--author-email", "x"), ("-A", "x"), ("--help",), ("-h",), ("--zz",), ("-z",), ("-",), ("--",)):
            self.rows(((mm(*(extra + ("--merge", "--match-head-commit", SHA40))), [G_OTHER]),
                       (mm("--merge", "--match-head-commit", SHA40, *extra), [G_OTHER])))

    def test_gm8_permitted_extras(self):   # GM8: each extra, and all together; a value option needs its value
        extras = (("--delete-branch",), ("-d",), ("--subject", "x"), ("-t", "x"), ("--body", "x"), ("-b", "x"), ("--body-file", "f"),
                  ("-F", "f"), ("--repo", "o/r"), ("-R", "o/r"))
        self.rows([(mm("7", "--merge", "--match-head-commit", SHA40, *extra), []) for extra in extras])
        self.rows([(mm(*(extra + ("--merge", "--match-head-commit", SHA40))), []) for extra in extras])
        self.rows(((mm("7", "--merge", "--match-head-commit", SHA40, "--delete-branch", "--subject", "s", "--body", "b", "--body-file", "f",
                       "--repo", "o/r"), []),
                   (mm("-R", "o/r", "-t", "s", "-b", "b", "-F", "f", "-d", "-m", "--match-head-commit", SHA40, "7"), []),
                   (mm("7", "--merge", "--match-head-commit", SHA40, "--subject"), [G_OTHER]),
                   (mm("7", "--merge", "--match-head-commit", SHA40, "-t"), [G_OTHER]),
                   (mm("7", "--merge", "--match-head-commit", SHA40, "--repo"), [G_OTHER]),
                   (mm("7", "--merge", "--match-head-commit", SHA40, "-F"), [G_OTHER])))

    def test_gm9_selectors(self):   # GM9: at most one; `-x` is an option; digits are text
        self.rows(((mm("7", "8", "--merge", "--match-head-commit", SHA40), [G_SELECTOR]),
                   (mm("7", "--merge", "8", "--match-head-commit", SHA40), [G_SELECTOR]),
                   (mm("--merge", "--match-head-commit", SHA40, "7", "8"), [G_SELECTOR]),
                   (mm("9" * 4300, "9" * 4301, "--merge", "--match-head-commit", SHA40), [G_SELECTOR]),
                   (mm("-x", "--merge", "--match-head-commit", SHA40), [G_OTHER]),
                   (mm("7", "-x", "--merge", "--match-head-commit", SHA40), [G_OTHER]),
                   (mm("''", "--merge", "--match-head-commit", SHA40), [G_SELECTOR]),   # an empty selector: refused (unstated shape)
                   (mm("7", "''", "--merge", "--match-head-commit", SHA40), [G_SELECTOR]),
                   (mm("7", "--merge", "--match-head-commit", SHA40, "--subject", "8"), [])))   # `8` is the subject's value

    def test_gm10_repeats(self):   # GM10: a repeat is another, unlisted argument
        flags = ("--merge", "--match-head-commit", SHA40)
        self.rows(((mm("--merge", *flags), [G_OTHER]), (mm("-m", *flags), [G_OTHER]), (mm(*flags, "-m"), [G_OTHER]),
                   (mm(*flags, "--match-head-commit", SHA40), [G_REQUIRED]),
                   (mm(*flags, "--match-head-commit", "''"), [G_REQUIRED]),   # a later empty value cannot replace the pinned sha
                   (mm("--match-head-commit", "''", *flags), [G_REQUIRED]),
                   (mm(*flags, "--match-head-commit=" + SHA40), [G_REQUIRED]),
                   (mm(*flags, "-d", "-d"), [G_OTHER]), (mm(*flags, "-d", "--delete-branch"), [G_OTHER]),
                   (mm(*flags, "--subject", "a", "--subject", "b"), [G_OTHER]), (mm(*flags, "-t", "a", "--subject", "b"), [G_OTHER]),
                   (mm(*flags, "--body", "a", "-b", "b"), [G_OTHER]), (mm(*flags, "-F", "a", "--body-file", "b"), [G_OTHER]),
                   (mm(*flags, "-R", "a", "--repo", "b"), [G_OTHER]),
                   (mm(*flags, "--body", "a", "--body-file", "b"), [])))   # two different names

    def test_gm11_option_values(self):   # GM11: the word after a value option is its value, whatever it starts with
        flags = ("--merge", "--match-head-commit", SHA40)
        self.rows(((mm(*flags, "--subject", "--admin"), []), (mm(*flags, "-t", "-x"), []), (mm(*flags, "-F", "-"), []),
                   (mm(*flags, "-b", "''"), []), (mm(*flags, "--repo", "--merge"), []),   # `--merge` here is the value of `--repo`, no repeat
                   (mm("--subject", "--merge", "--match-head-commit", SHA40), [G_REQUIRED]),   # `--merge` is the value: no merge flag
                   (mm("--merge", "--subject", "--match-head-commit", SHA40), [G_REQUIRED])))   # the flag is the value: no sha

    def test_gm12_clusters_and_attached_shorts(self):   # GM12
        flags = ("--merge", "--match-head-commit", SHA40)
        for word in ("-md", "-dm", "-mdt", "-tx", "-bx", "-Ff", "-Ro/r", "-mm", "-md=x"):
            self.rows(((mm(*flags, word), [G_OTHER]), (mm(*flags, word, "x"), [G_OTHER]), (mm(word, "--match-head-commit", SHA40), [G_OTHER])))

    def test_gm13_subcommand_exact(self):   # GM13: the words are equal and in the exact case
        self.rows(((mm("7", "--merge", "--match-head-commit", SHA40).replace("pr merge", "pr  merge"), []),
                   ("gh pr  merge 7", [G_REQUIRED]), ("gh pr merge-x 7 --admin", []), ("gh pr Merge 7 --admin", []),
                   ("gh PR merge 7 --admin", []), ("gh pr merge 7 --MERGE --match-head-commit " + SHA40, [G_OTHER]),
                   ("gh pr merge 7 --merge --Match-Head-Commit " + SHA40, [G_OTHER]), ("gh pr merge 7 -M --match-head-commit " + SHA40, [G_OTHER])))

    def test_gm14_compound(self):   # GM14: the read-back is its own command
        read = "gh pr view 7 --json number,headRefOid,mergeCommit,mergedAt,mergedBy"
        self.rows(((G_MERGE_CMD + " && " + read, [G_COMPOUND % "operator &&"]), (G_MERGE_CMD + "; " + read, [G_COMPOUND % "operator ;"]),
                   (G_MERGE_CMD + " | cat", [G_COMPOUND % "operator |"]), (read, [])))

    def test_gm15_mode_values(self):   # GM15
        self.rows(((G_MERGE_CMD, []),), cfg={"merge": {"mode": "controller"}})
        self.rows(((G_MERGE_CMD, [G_HOST]),), cfg={"merge": {"mode": "host"}})
        for mode, reason in (("Controller", "must be one of host, controller"), ("HOST", "must be one of host, controller"),
                             ("other", "must be one of host, controller"), ("", "must be a non-empty string"),
                             (None, "must be a non-empty string"), (1, "must be a non-empty string")):
            with self.subTest(mode=mode):   # an invalid mode is a GateError of `agent_may_merge`: a refusal, never True
                self.rows(((G_MERGE_CMD, [G_CONFIG % ("cfg: merge.mode " + reason)]),), cfg={"merge": {"mode": mode}})

    def test_gm16_other_pr_subcommands_pass(self):   # GM16: whatever the mode or the config
        texts = ("gh pr view 7 --json number,headRefOid,mergeCommit,mergedAt,mergedBy", "gh pr comment 7 -b x",
                 "gh pr checks 7", "gh pr close 7", "gh pr ready 7", "gh pr edit 7 --base main", "gh pr review --approve",
                 "gh pr list --search merge", "gh pr diff 7", "gh pr status")
        for kw in (dict(cfg=CTRL), dict(cfg={"merge": {"mode": "host"}}), dict(cfg=None, cfg_error="broken"), dict(cfg={})):
            # L2.2: `gh pr create` is no longer a pass; its own line (no body file) comes whatever the config says
            self.rows([(text, []) for text in texts] + [("gh pr create", [G_PR_COUNT])], **kw)

    def test_gm17_every_actor_gets_the_same_lines(self):   # GM17
        for key in ("session", "a1", "a2"):
            self.rows(((G_MERGE_CMD, []), (mm("--admin"), [G_OTHER]), (mm("7"), [G_REQUIRED])), agent_key=key)

    def test_gt7_the_config_is_read_for_pr_merge_only(self):   # GT7: nothing else calls `agent_may_merge`
        with mock.patch.object(gl.bp, "agent_may_merge", side_effect=AssertionError("config read")):
            for text, want in (("gh repo sync", [G_SYNC]), ("gh alias set a b", [G_ALIAS]), ("gh api x", []), ("gh pr view 7", []),
                               ("gh pr merge-x 7", []), ("echo gh pr merge 7", [G_NOT_GH]), (G_MERGE_CMD + " && ls", [G_COMPOUND % "operator &&"]),
                               ("gh --repo o/r pr merge 7", [G_OPTION])):
                with self.subTest(text=text):
                    self.assertEqual(gh(text), want)
        with mock.patch.object(gl.bp, "agent_may_merge", return_value=True) as called:
            self.assertEqual(gh(G_MERGE_CMD, cfg=CTRL), [])
        called.assert_called_once_with(CTRL)

    def test_gt7_config_reason_is_one_line(self):   # GT7: the config's text is made safe (one line)
        got = gh(G_MERGE_CMD, cfg=None, cfg_error="bad\nline\\x")
        self.assertEqual(got, [G_CONFIG % "bad\\nline\\\\x"])
        # a cfg that is not None but invalid reports the GateError's text, not a stale cfg_error
        self.assertEqual(gh(G_MERGE_CMD, cfg={}, cfg_error="stale"), [G_CONFIG % "cfg: merge.mode is missing"])

    def test_d8_exact_types(self):   # D8 (R2 section 5): `text` and `p` exact; a refused argument runs nothing
        class P2(gl.bp.Policy):
            pass
        good = gl.pol(cfg=CTRL)
        for bad in (gl._StrSub(G_MERGE_CMD), G_MERGE_CMD.encode(), None, 7, [G_MERGE_CMD]):
            with self.subTest(text=type(bad).__name__):
                with mock.patch.object(gl.bp, "agent_may_merge", side_effect=AssertionError("config")), \
                        mock.patch.object(gl.bp.shellscan, "scan", side_effect=AssertionError("scan")):
                    with self.assertRaises(TypeError):
                        gl.bp.gh_refusals(bad, good)
        for bad in (None, {}, object(), gl.types_ns(good),
                    P2(**{f.name: getattr(good, f.name) for f in gl.bp.dataclasses.fields(good)})):
            with self.subTest(p=type(bad).__name__):
                with self.assertRaises(TypeError):
                    gl.bp.gh_refusals(G_MERGE_CMD, bad)
        class D(dict):
            pass
        with self.assertRaises(TypeError):
            gl.pol(cfg=D(CTRL))   # a dict subclass could answer `agent_may_merge` with overridden keys
        with self.assertRaises(TypeError):
            gl.pol(cfg=None, cfg_error=gl._StrSub("x"))
        for text in (G_MERGE_CMD, mm("--admin"), mm()):
            got = gh(text)
            self.assertIs(type(got), list)
            self.assertTrue(all(type(line) is str for line in got))
        self.assertEqual([name for name in ("merge_line", "merge_args_reason", "sha40") if hasattr(gl.bp, name)], [])   # helpers are private

    def test_v1_digits_and_the_word_limit(self):   # V1a-V1d: a number is text on both interpreters
        for count in (4300, 4301):
            digits = "9" * count
            self.rows(((mm(digits, "--merge", "--match-head-commit", SHA40), []),
                       (mm("7", "--merge", "--match-head-commit", digits), [G_REQUIRED]),
                       (mm("7", "--merge", "--match-head-commit=" + digits), [G_REQUIRED]),
                       (mm("7", "--merge", "--match-head-commit", SHA40, "--subject", digits), [])))

    def test_v2_code_points_are_judged_as_ascii(self):   # V2: U+A7C0 (Cn on 3.9, Lu on 3.13), U+212A, U+017F, fullwidth and Arabic-Indic digits
        flags = ("--merge", "--match-head-commit", SHA40)
        for ch in ("Ꟁ", "ꟁ", "K", "ſ", "ﬆ", "ａ", "١"):
            q = "'" + ch + "'"   # non-ASCII text is plain only inside quotes
            self.rows(((mm(q, *flags), []), (mm(*flags, "--subject", q), []), (mm(*flags, "--subject", "'x" + ch + "'"), []),
                       (mm("7", "--merge", "--match-head-commit", "'" + SHA40[:39] + ch + "'"), [G_REQUIRED]),
                       (mm("7", "--merge", "--match-head-commit='" + ch + SHA40[1:] + "'"), [G_REQUIRED]),
                       (mm("7", "--merge", "--match-head-commit", "'" + ch * 40 + "'"), [G_REQUIRED]),
                       (mm("'" + ch + "-m'", *flags), []), (mm("'-" + ch + "'", *flags), [G_OTHER])))   # a selector that holds the letter; an option of it

    def test_v3_a_base_exception_is_not_swallowed(self):   # V3: BaseException, BaseExceptionGroup (3.11+) and a non-GateError propagate
        import builtins

        class Stand(BaseException):
            pass
        raisers = [Stand("stand-in"), ValueError("not a GateError")]
        if hasattr(builtins, "BaseExceptionGroup"):
            raisers.append(builtins.BaseExceptionGroup("g", [KeyboardInterrupt()]))
        for exc in raisers:
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(gl.bp, "agent_may_merge", side_effect=exc):
                    with self.assertRaises(type(exc)):
                        gh(G_MERGE_CMD, cfg=CTRL)
                with mock.patch.object(gl.bp.shellscan, "scan", side_effect=exc):
                    with self.assertRaises(type(exc)):
                        gh(G_MERGE_CMD, cfg=CTRL)

    def test_long_input_is_linear(self):   # C4-1: 10**5 words after the sha
        many = " ".join("w" * 3 for _ in range(10 ** 5))
        self.assertEqual(gl.bounded(lambda: gh(G_MERGE_CMD + " 7 " + many, cfg=CTRL), seconds=60), [G_SELECTOR])
        self.assertEqual(gl.bounded(lambda: gh(G_MERGE_CMD + " -d " * 5000, cfg=CTRL), seconds=60), [G_OTHER])
        self.assertEqual(gl.bounded(lambda: gh(mm("--merge", "--match-head-commit", SHA40, "--subject", many), cfg=CTRL), seconds=60), [G_SELECTOR])


class GhMergeHookTest(ActorCase):
    """``gh pr merge`` through the production hook (th rows) in a repository whose config sets ``merge.mode: controller``; each
    member for the three actors where the row says so (GM17); the host default is pinned in ``GhHookTest``."""

    def setUp(self):
        super().setUp()
        self.config(controller=True)

    def config(self, controller=True, mode=None):
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "echo ran >> %s" % self.marker}
        cfg["merge"] = {"mode": mode if mode is not None else ("controller" if controller else "host")}
        for root in (self.R, self.W):   # the subagent at W reads the config of its own checkout
            write(os.path.join(root, ".strict-delivery", "config.yml"), emit(cfg))

    def want(self, *lines):
        return "".join(line + "\n" for line in lines)

    def test_wh_gm1_gm3_gm4_gm17_the_pass_shapes_print_nothing(self):   # WH, GM1, GM3, GM4, GM17
        for command in (G_MERGE_CMD, mm("--merge", "--match-head-commit", SHA40), mm("7", "-m", "--match-head-commit=" + SHA40, "-d"),
                        mm("feat-x", "--merge", "--match-head-commit", SHA40, "-t", "s", "-b", "b", "-F", "f", "-R", "o/r")):
            for actor in self.actors():
                with self.subTest(command=command[:60], actor=actor[0]):
                    self.passes(self.run_actor(command, actor), command)

    def test_wh_gm5_gm7_gm9_the_refused_shapes(self):   # WH, GM5, GM7, GM9, GM10, GM12, GM17: exit 2 with the one line, for every actor
        for command, line in ((mm("7", "--merge", "--admin", "--match-head-commit", SHA40), G_OTHER),
                              (mm("7", "--match-head-commit", SHA40), G_REQUIRED), (mm("7", "--merge"), G_REQUIRED),
                              (mm("7", "8", "--merge", "--match-head-commit", SHA40), G_SELECTOR),
                              (mm("7", "-md", "--match-head-commit", SHA40), G_OTHER),
                              (mm("7", "--merge", "--merge", "--match-head-commit", SHA40), G_OTHER),
                              (mm("7", "--merge", "--match-head-commit", SHA40[:39]), G_REQUIRED)):
            self.exact(command, lambda actor, line=line: self.want(line))

    def test_wh_gm14_gm16_compound_refused_and_others_pass(self):   # GM14, GM16
        read = "gh pr view 7 --json number,headRefOid,mergeCommit,mergedAt,mergedBy"
        r = self.B(G_MERGE_CMD + " && " + read, timeout=HOOK_BOUND)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(G_COMPOUND % "operator &&")))
        for command in (read, "gh pr comment 7 -b x", "gh pr checks 7", "gh pr close 7", "gh pr ready 7"):
            with self.subTest(command=command):
                self.passes(self.B(command, timeout=HOOK_BOUND), command)
        r = self.B("gh pr create", timeout=HOOK_BOUND)   # L2.2: no body file, the one line
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(G_PR_COUNT)))

    def test_wh_gm2_host_mode(self):   # GM2 through the hook: the host line for every actor
        self.config(controller=False)
        self.exact(G_MERGE_CMD, lambda actor: self.want(G_HOST))

    def test_wh_gt7_gm15_an_invalid_mode_is_the_config_line(self):   # GT7, GM15: the config does not load: the config reason, one line
        head, tail = G_CONFIG.split("%s")
        for mode in ("bogus", "Controller", ""):
            self.config(mode=mode)
            with self.subTest(mode=mode):
                r = self.B(G_MERGE_CMD, timeout=HOOK_BOUND)
                self.assertEqual((r.returncode, r.stdout), (2, ""))
                self.assertTrue(r.stderr.startswith(head) and r.stderr.endswith(tail + "\n") and r.stderr.count("\n") == 1, r.stderr)
                self.passes(self.B("gh pr view 7", timeout=HOOK_BOUND))

    def test_wh_v1_digits_4300_and_4301(self):   # V1a-V1d through the hook: a selector of digits passes, a sha of digits is refused
        for count in (4300, 4301):
            digits = "9" * count
            self.passes(self.B(mm(digits, "--merge", "--match-head-commit", SHA40), timeout=HOOK_BOUND))
            r = self.B(mm("7", "--merge", "--match-head-commit", digits), timeout=HOOK_BOUND)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(G_REQUIRED)))

    def test_wh_v2_code_points_in_the_sha(self):   # V2: U+212A and U+A7C0 in the sha are no hex digit (the same verdict on both interpreters)
        for ch in ("K", "Ꟁ"):
            r = self.B(mm("7", "--merge", "--match-head-commit", "'" + SHA40[:39] + ch + "'"), timeout=HOOK_BOUND)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", self.want(G_REQUIRED)))
        self.passes(self.B(mm("7", "--merge", "--match-head-commit", SHA40, "--subject", "'Ꟁ'"), timeout=HOOK_BOUND))

    def test_wh9_leaves_the_repository_as_it_was(self):   # WH9: a refused or passed `gh pr merge` writes nothing
        before = git(self.R, "status", "--porcelain", "--untracked-files=all")
        refs = git(self.R, "for-each-ref")
        for command in (G_MERGE_CMD, mm("--admin"), mm()):
            self.B(command, timeout=HOOK_BOUND)
        self.assertEqual(git(self.R, "status", "--porcelain", "--untracked-files=all"), before)
        self.assertEqual(git(self.R, "for-each-ref"), refs)


# ---- Task 3b.3 fix round 4, group B (review 4B F1, F-20261212-ztya; decision Q16 (iii) (b): T3 :500, R2 3.5 GT4 KEEP, controller
# log 2026-12-12 17:14): the `cd <dir> && gh pr merge` form through the production hook. The cwd R is in controller mode; the
# directory resolves as `target_root` resolves it (a git top level the caller may use: for a subagent its bound worktree, for the
# main session the top level of its cwd), and the config at that top level must allow too. Expected lines are written by hand
# from rows CD1-CD9 of the dispatch's table (ch/hk20-fxb-brief.md) and the config texts of gates/lib/config.py:67-68, :259, :355
# and gates/lib/yamlsub.py:487-501.
G_CD = G_CONFIG % "the cd directory is in no worktree this caller may use"
G_OUTSIDE = G_CONFIG % "the config of the cd directory is outside its repository"
G_MISSING = G_CONFIG % ".strict-delivery/config.yml: missing; run /strict-delivery:init"
G_NOTREG = G_CONFIG % ".strict-delivery/config.yml: cannot read file (not a regular file)"
G_DENIED = G_CONFIG % ".strict-delivery/config.yml: cannot read file (Permission denied)"
G_BADMODE = G_CONFIG % ".strict-delivery/config.yml: merge.mode: must be one of host, controller"
CD_ROLES = ("top", "sub", "link-top", "link-sub")   # path role: the worktree, its subdirectory, a symlink to either
CD_STATES = ("controller", "host", "missing", "yaml", "schema", "dir", "fifo", "outside", "mode000")   # the config file's state
CD_SEED = 20261212
CD_WANT = {"controller": None, "host": G_HOST, "missing": G_MISSING, "yaml": "yaml", "schema": G_BADMODE, "dir": G_NOTREG,
           "fifo": G_NOTREG, "outside": G_OUTSIDE, "mode000": G_DENIED}   # None: passes; "yaml": the parser's own text in the line


class GhMergeCdHookTest(ActorCase):
    """Rows CD1-CD9: ``cd <dir> && gh pr merge`` from a controller-mode cwd R; every cell runs the hook in its own worktree of R."""

    def setUp(self):
        super().setUp()
        self.n = 0
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), self.cfg_text("controller"))

    def cfg_text(self, mode):
        cfg = dict(minimal_config())
        cfg["commands"] = {"test": "echo ran >> %s" % self.marker}
        cfg["merge"] = {"mode": mode}
        return emit(cfg)

    def tree(self, state):
        """A new worktree of R (with a ``sub`` directory) whose config file is in ``state`` (CD_STATES)."""
        self.n += 1
        w = self.worktree("cd%d" % self.n, "-b", "cd%d" % self.n)
        os.mkdir(os.path.join(w, "sub"))
        path = os.path.join(w, ".strict-delivery", "config.yml")
        if state in ("controller", "host"):
            write(path, self.cfg_text(state))
        elif state == "yaml":
            write(path, "schema: [\n")
        elif state == "schema":
            write(path, self.cfg_text("bogus"))
        elif state == "mode000":
            write(path, self.cfg_text("controller"))
            os.chmod(path, 0)
        else:
            os.rename(path, os.path.join(self.tmp, "away%d.yml" % self.n))   # the checked-out file leaves the tree: missing
            if state == "dir":
                os.mkdir(path)
            elif state == "fifo":
                os.mkfifo(path)
            elif state == "outside":
                outside = os.path.join(self.tmp, "outside%d.yml" % self.n)
                write(outside, self.cfg_text("controller"))   # a config that would allow, outside the worktree
                os.symlink(outside, path)
        return w

    def role(self, w, role):
        target = os.path.join(w, "sub") if role.endswith("sub") else w
        if role.startswith("link"):
            link = os.path.join(self.tmp, "link%d" % self.n)
            os.symlink(target, link)
            return link
        return target

    def merge_at(self, target, w, command=G_MERGE_CMD, cwd=None):
        """The hook's answer to ``cd <target> && <command>`` for subagent a1 bound to worktree ``w`` (``None``: the main session)."""
        agent = self.agent(w) if w is not None else None
        return self.B("cd %s && %s" % (target, command), cwd=cwd or self.R, agent=agent, timeout=HOOK_BOUND)

    @staticmethod
    def cell_ok(r, want):
        if want is None:
            return (r.returncode, r.stdout, r.stderr) == (0, "", "")
        if want == "yaml":
            head, tail = G_CONFIG.split("%s")
            return ((r.returncode, r.stdout) == (2, "") and r.stderr.startswith(head + ".strict-delivery/config.yml: ")
                    and r.stderr.endswith(tail + "\n") and r.stderr.count("\n") == 1)
        return (r.returncode, r.stdout, r.stderr) == (2, "", want + "\n")

    def test_cd_matrix_path_role_by_file_state(self):   # CD1, CD2, CD4, CD5, CD7 (line 69): 4 roles x 9 states, every cell, seeded order
        cells = [(role, state) for role in CD_ROLES for state in CD_STATES]
        self.assertEqual(len(cells), 4 * 9)
        random.Random(CD_SEED).shuffle(cells)
        bad, ran = [], 0
        for role, state in cells:
            if state == "mode000" and os.geteuid() == 0:
                continue   # root reads a file whatever its mode (as tests/test_config.py:223)
            w = self.tree(state)
            r = self.merge_at(self.role(w, role), w)
            ran += 1
            if not self.cell_ok(r, CD_WANT[state]):
                bad.append("seed=%d role=%s state=%s got=%r" % (CD_SEED, role, state, (r.returncode, r.stdout, r.stderr)))
        self.assertEqual(bad, [], "%d of %d cells" % (len(bad), ran))

    def test_cd3_the_same_top_level_and_its_subdirectory(self):   # CD3: the cwd's own top level decides twice; both allow
        os.mkdir(os.path.join(self.R, "sub"))
        for target in (self.R, os.path.join(self.R, "sub")):
            with self.subTest(target=target):
                self.passes(self.merge_at(target, None))
        w = self.tree("controller")
        for target in (w, os.path.join(w, "sub")):   # a1 at its own worktree
            with self.subTest(target=target):
                self.passes(self.merge_at(target, w, cwd=w))

    def test_cd6_a_directory_the_hook_cannot_use(self):   # CD6: no git work tree, absent, not the caller's worktree, a bad path
        w = self.tree("controller")
        plain = os.path.join(self.tmp, "plain")
        os.mkdir(plain)
        for target in (plain, os.path.join(self.tmp, "absent"), self.R,   # R is not a1's worktree
                       "'/x/\ud800'", "'/x/\udc80'", "'/x/\udcff'"):   # LS1, LS3: the same G_CD on every interpreter and platform
            with self.subTest(target=ascii(target)):
                r = self.merge_at(target, w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_CD + "\n"))
        r = self.merge_at(w, None)   # the main session may use only the top level of its cwd
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_CD + "\n"))
        for target, reason in (("''", "operator &&"), ("-", "operator &&"), ("~", "expansion"), ("$X", "expansion"),
                               ("rel/dir", "operator &&"), ("'/x\0y'", "nul character")):   # the scanner's cd form: absolute, no NUL
            with self.subTest(target=ascii(target)):
                r = self.merge_at(target, w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_COMPOUND % reason + "\n"))

    def test_ls2_a_lone_surrogate_in_any_position_of_the_cd_word(self):   # LS2: G_CD on every platform; a relative word is the scanner's
        w = self.tree("controller")
        for target in ("'/\ud800x'", "'/x/a\ud800b'", "'/x/a\ud800'", "'/x/\ud800\ud800'", "'/x/\ud800a\ud800'", "'/x/𐂀'",
                       "'/x/\udc80\ud800'", "'/\udcffx'", "'/x/a\udc80b'", "'/x/a\udcff'", "'/x/\udc80\udcff'"):
            with self.subTest(target=ascii(target)):
                r = self.merge_at(target, w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_CD + "\n"))
        for target in ("'rel/\ud800'", "'\ud800'", "'rel/\udc80'"):   # a relative word never reaches the directory step: the scanner's line
            with self.subTest(target=ascii(target)):
                r = self.merge_at(target, w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_COMPOUND % "operator &&" + "\n"))

    def test_ls5_v1_v2_a_word_that_names_no_worktree_gets_g_cd(self):   # LS5, V1, V2: valid non-ASCII, 4300/4301 digits, a code point
        w = self.tree("controller")   # whose category differs between 3.9 (Unicode 13) and 3.13 (Unicode 15.1)
        for target in ("'/x/é'", "/" + "9" * 4300, "/" + "9" * 4301, "'/x/\U0001fae0'", "'/x/Ꟁ'", "'/x/\U00031350'"):
            with self.subTest(target=ascii(target)[:40]):
                r = self.merge_at(target, w)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_CD + "\n"))

    def test_cd8_a_host_mode_cwd_refuses_first(self):   # CD8: the cwd's config refuses, whatever the directory's says (unchanged)
        write(os.path.join(self.R, ".strict-delivery", "config.yml"), self.cfg_text("host"))
        w = self.tree("controller")
        r = self.merge_at(w, w)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_HOST + "\n"))

    def test_cd9_not_the_cd_form(self):   # CD9: `;` and a subshell are no cd form: the compound line, never a pass
        w = self.tree("host")
        for text, reason in (("cd %s; %s" % (w, G_MERGE_CMD), "operator ;"), ("(cd %s && %s)" % (w, G_MERGE_CMD), "grouping")):
            with self.subTest(text=text[:60]):
                r = self.B(text, agent=self.agent(w), timeout=HOOK_BOUND)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_COMPOUND % reason + "\n"))

    def test_v1_digits_4300_and_4301_in_the_cd_form(self):   # V1: a selector of digits is text (GM9); the directory's mode decides
        host, ctl = self.tree("host"), self.tree("controller")
        for count in (4300, 4301):
            command = mm("9" * count, "--merge", "--match-head-commit", SHA40)
            with self.subTest(count=count):
                r = self.merge_at(host, host, command)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_HOST + "\n"))
                self.passes(self.merge_at(ctl, ctl, command))


# ---- Task L2.2 part A (residual batch 4, process learnings C3): `gh pr create` needs one checked body file. Library calls of
# `gh_refusals`; every file lies in the test's own mkdtemp sandbox; the expected lines are the G_PR_* constants above. Part B adds the
# file-reason rows (G3), the hook wiring test and the spec sentence.
PR_VALUE_OPTIONS = ("--base", "-B", "--head", "-H", "--title", "-t", "--repo", "-R", "--label", "-l", "--reviewer", "-r",
                    "--assignee", "-a", "--milestone", "-m", "--project", "-p")
PR_FLAGS = ("--draft", "-d", "--no-maintainer-edit")
# G2a-o: each other body source, as the words it is typed with
PR_OTHER_SOURCES = (("--body", "x"), ("-b", "x"), ("--fill",), ("-f",), ("--fill-first",), ("--fill-verbose",), ("-T", "t"),
                    ("--template", "t"), ("-e",), ("--editor",), ("-w",), ("--web",), ("--recover", "x"), ("--dry-run",))


class PrCreateListTest(unittest.TestCase):
    """Task L2.2 part A: the library list for ``gh pr create`` (``gh_refusals``), policies of ``gl.pol(cwd=<sandbox>)``; no git read,
    no state read (``gh`` fails the test on one)."""

    def setUp(self):
        patcher = mock.patch.object(gitinfo, "_run", side_effect=AssertionError("git read"))
        patcher.start()
        self.addCleanup(patcher.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.ok = os.path.join(self.dir, "ok.md")   # `<ok>`: a regular file holding `ok\n`, named by an absolute path
        write(self.ok, "ok\n")

    def other_dir(self, name="other"):
        path = os.path.join(self.dir, name)
        os.makedirs(path)
        return path

    def check(self, text, want, row="", bounded=False, **kw):
        """``bounded``: the call is run under ``within`` (a body file that is a FIFO must not block it)."""
        kw.setdefault("cwd", self.dir)
        with self.subTest(row=row, text=text[:90]):
            got = within(lambda: gh(text, **kw)) if bounded else gh(text, **kw)
            self.assertEqual(got, want)

    def test_pr_create_needs_one_checked_body_file(self):   # G1a-g
        for form in ("--body-file " + self.ok, "-F " + self.ok, "--body-file=" + self.ok):   # G1a, G1b, G1c
            self.check("gh pr create --title t " + form, [])
        self.check("gh pr create --title t", [G_PR_COUNT])   # G1d
        for form in ("-F %s -F %s", "-F %s --body-file %s", "--body-file=%s -F %s"):   # G1e
            self.check("gh pr create " + form % (self.ok, self.ok), [G_PR_COUNT])
        self.check("gh pr create --title -F", [G_PR_COUNT])   # G1f: the -F is the title's value
        self.check("gh pr create --title t -F", [G_PR_GRAMMAR])   # G1g: a value option with no next word

    def test_pr_create_other_body_sources_refused(self):   # G2a-q
        for words in PR_OTHER_SOURCES:   # G2a-o, with -F <ok> before and after
            self.check("gh pr create %s -F %s" % (" ".join(words), self.ok), [G_PR_GRAMMAR])
            self.check("gh pr create -F %s %s" % (self.ok, " ".join(words)), [G_PR_GRAMMAR])
        self.check("gh pr create -F -", [G_PR_STDIN])   # G2p
        self.check("gh pr create --body-file=-", [G_PR_STDIN])   # G2q

    def test_pr_create_listed_options_pass(self):   # L1
        for name in PR_VALUE_OPTIONS:
            self.check("gh pr create %s v -F %s" % (name, self.ok), [])
            self.check("gh pr create %s --body -F %s" % (name, self.ok), [])   # the next word is the value, whatever it starts with
        for name in PR_FLAGS:
            self.check("gh pr create %s -F %s" % (name, self.ok), [])
        self.check("gh pr create --label a --label b -F %s" % self.ok, [])   # a repeat
        self.check("gh pr create -F %s --draft -d --no-maintainer-edit --no-maintainer-edit" % self.ok, [])

    def test_pr_create_unlisted_words_refused(self):   # L2
        for word in ("--title=x", "--draft=true", "--", "extra", "--help", "-h", "--unknown"):
            self.check("gh pr create %s -F %s" % (word, self.ok), [G_PR_GRAMMAR])
            self.check("gh pr create -F %s %s" % (self.ok, word), [G_PR_GRAMMAR])
        for text in ("gh pr create -dF " + self.ok, "gh pr create -F" + self.ok, "gh pr create --BODY-FILE " + self.ok):
            self.check(text, [G_PR_GRAMMAR])

    def test_pr_create_shapes(self):   # G4a-e
        self.check("gh pr create -F %s && ls" % self.ok, [G_COMPOUND % "operator &&"])   # G4a
        # G4b: a quote that splits a token (`--bo''dy-file`) is not plain: the scanner's reason (tests row said [], the scanner refuses it)
        self.check("gh pr create '--bo''dy-file' " + self.ok, [G_COMPOUND % "quoting"])
        self.check("gh pr create '--body-file' '%s'" % self.ok, [])   # a quoted word is the word as the shell reads it
        self.check("gh -R o/r pr create -F " + self.ok, [G_OPTION])   # G4c
        self.check("echo gh pr create", [G_NOT_GH])   # G4d
        self.check("sh -c 'gh pr create -F %s'" % self.ok, [G_SHELL])
        for text in ("gh pr Create", "gh PR create"):   # G4e: exact case, not the rows' words
            self.check(text, [])
        self.check("gh issue create --title pr --body x", [])   # G4f: another group that names `pr` and `create` gets no line

    def test_pr_new_is_pr_create(self):   # N1, N2 (F-20261215-s5tb): `gh pr new` is gh's alias of `gh pr create` (gh 2.97.0, ALIASES)
        there = self.other_dir()
        write(os.path.join(there, "b.md"), "ok\n")
        write(os.path.join(self.dir, "t1a.md"), "Full suite: {{full_suite}}\n")
        for word in ("create", "new"):
            rows = [("G1a", "gh pr %s --title t --body-file %s" % (word, self.ok), []),
                    ("G1d", "gh pr %s --title t" % word, [G_PR_COUNT]),
                    ("G2 -b", "gh pr %s -b x -F %s" % (word, self.ok), [G_PR_GRAMMAR]),
                    ("G2p", "gh pr %s -F -" % word, [G_PR_STDIN]),
                    ("L2 --fill", "gh pr %s --fill -F %s" % (word, self.ok), [G_PR_GRAMMAR]),
                    ("T1a", "gh pr %s -F %s" % (word, os.path.join(self.dir, "t1a.md")), [G_PR_HIT % (1, "{{, }}")]),
                    ("P3", "cd %s && gh pr %s -F b.md" % (there, word), [])]
            for row, text, want in rows:
                self.check(text, want, row="%s %s" % (word, row))
        for text in ("gh pr New -b x", "gh PR new -b x"):   # N2: exact case, as G4e
            self.check(text, [], row="N2")

    def test_pr_create_path_resolution(self):   # P1-P7
        here, there = self.dir, self.other_dir()
        write(os.path.join(here, "b.md"), "ok\n")
        self.check("gh pr create -F b.md", [])   # P1
        self.check("gh pr create -F b.md", [G_PR_READ % "missing"], cwd=there)   # P2: b.md is not in there
        write(os.path.join(there, "b.md"), "ok\n")
        self.check("cd %s && gh pr create -F b.md" % there, [])   # P3
        self.check("gh pr create -F " + self.ok, [], cwd=there)   # P5: an absolute value stays itself
        fresh = self.other_dir("fresh")
        self.check("cd %s && gh pr create -F b.md" % fresh, [G_PR_READ % "missing"])   # P4: b.md is in p.cwd, not in fresh
        with mock.patch.object(prbody, "read_raw", side_effect=AssertionError("file read")):
            for word in ("$F", "~/b.md", "b*"):   # P6: run-time words, no file read
                self.check("gh pr create -F " + word, [G_COMPOUND % "expansion"])
        self.check("gh pr create -F '$F'", [G_PR_READ % "missing"])   # P7a
        write(os.path.join(here, "$F"), "ok\n")
        self.check("gh pr create -F '$F'", [])   # P7b: a file literally named $F

    def test_pr_create_path_matrix(self):   # PM (F-20261215-849k; stream-common :69, :79): role x state, seeded, one subTest per cell
        # The moment dimension (a swap between check and use) has no member here: the hook reads the file once, through one
        # descriptor (the prbody.py docstring, "a narrow promise, stated limit"); Task L2.1's test_swapped_file_is_never_judged pins it.
        outside = tempfile.mkdtemp()   # "outside" targets: a second directory beside the class's own sandbox, never inside it
        self.addCleanup(shutil.rmtree, outside, True)
        x = os.fsdecode(b"x\xff")   # the non-UTF-8 component
        # Hand-written from prbody.read_raw's contract (one os.open with O_NOFOLLOW and O_NONBLOCK: ENOENT and ENOTDIR give
        # "missing", ELOOP "a symlink", a non-regular file "not a regular file"); None is a body that passes, every other value
        # is the reason of the one line [G_PR_READ % reason].
        want = {("target", "absent"): "missing", ("target", "regular"): None, ("target", "directory"): "not a regular file",
                ("target", "link_in"): "a symlink", ("target", "link_out"): "a symlink", ("target", "fifo"): "not a regular file",
                ("target", "nonutf8"): None,
                ("parent", "absent"): "missing", ("parent", "regular"): "missing", ("parent", "directory"): None,
                ("parent", "link_in"): None, ("parent", "link_out"): None, ("parent", "fifo"): "missing",
                ("parent", "nonutf8"): None,
                ("base", "absent"): "missing", ("base", "regular"): "missing", ("base", "directory"): None,
                ("base", "link_in"): None, ("base", "link_out"): None, ("base", "fifo"): "missing", ("base", "nonutf8"): None,
                # cd: the directory of ``cd <absolute node> && gh pr create -F b.md`` is the join's first operand (scan.cd); the policy
                # cwd holds no b.md, so a cell that passes read it in the node (F-20261215-849k, delta review 1b finding 1)
                ("cd", "absent"): "missing", ("cd", "regular"): "missing", ("cd", "directory"): None,
                ("cd", "link_in"): None, ("cd", "link_out"): None, ("cd", "fifo"): "missing", ("cd", "nonutf8"): None}
        roles = ("target", "parent", "base", "cd")
        states = ("absent", "regular", "directory", "link_in", "link_out", "fifo", "nonutf8")
        cells = list(itertools.product(roles, states))
        self.assertEqual(sorted(cells), sorted(want))   # the expected verdicts cover the whole product, nothing else
        random.Random(20261215).shuffle(cells)

        def build(role, state, root, far):
            """The files of one cell; returns (policy cwd, the value of -F, the command prefix). The node is the path that takes the
            state: the target file itself, the directory ``d`` the value goes through (parent), the policy cwd (base), or the
            directory of the ``cd <node> &&`` prefix (cd; the policy cwd is ``root``, which holds no b.md)."""
            name = x if state == "nonutf8" else ("b.md" if role == "target" else "d")
            node = os.path.join(root, name)
            holder = role != "target"   # the node is, or reaches, a directory holding a regular b.md
            if state in ("regular", "nonutf8") and not (holder and state == "nonutf8"):
                write(node, "ok\n")
            elif state in ("directory", "nonutf8"):
                os.mkdir(node)
                if holder:
                    write(os.path.join(node, "b.md"), "ok\n")
            elif state in ("link_in", "link_out"):
                real = os.path.join(root if state == "link_in" else far, "real")
                if holder:
                    os.mkdir(real)
                    write(os.path.join(real, "b.md"), "ok\n")
                else:
                    write(real, "ok\n")
                os.symlink(real, node)
            elif state == "fifo":
                os.mkfifo(node)
            if role == "target":
                return root, name, ""
            if role == "parent":
                return root, name + "/b.md", ""
            if role == "cd":
                return root, "b.md", "cd '%s' && " % node
            return node, "b.md", ""

        for n, (role, state) in enumerate(cells):
            with self.subTest(role=role, state=state):
                root, far = os.path.join(self.dir, "m%02d" % n), os.path.join(outside, "m%02d" % n)
                os.mkdir(root)
                os.mkdir(far)
                try:
                    cwd, value, prefix = build(role, state, root, far)
                except OSError as e:
                    if e.errno != errno.EILSEQ:   # only that errno skips (as test_gate_pr_body.test_non_utf8_name)
                        raise
                    self.skipTest("APFS refuses non-UTF-8 names (EILSEQ)")
                exp = want[(role, state)]
                self.check("%sgh pr create -F '%s'" % (prefix, value), [] if exp is None else [G_PR_READ % exp], row="%s/%s" % (role, state),
                           bounded=(state == "fifo"), cwd=cwd)

    def test_pr_create_version_rows(self):   # K1-K3 (PC1: numeric text, the Unicode version, BaseExceptionGroup)
        for digits in (4300, 4301):   # K1: numbers are text
            self.check("gh pr create --title %s -F %s" % ("9" * digits, self.ok), [])
        self.check("gh pr create --milestone %s -F %s" % ("9" * 4301, self.ok), [])
        self.check("gh pr create --title 'Ⱟࡰ\U0001fae8' -F " + self.ok, [])   # K2: U+2C2F, U+0870, U+1FAE8
        source = inspect.getsource(gl.bp._pr_create_lines)   # K3
        for name in ("unicodedata", "isprintable", "BaseExceptionGroup", "splitlines", ".lower("):
            self.assertNotIn(name, source)

    def test_pr_create_body_file_rows(self):   # G3: the failing and passing values of Task L2.1's H, S, E and T rows, one subTest each
        d = self.dir

        def path(name):
            return os.path.join(d, name)

        def put(name, raw):
            with open(path(name), "wb") as fh:   # binary: a row needs its exact bytes
                fh.write(raw)
            return path(name)

        def read(reason):
            return [G_PR_READ % reason]

        def hit(line, tokens):
            return G_PR_HIT % (line, tokens)

        # H1, H2, H3: the path kinds, each in this test's own sandbox (stream-common :65)
        os.mkdir(path("adir"))
        os.symlink(self.ok, path("link-ok"))
        os.symlink(path("nowhere"), path("dangling"))
        os.mkfifo(path("fifo"))
        os.mkdir(path("real"))
        put("real/ok.md", b"ok\n")
        os.symlink(path("real"), path("link"))
        os.mkdir(path(".git"))
        put(".git/b.md", b"ok\n")
        rows = [("H1a", "-F " + path("adir"), read("not a regular file"), False),
                ("H1b", "-F " + path("link-ok"), read("a symlink"), False),
                ("H1c", "-F " + path("dangling"), read("a symlink"), False),
                ("H1d", "-F " + path("fifo"), read("not a regular file"), True),
                ("H1e", "-F /dev/null", read("not a regular file"), False),
                ("H2a", "-F link/ok.md", [], False),
                ("H3a", "-F .", read("not a regular file"), False),
                ("H3b", "-F ''", read("not a regular file"), False),
                ("H3c", "-F .git/b.md", [], False)]
        if os.geteuid() != 0:   # H1f: mode 000 refuses a non-root reader only
            os.chmod(put("nomode.md", b"ok\n"), 0)
            rows.append(("H1f", "-F " + path("nomode.md"), read("unreadable"), False))
        # H5: a name holding byte 0xff (as tests.test_gate_pr_body.test_non_utf8_name; only EILSEQ skips)
        name = os.fsdecode(b"b\xff.md")
        try:
            with open(os.fsencode(path(name)), "wb") as fh:
                fh.write(b"ok\n")
        except OSError as e:
            if e.errno != errno.EILSEQ:
                raise
            with self.subTest(row="H5a-b"):
                self.skipTest("APFS refuses non-UTF-8 names (EILSEQ)")
        else:
            rows.append(("H5a", "-F '%s'" % path(name), [], False))
            rows.append(("H5b", "-F '%s'" % path(name + "2"), read("missing"), False))   # the name is never echoed
        rows.append(("H5c", "-F %s" % path(name), [G_COMPOUND % "character"], False))
        for row, args, want, bounded in rows:
            self.check("gh pr create " + args, want, row=row, bounded=bounded)
        # S1, E1-E3, T1-T4: the bytes of the body file
        bodies = [("S1a", b"a" * 1048575 + b"\n", []),
                  ("S1b", b"a" * 1048577, read("over 1048576 bytes")),
                  ("E1a", b"\xff\n", [G_PR_TEXT % ("encoding", "not UTF-8")]),
                  ("E1b", b"\xef\xbb\xbfok\n", [G_PR_TEXT % ("encoding", "starts with a byte order mark")]),
                  ("E1c", b"ok\x00\n", [G_PR_TEXT % ("encoding", "control character U+0000 at line 1")]),
                  ("E1d", b"ok\n\x1b\n", [G_PR_TEXT % ("encoding", "control character U+001B at line 2")]),
                  ("E1e", b"ok\x7f\n", [G_PR_TEXT % ("encoding", "control character U+007F at line 1")]),
                  ("E1f", b"ok\tx\n", []),
                  ("E2a", b"ok\r\n", [G_PR_TEXT % ("line-ending", "CR at line 1")]),
                  ("E2b", b"a\nb\rc\n", [G_PR_TEXT % ("line-ending", "CR at line 2")]),
                  ("E2c", b"ok", []),
                  ("E3a", b"", [G_PR_TEXT % ("empty", "no text")]),
                  ("E3b", b"\n", [G_PR_TEXT % ("empty", "no text")]),
                  ("E3c", b" \t\n \n", [G_PR_TEXT % ("empty", "no text")]),
                  ("T1a", b"Full suite: {{full_suite}}\n", [hit(1, "{{, }}")]),
                  ("T1b", b"a {{ b\n", [hit(1, "{{")]),
                  ("T1c", b"a }} b\n", [hit(1, "}}")]),
                  ("T1d", b"{{{x}}}\n", [hit(1, "{{, }}")]),
                  ("T1e", b"{ {\n", []),
                  ("T1f", b"x `{{y}}` z\n", [hit(1, "{{, }}")]),
                  ("T1g", b"```\n{{y}}\n```\n", [hit(2, "{{, }}")]),
                  ("T2a", b"TBD\n", [hit(1, "TBD")]),
                  ("T2b", b"TODO\n", [hit(1, "TODO")]),
                  ("T2c", b"TODO: x\n", [hit(1, "TODO")]),
                  ("T2d", b"(TBD)\n", [hit(1, "TBD")]),
                  ("T2e", b"XTODO\n", []),
                  ("T2f", b"TODOs\n", []),
                  ("T2g", b"todo\n", []),
                  ("T2h", b"TODO_x\n", []),
                  ("T3a", b"TODO\nok\nTBD\n", [hit(1, "TODO"), hit(3, "TBD")]),
                  ("T3b", b"TBD {{ TODO\n", [hit(1, "TBD, {{, TODO")]),
                  ("T4", b"ok\n" * 4999 + b"TODO\n", [hit(5000, "TODO")]),
                  # V1, V2 (F-20261215-956w; Task L2.1's test_digit_runs and test_version_dependent_code_points_pass): both interpreters
                  ("V1a", b"9" * 4300 + b"\n", []),
                  ("V1b", b"9" * 4301 + b"\n", []),
                  ("V2", "Ⱟ ࡰ \U0001fae8\n".encode("utf-8"), [])]
        for row, raw, want in bodies:
            self.check("gh pr create -F " + put("body-%s.md" % row, raw), want, row=row)


class PrCreateHookTest(HookCase):
    """Task L2.2 part B: the wiring of ``gh pr create`` through the real PreToolUse Bash hook (rows W1-W3), exactly three hook
    subprocesses (stream-common :103); the files lie in the test's own ``self.tmp`` and ``self.work``."""

    def test_pr_create_through_the_hook(self):
        ok = os.path.join(self.tmp, "ok.md")
        write(ok, "ok\n")
        self.passes(self.B("gh pr create --title t -F " + ok, timeout=HOOK_BOUND))   # W1: an absolute body file that passes
        here = os.path.join(self.R, "here")   # inside the fixture repository: the hook does nothing for a cwd outside a repository
        os.mkdir(here)
        write(os.path.join(here, "b.md"), "ok\nTODO\n")
        r = self.B("gh pr create -F b.md", cwd=here, timeout=HOOK_BOUND)   # W2: the event's cwd is the policy's cwd
        self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", G_PR_HIT % (2, "TODO") + "\n"))
        there = os.path.join(self.work, "there")
        os.mkdir(there)
        write(os.path.join(there, "b.md"), "ok\n")
        # W3: the `cd` directory, not the event's cwd (self.R holds no b.md)
        self.passes(self.B("cd %s && gh pr create -F b.md" % there, timeout=HOOK_BOUND))
