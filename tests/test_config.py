import json
import os
import tempfile
import unittest
from pathlib import Path

from tests.aiuto import lancia

from flow import config
from flow.errori import ErroreFlow


class Carica(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "config.toml"

    def amb(self, **altro):
        return {"FLOW_CONFIG": str(self.file), **altro}

    def test_senza_file_valgono_i_predefiniti(self):
        cfg = config.carica(self.amb())
        self.assertFalse(cfg.file_presente)
        self.assertEqual(cfg["github.ramo_base"], "develop")
        self.assertEqual(cfg.valori["github.ramo_base"].fonte, "predefinito")
        self.assertFalse(cfg.token_notion_presente)

    def test_il_file_prevale_sui_predefiniti_e_l_ambiente_sul_file(self):
        self.file.write_text('[github]\nramo_base = "dev"\nowner = "gao318"\n', encoding="utf-8")
        cfg = config.carica(self.amb(FLOW_GITHUB_OWNER="altro"))
        self.assertEqual((cfg["github.ramo_base"], cfg.valori["github.ramo_base"].fonte), ("dev", "file"))
        self.assertEqual((cfg["github.owner"], cfg.valori["github.owner"].fonte), ("altro", "ambiente"))

    def test_percorso_predefinito_segue_xdg_e_home(self):
        self.assertEqual(config.percorso_file({"HOME": "/h"}), Path("/h/.config/flow/config.toml"))
        self.assertEqual(config.percorso_file({"HOME": "/h", "XDG_CONFIG_HOME": "/x"}), Path("/x/flow/config.toml"))

    def test_toml_rotto_dice_causa_e_rimedio(self):
        self.file.write_text("[github\n", encoding="utf-8")
        with self.assertRaises(ErroreFlow) as c:
            config.carica(self.amb())
        self.assertEqual(c.exception.codice, 3)
        self.assertIn(str(self.file), c.exception.causa)
        self.assertTrue(c.exception.rimedio)

    def test_valore_non_testuale_rifiutato(self):
        self.file.write_text("[github]\nramo_base = 3\n", encoding="utf-8")
        with self.assertRaises(ErroreFlow):
            config.carica(self.amb())

    def test_gestore_sconosciuto_dice_i_valori_validi(self):
        with self.assertRaises(ErroreFlow) as c:
            config.carica(self.amb(FLOW_WORKTREE_GESTORE="boh"))
        self.assertIn("treehouse", c.exception.rimedio)
        self.assertIn("git", c.exception.rimedio)

    def test_token_di_soli_spazi_e_assente(self):
        self.assertFalse(config.carica(self.amb(FLOW_NOTION_TOKEN="  ")).token_notion_presente)
        self.assertTrue(config.carica(self.amb(FLOW_NOTION_TOKEN="x")).token_notion_presente)

    def test_config_mostra_json_e_errore_del_file(self):
        codice, out, _ = lancia(["config", "mostra", "--json"], self.amb())
        self.assertEqual(codice, 0)
        self.assertEqual(json.loads(out)["token_notion"], "assente")
        self.file.write_text("[github\n", encoding="utf-8")
        codice, _, err = lancia(["config", "mostra"], self.amb())
        self.assertEqual(codice, 3)
        self.assertIn("rimedio:", err)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root legge anche i file con permessi 000")
    def test_file_illeggibile_esce_tre_con_rimedio(self):
        self.file.write_text('[github]\nramo_base = "dev"\n', encoding="utf-8")
        self.file.chmod(0)
        self.addCleanup(self.file.chmod, 0o600)
        for argv in (["doctor"], ["config", "mostra"]):
            with self.subTest(argv=argv):
                codice, _, err = lancia(argv, self.amb())
                self.assertEqual(codice, 3)
                self.assertIn("errore:", err)
                self.assertIn("rimedio:", err)


if __name__ == "__main__":
    unittest.main()
