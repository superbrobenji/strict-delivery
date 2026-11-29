"""Tests of Task READMEsplit (owner 2026-11-29: the README becomes a front page; its status, architecture and roadmap move to
docs/; CONTRIBUTING.md and SECURITY.md are first drafts): every relative link in the six documents resolves to a tracked file.

The six documents are read from the repository root and checked by ``link_problems``, the one function the real check and the
bad-sample checks both call. A link is checked as written: the target is percent-decoded, the part after ``#`` or ``?`` is
dropped, the path is resolved against the document's own directory and compared, exactly (no case folding), with the paths
``git ls-files`` lists. Fail closed: a scheme other than http, https and mailto, an absolute path, an empty target, a path that
leaves the repository, a directory and a missing file are each a named problem. Links inside fenced code blocks and code spans
are examples, not links, and are not read.

Input-domain table (row: input -> verdict -> test):
  L1  a relative link to a tracked file, with or without a #fragment, from the root and from docs/ -> no problem -> test_good_links
  L2  a link to a file that is not tracked, a directory, a wrong case, a #fragment on a missing file -> "not a tracked file"
      -> test_broken_links
  L3  an absolute path, ``..`` out of the repository, an empty target, a scheme (javascript:, file:, ftp:) -> refused with the
      named problem -> test_refused_links
  L4  http, https, mailto and #fragment-only targets -> not read (no network call; the fragment is the page's own) -> test_external_links
  L5  reference definitions ``[x]: path``, inline links with a title, html href and src, a <...> target -> read like inline
      links -> test_link_forms
  L6  a link inside a fenced block or a code span -> not read -> test_code_is_not_read
  L7  percent-encoded names (%20) and a tracked path with a space, non-ASCII names -> decoded, then compared exactly -> test_encoded_names
  L8  the six real documents: each is tracked, each is read as UTF-8, README.md links to the five others and to LICENSE
      -> test_real_documents (red on the parent: docs/status.md, docs/architecture.md, docs/roadmap.md, CONTRIBUTING.md and
      SECURITY.md do not exist there)
  H1  path rows (symlink, FIFO, parent swapped, outside the root): the check opens only the six fixed documents, by name, and
      never opens a link target; it only compares text with the index. A target that leaves the root is row L3. A symlink or
      directory target is not a regular tracked file: a directory is never in the index (L2), a tracked symlink is an index entry
      and resolves (git tracks it; the checker does not follow it).
  PC1 numeric text of 4300 and 4301 digits (a target that is a long number resolves to a missing file, no int() is called),
      Unicode look-alikes (compared exactly, no str.lower), BaseExceptionGroup (absent on 3.9; nothing here raises one)
      -> test_long_and_unicode_targets"""
import os
import posixpath
import re
import subprocess
import unittest
from urllib.parse import unquote

from tests import prose_check as pc

