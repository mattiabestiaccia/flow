"""Prove dei gesti vibe e aim con Notion e GitHub finti.

Comportamento atteso preso da docs/disegno.md, sezioni 3-6: un comando per
passaggio, rilanciabile senza doppioni, la fase non torna indietro, nulla si
scrive se manca una precondizione.
"""
import json
import tempfile
import unittest
from pathlib import Path

from tests.aiuto import lancia
from tests.finti import GhFinto, NotionFinto

from flow.github import GitHub

REPO = "mattiabestiaccia/prova"


class Base(unittest.TestCase):
    def setUp(self):
        self.finto = NotionFinto()
        self.finto.tabelle["db0"] = "ds0"
        self.gh = GhFinto()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def file(self, nome, testo):
        p = Path(self.tmp.name) / nome
        p.write_text(testo, encoding="utf-8")
        return str(p)

    def flow(self, *argv, **ambiente):
        servizi = {"notion": self.finto.cliente(), "github": GitHub(self.gh)}
        return lancia(list(argv), ambiente, servizi=servizi)

    def ok(self, *argv, **ambiente):
        codice, out, err = self.flow(*argv, **ambiente)
        self.assertEqual(codice, 0, err or out)
        return out

    def fino_ad_aim(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        self.ok("aim", "registra", "pannello", "--aim", self.file("aim.md", "# Aim\n\nFatto quando: X\n"))


class Vibe(Base):
    def test_apri_crea_la_riga_in_fase_vibe_con_chi_chiama(self):
        out = self.ok("vibe", "apri", "pannello", "--titolo", "Pannello delle PR", "--sessione", "M9", FLOW_AGENTE="codex")
        self.assertIn("fatto:", out)
        self.assertEqual(self.finto.campo("pannello", "Nome"), "Pannello delle PR")
        self.assertEqual(self.finto.campo("pannello", "Fase"), "vibe")
        self.assertEqual(self.finto.campo("pannello", "Agente"), "codex")
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "M9")
        self.assertRegex(self.finto.campo("pannello", "Aperto"), r"^\d{4}-\d\d-\d\d$")

    def test_apri_due_volte_non_crea_doppioni(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        scritture = len(self.finto.scritture)
        out = self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        self.assertIn("nulla e' cambiato", out)
        self.assertEqual(len(self.finto.righe), 1)
        self.assertEqual(len(self.finto.scritture), scritture)

    def test_senza_agente_dichiarato_la_colonna_resta_vuota(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello", CLAUDECODE="1", CLAUDE_CONFIG_DIR="/x", CODEX_HOME="/y", PI_CODING_AGENT_DIR="/z")
        self.assertEqual(self.finto.campo("pannello", "Agente"), "")

    def test_id_o_repository_con_a_capo_finale_escono_due_senza_scrivere(self):
        codice, _, _ = self.flow("vibe", "apri", "pannello\n", "--titolo", "x")
        self.assertEqual(codice, 2)
        self.assertEqual(self.finto.chiamate, [])
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        self.ok("aim", "registra", "pannello", "--aim", self.file("aim.md", "# Aim\n"))
        codice, _, _ = self.flow("aim", "issue", "pannello", "--repo", REPO + "\n", "--onda", "1", "--titolo", "t", "--intento", self.file("i.md", "x"))
        self.assertEqual(codice, 2)
        self.assertEqual(self.gh.comandi, [])

    def test_a_vuoto_non_scrive(self):
        out = self.ok("vibe", "apri", "pannello", "--titolo", "Pannello", "--a-vuoto")
        self.assertIn("a vuoto", out)
        self.assertEqual(self.finto.scritture, [])

    def test_id_non_valido_esce_due_senza_chiamare_notion(self):
        codice, _, err = self.flow("vibe", "apri", "Pannello PR", "--titolo", "x")
        self.assertEqual(codice, 2)
        self.assertIn("minuscole", err)
        self.assertEqual(self.finto.chiamate, [])

    def test_registra_carica_i_due_documenti_e_leggi_li_restituisce(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        v, r = self.file("v.md", "# Vibe\n\nDistillato.\n"), self.file("r.md", "# Reference\n\nEsteso.\n")
        self.ok("vibe", "registra", "pannello", "--vibe", v, "--reference", r)
        self.assertEqual(self.finto.documento("vibe.md"), "# Vibe\n\nDistillato.\n")
        self.assertEqual(self.ok("vibe", "leggi", "pannello", "--documento", "reference"), "# Reference\n\nEsteso.\n")
        dati = json.loads(self.ok("vibe", "leggi", "pannello", "--json"))
        self.assertEqual(dati["documento"], "vibe.md")

    def test_registra_uguale_non_scrive_e_diverso_sostituisce(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        v = self.file("v.md", "uno\n")
        self.ok("vibe", "registra", "pannello", "--vibe", v)
        scritture = len(self.finto.scritture)
        self.assertIn("nulla e' cambiato", self.ok("vibe", "registra", "pannello", "--vibe", v))
        self.assertEqual(len(self.finto.scritture), scritture)
        self.ok("vibe", "registra", "pannello", "--vibe", self.file("v.md", "due\n"))
        self.assertEqual(self.finto.documento("vibe.md"), "due\n")
        self.assertEqual(sum(1 for _, t in self.finto.figlie["p1"] if t == "vibe.md"), 1)

    def test_registra_su_lavoro_assente_esce_tre_con_il_comando_che_rimedia(self):
        codice, _, err = self.flow("vibe", "registra", "manca", "--vibe", self.file("v.md", "x"))
        self.assertEqual(codice, 3)
        self.assertIn("flow vibe apri manca", err)

    def test_registra_senza_file_o_con_file_vuoto(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        self.assertEqual(self.flow("vibe", "registra", "pannello")[0], 2)
        self.assertEqual(self.flow("vibe", "registra", "pannello", "--vibe", self.file("v.md", "  \n"))[0], 3)
        self.assertEqual(self.flow("vibe", "registra", "pannello", "--vibe", "/nonesiste/v.md")[0], 3)
        self.assertEqual(self.finto.documento("vibe.md"), None)

    def test_leggi_documento_assente(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        codice, _, err = self.flow("vibe", "leggi", "pannello")
        self.assertEqual(codice, 3)
        self.assertIn("vibe registra", err)


class FaseSconosciuta(Base):
    def test_registra_su_fase_sconosciuta_esce_tre_senza_scrivere(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        for pid in self.finto.righe:
            self.finto.righe[pid]["Fase"] = {"select": {"name": "sospeso"}}
        scritture = len(self.finto.scritture)
        prove = [
            ("vibe", "registra", "pannello", "--vibe", self.file("v.md", "x\n")),
            ("aim", "registra", "pannello", "--aim", self.file("a.md", "y\n")),
        ]
        for argv in prove:
            codice, out, err = self.flow(*argv, "--json")
            self.assertEqual(codice, 3, err or out)
            self.assertIn("sospeso", err + out)
        self.assertEqual(len(self.finto.scritture), scritture)
        self.assertEqual(self.finto.documento("vibe.md"), None)
        self.assertEqual(self.finto.documento("aim.md"), None)


class Aim(Base):
    def test_registra_porta_in_fase_aim_e_non_torna_indietro(self):
        self.fino_ad_aim()
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")
        self.ok("vibe", "registra", "pannello", "--vibe", self.file("v.md", "tardi\n"))
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")

    def test_un_lavoro_puo_cominciare_da_aim_solo_con_il_titolo(self):
        a = self.file("aim.md", "# Aim\n")
        codice, _, err = self.flow("aim", "registra", "diretto", "--aim", a)
        self.assertEqual(codice, 3)
        self.assertIn("--titolo", err)
        self.assertEqual(self.finto.righe, {})
        self.ok("aim", "registra", "diretto", "--aim", a, "--titolo", "Diretto")
        self.assertEqual(self.finto.campo("diretto", "Fase"), "aim")
        self.assertEqual(self.ok("aim", "leggi", "diretto"), "# Aim\n")

    def test_issue_apre_lega_e_porta_la_riga_nascosta(self):
        self.fino_ad_aim()
        intento = self.file("i.md", "## Richiesta\n\nUna cosa.\n\n## Prova\n\nUn comando.\n")
        out = self.ok("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "Onda 1", "--intento", intento, "--json")
        dati = json.loads(out)
        self.assertEqual(dati["issue"]["url"], f"https://github.com/{REPO}/issues/1")
        corpo = self.gh.issue[REPO][0]["body"]
        self.assertTrue(corpo.startswith("## Richiesta"))
        self.assertTrue(corpo.rstrip().endswith("<!-- flow lavoro=pannello onda=1 -->"))
        self.assertEqual(self.finto.campo("pannello", "Repository"), REPO)
        self.assertEqual(self.finto.campo("pannello", "Issue"), f"https://github.com/{REPO}/issues/1")
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")

    def test_issue_rilanciata_non_apre_doppioni_e_un_altra_onda_si_aggiunge(self):
        self.fino_ad_aim()
        intento = self.file("i.md", "## Richiesta\n\nUna cosa.\n")
        argv = ["aim", "issue", "pannello", "--repo", REPO, "--titolo", "Onda", "--intento", intento]
        self.ok(*argv, "--onda", "1")
        self.assertIn("nulla e' cambiato", self.ok(*argv, "--onda", "1"))
        self.assertEqual(len(self.gh.issue[REPO]), 1)
        self.ok(*argv, "--onda", "2")
        self.assertEqual(len(self.gh.issue[REPO]), 2)
        self.assertEqual(self.finto.campo("pannello", "Issue").splitlines(), [f"https://github.com/{REPO}/issues/{n}" for n in (1, 2)])
        self.assertEqual(self.finto.campo("pannello", "Repository"), REPO)

    def test_issue_rilanciata_non_apre_doppioni_se_l_elenco_di_github_e_in_ritardo(self):
        self.fino_ad_aim()
        intento = self.file("i.md", "## Richiesta\n\nUna cosa.\n")
        argv = ["aim", "issue", "pannello", "--repo", REPO, "--titolo", "Onda", "--intento", intento]
        self.ok(*argv, "--onda", "1")
        self.gh.elenco_in_ritardo = True
        self.assertIn("nulla e' cambiato", self.ok(*argv, "--onda", "1"))
        self.assertEqual(len(self.gh.issue[REPO]), 1)
        self.ok(*argv, "--onda", "2")
        self.assertEqual(len(self.gh.issue[REPO]), 2)

    def test_issue_cancellata_ma_ancora_nel_campo_non_blocca(self):
        self.fino_ad_aim()
        intento = self.file("i.md", "## Richiesta\n\nUna cosa.\n")
        argv = ["aim", "issue", "pannello", "--repo", REPO, "--titolo", "Onda", "--intento", intento]
        self.ok(*argv, "--onda", "1")
        self.gh.issue[REPO].clear()
        self.ok(*argv, "--onda", "2")
        self.assertEqual([i["number"] for i in self.gh.issue[REPO]], [2])
        self.assertEqual(self.finto.campo("pannello", "Issue").splitlines(), [f"https://github.com/{REPO}/issues/{n}" for n in (1, 2)])

    def test_un_documento_nuovo_conserva_il_primo_titolo(self):
        self.ok("vibe", "apri", "titolato", "--titolo", "Con titolo")
        testo = "# Il titolo\n\nIl corpo.\n"
        self.ok("vibe", "registra", "titolato", "--vibe", self.file("v.md", testo))
        self.assertEqual(self.finto.documento("vibe.md"), testo)

    def test_issue_riprende_dopo_un_arresto_a_meta(self):
        """La issue e' stata aperta ma la riga non e' stata legata: rilanciare lega senza riaprire."""
        self.fino_ad_aim()
        intento = self.file("i.md", "## Richiesta\n\nUna cosa.\n")
        argv = ["aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "Onda", "--intento", intento]
        self.finto.rompi = lambda metodo, percorso: (500, {"message": "guasto"}) if metodo == "PATCH" else None
        codice, _, err = self.flow(*argv)
        self.assertEqual(codice, 5)
        self.assertIn("rimedio:", err)
        self.assertEqual(len(self.gh.issue[REPO]), 1)
        self.assertEqual(self.finto.campo("pannello", "Issue"), "")
        self.finto.rompi = None
        self.ok(*argv)
        self.assertEqual(len(self.gh.issue[REPO]), 1)
        self.assertEqual(self.finto.campo("pannello", "Issue"), f"https://github.com/{REPO}/issues/1")

    def test_issue_senza_aim_o_con_ingressi_sbagliati_non_scrive(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        intento = self.file("i.md", "## Richiesta\n")
        base = ["aim", "issue", "pannello", "--titolo", "Onda", "--intento", intento]
        codice, _, err = self.flow(*base, "--repo", REPO, "--onda", "1")
        self.assertEqual(codice, 3)
        self.assertIn("aim registra", err)
        self.assertEqual(self.flow(*base, "--repo", "senza-barra", "--onda", "1")[0], 2)
        self.assertEqual(self.flow(*base, "--repo", REPO, "--onda", "0")[0], 2)
        self.assertEqual(self.gh.issue, {})

    def test_intento_troppo_lungo_o_gia_marcato(self):
        self.fino_ad_aim()
        lungo = self.file("l.md", "x" * 50000)
        marcato = self.file("m.md", "testo\n<!-- flow lavoro=altro onda=3 -->\n")
        for f in (lungo, marcato):
            codice, _, _ = self.flow("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "t", "--intento", f)
            self.assertEqual(codice, 3)
        self.assertEqual(self.gh.issue, {})

    def test_l_etichetta_gia_presente_resta_come_l_ha_lasciata_mattia(self):
        self.fino_ad_aim()
        self.gh.etichette[(REPO, "flow")] = "00ff00"
        self.ok("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "Onda", "--intento", self.file("i.md", "x"))
        self.assertEqual(self.gh.etichette[(REPO, "flow")], "00ff00")
        self.assertEqual(len(self.gh.issue[REPO]), 1)

    def test_gh_che_fallisce_esce_cinque(self):
        self.fino_ad_aim()
        self.gh.fallisci = True
        codice, _, err = self.flow("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "t", "--intento", self.file("i.md", "x"))
        self.assertEqual(codice, 5)
        self.assertIn("Not Found", err)


class Stato(Base):
    def test_elenco_vuoto_lo_dice(self):
        self.assertIn("Nessun lavoro", self.ok("stato"))

    def test_elenco_dice_n_di_m_e_rispetta_limite_e_fase(self):
        for i in range(5):
            self.ok("vibe", "apri", f"lavoro-{i}", "--titolo", f"Lavoro {i}")
        self.ok("aim", "registra", "lavoro-3", "--aim", self.file("a.md", "aim"))
        out = self.ok("stato", "--limit", "2")
        self.assertIn("2 di 5 lavori", out)
        self.assertIn("Altri 3", out)
        self.assertIn("5 di 5", self.ok("stato", "--full"))
        dati = json.loads(self.ok("stato", "--fase", "aim", "--json"))
        self.assertEqual((dati["totale"], dati["lavori"][0]["id"]), (1, "lavoro-3"))
        self.assertEqual(self.flow("stato", "--limit", "0")[0], 2)

    def test_un_lavoro_mostra_documenti_e_issue(self):
        self.fino_ad_aim()
        self.ok("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "Onda 1", "--intento", self.file("i.md", "x"))
        out = self.ok("stato", "pannello")
        self.assertIn("documenti: aim.md", out)
        self.assertIn(f"onda 1 [open] {REPO}#1 Onda 1", out)
        dati = json.loads(self.ok("stato", "pannello", "--json"))
        self.assertEqual(dati["issue"], [f"https://github.com/{REPO}/issues/1"])


class Tabella(Base):
    def test_prepara_crea_una_volta_sola(self):
        self.finto.tabelle.clear()
        codice, _, err = self.flow("stato")
        self.assertEqual(codice, 3)
        self.assertIn("flow notion prepara", err)
        self.assertIn("a vuoto", self.ok("notion", "prepara", "--a-vuoto"))
        self.assertEqual(self.finto.tabelle, {})
        self.ok("notion", "prepara")
        self.assertIn("nulla e' cambiato", self.ok("notion", "prepara"))
        self.assertEqual(len(self.finto.tabelle), 1)
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")


class ErroriDiNotion(Base):
    def test_token_rifiutato_e_pagina_non_condivisa(self):
        self.finto.rompi = lambda m, p: (401, {"message": "API token is invalid."})
        codice, _, err = self.flow("stato")
        self.assertEqual(codice, 3)
        self.assertIn("FLOW_NOTION_TOKEN", err)
        self.finto.rompi = lambda m, p: (404, {"message": "Could not find block"})
        codice, _, err = self.flow("stato")
        self.assertEqual(codice, 3)
        self.assertIn("condivisa", err)

    def test_il_token_viaggia_solo_nell_intestazione_e_non_esce(self):
        self.finto.rompi = lambda m, p: (500, {"message": "guasto"})
        _, out, err = self.flow("stato", "--json")
        self.assertEqual(self.finto.token_visti, {"Bearer token-finto"})
        self.assertNotIn("token-finto", out + err)

    def test_due_righe_con_lo_stesso_id_fermano_il_comando(self):
        self.ok("vibe", "apri", "pannello", "--titolo", "Pannello")
        self.finto.righe["doppia"] = dict(self.finto.righe["p1"])
        codice, _, err = self.flow("vibe", "registra", "pannello", "--vibe", self.file("v.md", "x"))
        self.assertEqual(codice, 3)
        self.assertIn("2 righe", err)


class SenzaServizi(unittest.TestCase):
    def test_senza_token_i_comandi_di_notion_escono_tre(self):
        for argv in (["stato"], ["vibe", "apri", "x", "--titolo", "y"], ["notion", "prepara"]):
            with self.subTest(argv=argv):
                codice, _, err = lancia(argv)
                self.assertEqual(codice, 3)
                self.assertIn("docs/notion-token.md", err)

    def test_con_token_ma_senza_pagina_madre(self):
        codice, _, err = lancia(["stato"], {"FLOW_NOTION_TOKEN": "x"})
        self.assertEqual(codice, 3)
        self.assertIn("pagina_madre", err)


if __name__ == "__main__":
    unittest.main()
