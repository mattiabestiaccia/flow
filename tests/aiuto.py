"""Aiuti comuni delle prove."""
import contextlib
import io
import os
import sys
from pathlib import Path
from unittest import mock

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "src"))

from flow import cli  # noqa: E402


def lancia(argv, ambiente=None, servizi=None):
    """Lancia la CLI in processo. Restituisce (codice, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    amb = {"HOME": "/nonesiste", "PATH": os.environ.get("PATH", "")}
    amb.update(ambiente or {})
    with mock.patch.dict(os.environ, amb, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            codice = cli.main(list(argv), servizi)
        except SystemExit as e:  # -h e --version di argparse
            codice = e.code or 0
    return codice, out.getvalue(), err.getvalue()
