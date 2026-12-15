"""Absence check of a short question id in command output (flake FLAKEq3, main CI run 46291183566).

A bare ``assertNotIn("q3", out)`` also matches the random four-character suffix of a freshly minted decision id
(``DEC-20261110-q3tc``; ids.ALPHABET holds ``q`` and ``3``), so it failed about once in a few hundred runs. The check here
asserts the qualified form the code prints (``<slug>:<qid>``, as in ``a-plan:q3``) and, as strictly as the bare check was
for every real output, the id as a standalone token: not preceded or followed by a letter or digit. A token inside a
longer word, which every real print of a question id is not, is the only text it no longer matches."""
import re


def bare_qid_pattern(qid: str):
    """The pattern for ``qid`` as a standalone token (a letter or digit on neither side)."""
    return re.compile(r"(?<![0-9A-Za-z])%s(?![0-9A-Za-z])" % re.escape(qid))


def assert_qid_absent(test, text: str, slug: str, qid: str) -> None:
    """Fail ``test`` when ``text`` holds the qualified id ``slug:qid`` or ``qid`` as a standalone token."""
    test.assertNotIn("%s:%s" % (slug, qid), text)
    test.assertIsNone(bare_qid_pattern(qid).search(text), "%s appears as a standalone token in %r" % (qid, text))
