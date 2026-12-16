import os
import subprocess as sp
import sys

import pytest

from .conftest import _make_pyconfig


def _setup_fake_pyconfig(tmp_path, monkeypatch, help_script):
    """Create a fake python-config script and intercept its Popen calls."""
    fake_py = tmp_path / "python"
    fake_py.write_text("")
    fake_conf = tmp_path / "python3-config"
    fake_conf.write_text(
        f"""\
import sys
args = sys.argv[1:]
if "--help" in args:
{help_script}
elif "--ldflags" in args:
    if "--embed" in args:
        print("-lpython -lm")
    else:
        print("-lm")
"""
    )

    fake_conf_path = os.path.realpath(fake_conf)
    orig_popen = sp.Popen

    def fake_popen(cmd, *args, **kwargs):
        if isinstance(cmd, list) and cmd and cmd[0] == fake_conf_path:
            cmd = [sys.executable, fake_conf_path, *cmd[1:]]
        return orig_popen(cmd, *args, **kwargs)

    monkeypatch.setattr(sp, "Popen", fake_popen)
    return fake_py


@pytest.mark.parametrize(
    "help_script",
    [
        "    print('Usage: python3-config [--ldflags|--embed]')",
        (
            "    print('Usage: python3-config [--ldflags|--embed]',"
            " file=sys.stderr)"
        ),
        (
            "    print('Usage: python3-config [--ldflags|--embed]',"
            " file=sys.stderr)\n    sys.exit(1)"
        ),
    ],
    ids=["stdout", "stderr", "stderr_nonzero"],
)
def test_pyconfig_detects_embed(tmp_path, monkeypatch, help_script):
    """Detect --embed even when python-config --help writes to stderr."""
    fake_py = _setup_fake_pyconfig(tmp_path, monkeypatch, help_script)
    pyconfig_func = _make_pyconfig(str(fake_py))
    assert pyconfig_func("ldflags") == ["-lpython", "-lm"]


def test_pyconfig_without_embed(tmp_path, monkeypatch):
    """Do not pass --embed when python-config --help does not list it."""
    fake_py = _setup_fake_pyconfig(
        tmp_path,
        monkeypatch,
        "    print('Usage: python3-config [--ldflags]', file=sys.stderr)",
    )
    pyconfig_func = _make_pyconfig(str(fake_py))
    assert pyconfig_func("ldflags") == ["-lm"]
