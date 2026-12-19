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

    def doctor_riporta_la_configurazione_rotta(self, ambiente):
        codice, out, err = lancia(["doctor"], ambiente)
        self.assertEqual(codice, 1)
        self.assertEqual(err, "")
        self.assertRegex(out, r"MANCA\s+configurazione: ")
        for altro in ("python:", "git:", "token di Notion:"):
            self.assertIn(altro, out)
        codice, out, _ = lancia(["doctor", "--json"], ambiente)
        self.assertEqual(codice, 1)
        controlli = {c["nome"]: c for c in json.loads(out)["controlli"]}
        self.assertEqual(controlli["configurazione"]["esito"], "manca")
        self.assertTrue(controlli["configurazione"]["rimedio"])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root legge anche i file con permessi 000")
    def test_file_illeggibile(self):
        self.file.write_text('[github]\nramo_base = "dev"\n', encoding="utf-8")
        self.file.chmod(0)
        self.addCleanup(self.file.chmod, 0o600)
        codice, _, err = lancia(["config", "mostra"], self.amb())
        self.assertEqual(codice, 3)
        self.assertIn("errore:", err)
        self.assertIn("rimedio:", err)
        self.doctor_riporta_la_configurazione_rotta(self.amb())

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root attraversa anche le cartelle con permessi 000")
    def test_cartella_illeggibile_non_vale_come_file_assente(self):
        cartella = Path(self.tmp.name) / "chiusa"
        cartella.mkdir()
        file = cartella / "config.toml"
        file.write_text('[github]\nramo_base = "dev"\n', encoding="utf-8")
        cartella.chmod(0)
        self.addCleanup(cartella.chmod, 0o700)
        ambiente = {"FLOW_CONFIG": str(file)}
        codice, out, err = lancia(["config", "mostra"], ambiente)
        self.assertEqual(codice, 3)
        self.assertEqual(out, "")
        self.assertIn("rimedio:", err)
        self.doctor_riporta_la_configurazione_rotta(ambiente)

    def test_una_cartella_al_posto_del_file_e_un_errore(self):
        codice, _, err = lancia(["config", "mostra"], {"FLOW_CONFIG": self.tmp.name})
        self.assertEqual(codice, 3)
        self.assertIn("rimedio:", err)

    def test_doctor_con_toml_rotto_o_gestore_sconosciuto(self):
        self.file.write_text("[github\n", encoding="utf-8")
        with self.subTest("toml rotto"):
            self.doctor_riporta_la_configurazione_rotta(self.amb())
        self.file.unlink()
        with self.subTest("gestore sconosciuto"):
            self.doctor_riporta_la_configurazione_rotta(self.amb(FLOW_WORKTREE_GESTORE="boh"))

    def doctor_json(self, ambiente):
        codice, out, _ = lancia(["doctor", "--json"], ambiente)
        return codice, {c["nome"]: c for c in json.loads(out)["controlli"]}

    def test_doctor_con_toml_rotto_usa_ancora_le_variabili_dell_ambiente(self):
        self.file.write_text("[github\n", encoding="utf-8")
        codice, controlli = self.doctor_json(self.amb(FLOW_NOTION_PAGINA_MADRE="abc", FLOW_WORKTREE_GESTORE="git"))
        self.assertEqual(codice, 1)
        self.assertEqual(controlli["configurazione"]["esito"], "manca")
        self.assertEqual(controlli["pagina madre di Notion"]["esito"], "ok")
        self.assertEqual(controlli["worktree"]["esito"], "ok")
        self.assertIn("git", controlli["worktree"]["dettaglio"])

    def test_doctor_con_un_valore_sbagliato_tiene_gli_altri_valori_del_file(self):
        self.file.write_text('[notion]\npagina_madre = "abc"\n[github]\nramo_base = 3\n', encoding="utf-8")
        codice, controlli = self.doctor_json(self.amb(FLOW_WORKTREE_GESTORE="git"))
        self.assertEqual(codice, 1)
        self.assertEqual(controlli["configurazione"]["esito"], "manca")
        self.assertIn("ramo_base", controlli["configurazione"]["dettaglio"])
        self.assertEqual(controlli["pagina madre di Notion"]["esito"], "ok")

    def test_una_sezione_che_non_e_una_tabella_e_un_errore(self):
        for testo in ('worktree = "git"\n', '[[github]]\nramo_base = "dev"\n'):
            with self.subTest(testo=testo):
                self.file.write_text(testo, encoding="utf-8")
                codice, _, err = lancia(["config", "mostra"], self.amb())
                self.assertEqual(codice, 3)
                self.assertIn("tabella", err)
                self.assertIn("rimedio:", err)
                codice, controlli = self.doctor_json(self.amb())
                self.assertEqual(codice, 1)
                self.assertEqual(controlli["configurazione"]["esito"], "manca")

    def test_doctor_con_gestore_sconosciuto_nel_file_non_lo_esegue(self):
        self.file.write_text('[notion]\npagina_madre = "abc"\n[worktree]\ngestore = "boh"\n', encoding="utf-8")
        codice, controlli = self.doctor_json(self.amb())
        self.assertEqual(codice, 1)
        self.assertEqual(controlli["worktree"]["esito"], "manca")
        self.assertIn("boh", controlli["worktree"]["dettaglio"])
        self.assertEqual(controlli["pagina madre di Notion"]["esito"], "ok")

    def test_doctor_con_gestore_sconosciuto_non_lo_da_per_buono(self):
        codice, controlli = self.doctor_json(self.amb(FLOW_WORKTREE_GESTORE="boh"))
        self.assertEqual(codice, 1)
        self.assertEqual(controlli["worktree"]["esito"], "manca")
        self.assertIn("boh", controlli["worktree"]["dettaglio"])

if __name__ == "__main__":
    unittest.main()
