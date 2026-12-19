"""GitHub attraverso `gh`, gia' installato e autenticato: flow non tocca token.

Questa onda usa solo le issue-intento. Ogni issue aperta da flow porta
l'etichetta `flow` e, in fondo al testo, una riga nascosta che la lega al lavoro.
"""
import json
import re
import subprocess

from flow.errori import PRECONDIZIONE, SERVIZIO, USO, ErroreFlow

ETICHETTA = "flow"
LIMITE_INTENTO = 49122  # byte: limite tecnico dell'intento di no-mistakes
_REPO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
_MARCA = re.compile(r"<!--\s*flow\s+lavoro=(\S+)\s+onda=(\d+)\s*-->")


def marca(lavoro: str, onda: int) -> str:
    return f"<!-- flow lavoro={lavoro} onda={onda} -->"


def leggi_marca(testo: str) -> tuple[str, int] | None:
    m = _MARCA.search(testo or "")
    return (m.group(1), int(m.group(2))) if m else None


def controlla_repo(repo: str) -> str:
    if not _REPO.fullmatch(repo):
        raise ErroreFlow(f"repository non valido: «{repo}»", "forma attesa: owner/nome, per esempio mattiabestiaccia/flow", USO)
    return repo


def _gh(argomenti: list[str], ingresso: str | None = None) -> tuple[int, str, str]:
    try:
        r = subprocess.run(["gh", *argomenti], input=ingresso, capture_output=True, text=True, timeout=60, check=False)
    except FileNotFoundError as e:
        raise ErroreFlow("gh non e' nel PATH", "flow doctor", PRECONDIZIONE) from e
    except subprocess.TimeoutExpired as e:
        raise ErroreFlow("gh non ha risposto in 60 secondi", "controlla la rete e rilancia lo stesso comando", SERVIZIO) from e
    return r.returncode, r.stdout, r.stderr


