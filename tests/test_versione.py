import contextlib
import io
import json
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import flow


class Versione(unittest.TestCase):
    def test_ha_una_versione(self):
        self.assertRegex(flow.__version__, r"^\d+\.\d+\.\d+$")


class PythonVecchio(unittest.TestCase):
    def lancia(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "version_info", (3, 10, 12, "final", 0)), mock.patch.object(sys, "argv", ["flow", *argv]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as uscita:
            flow.richiede_python()
        return uscita.exception.code, out.getvalue(), err.getvalue()

    def test_esce_tre_con_errore_e_rimedio(self):
        codice, out, err = self.lancia(["doctor"])
        self.assertEqual(codice, 3)
        self.assertEqual(out, "")
        self.assertIn("errore:", err)
        self.assertIn("3.10.12", err)
        self.assertIn("rimedio:", err)

    def test_con_json_l_errore_si_legge_come_json(self):
        codice, out, _ = self.lancia(["doctor", "--json"])
        self.assertEqual(codice, 3)
        self.assertEqual(json.loads(out)["codice"], 3)

    def test_python_recente_prosegue(self):
        self.assertIsNone(flow.richiede_python())


if __name__ == "__main__":
    unittest.main()
