"""Prove della fase implement su un repository git vero e temporaneo.

Oracolo: docs/disegno.md sezione 5 e la regola pulizia-rami-uniti del corredo
(nulla si cancella senza la prova d'unione). Git e' vero; GitHub e Notion sono finti.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.aiuto import lancia
from tests.finti import GestoreDiProva, GhFinto, NotionFinto

from flow import diagnostica, implement
from flow.github import GitHub
from flow.worktree import GestoreTreehouse, elenco

REPO = "mattiabestiaccia/prova"
RIF = f"{REPO}#1"
AMBIENTE_GIT = {
    "GIT_AUTHOR_NAME": "prova", "GIT_AUTHOR_EMAIL": "prova@example.invalid", "GIT_COMMITTER_NAME": "prova",
    "GIT_COMMITTER_EMAIL": "prova@example.invalid", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
}


def git(cartella, *argomenti):
    r = subprocess.run(["git", "-C", str(cartella), *argomenti], capture_output=True, text=True, env={**os.environ, **AMBIENTE_GIT})
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class ConRepository(unittest.TestCase):
    gestore = GestoreDiProva

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="flow-prova-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        vecchio = dict(os.environ)
        os.environ.update(AMBIENTE_GIT)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(vecchio)))
        # Il remoto finisce con owner/nome, come un indirizzo di GitHub.
        self.origine = self.tmp / "remoti" / "mattiabestiaccia" / "prova"
        self.origine.mkdir(parents=True)
        git(self.origine, "init", "-q", "--bare", "-b", "main")
        self.clone = self.tmp / "prova"
        subprocess.run(["git", "clone", "-q", str(self.origine), str(self.clone)], check=True, capture_output=True)
        git(self.clone, "checkout", "-q", "-b", "main")
        git(self.clone, "commit", "-q", "--allow-empty", "-m", "inizio")
        git(self.clone, "push", "-q", "origin", "main", "main:develop")

        self.finto = NotionFinto()
        self.finto.tabelle["db0"] = "ds0"
        self.gh = GhFinto()
        self.argomenti_comuni = ["--cartella", str(self.clone)]
        self.flow("vibe", "apri", "pannello", "--titolo", "Pannello")
        aim, intento = self.tmp / "aim.md", self.tmp / "intento.md"
        aim.write_text("# Aim\n"), intento.write_text("## Richiesta\n\nUna cosa.\n")
        self.flow("aim", "registra", "pannello", "--aim", str(aim))
        self.flow("aim", "issue", "pannello", "--repo", REPO, "--onda", "1", "--titolo", "Onda 1: l'ossatura!", "--intento", str(intento))
        self.ramo = "1-onda-1-l-ossatura"

    def flow(self, *argv, atteso=0, **ambiente):
        servizi = {"notion": self.finto.cliente(), "github": GitHub(self.gh), "gestore": self.gestore()}
        amb = {**AMBIENTE_GIT, "HOME": str(self.tmp), **ambiente}
        codice, out, err = lancia(list(argv), amb, servizi=servizi)
        if atteso is not None:
            self.assertEqual(codice, atteso, err or out)
        return out + err

    def prendi(self, sessione="M1", **kw):
        return self.flow("implement", "prendi", RIF, "--sessione", sessione, "--agente", "claude", *self.argomenti_comuni, **kw)

    def worktree(self):
        return next((Path(w["percorso"]) for w in elenco(self.clone) if w["ramo"] == self.ramo), None)

    def rami(self):
        return git(self.clone, "branch", "--format=%(refname:short)").split()

    def lavora_e_unisci(self):
        """Un commit sul ramo di lavoro, unito in develop sul remoto con un commit di unione (--no-ff)."""
        w = self.worktree()
        (w / "file.txt").write_text("lavoro\n")
        git(w, "add", "file.txt")
        git(w, "commit", "-q", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo)
        git(w, "fetch", "-q", "origin")
        unione = git(w, "commit-tree", "HEAD^{tree}", "-p", "origin/develop", "-p", "HEAD", "-m", "unione")
        git(w, "push", "-q", "origin", f"{unione}:refs/heads/develop")

    def unisci_altro_in_develop(self):
        """In develop entra il lavoro di un'altra richiesta, con un'unione --no-ff (secondo genitore)."""
        git(self.clone, "fetch", "-q", "origin")
        vuoto = git(self.clone, "rev-parse", "origin/develop^{tree}")
        altro = git(self.clone, "commit-tree", vuoto, "-p", "origin/develop", "-m", "lavoro di un'altra richiesta")
        unione = git(self.clone, "commit-tree", vuoto, "-p", "origin/develop", "-p", altro, "-m", "unione dell'altra richiesta")
        git(self.clone, "push", "-q", "origin", f"{unione}:refs/heads/develop")

    def porta_avanti_su_develop(self, w):
        git(w, "fetch", "-q", "origin")
        git(w, "merge", "-q", "--ff-only", "origin/develop")

    def riga(self, id_lavoro="pannello"):
        return next(props for props in self.finto.righe.values() if "".join(x["plain_text"] for x in props["Id"]["rich_text"]) == id_lavoro)

    def commenti(self):
        return self.gh.issue[REPO][0].get("commenti", [])


class Prendi(ConRepository):
    def test_crea_ramo_da_develop_worktree_commento_e_fase(self):
        out = self.prendi()
        w = self.worktree()
        self.assertIsNotNone(w)
        self.assertTrue(w.is_dir())
        self.assertIn(str(w), out)
        self.assertEqual(git(w, "rev-parse", "HEAD"), git(self.clone, "rev-parse", "origin/develop"))
        self.assertEqual(len(self.commenti()), 1)
        self.assertIn("sessione M1", self.commenti()[0])
        self.assertEqual(self.finto.campo("pannello", "Fase"), "implement")
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "M1")
        self.assertEqual(self.finto.campo("pannello", "Agente"), "claude")

    def test_rilanciato_non_cambia_nulla(self):
        self.prendi()
        scritture = len(self.finto.scritture)
        self.assertIn("nulla e' cambiato", self.prendi())
        self.assertEqual(len(self.commenti()), 1)
        self.assertEqual(len(self.finto.scritture), scritture)
        self.assertEqual(len(elenco(self.clone)), 2)

    def test_un_altra_sessione_trova_il_conflitto(self):
        self.prendi()
        out = self.prendi(sessione="M2", atteso=4)
        self.assertIn("gia' presa dalla sessione M1", out)
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "M1")

    def test_riprende_dopo_un_arresto_prima_del_commento(self):
        """Ramo e worktree ci sono, il commento no: rilanciare completa senza rifare."""
        originale = self.gh.__call__

        def rotto(argomenti, ingresso=None):
            if argomenti[:2] == ["issue", "comment"]:
                return 1, "", "HTTP 502"
            return originale(argomenti, ingresso)

        servizi = {"notion": self.finto.cliente(), "github": GitHub(rotto), "gestore": self.gestore()}
        codice, _, _ = lancia(["implement", "prendi", RIF, "--sessione", "M1", *self.argomenti_comuni], {**AMBIENTE_GIT, "HOME": str(self.tmp)}, servizi=servizi)
        self.assertEqual(codice, 5)
        self.assertIsNotNone(self.worktree())
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")
        self.prendi()
        self.assertEqual(len(self.commenti()), 1)
        self.assertEqual(self.finto.campo("pannello", "Fase"), "implement")
        self.assertEqual(len(elenco(self.clone)), 2)

    def test_ripresa_dopo_che_develop_e_avanzato_non_finge_un_unione(self):
        """Il ramo nasce a B, il commento fallisce, develop va a D: la presa deve dire B, non D."""
        originale = self.gh.__call__

        def rotto(argomenti, ingresso=None):
            if argomenti[:2] == ["issue", "comment"]:
                return 1, "", "HTTP 502"
            return originale(argomenti, ingresso)

        servizi = {"notion": self.finto.cliente(), "github": GitHub(rotto), "gestore": self.gestore()}
        codice, _, _ = lancia(["implement", "prendi", RIF, "--sessione", "M1", *self.argomenti_comuni], {**AMBIENTE_GIT, "HOME": str(self.tmp)}, servizi=servizi)
        self.assertEqual(codice, 5)
        partenza = git(self.worktree(), "rev-parse", "HEAD")
        self.avanza_develop()
        self.prendi()
        self.assertIn(f"base={partenza}", self.commenti()[-1])
        self.assertIn("manca la prova d'unione", self.flow("implement", "chiudi", RIF, *self.argomenti_comuni, atteso=3))
        self.assertIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_un_ramo_ricreato_sotto_la_presa_riscrive_la_presa(self):
        """Presa attiva, ramo sparito ovunque: prendi lo ricrea da develop di adesso e lo scrive sulla issue."""
        self.prendi()
        w = self.worktree()
        git(self.clone, "worktree", "remove", "--force", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        self.avanza_develop()
        self.prendi()
        self.assertEqual(len(self.commenti()), 2)
        self.assertIn(f"base={git(self.clone, 'rev-parse', 'origin/develop')}", self.commenti()[-1])
        self.assertIn("manca la prova d'unione", self.flow("implement", "chiudi", RIF, *self.argomenti_comuni, atteso=3))
        self.assertIn(self.ramo, self.rami())

    def avanza_develop(self):
        git(self.clone, "commit", "-q", "--allow-empty", "-m", "lavoro di altri in develop")
        git(self.clone, "push", "-q", "origin", "HEAD:develop")

    def test_una_sigla_che_la_presa_non_saprebbe_rileggere_si_rifiuta(self):
        self.assertIn("sigla della sessione non valida", self.prendi(sessione="M 244", atteso=2))
        self.assertEqual(self.rami(), ["main"])
        self.assertEqual(self.commenti(), [])

    def test_gh_autenticato_con_un_autore_non_ammesso_non_scrive(self):
        """Un commento «presa» di un autore non ammesso verrebbe ignorato: la presa sarebbe invisibile."""
        self.gh.utente = "gao318"
        out = self.prendi(atteso=3)
        self.assertIn("gao318", out)
        self.assertEqual(self.rami(), ["main"])
        self.assertEqual(self.commenti(), [])

    def test_da_un_secondo_computer_non_riparte_da_develop(self):
        """Presa attiva e ramo gia' inviato con del lavoro, ma assente in questo clone: si riprende quello."""
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro dal computer A")
        git(w, "push", "-q", "origin", self.ramo)
        lavoro = git(w, "rev-parse", "HEAD")
        git(self.clone, "worktree", "remove", "--force", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        self.prendi()
        self.assertEqual(git(self.worktree(), "rev-parse", "HEAD"), lavoro)
        self.assertEqual(git(self.worktree(), "branch", "--show-current"), self.ramo)
        self.assertEqual(len(self.commenti()), 1)

    def test_un_ramo_senza_worktree_si_riapre_dal_gestore(self):
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        lavoro = git(w, "rev-parse", "HEAD")
        git(self.clone, "worktree", "remove", str(w))
        self.assertIsNone(self.worktree())
        self.prendi()
        self.assertEqual(git(self.worktree(), "rev-parse", "HEAD"), lavoro)
        self.assertEqual(len(self.commenti()), 1)

    def test_un_lavoro_gia_unito_torna_in_implement_con_un_onda_nuova(self):
        """Decisione di Mattia: l'onda nuova riapre il lavoro."""
        self.riga()["Fase"] = {"select": {"name": "unito"}}
        self.prendi()
        self.assertEqual(self.finto.campo("pannello", "Fase"), "implement")

    def test_precondizioni(self):
        self.assertIn("sigla della sessione", self.flow("implement", "prendi", RIF, *self.argomenti_comuni, atteso=2))
        self.flow("implement", "prendi", "senza-numero", atteso=2)
        self.assertIn("gh repo clone", self.flow("implement", "prendi", RIF, "--sessione", "M1", "--cartella", str(self.tmp / "manca"), atteso=3))
        self.gh.issue[REPO].append({"number": 2, "url": "u", "title": "a mano", "state": "OPEN", "body": "senza riga", "author": {"login": "mattiabestiaccia"}})
        self.assertIn("non e' una issue-intento", self.flow("implement", "prendi", f"{REPO}#2", "--sessione", "M1", *self.argomenti_comuni, atteso=3))
        self.assertEqual(self.rami(), ["main"])

    def test_una_issue_aperta_da_un_estraneo_non_si_prende(self):
        """In un repository pubblico chiunque apre issue: il suo testo non deve diventare intento."""
        self.gh.issue[REPO][0]["author"] = {"login": "estraneo"}
        out = self.prendi(atteso=3)
        self.assertIn("estraneo", out)
        self.assertIn("github.autori", out)
        self.assertEqual(self.rami(), ["main"])
        self.assertEqual(self.commenti(), [])
        self.prendi(FLOW_GITHUB_AUTORI="mattiabestiaccia, Estraneo")
        self.assertIn(self.ramo, self.rami())

    def test_senza_develop_dice_come_rimediare(self):
        git(self.clone, "push", "-q", "origin", "--delete", "develop")
        self.assertIn("develop", self.prendi(atteso=3))
        self.assertEqual(self.rami(), ["main"])

    def test_a_vuoto_non_tocca_nulla(self):
        self.assertIn("a vuoto", self.prendi_a_vuoto())
        self.assertEqual(self.rami(), ["main"])
        self.assertEqual(self.commenti(), [])
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")

    def prendi_a_vuoto(self):
        return self.flow("implement", "prendi", RIF, "--sessione", "M1", "--a-vuoto", *self.argomenti_comuni)


class Chiudi(ConRepository):
    def chiudi(self, *altro, atteso=0):
        return self.flow("implement", "chiudi", RIF, *altro, *self.argomenti_comuni, atteso=atteso)

    def test_senza_prova_d_unione_non_cancella_nulla(self):
        self.prendi()
        w = self.worktree()
        (w / "file.txt").write_text("lavoro\n")
        git(w, "add", "file.txt")
        git(w, "commit", "-q", "-m", "lavoro non unito")
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertTrue(w.is_dir())
        self.assertIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_un_ramo_senza_commit_non_vale_come_unito(self):
        self.prendi()
        self.assertIn("implement lascia", self.chiudi(atteso=3))
        self.assertIn(self.ramo, self.rami())

    def test_dopo_l_unione_pulisce_tutto_e_porta_la_fase_a_unito(self):
        self.prendi()
        w = self.worktree()
        self.lavora_e_unisci()
        self.chiudi()
        self.assertFalse(w.exists())
        self.assertNotIn(self.ramo, self.rami())
        self.assertEqual(git(self.clone, "ls-remote", "--heads", "origin", self.ramo), "")
        self.assertEqual(self.gh.issue[REPO][0]["state"], "CLOSED")
        self.assertEqual(self.finto.campo("pannello", "Fase"), "unito")
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "")
        self.assertIn("nulla e' cambiato", self.chiudi())

    def test_unione_squash_si_prova_con_la_richiesta_di_unione(self):
        self.prendi()
        w = self.worktree()
        (w / "file.txt").write_text("lavoro\n")
        git(w, "add", "file.txt")
        git(w, "commit", "-q", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo)
        self.unita_con_squash(w)
        self.chiudi()
        self.assertNotIn(self.ramo, self.rami())
        self.assertEqual(self.finto.campo("pannello", "PR"), f"https://github.com/{REPO}/pull/9")

    def unita_con_squash(self, w, base="develop"):
        self.gh.richieste[(REPO, self.ramo)] = [
            {"number": 9, "url": f"https://github.com/{REPO}/pull/9", "state": "MERGED", "baseRefName": base, "headRefOid": git(w, "rev-parse", "HEAD")}
        ]

    def lavora_senza_unire(self, invia=True):
        self.prendi()
        w = self.worktree()
        (w / "file.txt").write_text("lavoro\n")
        git(w, "add", "file.txt")
        git(w, "commit", "-q", "-m", "lavoro")
        if invia:
            git(w, "push", "-q", "origin", self.ramo)
        return w

    def test_i_commit_fatti_dopo_l_unione_non_si_perdono(self):
        """La richiesta di unione prova i commit che conteneva, non quelli aggiunti dopo."""
        w = self.lavora_senza_unire()
        self.unita_con_squash(w)
        git(w, "commit", "-q", "--allow-empty", "-m", "aggiunto dopo l'unione")
        self.assertIn("cancellarlo li perderebbe", self.chiudi(atteso=3))
        self.assertIn(self.ramo, self.rami())
        self.assertNotEqual(git(self.clone, "ls-remote", "origin", f"refs/heads/{self.ramo}"), "")
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_un_commit_inviato_durante_la_pulizia_non_si_cancella_da_origin(self):
        """Fra la prova e la cancellazione del ramo remoto un altro computer invia un commit."""
        self.prendi()
        self.lavora_e_unisci()
        ramo, origine = self.ramo, self.origine

        class Intruso(GestoreDiProva):
            def rilascia(self, cartella, percorso):
                altro = Path(str(origine) + "-altro")
                subprocess.run(["git", "clone", "-q", "-b", ramo, str(origine), str(altro)], check=True, capture_output=True)
                git(altro, "commit", "-q", "--allow-empty", "-m", "dall'altro computer")
                git(altro, "push", "-q", "origin", ramo)
                super().rilascia(cartella, percorso)

        self.gestore = Intruso
        self.chiudi(atteso=5)
        nuovo_altrove = git(self.origine, "rev-parse", f"refs/heads/{self.ramo}")
        self.assertNotEqual(nuovo_altrove, git(self.origine, "rev-parse", "develop"))
        self.gestore = GestoreDiProva
        self.assertIn("cancellarlo li perderebbe", self.chiudi(atteso=3))
        self.assertEqual(git(self.origine, "rev-parse", f"refs/heads/{self.ramo}"), nuovo_altrove)

    def test_un_ramo_solo_portato_avanti_su_develop_non_vale_come_unito(self):
        """Decisione di Mattia: senza commit propri fuori dalla prima linea di develop non c'e' prova."""
        self.prendi()
        w = self.worktree()
        git(self.clone, "commit", "-q", "--allow-empty", "-m", "lavoro di altri in develop")
        git(self.clone, "push", "-q", "origin", "HEAD:develop")
        git(w, "fetch", "-q", "origin")
        git(w, "merge", "-q", "--ff-only", "origin/develop")
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertTrue(w.is_dir())
        self.assertIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_portato_avanti_su_un_develop_con_unioni_di_altri_non_vale_come_unito(self):
        """Il commit dell'altra richiesta, arrivato col fast-forward, non e' lavoro del ramo."""
        self.prendi()
        w = self.worktree()
        self.unisci_altro_in_develop()
        self.porta_avanti_su_develop(w)
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_lavoro_proprio_unito_dopo_aver_preso_develop_vale_come_unito(self):
        self.prendi()
        w = self.worktree()
        self.unisci_altro_in_develop()
        self.porta_avanti_su_develop(w)
        self.lavora_e_unisci()
        self.chiudi()
        self.assertNotIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "CLOSED")

    def test_un_unione_in_fast_forward_non_vale_come_prova(self):
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo, f"{self.ramo}:develop")
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertIn(self.ramo, self.rami())

    def test_una_richiesta_unita_in_un_altro_ramo_non_vale(self):
        w = self.lavora_senza_unire()
        self.unita_con_squash(w, base="esperimento")
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertIn(self.ramo, self.rami())

    def test_una_issue_chiusa_a_mano_non_fa_cancellare_il_ramo_remoto(self):
        """Lavoro inviato e non unito, issue chiusa a mano, ramo locale assente (un altro computer)."""
        w = self.lavora_senza_unire()
        git(self.clone, "worktree", "remove", "--force", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        self.gh.issue[REPO][0]["state"] = "CLOSED"
        self.assertIn("manca la prova d'unione", self.chiudi(atteso=3))
        self.assertNotEqual(git(self.clone, "ls-remote", "origin", f"refs/heads/{self.ramo}"), "")
        self.assertNotEqual(self.finto.campo("pannello", "Fase"), "unito")

    def test_un_commento_di_un_estraneo_non_decide_quale_ramo_cancellare(self):
        """In un repository pubblico chiunque commenta: una «presa» falsa non deve puntare a un altro ramo."""
        git(self.clone, "branch", "vittima", "origin/develop")
        git(self.clone, "push", "-q", "origin", "vittima")
        falso = "<!-- flow presa ramo=vittima sessione=X base=0000000 -->"
        self.gh.issue[REPO][0]["commenti"] = [{"body": falso, "author": {"login": "estraneo"}}]
        self.assertIn("non e' mai stata presa", self.chiudi(atteso=3))
        # Anche scritto da un autore ammesso, un ramo che non e' della issue non vale.
        self.gh.issue[REPO][0]["commenti"] = [{"body": falso, "author": {"login": "mattiabestiaccia"}}]
        self.assertIn("non e' mai stata presa", self.chiudi(atteso=3))
        self.assertIn("vittima", self.rami())
        self.assertNotEqual(git(self.clone, "ls-remote", "origin", "refs/heads/vittima"), "")

    def test_un_ramo_remoto_con_il_nome_che_finisce_uguale_non_confonde(self):
        self.prendi()
        git(self.clone, "push", "-q", "origin", f"origin/develop:refs/heads/altro/{self.ramo}")
        self.lavora_e_unisci()
        git(self.clone, "push", "-q", "origin", "--delete", self.ramo)
        self.chiudi()
        self.assertNotEqual(git(self.clone, "ls-remote", "origin", f"refs/heads/altro/{self.ramo}"), "")
        self.assertIn("nulla e' cambiato", self.chiudi())

    def test_modifiche_non_registrate_fermano_la_pulizia(self):
        self.prendi()
        self.lavora_e_unisci()
        (self.worktree() / "bozza.txt").write_text("non registrata\n")
        self.assertIn("modifiche non registrate", self.chiudi(atteso=3))
        self.assertTrue(self.worktree().is_dir())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")

    def test_con_un_altra_onda_aperta_la_fase_resta_implement(self):
        intento = self.tmp / "intento.md"
        self.flow("aim", "issue", "pannello", "--repo", REPO, "--onda", "2", "--titolo", "Onda 2", "--intento", str(intento))
        self.prendi()
        self.lavora_e_unisci()
        self.assertIn("restano 1 onde aperte", self.chiudi())
        self.assertEqual(self.finto.campo("pannello", "Fase"), "implement")

    def test_a_vuoto_e_issue_mai_presa(self):
        self.assertIn("implement prendi", self.chiudi(atteso=3))
        self.prendi()
        self.lavora_e_unisci()
        self.assertIn("a vuoto", self.chiudi("--a-vuoto"))
        self.assertIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "OPEN")


