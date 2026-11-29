"""Tests of Task READMEsplit (owner 2026-11-29: the README becomes a front page; its status, architecture and roadmap move to
docs/; CONTRIBUTING.md and SECURITY.md are first drafts): every relative link in the six documents resolves to a tracked file,
and every anchor resolves to a heading of its target (fix round 1 of PR #65, controller ruling F2).

The six documents are read from the repository root and checked by ``link_problems``, the one function the real check and the
bad-sample checks both call. A link is checked as written: the target is percent-decoded, the part after ``?`` is dropped, the
path is resolved against the document's own directory and compared, exactly (no case folding), with the paths ``git ls-files``
lists. The part after ``#`` must be a heading slug of the target (or of the document itself for ``#x``), by GitHub's rule:
the heading text lowercased, every character dropped except letters, marks, numbers, ``_``, spaces and hyphens, spaces turned
into hyphens, and a repeated slug getting ``-1``, ``-2``. Fail closed: a scheme other than http, https and mailto, an absolute
path, an empty target, an empty anchor, a path that leaves the repository, a directory, a missing file, an unreadable target
and an anchor that matches no heading (a setext heading and an html id are not read) are each a named problem. Links inside
fenced code blocks and code spans are examples, not links, and are not read. A reference definition is read at any indentation.

Input-domain table (row: input -> verdict -> test):
  L1  a relative link to a tracked file, with or without an anchor that is a heading, from the root and from docs/ -> no
      problem -> test_good_links
  L2  a link to a file that is not tracked, a directory, a wrong case, an anchor on a missing file -> "not a tracked file"
      -> test_broken_links
  L3  an absolute path, ``..`` out of the repository, an empty target, a scheme (javascript:, file:, ftp:) -> refused with the
      named problem -> test_refused_links
  L4  http, https and mailto targets -> not read (no network call) -> test_external_links
  L5  reference definitions ``[x]: path`` at any indentation (0, 3, 4 spaces, a tab, inside a list item), inline links with a
      title, html href and src, a <...> target -> read like inline links -> test_link_forms
  L6  a link inside a fenced block or a code span -> not read -> test_code_is_not_read
  L7  percent-encoded names (%20) and a tracked path with a space, non-ASCII names -> decoded, then compared exactly -> test_encoded_names
  L8  the six real documents: each is tracked, each is read as UTF-8, README.md links to the five others and to LICENSE
      -> test_real_documents (red on the parent: docs/status.md, docs/architecture.md, docs/roadmap.md, CONTRIBUTING.md and
      SECURITY.md do not exist there)
  A1  an anchor-only link ``#x`` and a link ``path#x``: the slug must match a heading of the target -> no problem; no match,
      a wrong case, an empty anchor (``#``, ``path#``), an anchor on a file with no heading, an unreadable target -> named
      problem -> test_anchors_resolve, test_anchors_refused
  A2  GitHub's slug rule: punctuation dropped, spaces to hyphens, code and link markup in a heading, a closing ``#`` run, a
      repeated heading (-1, -2), a heading inside a fenced block (not a heading), Unicode letters -> test_slugs
  T1  the texts of fix round 1 (security reporting not enabled yet, the estimate's label, the merged list, CI routing,
      unmerged parts marked in progress, the profile summary) occur once and their flagged old texts are gone -> TextPinsTest
  H1  path rows (symlink, FIFO, parent swapped, outside the root): the check opens only the six fixed documents, by name, and
      the targets of anchor links that ``git ls-files`` lists; it never follows a link to anything it has not listed. A target that
      leaves the root is row L3. A directory is never in the index (L2); a tracked symlink is an index entry and is read by
      path like any other (git tracks it; the checker does not resolve it further).
  PC1 numeric text of 4300 and 4301 digits (a target that is a long number resolves to a missing file, no int() is called),
      Unicode look-alikes (compared exactly, no str.lower on a path), BaseExceptionGroup (absent on 3.9; nothing here raises
      one) -> test_long_and_unicode_targets"""
