"""Fase implement: presa in carico di una issue-intento, rilascio e pulizia dopo l'unione.

Tre gesti, tutti riprendibili:

- prendi: ramo `<N>-<titolo>` staccato da origin/<ramo base>, worktree dal gestore,
  commento «presa» sulla issue, riga di Notion in fase implement;
- chiudi: solo con la prova d'unione; chiude la issue, rilascia il worktree,
  cancella il ramo locale e remoto, aggiorna Notion;
- lascia: restituisce una presa su cui non c'e' lavoro.

La presa sta nei commenti della issue, in una riga nascosta: cosi' si vede da
ogni computer e non serve stato locale.
"""
import re
from pathlib import Path

from flow import github as gh
from flow import worktree as wt
from flow.errori import CONFLITTO, PRECONDIZIONE, USO, ErroreFlow
from flow.fasi import Passi, _esiste, _esito, oggi

_RIF = re.compile(r"^([A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+)#(\d+)$")
_SIGLA = re.compile(r"^[A-Za-z0-9._-]+$")
_PRESA = re.compile(r"<!--\s*flow\s+(presa|lasciata|chiusa)(?:\s+ramo=(\S+))?(?:\s+sessione=(\S+))?(?:\s+base=([0-9a-f]+))?\s*-->")
OWNER_CON_PULIZIA_REMOTA = ("mattiabestiaccia", "gao318")  # regola pulizia-rami-uniti del corredo
# Fasi da cui la presa porta il lavoro a implement; `unito` c'e' perche' un'onda nuova riapre il lavoro (decisione di Mattia).
FASI_PRIMA_DI_IMPLEMENT = ("vibe", "aim", "unito", "")


def analizza(riferimento: str) -> tuple[str, int]:
    m = _RIF.match(riferimento)
    if not m:
        raise ErroreFlow(f"riferimento non valido: «{riferimento}»", "forma attesa: owner/nome#numero, per esempio mattiabestiaccia/flow#3", USO)
    return m.group(1), int(m.group(2))


def nome_ramo(numero: int, titolo: str) -> str:
    pezzi = re.sub(r"[^a-z0-9]+", "-", titolo.lower()).strip("-")[:40].rstrip("-")
    return f"{numero}-{pezzi}" if pezzi else str(numero)


def stato_presa(commenti: list[dict], numero: int, autori: str) -> tuple[dict | None, bool, str]:
    """L'ultima presa scritta nei commenti, se e' ancora attiva, e l'ultimo evento.

    Valgono solo i commenti di un autore ammesso e solo i rami della issue (`<numero>-...`):
    in un repository pubblico chiunque puo' commentare, e da qui si decide quale ramo cancellare.
    """
    ammessi = gh.autori_ammessi(autori)
    nome_valido = re.compile(rf"^{numero}(-[a-z0-9]+)*$")
    ultima, attiva, evento_finale = None, False, ""
    for commento in commenti:
        if commento.get("autore", "").lower() not in ammessi:
            continue
        for evento, ramo, sessione, base in _PRESA.findall(commento.get("testo") or ""):
            if not nome_valido.match(ramo or ""):
                continue
            evento_finale = evento
            if evento == "presa":
                ultima, attiva = {"ramo": ramo, "sessione": sessione, "base": base}, True
            else:
                attiva = False
    return ultima, attiva, evento_finale


def trova_cartella(repo: str, indicata: str | None, qui: str | None = None) -> Path:
    """Il clone locale del repository: quello indicato, la cartella corrente, oppure ~/Projects/<nome>."""
    candidati = [Path(indicata).expanduser()] if indicata else [Path(qui or "."), Path.home() / "Projects" / repo.split("/")[1]]
    for c in candidati:
        if not c.is_dir():
            continue
        r = wt.git(c, "remote", "get-url", "origin", controlla=False)
        url = r.stdout.strip().removesuffix(".git").removesuffix("/")
        if r.returncode == 0 and (url.endswith("/" + repo) or url.endswith(":" + repo)):
            return Path(wt.git(c, "rev-parse", "--show-toplevel").stdout.strip())
    dove = indicata or f"la cartella corrente o ~/Projects/{repo.split('/')[1]}"
    raise ErroreFlow(f"non trovo un clone di {repo} in {dove}", f"indica il clone con --cartella, oppure: gh repo clone {repo} ~/Projects/{repo.split('/')[1]}", PRECONDIZIONE)


