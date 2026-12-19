"""Task 4d.4 part B, final review fix round 1 (A2, F-20261129-jgqm), moved here by fix round 2 (D3): a FIFO is never opened blocking.

``init``'s ``_read_data`` opens the file of a path key with ``os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)``, so a FIFO at the path of
``paths.index`` is a refused object and not a hang. The test records the flag of the open of ``INDEX.md`` and adds ``O_NONBLOCK`` itself,
so it never blocks, whatever ``init`` passes. It lives in a module of its own: against the mutant that drops the flag, every FIFO member
of ``tests.test_init_existing_objects`` blocks in the open until the runner's time limit (a TIMEOUT, which fails the mutant summary of
``the retired CI mutation runner``), while this module fails on its assertion in a second. The module holds no other test, and imports the fixtures
of ``tests.test_init_existing_objects.Cases``, a base class with no test method of its own, so no test of that module runs twice."""
import os
import tempfile
from unittest import mock

from gates.tools import init
from tests import test_init_existing_objects as existing


class TestFifoOpen(existing.Cases):
    def test_fifo_is_opened_nonblocking(self):  # A2 (init.py ``_read_data``): a FIFO is never opened blocking, so the open flag has O_NONBLOCK
        real, flags = os.open, []

        def opener(path, flag, *args, **kwargs):
            if type(path) is str and path.endswith("/INDEX.md"):
                flags.append(flag)
            return real(path, flag | os.O_NONBLOCK, *args, **kwargs)  # the test itself never blocks, whatever ``init`` passes
        with tempfile.TemporaryDirectory(dir=self.tmp) as d:
            root, answers = self.build(os.path.realpath(d), ("index", "default", "fifo"))
            with mock.patch.object(init.os, "open", side_effect=opener):
                code, out = self.init("plan", root, answers)
        self.assertEqual(code, 1, out)
        self.assertTrue(flags and all(f & os.O_NONBLOCK for f in flags), flags)
