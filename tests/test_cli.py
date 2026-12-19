import json
import subprocess
import sys
import unittest

from tests.aiuto import RADICE, lancia


class Aiuto(unittest.TestCase):
    def test_h_esce_zero_e_dice_le_quattro_fasi(self):
        codice, out, _ = lancia(["-h"])
        self.assertEqual(codice, 0)
        for fase in ("vibe", "aim", "implement", "no-mistake", "doctor", "esempi:"):
            self.assertIn(fase, out)

    def test_senza_argomenti_mostra_l_aiuto(self):
        codice, out, _ = lancia([])
        self.assertEqual(codice, 0)
        self.assertIn("flow doctor", out)

    def test_h_di_ogni_sottocomando_esce_zero_e_dichiara_che_cosa_tocca(self):
        for comando in ("doctor", "config", "vibe", "aim", "stato", "notion", "implement", "no-mistake", "artefatto"):
            with self.subTest(comando=comando):
                codice, out, _ = lancia([comando, "-h"])
                self.assertEqual(codice, 0)
                self.assertIn("Tocca:", out)

    def test_versione(self):
        codice, out, _ = lancia(["--version"])
        self.assertEqual(codice, 0)
        self.assertRegex(out, r"^flow \d+\.\d+\.\d+")


class UsoSbagliato(unittest.TestCase):
    def test_opzione_sconosciuta_esce_due_con_rimedio(self):
        codice, out, err = lancia(["--boh"])
        self.assertEqual(codice, 2)
        self.assertEqual(out, "")
        self.assertIn("errore:", err)
        self.assertIn("rimedio: flow -h", err)

    def test_opzione_sconosciuta_elenca_le_opzioni_del_comando_sbagliato(self):
        casi = {
            ("--boh",): ("--json", "--version", "rimedio: flow -h"),
            ("doctor", "--boh"): ("--json", "--breve", "rimedio: flow doctor -h"),
            ("doctor", "--breve", "x"): ("--breve", "rimedio: flow doctor -h"),
            ("config", "mostra", "--boh"): ("--json", "rimedio: flow config mostra -h"),
        }
        for argv, attese in casi.items():
            with self.subTest(argv=argv):
                codice, out, err = lancia(list(argv))
                self.assertEqual(codice, 2)
                self.assertEqual(out, "")
                self.assertIn(argv[-1], err)
                for attesa in attese:
                    self.assertIn(attesa, err)

    def test_comando_sconosciuto_dice_i_valori_validi(self):
        codice, _, err = lancia(["pippo"])
        self.assertEqual(codice, 2)
        self.assertIn("doctor", err)
        self.assertIn("vibe", err)

    def test_errore_d_uso_in_json_va_su_stdout(self):
        codice, out, err = lancia(["pippo", "--json"])
        self.assertEqual(codice, 2)
        self.assertEqual(err, "")
        dati = json.loads(out)
        self.assertEqual(dati["codice"], 2)
        self.assertIn("rimedio", dati)

    def test_un_opzione_abbreviata_non_vale(self):
        codice, out, _ = lancia(["doctor", "--jso"])
        self.assertEqual(codice, 2)
        self.assertEqual(out, "")

    def test_config_senza_gesto(self):
        codice, _, err = lancia(["config"])
        self.assertEqual(codice, 2)
        self.assertIn("mostra", err)


class FasiNonCostruite(unittest.TestCase):
    def test_ogni_fase_esce_tre_e_cita_la_sua_issue(self):
        attese = {"vibe": 2, "aim": 2, "stato": 2, "notion": 2, "implement": 3, "no-mistake": 4, "artefatto": 5}
        for fase, issue in attese.items():
            with self.subTest(fase=fase):
                codice, _, err = lancia([fase, "qualcosa", "--con", "opzioni"])
                self.assertEqual(codice, 3)
                self.assertIn(f"/issues/{issue}", err)
                self.assertIn(f"flow {fase} -h", err)


class Doctor(unittest.TestCase):
    def test_json_si_legge_e_il_codice_segue_a_posto(self):
        codice, out, _ = lancia(["doctor", "--json"])
        dati = json.loads(out)
        self.assertEqual(dati["totale"], len(dati["controlli"]))
        self.assertEqual(codice, 0 if dati["a_posto"] else 1)

    def test_json_vale_prima_e_dopo_il_sottocomando(self):
        _, prima, _ = lancia(["--json", "doctor"])
        _, dopo, _ = lancia(["doctor", "--json"])
        self.assertEqual(json.loads(prima)["totale"], json.loads(dopo)["totale"])

    def test_senza_token_esce_uno_e_non_stampa_segreti(self):
        codice, out, _ = lancia(["doctor"])
        self.assertEqual(codice, 1)
        self.assertIn("FLOW_NOTION_TOKEN", out)

    def test_il_valore_del_token_non_compare_mai(self):
        segreto = "ntn_valore-che-non-deve-uscire"
        for argv in (["doctor"], ["doctor", "--json"], ["config", "mostra"], ["config", "mostra", "--json"]):
            with self.subTest(argv=argv):
                _, out, err = lancia(argv, {"FLOW_NOTION_TOKEN": segreto})
                self.assertNotIn(segreto, out + err)
                self.assertIn("presente", out)


class Lanciatore(unittest.TestCase):
    def test_bin_flow_parte_da_un_clone(self):
        r = subprocess.run([sys.executable, str(RADICE / "bin" / "flow"), "--version"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("flow", r.stdout)

    def test_modulo(self):
        r = subprocess.run(
            [sys.executable, "-m", "flow", "pippo"], capture_output=True, text=True, env={"PYTHONPATH": str(RADICE / "src"), "PATH": "/usr/bin:/bin"}
        )
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
