"""Prove della fase no-mistake con un gate finto.

Oracolo: parole di Mattia (l'intento «viene scaricato in locale, consumato e si procede»)
e docs/disegno.md: l'intento arriva per file, il file non resta, mai --yes.
"""
from pathlib import Path

from tests.aiuto import lancia
from tests.finti import GhFinto, NotionFinto  # noqa: F401
from tests.test_implement import AMBIENTE_GIT, RIF, ConRepository, git

from flow.github import GitHub


class GateFinto:
    def __init__(self, codice=0, scoppia=False):
        self.codice, self.scoppia = codice, scoppia
        self.chiamate, self.intenti, self.file = [], [], []

    def __call__(self, argomenti, cartella):
        self.chiamate.append((list(argomenti), Path(cartella)))
        if "--intent-file" in argomenti:
            f = Path(argomenti[argomenti.index("--intent-file") + 1])
            self.file.append(f)
            self.intenti.append(f.read_text(encoding="utf-8"))
            assert oct(f.stat().st_mode & 0o777) == "0o600"
        if self.scoppia:
            raise KeyboardInterrupt
        return self.codice


class Gate(ConRepository):
    def setUp(self):
        super().setUp()
        self.flow("implement", "prendi", RIF, "--sessione", "M1", *self.argomenti_comuni)
        self.w = self.worktree()
        self.tmp_intenti = self.tmp / "intenti"
        self.tmp_intenti.mkdir()

    def gate(self, finto, *argv):
        servizi = {"notion": self.finto.cliente(), "github": GitHub(self.gh), "gate": finto}
        amb = {**AMBIENTE_GIT, "HOME": str(self.tmp), "TMPDIR": str(self.tmp_intenti)}
        import tempfile

        tempfile.tempdir = None  # rilegge TMPDIR
        try:
            return lancia(["no-mistake", *argv], amb, servizi=servizi)
        finally:
            tempfile.tempdir = None

    def test_lancia_passa_l_intento_per_file_e_non_lo_lascia(self):
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 0, err)
        argomenti, cartella = finto.chiamate[0]
        self.assertEqual(argomenti[:2], ["axi", "run"])
        self.assertEqual(argomenti[argomenti.index("--base-branch") + 1], "develop")
        self.assertNotIn("--yes", argomenti)
        self.assertEqual(cartella, self.w)
        self.assertEqual(finto.intenti, ["## Richiesta\n\nUna cosa.\n"])
        self.assertFalse(finto.file[0].exists())
        self.assertEqual(list(self.tmp_intenti.iterdir()), [])
        self.assertEqual(self.finto.campo("pannello", "Fase"), "no-mistake")

    def test_il_codice_del_gate_torna_tale_e_quale_e_il_file_sparisce_comunque(self):
        finto = GateFinto(codice=7)
        codice, _, _ = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 7)
        self.assertEqual(list(self.tmp_intenti.iterdir()), [])

    def test_il_file_sparisce_anche_se_il_gate_viene_interrotto(self):
        finto = GateFinto(scoppia=True)
        with self.assertRaises(KeyboardInterrupt):
            self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(len(finto.file), 1)
        self.assertEqual(list(self.tmp_intenti.iterdir()), [])

    def test_stato_chiede_lo_stato_nel_worktree(self):
        finto = GateFinto()
        self.assertEqual(self.gate(finto, "stato", "--cartella", str(self.w))[0], 0)
        self.assertEqual(finto.chiamate, [(["axi", "status"], self.w)])

    def test_ramo_senza_issue_e_modifiche_non_registrate_fermano_prima_del_gate(self):
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.clone))  # ramo main
        self.assertEqual(codice, 3)
        self.assertIn("flow implement prendi", err)
        (self.w / "bozza.txt").write_text("x")
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 3)
        self.assertIn("commit", err)
        codice, _, _ = self.gate(finto, "lancia", "--cartella", str(self.tmp_intenti))
        self.assertEqual(codice, 3)
        self.assertEqual(finto.chiamate, [])

    def test_non_inoltra_opzioni_al_gate(self):
        finto = GateFinto()
        codice, _, _ = self.gate(finto, "lancia", "--yes")
        self.assertEqual(codice, 2)
        self.assertEqual(finto.chiamate, [])

    def test_l_intento_di_un_estraneo_non_arriva_al_gate(self):
        self.gh.issue["mattiabestiaccia/prova"][0]["author"] = {"login": "estraneo"}
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 3)
        self.assertIn("estraneo", err)
        self.assertEqual(finto.chiamate, [])
        self.assertEqual(list(self.tmp_intenti.iterdir()), [])

    def test_issue_non_di_flow(self):
        git(self.w, "checkout", "-q", "-b", "2-a-mano")
        self.gh.issue["mattiabestiaccia/prova"].append({"number": 2, "url": "u", "title": "a mano", "state": "OPEN", "body": "senza riga"})
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 3)
        self.assertIn("issue-intento", err)
        self.assertEqual(finto.chiamate, [])

    def test_ramo_numerato_senza_issue_esce_tre_e_dice_come_legarlo(self):
        """Oracolo: l'intento, «su un ramo senza issue il comando esce 3 e dice come legarlo»."""
        git(self.w, "checkout", "-q", "-b", "99-hotfix")
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 3, err)
        self.assertIn("#99", err)
        self.assertIn("flow implement prendi", err)
        self.assertEqual(finto.chiamate, [])
        self.assertEqual(list(self.tmp_intenti.iterdir()), [])

    def test_gh_guasto_sulla_issue_resta_un_errore_di_servizio(self):
        originale = self.gh.__call__
        self.gh = lambda argomenti, ingresso=None: (1, "", "HTTP 502: Bad Gateway") if argomenti[:2] == ["issue", "view"] else originale(argomenti, ingresso)
        finto = GateFinto()
        codice, _, err = self.gate(finto, "lancia", "--cartella", str(self.w))
        self.assertEqual(codice, 5, err)
        self.assertEqual(finto.chiamate, [])

    def test_la_fase_cambia_solo_da_implement_o_vuota(self):
        """Oracolo: decisione di Mattia (q2), la Fase diventa no-mistake solo da implement o vuota, qualunque sia l'esito."""
        for fase in ("vibe", "aim"):
            self.riga()["Fase"] = {"select": {"name": fase}}
            finto = GateFinto(codice=7)
            codice, _, _ = self.gate(finto, "lancia", "--cartella", str(self.w))
            self.assertEqual(codice, 7)
            self.assertEqual(self.finto.campo("pannello", "Fase"), fase)
            self.assertEqual(list(self.tmp_intenti.iterdir()), [])
            self.assertEqual(len(finto.chiamate), 1)
