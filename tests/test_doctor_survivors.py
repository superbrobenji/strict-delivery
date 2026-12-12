"""Task 4d.4 part C2: the doctor planted bugs of table 4d.3 that survived the full run at ee8ca35 and name no killing test
yet (``d3-dr-72-2``, ``d3-dr-72-3``, ``d3-dr-82-3``, ``d3-dr-102-3``, ``d3-dr-132-1``, ``d3-dr-135-1``,
``d3-dr-137-3``, ``d3-dr-191-2``).

Every test goes through ``doctor.main`` (``Base.run_doctor``) on a sandbox repository: every path lies in the test's own
mkdtemp sandbox (``self.tmp``). The OSError a real filesystem raises only on a race or a fault (an ``lstat``, an
``fstat`` or an ``open`` of one name that fails after the check; an ``rev-parse`` that fails) is injected for that one
name by a wrapper that calls the real function for every other call. The reasons are asserted whole, so a changed
message, a changed ``strerror`` fallback and a changed branch all fail."""
import errno
import os
from unittest import mock

from gates.tools import doctor
from tests.doctor_base import Base

CONFIG = ".strict-delivery/config.yml"
GONE = "disk gone"


def fail_line(lines, id_):
    found = [ln for ln in lines if ln.startswith("FAIL doctor.%s:" % id_)]
    return found


class DoctorSurvivorsTest(Base):
    def out(self, *argv):
        code, out, err = self.run_doctor(*argv)
        self.assertEqual(err, "")
        return code, out.splitlines()

    def input_reason(self):
        """The one ``doctor.input`` line of the run (the refusal of the config read ends the run there)."""
        code, lines = self.out()
        self.assertEqual(code, 1)
        found = fail_line(lines, "input")
        self.assertEqual(len(found), 1, lines)
        return found[0]

    # ----------------------------------------------------------------------- _read_bytes: the root cannot be opened
    def test_root_that_cannot_be_opened_after_the_config_read_gives_its_strerror(self):  # d3-dr-72-2, d3-dr-72-3
        real, opens = os.open, []

        def open_(path, flags, *a, dir_fd=None, **kw):
            if dir_fd is None and path == self.r:
                opens.append(path)
                if len(opens) == 2:  # the first is the config read; the second is the context read
                    raise OSError(errno.EIO, GONE)
            return real(path, flags, *a, dir_fd=dir_fd, **kw)
        with mock.patch.object(os, "open", open_):
            code, lines = self.out()
        self.assertEqual(code, 1)
        self.assertEqual(fail_line(lines, "context"),
                         ["FAIL doctor.context: .strict-delivery/context.yml: cannot be read (%s)" % GONE])

    # ------------------------------------------------------ _read_bytes: a component fails to lstat for another reason
    def test_lstat_of_a_component_failing_gives_its_strerror(self):  # d3-dr-82-3
        real = os.lstat

        def lstat(path, *a, dir_fd=None, **kw):
            if dir_fd is not None and path == ".strict-delivery":
                raise OSError(errno.EIO, GONE)
            return real(path, *a, dir_fd=dir_fd, **kw)
        with mock.patch.object(os, "lstat", lstat):
            self.assertEqual(self.input_reason(), "FAIL doctor.input: %s: cannot be read (%s)" % (CONFIG, GONE))

    # --------------------------------------------------- _read_bytes: the fstat or the read of the opened file fails
    def test_fstat_of_the_opened_file_failing_gives_its_strerror(self):  # d3-dr-102-3
        with mock.patch.object(os, "fstat", side_effect=OSError(errno.EIO, GONE)):
            self.assertEqual(self.input_reason(), "FAIL doctor.input: %s: cannot be read (%s)" % (CONFIG, GONE))

    # -------------------------------------------------------------- _open_reason: the open of the last name fails
    def open_fails(self, error, stat_error=None):
        real_open, real_stat = os.open, os.stat

        def open_(path, flags, *a, dir_fd=None, **kw):
            if dir_fd is not None and path == "config.yml":
                raise error
            return real_open(path, flags, *a, dir_fd=dir_fd, **kw)

        def stat_(path, *a, dir_fd=None, **kw):
            if stat_error is not None and dir_fd is not None and path == "config.yml":
                raise stat_error
            return real_stat(path, *a, dir_fd=dir_fd, **kw)
        with mock.patch.object(os, "open", open_), mock.patch.object(os, "stat", stat_):
            return self.input_reason()

    def test_open_failing_with_enotdir_and_no_symlink_found_is_not_a_directory(self):  # d3-dr-132-1, d3-dr-135-1
        reason = self.open_fails(OSError(errno.ENOTDIR, os.strerror(errno.ENOTDIR)), OSError(errno.EIO, GONE))
        self.assertEqual(reason, "FAIL doctor.input: %s: parent %s is not a directory" % (CONFIG, CONFIG))

    def test_open_failing_for_another_reason_gives_its_strerror(self):  # d3-dr-137-3, d3-dr-135-1
        reason = self.open_fails(OSError(errno.EIO, GONE))
        self.assertEqual(reason, "FAIL doctor.input: %s: cannot be read (%s)" % (CONFIG, GONE))

    # ------------------------------------------------------------------ _common_dir: the git call names itself
    def test_git_common_dir_failing_is_named_by_its_label(self):  # d3-dr-191-2
        real = doctor.gitinfo._run

        def run(root, name, args, *a, **kw):
            if args == ["rev-parse", "--git-common-dir"]:
                args = ["rev-parse", "--verify", "no-such-ref-for-the-test"]  # git exits 128
            return real(root, name, args, *a, **kw)
        with mock.patch.object(doctor.gitinfo, "_run", run):
            code, lines = self.out()
        self.assertEqual(code, 1)
        self.assertEqual(fail_line(lines, "extras"),
                         ["FAIL doctor.extras: cannot be checked: git rev-parse --git-common-dir failed (exit 128)"])