def _ramo_esiste(cartella, ramo: str) -> bool:
    return wt.git(cartella, "show-ref", "--verify", "--quiet", f"refs/heads/{ramo}", controlla=False).returncode == 0


def _punta_remota(cartella, ramo: str) -> str:
    """Il commit di refs/heads/<ramo> su origin, col nome esatto; vuoto se non c'e'."""
    for riga in wt.git(cartella, "ls-remote", "origin", f"refs/heads/{ramo}").stdout.splitlines():
        sha, _, nome = riga.partition("\t")
        if nome == f"refs/heads/{ramo}":
            return sha
    return ""


def _dentro(cartella, commit: str, contenitore: str) -> bool:
    """Vero se `commit` e' antenato di `contenitore`. Un oggetto che manca in locale vale no."""
    return bool(commit and contenitore) and wt.git(cartella, "merge-base", "--is-ancestor", commit, contenitore, controlla=False).returncode == 0


def _punta(cartella, riferimento: str) -> str:
    r = wt.git(cartella, "rev-parse", "--verify", "--quiet", riferimento, controlla=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def _base(cartella, ramo_base: str) -> None:
    wt.git(cartella, "fetch", "--prune", "origin")
    if not _punta(cartella, f"origin/{ramo_base}"):
        raise ErroreFlow(f"il repository non ha il ramo origin/{ramo_base}", f"i rami di lavoro si staccano da {ramo_base}: crealo da main, poi rilancia", PRECONDIZIONE)


def _commit_propri(cartella, base: str, punta: str, ramo_base: str) -> bool:
    """Vero se fra `base` e `punta` c'e' un commit che il ramo non ha preso da origin/<ramo base>.

    Il ramo puo' essersi portato avanti sul ramo base: tutto cio' che sta sotto il commit piu'
    recente della prima linea del ramo base contenuto nella punta, unioni di altri comprese,
    non e' lavoro del ramo.
    """
    if not base:
        return False
    dopo_base = wt.git(cartella, "rev-list", f"{base}..{punta}", controlla=False).stdout.split()
    presi = set(dopo_base)
    linea = wt.git(cartella, "rev-list", "--first-parent", f"{base}..origin/{ramo_base}", controlla=False).stdout.split()
    ultimo_preso = next((c for c in linea if c in presi), None)
    if ultimo_preso is None:
        return bool(dopo_base)
    return bool(wt.git(cartella, "rev-list", "--max-count=1", f"{base}..{punta}", f"^{ultimo_preso}", controlla=False).stdout.strip())


def _senza_lavoro(cartella, base: str, punta: str, ramo_base: str) -> bool:
    """Vero se la punta non porta lavoro del ramo: e' il punto di partenza, o solo il ramo base portato avanti."""
    return bool(base) and _dentro(cartella, punta, f"origin/{ramo_base}") and not _commit_propri(cartella, base, punta, ramo_base)


def prova_unione(clone, github, repo: str, ramo: str, ramo_base: str, base: str, punte) -> tuple[list[dict], bool, list[str]]:
    """Prova d'unione (regola pulizia-rami-uniti): le richieste unite, se c'e' la prova, e le punte non unite.

    Vale una richiesta di unione unita nel ramo base, oppure un ramo dentro il ramo base con
    commit propri, cioe' commit dopo il punto di partenza (`base`) che non stanno sulla prima
    linea del ramo base: un ramo senza commit, o solo portato avanti sul ramo base, e' «dentro»
    per forza e da solo non prova nulla. La prova vale per i commit uniti, non per quelli
    aggiunti dopo: ogni punta del ramo si controlla da se'.
    """
    unite = [p for p in github.richieste_di_unione(repo, ramo) if p["stato"] == "merged" and p["base"] == ramo_base]

    def unito(commit: str) -> bool:
        return _dentro(clone, commit, f"origin/{ramo_base}") or any(commit == p["testa"] or _dentro(clone, commit, p["testa"]) for p in unite)

    prova = bool(unite) or any(c and _dentro(clone, c, f"origin/{ramo_base}") and _commit_propri(clone, base, c, ramo_base) for c in punte)
    return unite, prova, [c for c in punte if c and not unito(c)]


def prendi(notion, github, gestore, riferimento: str, chi: dict, ramo_base: str, autori: str, cartella: str | None = None, a_vuoto: bool = False):
    repo, numero = analizza(riferimento)
    if not chi.get("sessione"):
        raise ErroreFlow("manca la sigla della sessione: serve per sapere chi tiene il lavoro", "aggiungi --sessione <sigla>, oppure imposta FLOW_SESSIONE", USO)
    if not _SIGLA.match(chi["sessione"]):
        raise ErroreFlow(f"sigla della sessione non valida: «{chi['sessione']}»", "usa solo lettere, cifre, punto, trattino e trattino basso, per esempio M244", USO)
    clone = trova_cartella(repo, cartella)
    issue = gh.issue_di_flow(github, repo, numero, autori)
    if issue["stato"] != "open":
        raise ErroreFlow(f"{repo}#{numero} e' chiusa: non c'e' nulla da prendere", f"flow stato {issue['legame'][0]}", PRECONDIZIONE)
    presa, attiva, _ = stato_presa(issue["commenti"], numero, autori)
    if attiva and presa["sessione"] != chi["sessione"]:
        raise ErroreFlow(
            f"{repo}#{numero} e' gia' presa dalla sessione {presa['sessione']} (ramo {presa['ramo']})",
            "chiedi a quella sessione; se la presa e' abbandonata, decide Mattia",
            CONFLITTO,
        )
    lavoro = _esiste(notion, issue["legame"][0])
    ramo = presa["ramo"] if attiva else nome_ramo(numero, issue["titolo"])
    _base(clone, ramo_base)

    passi = Passi(a_vuoto)
    creato = False
    esistente = wt.del_ramo(clone, ramo)
    if esistente:
        percorso = Path(esistente["percorso"])
        passi.gia(f"ramo {ramo} e worktree {percorso}")
    elif _ramo_esiste(clone, ramo) or _punta_remota(clone, ramo):
        # Il ramo c'e' gia' (qui, o inviato da un altro computer): ripartire da develop lo farebbe divergere.
        if not _ramo_esiste(clone, ramo):
            passi.scrive(f"ramo {ramo} portato da origin", lambda: wt.git(clone, "fetch", "origin", f"refs/heads/{ramo}:refs/heads/{ramo}"))
        percorso = passi.scrive(f"worktree del ramo {ramo} dal gestore {gestore.nome}", lambda: gestore.apri(clone, ramo, f"origin/{ramo_base}", chi["sessione"]))
    else:
        percorso = passi.scrive(f"ramo {ramo} da origin/{ramo_base}, worktree dal gestore {gestore.nome}", lambda: gestore.prendi(clone, ramo, f"origin/{ramo_base}", chi["sessione"]))
        creato = True

    if attiva and not creato:
        passi.gia("commento «presa» sulla issue")
    else:
        chi_e = f"{chi.get('agente') or 'un agente'}, sessione {chi['sessione']}"

        def commenta():
            # La base e' il punto da cui il ramo e' partito davvero, non il develop di adesso.
            partenza = wt.git(clone, "merge-base", f"refs/heads/{ramo}", f"origin/{ramo_base}").stdout.strip()
            testo = f"Presa in carico da {chi_e}. Ramo `{ramo}`, staccato da `{ramo_base}`.\n\n<!-- flow presa ramo={ramo} sessione={chi['sessione']} base={partenza} -->"
            github.commenta(repo, numero, testo)

        passi.scrive("commento «presa» sulla issue", commenta)

    campi = {}
    if lavoro.sessione != chi["sessione"]:
        campi["Sessione"] = chi["sessione"]
    if chi.get("agente") and lavoro.agente != chi["agente"]:
        campi["Agente"] = chi["agente"]
    if lavoro.fase in FASI_PRIMA_DI_IMPLEMENT:
        campi["Fase"] = "implement"
    if campi:
        campi["Cambiato"] = oggi()
        passi.scrive("riga del lavoro: fase implement, sessione e agente", lambda: notion.aggiorna(lavoro.pagina, campi))
    else:
        passi.gia("riga del lavoro in fase implement")

    dati, testo = _esito(f"implement prendi {riferimento}", passi, ramo=ramo, worktree=str(percorso) if percorso else None, lavoro=lavoro.id)
    if percorso:
        testo += f"\nworktree: {percorso}"
    return dati, testo


def _contesto(github, repo: str, numero: int, cartella: str | None, ramo_base: str, autori: str):
    clone = trova_cartella(repo, cartella)
    issue = gh.issue_di_flow(github, repo, numero, autori)
    presa, attiva, evento = stato_presa(issue["commenti"], numero, autori)
    if not presa:
        raise ErroreFlow(f"{repo}#{numero} non e' mai stata presa in carico", f"flow implement prendi {repo}#{numero}", PRECONDIZIONE)
    _base(clone, ramo_base)
    return clone, issue, presa, attiva, evento


def _worktree_pulito(clone, ramo: str) -> dict | None:
    albero = wt.del_ramo(clone, ramo)
    if albero and not albero["potabile"] and not wt.pulito(albero["percorso"]):
        raise ErroreFlow(f"nel worktree {albero['percorso']} ci sono modifiche non registrate", "registrale con un commit o scartale tu; poi rilancia", PRECONDIZIONE)
    return albero


def chiudi(notion, github, gestore, riferimento: str, ramo_base: str, autori: str, cartella: str | None = None, a_vuoto: bool = False):
    repo, numero = analizza(riferimento)
    clone, issue, presa, _, evento = _contesto(github, repo, numero, cartella, ramo_base, autori)
    ramo = presa["ramo"]
    lavoro = _esiste(notion, issue["legame"][0])

    punta, remota = _punta(clone, f"refs/heads/{ramo}"), _punta_remota(clone, ramo)
    unite, prova, non_uniti = prova_unione(clone, github, repo, ramo, ramo_base, presa["base"], (punta, remota))
    if not (prova or evento == "chiusa"):
        raise ErroreFlow(
            f"manca la prova d'unione del ramo {ramo}: nessuna richiesta di unione unita in {ramo_base}, e il ramo non e' dentro origin/{ramo_base}",
            f"se sul ramo non c'e' lavoro: flow implement lascia {riferimento}; altrimenti il ramo passa dal gate, e l'unione segue le regole",
            PRECONDIZIONE,
        )
    for dove, commit in (("locale", punta), ("su origin", remota)):
        if commit in non_uniti:
            raise ErroreFlow(
                f"il ramo {ramo} {dove} ha commit che non risultano uniti in {ramo_base}: cancellarlo li perderebbe",
                "porta quei commit al gate con una richiesta di unione nuova; scartarli lo decide Mattia",
                PRECONDIZIONE,
            )
    albero = _worktree_pulito(clone, ramo)

    passi = Passi(a_vuoto)
    if issue["stato"] == "open":
        dove = unite[0]["url"] if unite else f"`{ramo_base}`"
        testo = f"Unito in {dove}. Ramo `{ramo}` e worktree puliti da flow.\n\n<!-- flow chiusa ramo={ramo} -->"
        passi.scrive("issue chiusa con il commento «chiusa»", lambda: github.chiudi_issue(repo, numero, testo))
    else:
        passi.gia("issue chiusa")

    if albero:
        passi.scrive(f"worktree {albero['percorso']} rilasciato", lambda: gestore.rilascia(clone, albero["percorso"]))
    else:
        passi.gia("worktree rilasciato")

    if punta:
        # -D solo con la prova: dopo un'unione squash git non vede il ramo come unito.
        passi.scrive(f"ramo locale {ramo} cancellato", lambda: wt.git(clone, "branch", "-D", ramo))
    else:
        passi.gia("ramo locale cancellato")

    remoto = bool(remota)
    if remoto and repo.split("/")[0] in OWNER_CON_PULIZIA_REMOTA:
        passi.scrive(f"ramo remoto origin/{ramo} cancellato", lambda: wt.git(clone, "push", f"--force-with-lease=refs/heads/{ramo}:{remota}", "origin", "--delete", ramo))
    elif remoto:
        passi.voci.append({"passo": f"ramo remoto origin/{ramo}: non e' un repository di Mattia, resta dov'e'", "esito": "saltato"})
    else:
        passi.gia("ramo remoto cancellato")

    campi = {}
    righe = [r for r in lavoro.pr.splitlines() if r.strip()]
    nuove = [p["url"] for p in unite if p["url"] not in righe]
    if nuove:
        campi["PR"] = "\n".join(righe + nuove)
    if lavoro.sessione == presa["sessione"] and lavoro.sessione:
        campi["Sessione"] = ""
    aperte = [i for r in lavoro.repository.split(",") if r.strip() for i in github.issue_del_lavoro(r.strip(), lavoro.id) if i["stato"] == "open" and (r.strip(), i["numero"]) != (repo, numero)]
    if not aperte and lavoro.fase in ("vibe", "aim", "implement", "no-mistake", ""):
        campi["Fase"] = "unito"
    if campi:
        campi["Cambiato"] = oggi()
        descrizione = "riga del lavoro: fase unito" if "Fase" in campi else f"riga del lavoro aggiornata (restano {len(aperte)} onde aperte)"
        passi.scrive(descrizione, lambda: notion.aggiorna(lavoro.pagina, campi))
    else:
        passi.gia("riga del lavoro aggiornata")
    return _esito(f"implement chiudi {riferimento}", passi, ramo=ramo, lavoro=lavoro.id, onde_aperte=len(aperte))


def lascia(notion, github, gestore, riferimento: str, chi: dict, ramo_base: str, autori: str, cartella: str | None = None, a_vuoto: bool = False):
    repo, numero = analizza(riferimento)
    clone, issue, presa, attiva, _ = _contesto(github, repo, numero, cartella, ramo_base, autori)
    ramo = presa["ramo"]
    passi = Passi(a_vuoto)
    if not attiva:
        passi.gia("presa restituita")
        return _esito(f"implement lascia {riferimento}", passi, ramo=ramo)
    if presa["sessione"] != chi.get("sessione"):
        raise ErroreFlow(f"la presa di {riferimento} e' della sessione {presa['sessione']}", "la restituisce quella sessione (--sessione); se e' abbandonata, decide Mattia", CONFLITTO)
    lavoro = _esiste(notion, issue["legame"][0])
    punta = _punta(clone, f"refs/heads/{ramo}")
    if punta and not _senza_lavoro(clone, presa["base"], punta, ramo_base):
        raise ErroreFlow(
            f"sul ramo {ramo} ci sono commit: lasciare la presa li perderebbe",
            f"porta il ramo al gate e poi: flow implement chiudi {riferimento}; scartare del lavoro lo decide Mattia",
            PRECONDIZIONE,
        )
    remota = _punta_remota(clone, ramo)
    if remota and not _senza_lavoro(clone, presa["base"], remota, ramo_base):
        raise ErroreFlow(
            f"il ramo {ramo} su origin ha dei commit: la presa non e' vuota",
            f"porta il ramo al gate e poi: flow implement chiudi {riferimento}; scartare del lavoro lo decide Mattia",
            PRECONDIZIONE,
        )
    albero = _worktree_pulito(clone, ramo)
    if albero:
        passi.scrive(f"worktree {albero['percorso']} rilasciato", lambda: gestore.rilascia(clone, albero["percorso"]))
    if punta:
        passi.scrive(f"ramo locale {ramo} cancellato (senza commit)", lambda: wt.git(clone, "branch", "-D", ramo))
    testo = f"Presa restituita dalla sessione {presa['sessione']}: sul ramo `{ramo}` non c'era lavoro.\n\n<!-- flow lasciata ramo={ramo} -->"
    passi.scrive("commento «lasciata» sulla issue", lambda: github.commenta(repo, numero, testo))
    if lavoro.sessione == presa["sessione"]:
        passi.scrive("riga del lavoro: sessione tolta", lambda: notion.aggiorna(lavoro.pagina, {"Sessione": "", "Cambiato": oggi()}))
    return _esito(f"implement lascia {riferimento}", passi, ramo=ramo)