DOCS = ("README.md", "docs/status.md", "docs/architecture.md", "docs/roadmap.md", "CONTRIBUTING.md", "SECURITY.md")
README_LINKS = ("docs/status.md", "docs/architecture.md", "docs/roadmap.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE = re.compile(r"\]\(\s*(<[^>]*>|(?:[^()\s]|\([^()\s]*\))*)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
REFERENCE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)", re.M)
HTML = re.compile(r"""(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
EXTERNAL = ("http", "https", "mailto")


def strip_code(text):
    """The text without fenced code blocks and code spans."""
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
        out.append(CODE_SPAN.sub("", line))
    return "\n".join(out)


def link_targets(text):
    """Every link target of the text, as written (angle brackets removed)."""
    plain = strip_code(text)
    found = [m.group(1) for m in INLINE.finditer(plain)]
    found += [m.group(1) for m in REFERENCE.finditer(plain)]
    for m in HTML.finditer(plain):
        found.append(m.group(1) if m.group(1) is not None else m.group(2))
    return [t[1:-1] if t.startswith("<") and t.endswith(">") else t for t in found]


def link_problems(rel, text, tracked):
    """Problems of every relative link of the document ``rel`` (a /-separated path from the root): a list of strings."""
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
        if target.startswith("#"):
            continue
        path = unquote(re.split(r"[#?]", target, 1)[0])
        if path.startswith("/") or "\\" in path:
            out.append("%s: %s: absolute or backslash path" % (rel, target))
            continue
        if path == "":
            out.append("%s: %s: empty link path" % (rel, target))
            continue
        full = posixpath.normpath(posixpath.join(posixpath.dirname(rel), path))
        if full == ".." or full.startswith("../"):
            out.append("%s: %s: leaves the repository" % (rel, target))
        elif full not in tracked:
            out.append("%s: %s: not a tracked file" % (rel, target))
    return out


def tracked_files():
    """The set of paths ``git ls-files`` lists at the repository root."""
    p = subprocess.run(["git", "-C", pc.REPO_ROOT, "ls-files", "-z"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise AssertionError("git ls-files failed: %r" % p.stderr)
    return {os.fsdecode(n) for n in p.stdout.split(b"\0") if n}


TRACKED = {"README.md", "LICENSE", "docs/a.md", "docs/sub/b.md", "docs/with space.md", "docs/café.md", "CONTRIBUTING.md"}


class LinkProblemsTest(unittest.TestCase):
    def check(self, text, rel="README.md"):
        return link_problems(rel, text, TRACKED)

    def test_good_links(self):
        self.assertEqual(self.check("[a](docs/a.md) [b](docs/sub/b.md#h) [l](LICENSE) [c](./CONTRIBUTING.md)"), [])
        self.assertEqual(self.check("[r](../README.md) [s](sub/b.md#x) [t](a.md?plain=1)", rel="docs/x.md"), [])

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
                 ("ftp://x/y", "unsupported scheme"), ("#", None), ("?x", "empty link path"))
        for target, problem in cases:
            with self.subTest(target=target):
                want = [] if problem is None else ["README.md: %s: %s" % (target, problem)]
                self.assertEqual(self.check("[x](%s)" % target), want)
        self.assertEqual(self.check("[x](<>)"), ["README.md: empty link target"])
        self.assertEqual(self.check("[x]()"), ["README.md: empty link target"])

    def test_external_links(self):
        text = "[a](https://example.org/x) [b](http://example.org) [c](mailto:a@example.org) [d](#anchor) [e](HTTPS://X.org/y)"
        self.assertEqual(self.check(text), [])

    def test_link_forms(self):
        self.assertEqual(self.check("[x][1]\n\n[1]: docs/a.md\n[2]: <docs/with space.md>\n"), [])
        self.assertEqual(self.check("[1]: docs/gone.md \"t\"\n"), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check("[x](docs/a.md \"title\") [y](docs/a.md 'title') [z](<docs/with space.md>)"), [])
        self.assertEqual(self.check("[x](docs/gone.md \"title\")"), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check('<a href="docs/gone.md">x</a>'), ["README.md: docs/gone.md: not a tracked file"])
        self.assertEqual(self.check("<img src='docs/gone.png'>"), ["README.md: docs/gone.png: not a tracked file"])
        self.assertEqual(self.check('<a href="docs/a.md">x</a><img src="LICENSE">'), [])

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
            with open(os.path.join(pc.REPO_ROOT, rel), "rb") as f:
                text = f.read().decode("utf-8")
            problems += link_problems(rel, text, tracked)
        self.assertEqual(problems, [])

    def test_readme_links_to_every_other_page(self):
        with open(os.path.join(pc.REPO_ROOT, "README.md"), "rb") as f:
            targets = {re.split(r"[#?]", unquote(t), 1)[0] for t in link_targets(f.read().decode("utf-8"))}
        self.assertEqual([p for p in README_LINKS if p not in targets], [])


if __name__ == "__main__":
    unittest.main()
