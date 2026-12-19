import unittest

import tests.aiuto  # noqa: F401  (mette src nel percorso)

from flow import config, diagnostica


def cfg(**amb):
    return config.carica({"FLOW_CONFIG": "/nonesiste/config.toml", **amb})


def tutto_presente(nome):
    return f"/usr/bin/{nome}"


def va_bene(comando):
    return 0, "v9.9.9"


def per_nome(esiti):
    return {c.nome: c for c in esiti}


class Ambiente(unittest.TestCase):
    def test_tutto_a_posto(self):
        c = cfg(FLOW_NOTION_TOKEN="x", FLOW_NOTION_PAGINA_MADRE="abc")
        esiti = diagnostica.controlli_ambiente(c, trova=tutto_presente, esegue=va_bene, versione_python=(3, 12, 0))
        dati = diagnostica.riepilogo(esiti)
        self.assertTrue(dati["a_posto"])
        self.assertEqual(dati["manca"], 0)
        self.assertEqual(dati["avviso"], 1)  # il file di configurazione non c'e'
        self.assertEqual(dati["totale"], dati["ok"] + dati["avviso"] + dati["manca"])

    def test_strumenti_assenti_hanno_un_rimedio(self):
        esiti = per_nome(diagnostica.controlli_ambiente(cfg(), trova=lambda n: None, esegue=va_bene, versione_python=(3, 12, 0)))
        for nome in ("git", "gh", "no-mistakes", "worktree", "token di Notion", "pagina madre di Notion"):
            with self.subTest(nome=nome):
                self.assertEqual(esiti[nome].esito, "manca")
                self.assertTrue(esiti[nome].rimedio)

    def test_gh_non_autenticato(self):
        def esegue(comando):
            return (1, "non importa") if comando[:2] == ["gh", "auth"] else (0, "v1")

        esiti = per_nome(diagnostica.controlli_ambiente(cfg(), trova=tutto_presente, esegue=esegue, versione_python=(3, 12, 0)))
        self.assertEqual(esiti["gh"].esito, "manca")
        self.assertIn("gh auth login", esiti["gh"].rimedio)
        self.assertNotIn("non importa", esiti["gh"].dettaglio)

    def test_python_vecchio(self):
        esiti = per_nome(diagnostica.controlli_ambiente(cfg(), trova=tutto_presente, esegue=va_bene, versione_python=(3, 10, 4)))
        self.assertEqual(esiti["python"].esito, "manca")


class Riepilogo(unittest.TestCase):
    def test_un_passaggio_a_meta_non_e_a_posto(self):
        ok = diagnostica.Controllo("a", "ok", "")
        self.assertTrue(diagnostica.riepilogo([ok, diagnostica.Controllo("b", "avviso", "")])["a_posto"])
        dati = diagnostica.riepilogo([ok, diagnostica.Controllo("ramo 1-x", "a-meta", "unito ma non pulito", "flow implement chiudi o/n#1")])
        self.assertFalse(dati["a_posto"])
        self.assertEqual(dati["a_meta"], 1)
        self.assertIn("flow implement chiudi o/n#1", diagnostica.come_testo(dati, breve=True))


class Testo(unittest.TestCase):
    def dati(self, **amb):
        return diagnostica.riepilogo(diagnostica.controlli_ambiente(cfg(**amb), trova=tutto_presente, esegue=va_bene, versione_python=(3, 12, 0)))

    def test_breve_mostra_solo_cio_che_non_va(self):
        testo = diagnostica.come_testo(self.dati(), breve=True)
        self.assertIn("token di Notion", testo)
        self.assertNotIn("python:", testo)

    def test_completo_mostra_tutto_con_i_rimedi(self):
        testo = diagnostica.come_testo(self.dati())
        self.assertIn("python:", testo)
        self.assertIn("rimedio:", testo)
        self.assertIn("8 controlli", testo)


if __name__ == "__main__":
    unittest.main()
