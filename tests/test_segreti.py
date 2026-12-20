"""Il token di Notion preso da un file sops: una voce sola, mai stampata."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tests.aiuto import lancia

from flow import config, segreti
from flow.errori import PRECONDIZIONE, ErroreFlow

SEGRETO = "ntn_valore-che-non-deve-uscire"


class Sops:
    """Fa le veci di sops: registra la chiamata e risponde come deciso."""

    def __init__(self, codice=0, uscita=SEGRETO + "\n", errore="", eccezione=None):
        self.codice, self.uscita, self.errore, self.eccezione = codice, uscita, errore, eccezione
        self.chiamate = []

    def __call__(self, argomenti, **altro):
        self.chiamate.append((argomenti, altro))
        if self.eccezione:
            raise self.eccezione
        return SimpleNamespace(returncode=self.codice, stdout=self.uscita, stderr=self.errore)


class TestSegreti(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "agenti.sops.yaml"
        self.file.write_text("ALTRA_VOCE: ENC[x]\nFLOW_NOTION_TOKEN: ENC[y]\nsops:\n    age: []\n", encoding="utf-8")

    def amb(self, **altro):
        return {"HOME": self.tmp.name, "FLOW_CONFIG": str(Path(self.tmp.name) / "manca.toml"), **altro}

    def test_chiede_a_sops_la_sola_voce_del_token(self):
        sops = Sops()
        ambiente = {"HOME": "/casa", "PATH": "/usr/bin", "FLOW_NOTION_TOKEN": "", "ALTRO_SEGRETO": "x", "SOPS_AGE_KEY_FILE": "/chiave"}
        self.assertEqual(segreti.leggi_token(self.file, ambiente, sops), SEGRETO)
        argomenti, altro = sops.chiamate[0]
        self.assertEqual(argomenti, ["sops", "decrypt", "--extract", '["FLOW_NOTION_TOKEN"]', str(self.file)])
        self.assertEqual(altro["env"], {"HOME": "/casa", "PATH": "/usr/bin", "SOPS_AGE_KEY_FILE": "/chiave"})
        self.assertTrue(altro["capture_output"])
        self.assertNotIn("text", altro)
        self.assertEqual(altro["timeout"], segreti.ATTESA)

    def test_ogni_guasto_esce_tre_con_rimedio_e_senza_l_uscita_di_sops(self):
        casi = [
            Sops(codice=128, uscita="", errore="errore con " + SEGRETO),
            Sops(uscita=""),
            Sops(uscita="riga uno\nriga due\n"),
            Sops(uscita=(SEGRETO + "\rseconda riga").encode()),
            Sops(eccezione=FileNotFoundError("sops")),
            Sops(eccezione=subprocess.TimeoutExpired("sops", 15, output=SEGRETO)),
            Sops(eccezione=PermissionError("no")),
        ]
        for sops in casi:
            with self.subTest(sops=vars(sops)):
                with self.assertRaises(ErroreFlow) as c:
                    segreti.leggi_token(self.file, {"PATH": "/usr/bin"}, sops)
                self.assertEqual(c.exception.codice, PRECONDIZIONE)
                self.assertIn("docs/notion-token.md", c.exception.rimedio)
                self.assertNotIn(SEGRETO, c.exception.causa + c.exception.rimedio)
                self.assertIsNone(c.exception.__cause__)
                self.assertEqual("SOPS_AGE_KEY_FILE" in c.exception.rimedio, sops.codice != 0)

    def test_la_presenza_si_vede_dal_nome_senza_decifrare(self):
        self.assertTrue(segreti.nomina_la_voce(self.file))
        self.file.write_text("ALTRA_VOCE: ENC[x]\n  FLOW_NOTION_TOKEN: rientrata\n", encoding="utf-8")
        self.assertFalse(segreti.nomina_la_voce(self.file))
        self.assertFalse(segreti.nomina_la_voce(Path(self.tmp.name) / "non-c-e"))

    def test_la_fonte_del_token_ambiente_poi_segreti_poi_nulla(self):
        self.assertEqual(config.carica(self.amb()).token_notion_fonte, "")
        con_file = self.amb(FLOW_NOTION_TOKEN_SOPS=str(self.file))
        self.assertEqual(config.carica(con_file).token_notion_fonte, "segreti")
        self.assertTrue(config.carica(con_file).token_notion_presente)
        self.assertEqual(config.carica({**con_file, "FLOW_NOTION_TOKEN": "x"}).token_notion_fonte, "ambiente")
        self.assertEqual(config.carica(self.amb(FLOW_NOTION_TOKEN_SOPS=str(self.file) + ".manca")).token_notion_fonte, "")

    def test_la_tilde_si_risolve_sulla_home_dell_ambiente(self):
        self.assertEqual(segreti.percorso("~/x/y.yaml", {"HOME": "/casa"}), Path("/casa/x/y.yaml"))
        self.assertEqual(segreti.percorso("/a/b.yaml", {"HOME": "/casa"}), Path("/a/b.yaml"))
        self.assertEqual(segreti.percorso("~/x", {"HOME": "/casa", "ALTRO": "1"}), Path("/casa/x"))
        for no in ("  ", "relativo/x.yaml", "~altro/x.yaml", "~"):
            self.assertIsNone(segreti.percorso(no, {"HOME": "/casa"}), no)
        self.assertIsNone(segreti.percorso("~/x", {}))

    def test_un_percorso_non_assoluto_non_e_una_fonte(self):
        for no in ("relativo.yaml", "~altro/agenti.sops.yaml"):
            self.assertEqual(config.carica(self.amb(FLOW_NOTION_TOKEN_SOPS=no)).token_notion_fonte, "", no)

    def test_uscita_di_sops_a_byte_e_non_testo(self):
        self.assertEqual(segreti.leggi_token(self.file, {"PATH": "/usr/bin"}, Sops(uscita=(SEGRETO + "\n").encode())), SEGRETO)
        for sops in (Sops(uscita=b"\xff\xfe"), Sops(eccezione=UnicodeDecodeError("utf-8", b"\xff", 0, 1, "x")), Sops(eccezione=subprocess.SubprocessError("x"))):
            with self.assertRaises(ErroreFlow) as c:
                segreti.leggi_token(self.file, {"PATH": "/usr/bin"}, sops)
            self.assertEqual(c.exception.codice, PRECONDIZIONE)

    def test_config_mostra_dice_da_dove_viene_e_non_decifra(self):
        codice, out, err = lancia(["config", "mostra"], self.amb(FLOW_NOTION_TOKEN_SOPS=str(self.file)))
        self.assertEqual(codice, 0, err)
        self.assertIn("token di Notion: presente (voce FLOW_NOTION_TOKEN del file sops", out)
        self.assertNotIn("ENC[y]", out)

    def test_doctor_senza_sops_da_il_rapporto_con_notion_che_manca(self):
        vuota = Path(self.tmp.name) / "vuota"
        vuota.mkdir()
        ambiente = self.amb(FLOW_NOTION_TOKEN_SOPS=str(self.file), FLOW_NOTION_PAGINA_MADRE="abc", PATH=str(vuota))
        codice, out, err = lancia(["doctor", "--json"], ambiente)
        self.assertEqual(codice, 1, err)
        controlli = {c["nome"]: c for c in json.loads(out)["controlli"]}
        self.assertEqual(controlli["configurazione"]["esito"], "avviso")
        self.assertEqual(controlli["token di Notion"]["esito"], "ok")
        self.assertEqual(controlli["Notion"]["esito"], "manca")
        self.assertIn("sops non e' installato", controlli["Notion"]["dettaglio"])
        self.assertNotIn(SEGRETO, out + err)

    def test_senza_la_voce_ogni_uscita_nomina_il_file_sops(self):
        self.file.write_text("FLOW_NOTION_TOKEN=ENC[y]\n", encoding="utf-8")
        ambiente = self.amb(FLOW_NOTION_TOKEN_SOPS=str(self.file), FLOW_NOTION_PAGINA_MADRE="abc")

        _, out, _ = lancia(["doctor", "--json"], ambiente)
        riga = {c["nome"]: c for c in json.loads(out)["controlli"]}["token di Notion"]
        self.assertEqual(riga["esito"], "manca")
        self.assertIn(str(self.file), riga["dettaglio"])
        self.assertIn("Dal file dei segreti", riga["rimedio"])
        self.assertNotIn("SOPS_AGE_KEY_FILE", riga["rimedio"])

        codice, out, err = lancia(["config", "mostra"], ambiente)
        self.assertEqual(codice, 0, err)
        self.assertIn(f"token di Notion: assente (variabile FLOW_NOTION_TOKEN assente e il file sops {self.file}", out)

        codice, _, err = lancia(["stato"], ambiente)
        self.assertEqual(codice, PRECONDIZIONE)
        self.assertIn(str(self.file), err)
        self.assertIn("Dal file dei segreti", err)

    def test_il_percorso_con_nul_rende_il_token_assente(self):
        file_config = Path(self.tmp.name) / "config.toml"
        file_config.write_text('[notion]\ntoken_sops = "/x\\u0000y"\npagina_madre = "abc"\n', encoding="utf-8")
        ambiente = self.amb(FLOW_CONFIG=str(file_config), PATH=self.tmp.name)

        codice, out, err = lancia(["config", "mostra", "--json"], ambiente)
        self.assertEqual(codice, 0, err)
        self.assertEqual(json.loads(out)["token_notion"], "assente")

        codice, out, err = lancia(["doctor", "--json"], ambiente)
        self.assertEqual(codice, 1, err)
        controlli = {c["nome"]: c for c in json.loads(out)["controlli"]}
        self.assertEqual(controlli["configurazione"]["esito"], "ok")
        self.assertEqual(controlli["token di Notion"]["esito"], "manca")

        codice, _, err = lancia(["stato"], ambiente)
        self.assertEqual(codice, PRECONDIZIONE)
        self.assertIn("manca il token di Notion", err)
        self.assertIn("Dal file dei segreti", err)


if __name__ == "__main__":
    unittest.main()