class GitHub:
    def __init__(self, esegue=_gh):
        self._esegue = esegue

    def _ok(self, argomenti: list[str], ingresso: str | None = None, gia_fatto: str = "") -> str:
        return self._controlla(argomenti, *self._esegue(argomenti, ingresso), gia_fatto=gia_fatto)

    @staticmethod
    def _controlla(argomenti: list[str], codice: int, out: str, err: str, gia_fatto: str = "") -> str:
        if codice != 0 and not (gia_fatto and gia_fatto in f"{err}{out}"):
            ultima = (err or out).strip().splitlines()[-1:] or ["nessun messaggio"]
            raise ErroreFlow(f"gh {' '.join(argomenti[:2])} e' fallito: {ultima[0]}", "controlla che il repository esista e che gh sia autenticato: flow doctor", SERVIZIO)
        return out

    def issue_del_lavoro(self, repo: str, lavoro: str) -> list[dict]:
        """Le issue-intento di un lavoro in un repository, aperte e chiuse, con l'onda."""
        out = self._ok(["issue", "list", "--repo", repo, "--label", ETICHETTA, "--state", "all", "--limit", "500", "--json", "number,url,title,state,body"])
        esiti = []
        for i in json.loads(out or "[]"):
            legame = leggi_marca(i.get("body", ""))
            if legame and legame[0] == lavoro:
                esiti.append({"numero": i["number"], "url": i["url"], "titolo": i["title"], "stato": i["state"].lower(), "onda": legame[1]})
        return sorted(esiti, key=lambda i: (i["onda"], i["numero"]))

    def apri_issue(self, repo: str, titolo: str, corpo: str) -> dict:
        self._ok(["label", "create", ETICHETTA, "--repo", repo, "--color", "5319e7", "--description", "Issue-intento aperta dal metodo flow"], gia_fatto="already exists")
        url = self._ok(["issue", "create", "--repo", repo, "--title", titolo, "--label", ETICHETTA, "--body-file", "-"], corpo).strip().splitlines()[-1]
        m = re.search(r"/issues/(\d+)$", url)
        if not m:
            raise ErroreFlow(f"gh non ha restituito l'indirizzo della issue: «{url}»", "flow stato, per vedere se la issue esiste gia'", SERVIZIO)
        return {"numero": int(m.group(1)), "url": url, "titolo": titolo, "stato": "open"}

    # --- presa in carico e chiusura (onda 3) ------------------------------

    def issue(self, repo: str, numero: int) -> dict:
        argomenti = ["issue", "view", str(numero), "--repo", repo, "--json", "number,url,title,state,body,comments,author"]
        codice, out, err = self._esegue(argomenti, None)
        if codice != 0 and "could not resolve to an issue" in err.lower():
            raise ErroreFlow(
                f"{repo}#{numero} non esiste o non e' una issue",
                "controlla il numero: un ramo di flow si chiama <numero>-<titolo> e nasce da flow implement prendi <owner/nome>#<N>",
                PRECONDIZIONE,
            )
        out = self._controlla(argomenti, codice, out, err)
        i = json.loads(out)
        return {
            "numero": i["number"], "url": i["url"], "titolo": i["title"], "stato": i["state"].lower(),
            "legame": leggi_marca(i.get("body", "")), "corpo": i.get("body", ""), "commenti": [{"testo": c.get("body") or "", "autore": (c.get("author") or {}).get("login", "")} for c in i.get("comments", [])],
            "autore": (i.get("author") or {}).get("login", ""),
        }

    def commenta(self, repo: str, numero: int, testo: str) -> None:
        self._ok(["issue", "comment", str(numero), "--repo", repo, "--body-file", "-"], testo)

    def chiudi_issue(self, repo: str, numero: int, testo: str) -> None:
        self._ok(["issue", "close", str(numero), "--repo", repo, "--comment", testo])

    def richieste_di_unione(self, repo: str, ramo: str) -> list[dict]:
        out = self._ok(["pr", "list", "--repo", repo, "--head", ramo, "--state", "all", "--json", "number,url,state,baseRefName,headRefOid"])
        return [{"numero": p["number"], "url": p["url"], "stato": p["state"].lower(), "base": p["baseRefName"], "testa": p.get("headRefOid", "")} for p in json.loads(out or "[]")]

    def utente(self) -> str:
        return self._ok(["api", "user", "--jq", ".login"]).strip()

    def issue_aperte(self, repo: str) -> list[dict]:
        out = self._ok(["issue", "list", "--repo", repo, "--label", ETICHETTA, "--state", "open", "--limit", "500", "--json", "number,url,title,body"])
        return [{"numero": i["number"], "url": i["url"], "titolo": i["title"], "legame": leggi_marca(i.get("body", ""))} for i in json.loads(out or "[]")]


def autori_ammessi(autori: str) -> list[str]:
    return [a.strip().lower() for a in autori.split(",") if a.strip()]


def issue_di_flow(github: GitHub, repo: str, numero: int, autori: str) -> dict:
    """Una issue-intento fidata: ha la riga nascosta e l'ha aperta un autore ammesso.

    Il testo della issue diventa l'intento del gate, cioe' un'istruzione per un agente:
    in un repository pubblico chiunque puo' aprire una issue, quindi l'autore si controlla.
    Anche chi scrive da qui deve essere ammesso: la presa si legge solo dai suoi commenti.
    """
    issue = github.issue(repo, numero)
    if not issue["legame"]:
        raise ErroreFlow(f"{repo}#{numero} non e' una issue-intento di flow: manca la riga nascosta", "le issue-intento le apre: flow aim issue -h", PRECONDIZIONE)
    ammessi = autori_ammessi(autori)
    if issue["autore"].lower() not in ammessi:
        raise ErroreFlow(
            f"{repo}#{numero} e' stata aperta da «{issue['autore'] or 'sconosciuto'}», che non e' fra gli autori ammessi ({', '.join(ammessi)})",
            "il testo di una issue diventa istruzione per il gate: se l'autore e' fidato lo aggiunge Mattia a github.autori in config.toml",
            PRECONDIZIONE,
        )
    utente = github.utente()
    if utente.lower() not in ammessi:
        raise ErroreFlow(
            f"gh e' autenticato come «{utente}», che non e' fra gli autori ammessi ({', '.join(ammessi)}): i commenti di flow scritti da qui non varrebbero",
            "autentica gh con un autore ammesso (gh auth switch), oppure lo aggiunge Mattia a github.autori in config.toml",
            PRECONDIZIONE,
        )
    return issue
