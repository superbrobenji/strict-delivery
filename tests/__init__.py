"""The test package: importing it installs the run-time git isolation guard (``tests/git_guard.py``), once."""
from tests import git_guard

git_guard.install()
