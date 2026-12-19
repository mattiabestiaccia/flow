"""Servizi finti per le prove: un Notion in memoria che risponde alle chiamate HTTP
che il cliente fa davvero, e un `gh` in memoria.

Le forme delle risposte seguono la documentazione di Notion (Context7
/websites/developers_notion_guides, versione 2026-03-11): sono l'oracolo
indipendente contro cui si prova il cliente.
"""
import itertools
import json
import re
import urllib.parse

from pathlib import Path

from flow.notion import Notion
from flow.worktree import git

MADRE = "madre"


class NotionFinto:
    def __init__(self):
        self._n = itertools.count(1)
        self.tabelle = {}  # id database -> id sorgente dati
        self.righe = {}  # id pagina -> proprieta'
        self.figlie = {}  # id pagina madre -> [(id, titolo)]
        self.markdown = {}  # id pagina -> testo
        self.chiamate = []  # (metodo, percorso)
        self.token_visti = set()
        self.rompi = None  # funzione (metodo, percorso) -> (stato, corpo) | None

    def cliente(self, **altro) -> Notion:
        return Notion("token-finto", MADRE, trasporto=self, **altro)

    @property
    def scritture(self):
        return [c for c in self.chiamate if c[0] in ("POST", "PATCH") and not c[1].endswith("/query")]

    def _pagina(self, pid):
        return {"object": "page", "id": pid, "url": f"https://notion.finta/{pid}", "properties": self.righe[pid]}

    @staticmethod
    def _con_plain(props):
        esito = {}
        for nome, p in props.items():
            p = json.loads(json.dumps(p))
            for tipo in ("title", "rich_text"):
                for pezzo in p.get(tipo) or []:
                    pezzo["plain_text"] = pezzo["text"]["content"]
            esito[nome] = p
        return esito

    def __call__(self, metodo, url, intestazioni, corpo):
        u = urllib.parse.urlparse(url)
        percorso, query = u.path, dict(urllib.parse.parse_qsl(u.query))
        self.chiamate.append((metodo, percorso))
        self.token_visti.add(intestazioni.get("Authorization"))
        assert intestazioni.get("Notion-Version") == "2026-03-11", intestazioni
        dati = json.loads(corpo) if corpo else {}
        if self.rompi:
            rotto = self.rompi(metodo, percorso)
            if rotto:
                return rotto[0], json.dumps(rotto[1]).encode()
        stato, risposta = self._rispondi(metodo, percorso, query, dati)
        return stato, json.dumps(risposta).encode()

    def _rispondi(self, metodo, percorso, query, dati):
        if m := re.fullmatch(r"/v1/blocks/([^/]+)/children", percorso):
            pid = m.group(1)
            blocchi = [{"id": i, "type": "child_page", "child_page": {"title": t}} for i, t in self.figlie.get(pid, [])]
            if pid == MADRE:
                blocchi += [{"id": d, "type": "child_database", "child_database": {"title": "Lavori"}} for d in self.tabelle]
            return 200, {"results": blocchi, "has_more": False, "next_cursor": None}
        if m := re.fullmatch(r"/v1/databases/([^/]+)", percorso):
            return 200, {"id": m.group(1), "data_sources": [{"id": self.tabelle[m.group(1)]}]}
        if metodo == "POST" and percorso == "/v1/databases":
            assert dati["parent"] == {"type": "page_id", "page_id": MADRE}
            assert set(dati["initial_data_source"]["properties"]) >= {"Nome", "Id", "Fase"}
            did, sid = f"db{next(self._n)}", f"ds{next(self._n)}"
            self.tabelle[did] = sid
            return 200, {"id": did, "data_sources": [{"id": sid}]}
        if m := re.fullmatch(r"/v1/data_sources/([^/]+)/query", percorso):
            if m.group(1) not in self.tabelle.values():
                return 404, {"code": "object_not_found", "message": "Could not find data source"}
            esiti = []
            for pid, props in self.righe.items():
                f = dati.get("filter")
                if f and "rich_text" in f:
                    testo = "".join(x["plain_text"] for x in props.get(f["property"], {}).get("rich_text", []))
                    if testo != f["rich_text"]["equals"]:
                        continue
                if f and "select" in f:
                    if (props.get(f["property"], {}).get("select") or {}).get("name") != f["select"]["equals"]:
                        continue
                esiti.append(self._pagina(pid))
            # due risultati per volta: prova la paginazione
            inizio = int(dati.get("start_cursor") or 0)
            pezzo = esiti[inizio : inizio + 2]
            altro = inizio + 2 < len(esiti)
            return 200, {"results": pezzo, "has_more": altro, "next_cursor": str(inizio + 2) if altro else None}
        if metodo == "POST" and percorso == "/v1/pages":
            pid = f"p{next(self._n)}"
            if "data_source_id" in dati["parent"]:
                assert dati["parent"]["data_source_id"] in self.tabelle.values()
                self.righe[pid] = self._con_plain(dati["properties"])
                return 200, self._pagina(pid)
            assert dati["markdown_version"] == "v2"
            titolo = dati["properties"]["title"][0]["text"]["content"]
            self.figlie.setdefault(dati["parent"]["page_id"], []).append((pid, titolo))
            # come il servizio vero: alla creazione il primo titolo «# ...» esce dal testo
            self.markdown[pid] = re.sub(r"\A\s*# [^\n]*\n*", "", dati["markdown"])
            return 200, {"object": "page", "id": pid}
        if m := re.fullmatch(r"/v1/pages/([^/]+)/markdown", percorso):
            pid = m.group(1)
            if metodo == "GET":
                assert query == {"markdown_version": "v2"}
                return 200, {"object": "page_markdown", "id": pid, "markdown": self.markdown[pid], "truncated": False}
            assert dati["type"] == "replace_content" and dati["markdown_version"] == "v2"
            self.markdown[pid] = dati["replace_content"]["new_str"]
            return 200, {"object": "page_markdown", "id": pid}
        if metodo == "PATCH" and (m := re.fullmatch(r"/v1/pages/([^/]+)", percorso)):
            self.righe[m.group(1)].update(self._con_plain(dati["properties"]))
            return 200, self._pagina(m.group(1))
        return 400, {"code": "validation_error", "message": f"chiamata non prevista: {metodo} {percorso}"}

    # letture comode per le prove
    def campo(self, id_lavoro, nome):
        for props in self.righe.values():
            if "".join(x["plain_text"] for x in props["Id"]["rich_text"]) == id_lavoro:
                p = props.get(nome, {})
                if "select" in p:
                    return (p["select"] or {}).get("name", "")
                if "date" in p:
                    return (p["date"] or {}).get("start", "")
                return "".join(x["plain_text"] for x in p.get("rich_text") or p.get("title") or [])
        raise KeyError(id_lavoro)

    def documento(self, titolo):
        for figlie in self.figlie.values():
            for pid, t in figlie:
                if t == titolo:
                    return self.markdown[pid]
        return None