import os
import posixpath
import re
import subprocess
import unicodedata
import unittest
from urllib.parse import unquote

from tests import prose_check as pc

DOCS = ("README.md", "docs/status.md", "docs/architecture.md", "docs/roadmap.md", "CONTRIBUTING.md", "SECURITY.md")
README_LINKS = ("docs/status.md", "docs/architecture.md", "docs/roadmap.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE = re.compile(r"\]\(\s*(<[^>]*>|(?:[^()\s]|\([^()\s]*\))*)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
REFERENCE = re.compile(r"^[ \t]*\[[^\]]+\]:\s*(<[^>]*>|\S+)", re.M)
HTML = re.compile(r"""(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
EXTERNAL = ("http", "https", "mailto")
HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?[ \t]*$")
CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")
MARKUP = ((re.compile(r"!?\[([^\]]*)\]\([^)]*\)"), r"\1"), (re.compile(r"<[^>]+>"), ""), (re.compile(r"[`*]"), ""))


def outside_code(text):
    """The lines of the text without fenced code blocks, as a list."""
    out, fence = [], None
    for line in text.split("\n"):
        m = FENCE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * len(m.group(1))
            continue
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip(" ").strip(fence[0]):
                fence = None
            continue
        out.append(line)
    return out


def strip_code(text):
    """The text without fenced code blocks and code spans."""
    return "\n".join(CODE_SPAN.sub("", line) for line in outside_code(text))


def slug_base(heading):
    """GitHub's slug of one heading text, before the duplicate suffix."""
    for pattern, repl in MARKUP:
        heading = pattern.sub(repl, heading)
    heading = CLOSING_HASHES.sub("", heading).strip().lower()
    kept = [c for c in heading if c in " -" or unicodedata.category(c)[0] in "LMN" or unicodedata.category(c) == "Pc"]
    return "".join(kept).replace(" ", "-")


def heading_slugs(text):
    """The set of anchors the ATX headings of the text give (a repeated slug gets -1, -2), as GitHub makes them."""
    seen, used = {}, set()
    for line in outside_code(text):
        m = HEADING.match(line)
        if not m:
            continue
        base = slug_base(m.group(1) or "")
        n = seen.get(base, 0)
        slug = base if n == 0 else "%s-%d" % (base, n)
        while slug in used:
            n += 1
            slug = "%s-%d" % (base, n)
        seen[base] = n + 1
        used.add(slug)
    return used


def link_targets(text):
    """Every link target of the text, as written (angle brackets removed)."""
    plain = strip_code(text)
    found = [m.group(1) for m in INLINE.finditer(plain)]
    found += [m.group(1) for m in REFERENCE.finditer(plain)]
    for m in HTML.finditer(plain):
        found.append(m.group(1) if m.group(1) is not None else m.group(2))
    return [t[1:-1] if t.startswith("<") and t.endswith(">") else t for t in found]


def link_problems(rel, text, tracked, read):
    """Problems of every relative link of the document ``rel`` (a /-separated path from the root): a list of strings.
    ``read(path)`` is the text of a tracked document or None when it cannot be read."""
    out = []
    for target in link_targets(text):
        if target == "":
            out.append("%s: empty link target" % rel)
            continue
        m = SCHEME.match(target)
        if m:
            if m.group(0)[:-1].lower() not in EXTERNAL:
                out.append("%s: %s: unsupported scheme" % (rel, target))
            continue
        before, has_anchor, anchor = target.partition("#")
        path = unquote(before.split("?", 1)[0])
        if path.startswith("/") or "\\" in path:
            out.append("%s: %s: absolute or backslash path" % (rel, target))
            continue
        if path == "" and not has_anchor:
            out.append("%s: %s: empty link path" % (rel, target))
            continue
        if path == "":
            full = rel
        else:
            full = posixpath.normpath(posixpath.join(posixpath.dirname(rel), path))
            if full == ".." or full.startswith("../"):
                out.append("%s: %s: leaves the repository" % (rel, target))
                continue
            if full not in tracked:
                out.append("%s: %s: not a tracked file" % (rel, target))
                continue
        if not has_anchor:
            continue
        anchor = unquote(anchor)
        if anchor == "":
            out.append("%s: %s: empty anchor" % (rel, target))
            continue
        body = text if full == rel else read(full)
        if body is None:
            out.append("%s: %s: target cannot be read" % (rel, target))
        elif anchor not in heading_slugs(body):
            out.append("%s: %s: no heading with anchor #%s" % (rel, target, anchor))
    return out


def tracked_files():
    """The set of paths ``git ls-files`` lists at the repository root."""
    p = subprocess.run(["git", "-C", pc.REPO_ROOT, "ls-files", "-z"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise AssertionError("git ls-files failed: %r" % p.stderr)
    return {os.fsdecode(n) for n in p.stdout.split(b"\0") if n}


def read_real(rel):
    """UTF-8 text of a repository file, or None when it is not UTF-8."""
    try:
        with open(os.path.join(pc.REPO_ROOT, rel), "rb") as f:
            return f.read().decode("utf-8")
    except (UnicodeDecodeError, OSError):
        return None


TEXTS = {"docs/a.md": "# Alpha\n\n## Alpha\n\n### Alpha\n\n## Done so far: (x)\n", "docs/sub/b.md": "# B\n",
         "README.md": "# Title\n\n## Install and quick start\n", "LICENSE": "MIT License\n\nCopyright\n",
         "CONTRIBUTING.md": "# Contributing\n", "docs/with space.md": "# S\n", "docs/café.md": "# C\n"}
TRACKED = set(TEXTS) | {"docs/binary.md"}


HEADINGS = "# Title\n\n## Install and quick start\n\n"   # the document under test, for anchor-only links


def fake_read(path):
    return TEXTS.get(path)


class LinkProblemsTest(unittest.TestCase):
    def check(self, text, rel="README.md"):
        return link_problems(rel, text, TRACKED, fake_read)

    def test_good_links(self):
        self.assertEqual(self.check("[a](docs/a.md) [b](docs/sub/b.md#b) [l](LICENSE) [c](./CONTRIBUTING.md)"), [])
        self.assertEqual(self.check("[r](../README.md) [s](sub/b.md#b) [t](a.md?plain=1)", rel="docs/x.md"), [])

    def test_broken_links(self):
        for target, rel in (("docs/missing.md", "README.md"), ("docs", "README.md"), ("docs/", "README.md"),
                            ("docs/A.md", "README.md"), ("docs/missing.md#h", "README.md"), ("a.md", "README.md"),
                            ("sub", "docs/x.md"), ("b.md", "docs/x.md")):
            with self.subTest(target=target, rel=rel):
                self.assertEqual(self.check("[x](%s)" % target, rel),
                                 ["%s: %s: not a tracked file" % (rel, target)])

    def test_refused_links(self):
        cases = (("/docs/a.md", "absolute or backslash path"), ("docs\\a.md", "absolute or backslash path"),
                 ("../README.md", "leaves the repository"), ("../../x", "leaves the repository"),
                 ("javascript:alert(1)", "unsupported scheme"), ("file:///etc/passwd", "unsupported scheme"),
                 ("ftp://x/y", "unsupported scheme"), ("?x", "empty link path"))
        for target, problem in cases:
            with self.subTest(target=target):
                self.assertEqual(self.check("[x](%s)" % target), ["README.md: %s: %s" % (target, problem)])
        self.assertEqual(self.check("[x](<>)"), ["README.md: empty link target"])
        self.assertEqual(self.check("[x]()"), ["README.md: empty link target"])

    def test_external_links(self):
        text = "[a](https://example.org/x) [b](http://example.org) [c](mailto:a@example.org) [e](HTTPS://X.org/y#frag)"
        self.assertEqual(self.check(text), [])

    def test_anchors_resolve(self):
        self.assertEqual(self.check(HEADINGS + "[a](#title) [b](#install-and-quick-start) [c](docs/a.md#alpha) "
                                    "[d](docs/a.md#alpha-1) [e](docs/a.md#alpha-2) [f](docs/a.md#done-so-far-x) "
                                    "[g](docs/sub/b.md#b)"), [])
        self.assertEqual(self.check("# B\n\n[a](#b)", rel="docs/sub/b.md"), [])
        self.assertEqual(self.check("[a](a.md#alpha-1)", rel="docs/x.md"), [])

    def test_anchors_refused(self):
        cases = (("#no-such-heading", "no heading with anchor #no-such-heading"),
                 ("docs/a.md#no-such-heading", "no heading with anchor #no-such-heading"),
                 ("docs/a.md#Alpha", "no heading with anchor #Alpha"), ("#Title", "no heading with anchor #Title"),
                 ("docs/a.md#alpha-3", "no heading with anchor #alpha-3"), ("LICENSE#license", "no heading with anchor #license"),
                 ("docs/a.md#done-so-far-(x)", "no heading with anchor #done-so-far-(x)"),
                 ("docs/a.md#", "empty anchor"), ("#", "empty anchor"), ("docs/binary.md#x", "target cannot be read"))
        for target, problem in cases:
            with self.subTest(target=target):
                self.assertEqual(self.check(HEADINGS + "[x](%s)" % target), ["README.md: %s: %s" % (target, problem)])
        self.assertEqual(self.check("[x](docs/missing.md#h)"), ["README.md: docs/missing.md#h: not a tracked file"])

    def test_slugs(self):
        cases = (("Install and quick start", "install-and-quick-start"), ("Done so far: (x)", "done-so-far-x"),
                 ("`init` and `doctor`", "init-and-doctor"), ("A / B", "a--b"), ("Title ##", "title"), ("[Link](a.md) text", "link-text"),
                 ("snake_case & more", "snake_case--more"), ("Café", "café"), ("v0.2 (designed)", "v02-designed"),
                 ("a<b>c</b>", "ac"), ("**Bold** word", "bold-word"))
        for heading, want in cases:
            with self.subTest(heading=heading):
                self.assertEqual(slug_base(heading), want)
        text = "# One\n## One\n### One\n# One-1\n```\n# Hidden\n```\n#\n#NoSpace\nSetext\n======\n    # indented code\n"
        self.assertEqual(heading_slugs(text), {"one", "one-1", "one-2", "one-1-1", ""})

    def test_link_forms(self):
        self.assertEqual(self.check("[x][1]\n\n[1]: docs/a.md\n[2]: <docs/with space.md>\n"), [])
        self.assertEqual(self.check("[1]: docs/gone.md \"t\"\n"), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check("[x](docs/a.md \"title\") [y](docs/a.md 'title') [z](<docs/with space.md>)"), [])
        self.assertEqual(self.check("[x](docs/gone.md \"title\")"), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check('<a href="docs/gone.md">x</a>'), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check("<img src='docs/gone.png'>"), ["README.md: docs/gone.png: not a tracked file"])
        self.assertEqual(self.check('<a href="docs/a.md">x</a><img src="LICENSE">'), [])
        self.assertEqual(self.check("[1]: docs/a.md#nope"), ["README.md: docs/a.md#nope: no heading with anchor #nope"])
        for indent in (" ", "   ", "    ", "\t", "      "):
            with self.subTest(indent=repr(indent)):
                self.assertEqual(self.check("- item\n\n%s[r]: docs/gone.md\n\n[x][r]" % indent),
                                 ["README.md: docs/gone.md: not a tracked file"])
                self.assertEqual(self.check("- item\n\n%s[r]: docs/a.md\n\n[x][r]" % indent), [])

    def test_code_is_not_read(self):
        text = "```\n[x](docs/gone.md)\n```\n`[y](docs/gone2.md)` and ``[z](`docs/gone3.md`)`` ok\n~~~~\n[w](gone4.md)\n~~~\n[v](gone5.md)\n~~~~\n"
        self.assertEqual(self.check(text), [])
        self.assertEqual(self.check("```\n[x](docs/gone.md)\n```\n[y](docs/gone2.md)\n"),
                         ["README.md: docs/gone2.md: not a tracked file"])
        self.assertEqual(self.check("```\nunclosed [x](docs/gone.md)\n"), [])

    def test_encoded_names(self):
        self.assertEqual(self.check("[x](docs/with%20space.md) [y](docs/caf%C3%A9.md) [z](docs/café.md)"), [])
        self.assertEqual(self.check("[x](docs/with%20gone.md)"), ["README.md: docs/with%20gone.md: not a tracked file"])
        self.assertEqual(self.check("[x](docs%2Fa.md)"), [])

    def test_long_and_unicode_targets(self):
        for digits in (4300, 4301):
            target = "9" * digits
            with self.subTest(digits=digits):
                self.assertEqual(self.check("[x](%s)" % target), ["README.md: %s: not a tracked file" % target])
        for name in ("docs/café.md", "docs/CAFÉ.md", "docs/café.MD", "docs/a​.md", "docs/а.md"):
            with self.subTest(name=name):
                self.assertEqual(self.check("[x](%s)" % name), ["README.md: %s: not a tracked file" % name])


class RealDocumentsTest(unittest.TestCase):
    def test_real_documents(self):
        tracked = tracked_files()
        problems = []
        for rel in DOCS:
            if rel not in tracked:
                problems.append("%s: not a tracked file" % rel)
                continue
            text = read_real(rel)
            if text is None:
                problems.append("%s: not UTF-8" % rel)
                continue
            problems += link_problems(rel, text, tracked, read_real)
        self.assertEqual(problems, [])

    def test_readme_links_to_every_other_page(self):
        text = read_real("README.md")
        targets = {unquote(t).split("#", 1)[0].split("?", 1)[0] for t in link_targets(text)}
        self.assertEqual([p for p in README_LINKS if p not in targets], [])


TEXT_PINS = (   # PR #65 fix round 1 (controller rulings): (file, text that must occur once, text that must be gone)
    ("SECURITY.md", "private vulnerability reporting is not enabled yet", "You will get a reply"),
    ("SECURITY.md", "\"Security contact request\"", "Do not open a public issue or pull request"),
    ("CONTRIBUTING.md", "private vulnerability reporting is not enabled yet", "not in a public issue"),
    ("CONTRIBUTING.md", "\"Security contact request\"", None),
    ("docs/status.md", "Estimate (program controller, 2026-11-29)", "Estimate (ledger, 2026-11-29 17:00)"),
    ("docs/status.md", "Merged pull requests: #1-#52, #54-#56 and #61-#64.", "#48-#52"),
    ("docs/status.md", "CImut first (see \"Pause and run order\"), with the CI review's items 2 to 5; wave 2", "next CI task"),
    ("docs/architecture.md", "`init` and `doctor` are in progress (#59, open)", "`init` writes these files into"),
    ("docs/architecture.md", "the Bash hook is in progress (#58, open)", None),
    ("README.md", "mutation proof that tests can fail (per finding in standard, for every pin in strict)",
     "strict: an adversarial top-tier verifier per stream and mutation proof"),
)


class TextPinsTest(unittest.TestCase):
    def test_pinned_text_is_in_place_and_the_flagged_text_gone(self):
        for rel, new, old in TEXT_PINS:
            with self.subTest(rel=rel, new=new[:40]):
                text = read_real(rel)
                self.assertIsNotNone(text)
                self.assertEqual(text.count(new), 1)
                if old is not None:
                    self.assertNotIn(old, text)


if __name__ == "__main__":
    unittest.main()