class Lascia(ConRepository):
    def lascia(self, sessione="M1", atteso=0):
        return self.flow("implement", "lascia", RIF, "--sessione", sessione, *self.argomenti_comuni, atteso=atteso)

    def test_restituisce_una_presa_senza_lavoro_e_si_puo_riprendere(self):
        self.prendi()
        w = self.worktree()
        self.assertIn("la presa di", self.lascia("M2", atteso=4))
        self.lascia()
        self.assertFalse(w.exists())
        self.assertNotIn(self.ramo, self.rami())
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "")
        self.assertIn("nulla e' cambiato", self.lascia())
        self.prendi(sessione="M2")
        self.assertEqual(self.finto.campo("pannello", "Sessione"), "M2")

    def test_con_commit_solo_sul_ramo_remoto_rifiuta(self):
        """Secondo computer: il ramo locale non c'e', ma su origin c'e' del lavoro."""
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo)
        git(self.clone, "worktree", "remove", "--force", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        self.assertIn("su origin ha dei commit", self.lascia(atteso=3))
        self.assertNotEqual(git(self.clone, "ls-remote", "origin", f"refs/heads/{self.ramo}"), "")

    def test_un_ramo_solo_portato_avanti_su_develop_si_puo_lasciare(self):
        self.prendi()
        w = self.worktree()
        self.unisci_altro_in_develop()
        self.porta_avanti_su_develop(w)
        self.lascia()
        self.assertFalse(w.exists())
        self.assertNotIn(self.ramo, self.rami())

    def test_con_commit_sul_ramo_rifiuta(self):
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        self.assertIn("ci sono commit", self.lascia(atteso=3))
        self.assertTrue(w.is_dir())


class DoctorRepo(ConRepository):
    def doctor(self):
        # Il codice di uscita dipende anche dall'ambiente della macchina: qui si guardano solo i controlli «a-meta».
        atteso = None
        return self.flow("doctor", "--repo", REPO, "--json", *self.argomenti_comuni, atteso=atteso, FLOW_NOTION_PAGINA_MADRE="x", FLOW_NOTION_TOKEN="x")

    def a_meta(self, out):
        return [c for c in json.loads(out)["controlli"] if c["esito"] == "a-meta"]

    def test_trova_un_ramo_unito_e_non_pulito_e_dopo_chiudi_non_piu(self):
        self.prendi()
        self.assertEqual(self.a_meta(self.doctor()), [])
        self.lavora_e_unisci()
        trovati = self.a_meta(self.doctor())
        self.assertEqual(len(trovati), 1)
        self.assertIn(f"flow implement chiudi {RIF}", trovati[0]["rimedio"])
        self.flow("implement", "chiudi", RIF, *self.argomenti_comuni)
        self.assertEqual(self.a_meta(self.doctor()), [])

    def test_commit_aggiunti_dopo_l_unione_non_rimandano_a_chiudi(self):
        """Il rimedio di doctor deve essere uno che chiudi accetta."""
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo)
        self.gh.richieste[(REPO, self.ramo)] = [
            {"number": 9, "url": f"https://github.com/{REPO}/pull/9", "state": "MERGED", "baseRefName": "develop", "headRefOid": git(w, "rev-parse", "HEAD")}
        ]
        git(w, "commit", "-q", "--allow-empty", "-m", "aggiunto dopo l'unione")
        trovati = self.a_meta(self.doctor())
        self.assertEqual(len(trovati), 1)
        self.assertIn("dopo l'unione", trovati[0]["dettaglio"])
        self.assertNotIn("implement chiudi", trovati[0]["rimedio"])
        self.flow("implement", "chiudi", RIF, *self.argomenti_comuni, atteso=3)

    def test_presa_interrotta_non_si_scambia_per_unito(self):
        """Ramo creato, commento fallito: il rimedio e' rilanciare prendi, non chiudi."""
        originale = self.gh.__call__

        def rotto(argomenti, ingresso=None):
            if argomenti[:2] == ["issue", "comment"]:
                return 1, "", "HTTP 502"
            return originale(argomenti, ingresso)

        servizi = {"notion": self.finto.cliente(), "github": GitHub(rotto), "gestore": self.gestore()}
        lancia(["implement", "prendi", RIF, "--sessione", "M1", *self.argomenti_comuni], {**AMBIENTE_GIT, "HOME": str(self.tmp)}, servizi=servizi)
        trovati = self.a_meta(self.doctor())
        self.assertEqual(len(trovati), 1)
        self.assertIn("presa interrotta", trovati[0]["dettaglio"])
        self.assertIn(f"flow implement prendi {RIF}", trovati[0]["rimedio"])
        self.prendi()
        self.assertEqual(self.a_meta(self.doctor()), [])

    def test_fase_indietro_dopo_una_presa_che_non_ha_scritto_notion(self):
        self.finto.rompi = lambda metodo, percorso: (500, {"message": "guasto"}) if metodo == "PATCH" else None
        self.prendi(atteso=5)
        self.finto.rompi = None
        self.assertEqual(self.finto.campo("pannello", "Fase"), "aim")
        trovati = self.a_meta(self.doctor())
        self.assertEqual([c["nome"] for c in trovati], ["lavoro pannello"])
        self.assertIn("fase indietro", trovati[0]["dettaglio"])
        self.assertIn(f"flow implement prendi {RIF} --sessione M1", trovati[0]["rimedio"])
        self.prendi()
        self.assertEqual(self.a_meta(self.doctor()), [])

    def test_unito_non_pulito_anche_senza_ramo_locale(self):
        """Richiesta di unione unita, issue aperta, ramo in nessun clone di qui."""
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        git(w, "push", "-q", "origin", self.ramo)
        self.gh.richieste[(REPO, self.ramo)] = [
            {"number": 9, "url": f"https://github.com/{REPO}/pull/9", "state": "MERGED", "baseRefName": "develop", "headRefOid": git(w, "rev-parse", "HEAD")}
        ]
        git(self.clone, "worktree", "remove", "--force", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        git(self.clone, "push", "-q", "origin", "--delete", self.ramo)
        trovati = self.a_meta(self.doctor())
        self.assertEqual([c["nome"] for c in trovati], ["issue #1"])
        self.assertIn(f"flow implement chiudi {RIF}", trovati[0]["rimedio"])
        self.flow("implement", "chiudi", RIF, *self.argomenti_comuni)
        self.assertEqual(self.a_meta(self.doctor()), [])

    def test_ramo_rimasto_solo_su_origin_dopo_un_chiudi_interrotto(self):
        """chiudi ha chiuso la issue e cancellato il ramo locale, poi l'invio della cancellazione e' fallito."""
        self.prendi()
        self.lavora_e_unisci()
        w = self.worktree()
        git(self.clone, "worktree", "remove", str(w))
        git(self.clone, "branch", "-D", self.ramo)
        GitHub(self.gh).chiudi_issue(REPO, 1, f"Unito.\n\n<!-- flow chiusa ramo={self.ramo} -->")
        trovati = self.a_meta(self.doctor())
        self.assertEqual([c["nome"] for c in trovati], [f"ramo {self.ramo}"])
        self.assertIn(f"flow implement chiudi {RIF}", trovati[0]["rimedio"])
        self.flow("implement", "chiudi", RIF, *self.argomenti_comuni)
        self.assertEqual(git(self.clone, "ls-remote", "--heads", "origin", self.ramo), "")
        self.assertEqual(self.a_meta(self.doctor()), [])

    def test_il_ramo_remoto_che_chiudi_lascia_fuori_dai_repository_di_mattia_non_e_a_meta(self):
        """Fuori da OWNER_CON_PULIZIA_REMOTA chiudi lascia apposta il ramo su origin: doctor non lo deve segnalare."""
        self.prendi()
        self.lavora_e_unisci()
        git(self.clone, "worktree", "remove", str(self.worktree()))
        git(self.clone, "branch", "-D", self.ramo)
        GitHub(self.gh).chiudi_issue(REPO, 1, f"Unito.\n\n<!-- flow chiusa ramo={self.ramo} -->")
        self.gh.issue["altro/prova"] = self.gh.issue[REPO]

        def a_meta(repo):
            return [c for c in diagnostica.controlli_repo(self.clone, repo, GitHub(self.gh), "develop", "mattiabestiaccia") if c.esito == "a-meta"]

        self.assertEqual(a_meta("altro/prova"), [])
        self.assertEqual([c.nome for c in a_meta(REPO)], [f"ramo {self.ramo}"])
        altro = Path(str(self.origine) + "-altro")
        subprocess.run(["git", "clone", "-q", "-b", self.ramo, str(self.origine), str(altro)], check=True, capture_output=True)
        git(altro, "commit", "-q", "--allow-empty", "-m", "inviato dopo la chiusura")
        git(altro, "push", "-q", "origin", self.ramo)
        trovati = a_meta("altro/prova")
        self.assertEqual([c.nome for c in trovati], [f"ramo {self.ramo}"])
        self.assertIn("non risulta unito", trovati[0].dettaglio)

    def test_fase_indietro_con_il_ramo_su_un_altro_computer_non_propone_prendi_qui(self):
        self.finto.rompi = lambda metodo, percorso: (500, {"message": "guasto"}) if metodo == "PATCH" else None
        self.prendi(atteso=5)
        self.finto.rompi = None
        git(self.clone, "worktree", "remove", str(self.worktree()))
        git(self.clone, "branch", "-D", self.ramo)
        trovati = self.a_meta(self.doctor())
        self.assertEqual([c["nome"] for c in trovati], ["lavoro pannello"])
        self.assertIn("sul computer che ha il ramo", trovati[0]["rimedio"])

    def test_trova_un_worktree_la_cui_cartella_e_sparita(self):
        self.prendi()
        shutil.rmtree(self.worktree())
        trovati = self.a_meta(self.doctor())
        self.assertTrue(any("worktree prune" in c["rimedio"] for c in trovati))

    def test_notion_lavoro_in_aim_senza_documento(self):
        self.flow("vibe", "apri", "monco", "--titolo", "Monco")
        self.finto.righe["p99"] = json.loads(json.dumps(self.finto.righe["p1"]))
        self.finto.righe["p99"]["Id"]["rich_text"][0]["plain_text"] = "senza-aim"
        self.finto.righe["p99"]["Fase"] = {"select": {"name": "aim"}}
        trovati = self.a_meta(self.doctor())
        self.assertEqual([c["nome"] for c in trovati], ["lavoro senza-aim"])


@unittest.skipUnless(shutil.which("treehouse"), "treehouse non installato")
class ConTreehouse(ConRepository):
    """Lo stesso giro con il gestore treehouse, in un pool temporaneo."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self._aspetta_treehouse)

    def _aspetta_treehouse(self):
        # treehouse scrive ~/.treehouse/update-check.json da un processo staccato, anche dopo la fine
        # del comando: si aspetta quel file, cosi' la cartella temporanea non rinasce dopo la pulizia.
        import time

        # Ogni comando di treehouse lo riscrive: si aspetta che resti fermo per un secondo.
        segno = self.tmp / ".treehouse" / "update-check.json"
        fine, fermo_da, ultimo = time.monotonic() + 8, time.monotonic(), None
        while time.monotonic() < fine:
            ora = segno.stat().st_mtime_ns if segno.exists() else None
            if ora != ultimo:
                ultimo, fermo_da = ora, time.monotonic()
            elif ora is not None and time.monotonic() - fermo_da > 1:
                break
            time.sleep(0.05)
        shutil.rmtree(self.tmp, True)

    def gestore(self):
        return GestoreTreehouse(radice=str(self.tmp / "pool"))

    def test_prendi_e_chiudi(self):
        self.prendi()
        w = self.worktree()
        self.assertIn(str(self.tmp / "pool"), str(w))
        self.lavora_e_unisci()
        self.flow("implement", "chiudi", RIF, *self.argomenti_comuni)
        self.assertNotIn(self.ramo, self.rami())
        self.assertEqual(self.gh.issue[REPO][0]["state"], "CLOSED")

    def test_un_ramo_esistente_si_riapre_nel_pool(self):
        self.prendi()
        w = self.worktree()
        git(w, "commit", "-q", "--allow-empty", "-m", "lavoro")
        lavoro = git(w, "rev-parse", "HEAD")
        git(self.clone, "worktree", "remove", str(w))
        self.prendi()
        w = self.worktree()
        self.assertIn(str(self.tmp / "pool"), str(w))
        self.assertEqual(git(w, "rev-parse", "HEAD"), lavoro)


class Nomi(unittest.TestCase):
    def test_nome_del_ramo(self):
        self.assertEqual(implement.nome_ramo(12, "Onda 1: l'ossatura!"), "12-onda-1-l-ossatura")
        self.assertEqual(implement.nome_ramo(3, "???"), "3")
        self.assertLessEqual(len(implement.nome_ramo(3, "x" * 200)), 43)

    def test_stato_della_presa_segue_l_ordine_dei_commenti(self):
        def c(testo, autore="mattiabestiaccia"):
            return {"testo": testo, "autore": autore}

        def stato(*commenti):
            return implement.stato_presa(list(commenti), 1, "mattiabestiaccia")

        presa = "<!-- flow presa ramo=1-x sessione=M1 base=abc123 -->"
        lasciata = "<!-- flow lasciata ramo=1-x -->"
        self.assertEqual(stato(), (None, False, ""))
        self.assertEqual(stato(c("ciao"), c(presa)), ({"ramo": "1-x", "sessione": "M1", "base": "abc123"}, True, "presa"))
        self.assertEqual(stato(c(presa), c(lasciata))[1:], (False, "lasciata"))
        self.assertTrue(stato(c(presa), c(lasciata), c(presa))[1])

    def test_stato_della_presa_ignora_estranei_e_rami_di_altre_issue(self):
        def stato(testo, autore="mattiabestiaccia"):
            return implement.stato_presa([{"testo": testo, "autore": autore}], 1, "mattiabestiaccia")[0]

        self.assertIsNone(stato("<!-- flow presa ramo=1-x sessione=M1 base=abc -->", "estraneo"))
        for ramo in ("main", "develop", "2-altra", "10-x", "-D", "1-x/../y", "--force"):
            with self.subTest(ramo=ramo):
                self.assertIsNone(stato(f"<!-- flow presa ramo={ramo} sessione=M1 base=abc -->"))
        self.assertIsNotNone(stato("<!-- flow presa ramo=1 sessione=M1 base=abc -->"))

if __name__ == "__main__":
    unittest.main()