class GhFinto:
    """Risponde ai tre comandi di gh che flow usa per le issue."""

    def __init__(self):
        self.issue = {}  # repo -> [dict]
        self.ultimo_numero = {}  # repo -> int: come GitHub, un numero non torna dopo una cancellazione
        self.etichette = {}  # (repo, nome) -> colore
        self.utente = "mattiabestiaccia"  # chi risulta autore delle issue aperte da qui
        self.richieste = {}  # (repo, ramo) -> [dict come li da' gh pr list]
        self.comandi = []
        self.fallisci = False
        self.elenco_in_ritardo = False  # come il servizio vero: l'elenco puo' non mostrare una issue appena aperta

    def _una(self, repo, numero):
        return next(i for i in self.issue[repo] if i["number"] == int(numero))

    def __call__(self, argomenti, ingresso=None):
        self.comandi.append(list(argomenti))
        if self.fallisci:
            return 1, "", "HTTP 404: Not Found (https://api.github.com/repos/x/y)"
        opz = {argomenti[i]: argomenti[i + 1] for i in range(len(argomenti) - 1) if argomenti[i].startswith("--")}
        repo = opz.get("--repo")
        if argomenti[:2] == ["label", "create"]:
            if (repo, argomenti[2]) in self.etichette and "--force" not in argomenti:
                return 1, "", f'label with name "{argomenti[2]}" already exists; use `--force` to update its color and description'
            self.etichette[(repo, argomenti[2])] = opz.get("--color")
            return 0, "", ""
        if argomenti[:2] == ["issue", "list"]:
            assert opz["--label"] == "flow" and opz["--state"] in ("all", "open")
            elenco = [] if self.elenco_in_ritardo else [i for i in self.issue.get(repo, []) if opz["--state"] == "all" or i["state"] == "OPEN"]
            return 0, json.dumps(elenco), ""
        if argomenti[:2] == ["issue", "view"]:
            trovate = [i for i in self.issue.get(repo, []) if i["number"] == int(argomenti[2])]
            if not trovate:
                return 1, "", "GraphQL: Could not resolve to an issue"
            return 0, json.dumps({**trovate[0], "comments": [c if isinstance(c, dict) else {"body": c, "author": {"login": self.utente}} for c in trovate[0].get("commenti", [])]}), ""
        if argomenti[:2] == ["issue", "comment"]:
            assert opz["--body-file"] == "-"
            self._una(repo, argomenti[2]).setdefault("commenti", []).append(ingresso)
            return 0, "", ""
        if argomenti[:2] == ["issue", "close"]:
            issue = self._una(repo, argomenti[2])
            issue["state"] = "CLOSED"
            issue.setdefault("commenti", []).append(opz["--comment"])
            return 0, "", ""
        if argomenti[:2] == ["api", "user"]:
            assert opz["--jq"] == ".login"
            return 0, self.utente + "\n", ""
        if argomenti[:2] == ["pr", "list"]:
            return 0, json.dumps(self.richieste.get((repo, opz["--head"]), [])), ""
        if argomenti[:2] == ["issue", "create"]:
            assert opz["--body-file"] == "-" and (repo, "flow") in self.etichette
            elenco = self.issue.setdefault(repo, [])
            n = self.ultimo_numero[repo] = self.ultimo_numero.get(repo, 0) + 1
            url = f"https://github.com/{repo}/issues/{n}"
            elenco.append({"number": n, "url": url, "title": opz["--title"], "state": "OPEN", "body": ingresso, "author": {"login": self.utente}})
            return 0, f"Creating issue in {repo}\n\n{url}\n", ""
        return 1, "", f"comando non previsto: {argomenti}"


class GestoreDiProva:
    """Sta al posto di treehouse dove treehouse non c'e' (la CI): stessi gesti, con git worktree.

    Non e' un gestore alternativo: il codice vero usa solo treehouse, e il giro con
    treehouse vero e' provato a parte, dove e' installato.
    """

    nome = "prova"

    def prendi(self, cartella, ramo, base, chi=""):
        radice = Path(git(cartella, "rev-parse", "--show-toplevel").stdout.strip())
        percorso = radice.parent / f"{radice.name}-worktrees" / ramo
        percorso.parent.mkdir(parents=True, exist_ok=True)
        git(cartella, "worktree", "add", "-b", ramo, str(percorso), base)
        return percorso

    def apri(self, cartella, ramo, base, chi=""):
        radice = Path(git(cartella, "rev-parse", "--show-toplevel").stdout.strip())
        percorso = radice.parent / f"{radice.name}-worktrees" / ramo
        percorso.parent.mkdir(parents=True, exist_ok=True)
        git(cartella, "worktree", "add", str(percorso), ramo)
        return percorso

    def rilascia(self, cartella, percorso):
        git(cartella, "worktree", "remove", str(percorso))
