import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import filiera


class Versione(unittest.TestCase):
    def test_ha_una_versione(self):
        self.assertRegex(filiera.__version__, r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
