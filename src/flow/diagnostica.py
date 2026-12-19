"""Diagnostica: sola lettura. Non ripara: dice il comando che ripara.

Ogni controllo ha un esito: «ok», «avviso» (non blocca), «manca» (blocca
almeno una fase) o «a-meta» (un passaggio non finito o non registrato).
"""
import datetime
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass

from flow import PYTHON_MINIMO
from flow import worktree as wt
from flow.config import VARIABILE_TOKEN, Configurazione
from flow.errori import ErroreFlow


@dataclass(frozen=True)
class Controllo:
    nome: str
    esito: str  # ok | avviso | manca | a-meta
    dettaglio: str
    rimedio: str = ""


def _esegue(comando: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)
    righe = (r.stdout or r.stderr).strip().splitlines()
    return r.returncode, righe[-1] if righe else ""


def controlli_ambiente(cfg: Configurazione, trova=shutil.which, esegue=_esegue, versione_python=None, errore_config: ErroreFlow | None = None) -> list[Controllo]:
    esiti: list[Controllo] = []
    v = versione_python or sys.version_info[:3]
    if tuple(v[:2]) >= PYTHON_MINIMO:
        esiti.append(Controllo("python", "ok", ".".join(map(str, v))))
    else:
        esiti.append(Controllo("python", "manca", ".".join(map(str, v)), "serve Python 3.11 o piu' recente"))

    if trova("git"):
        esiti.append(Controllo("git", "ok", trova("git")))
    else:
        esiti.append(Controllo("git", "manca", "non trovato nel PATH", "installa git (lo decide Mattia)"))

    if not trova("gh"):
        esiti.append(Controllo("gh", "manca", "non trovato nel PATH", "installa gh (lo decide Mattia): serve ad aim, implement e no-mistake"))
    else:
        # Si legge solo il codice di uscita: l'uscita di gh non viene mai riportata.
        codice, _ = esegue(["gh", "auth", "status"])
        if codice == 0:
            esiti.append(Controllo("gh", "ok", "presente e autenticato"))
        else:
            esiti.append(Controllo("gh", "manca", "presente ma non autenticato", "Mattia lancia: gh auth login"))

    if trova("no-mistakes"):
        codice, riga = esegue(["no-mistakes", "--version"])
        esiti.append(Controllo("no-mistakes", "ok", riga if codice == 0 and riga else trova("no-mistakes")))
    else:
        esiti.append(Controllo("no-mistakes", "manca", "non trovato nel PATH", "serve alla fase no-mistake; l'installazione la decide Mattia"))

    if trova("treehouse"):
        codice, riga = esegue(["treehouse", "--version"])
        esiti.append(Controllo("worktree", "ok", "treehouse" + (f" ({riga})" if codice == 0 and riga else "")))
    else:
        esiti.append(Controllo("worktree", "manca", "treehouse non trovato nel PATH: e' il gestore unico dei worktree", "l'installazione la decide Mattia"))

    if errore_config:
        esiti.append(Controllo("configurazione", "manca", errore_config.causa, errore_config.rimedio))
    elif cfg.file_presente:
        esiti.append(Controllo("configurazione", "ok", str(cfg.file)))
    else:
        esiti.append(Controllo("configurazione", "avviso", f"{cfg.file} non c'e': valgono i valori predefiniti", "flow config mostra"))

    if cfg.token_notion_presente:
        esiti.append(Controllo("token di Notion", "ok", "presente" + (" (dal file dei segreti)" if cfg.token_notion_fonte == "segreti" else "")))
    else:
        esiti.append(Controllo("token di Notion", "manca", f"variabile {VARIABILE_TOKEN} assente: vibe e aim non possono registrare", "lo crea Mattia: docs/notion-token.md"))

    if cfg["notion.pagina_madre"]:
        esiti.append(Controllo("pagina madre di Notion", "ok", f"configurata (fonte: {cfg.valori['notion.pagina_madre'].fonte})"))
    else:
        esiti.append(Controllo("pagina madre di Notion", "manca", "notion.pagina_madre e' vuota", "scrivi l'id della pagina «Lavori» in config.toml: docs/notion-token.md"))
    return esiti


GIORNI_FERMO = 7
_RAMO_DI_ISSUE = re.compile(r"^(\d+)(-|$)")


def controlli_notion(notion, oggi: datetime.date | None = None) -> list[Controllo]:
    """Lavori senza i documenti della loro fase, e lavori fermi da piu' di sette giorni."""
    oggi = oggi or datetime.date.today()
    try:
        lavori = notion.elenco()
    except ErroreFlow as e:
        return [Controllo("Notion", "manca", e.causa, e.rimedio)]
    esiti = [Controllo("Notion", "ok", f"tabella «Lavori» raggiungibile, {len(lavori)} lavori")]
    for l in lavori:
        if l.fase in ("chiuso", "scartato", "unito", ""):
            continue
        documenti = notion.documenti(l.pagina)
        # Un vibe appena aperto non ha ancora documenti: non e' un errore.
        attesi = [] if l.fase == "vibe" else ["aim.md"]
        for titolo in attesi:
            if titolo not in documenti:
                esiti.append(Controllo(f"lavoro {l.id}", "a-meta", f"fase {l.fase} senza {titolo}", f"flow aim registra {l.id} --aim FILE"))
        if l.fase in ("implement", "no-mistake") and l.cambiato:
            try:
                fermo = (oggi - datetime.date.fromisoformat(l.cambiato[:10])).days
            except ValueError:
                continue
            if fermo > GIORNI_FERMO:
                esiti.append(Controllo(f"lavoro {l.id}", "avviso", f"fermo in fase {l.fase} da {fermo} giorni", f"flow stato {l.id}"))
    return esiti


def controlli_repo(clone, repo: str, github, ramo_base: str, autori: str, notion=None) -> list[Controllo]:
    """Rami, worktree e issue rimasti a meta' in un repository; con Notion, anche le fasi rimaste indietro."""
    from flow.implement import FASI_PRIMA_DI_IMPLEMENT, OWNER_CON_PULIZIA_REMOTA, prova_unione, stato_presa  # qui per non creare un giro di importazioni

    esiti: list[Controllo] = []
    wt.git(clone, "fetch", "--prune", "origin", controlla=False)

    def unione(nome: str, rif: str, presa: dict, punte, resta: str) -> bool:
        """Lo stesso giudizio di `implement chiudi`, perche' il rimedio proposto funzioni."""
        _, prova, non_uniti = prova_unione(clone, github, repo, presa["ramo"], ramo_base, presa["base"], punte)
        if prova and non_uniti:
            esiti.append(Controllo(nome, "a-meta", "unito, ma con commit aggiunti dopo l'unione", "porta quei commit al gate con una richiesta di unione nuova; scartarli lo decide Mattia"))
        elif prova:
            esiti.append(Controllo(nome, "a-meta", f"unito ma non pulito: {resta}", f"flow implement chiudi {rif}"))
        return prova

    def rami(dove: str) -> dict:
        righe = wt.git(clone, "for-each-ref", "--format=%(refname) %(objectname)", dove).stdout.splitlines()
        return {nome.removeprefix(dove): sha for nome, sha in (r.split(" ") for r in righe)}

    locali, remoti = rami("refs/heads/"), rami("refs/remotes/origin/")
    prese = {}  # numero -> (id del lavoro, presa attiva, ramo in questo clone o su origin) delle issue aperte
    con_ramo = set()
    for ramo in sorted(locali.keys() | remoti.keys()):
        punta = locali.get(ramo, "")
        m = _RAMO_DI_ISSUE.match(ramo)
        if not m:
            continue
        numero = int(m.group(1))
        rif = f"{repo}#{numero}"
        try:
            issue = github.issue(repo, numero)
        except ErroreFlow:
            esiti.append(Controllo(f"ramo {ramo}", "avviso", f"la issue #{numero} non si legge", f"gh issue view {numero} --repo {repo}"))
            continue
        if not issue["legame"]:
            continue  # ramo di una issue che non e' di flow: non ci riguarda
        con_ramo.add(numero)
        presa, attiva, evento = stato_presa(issue["commenti"], numero, autori)
        aperta = issue["stato"] == "open"
        if (
            not punta and evento == "chiusa" and presa and presa["ramo"] == ramo and repo.split("/")[0] not in OWNER_CON_PULIZIA_REMOTA
            and not prova_unione(clone, github, repo, ramo, ramo_base, presa["base"], ("", remoti[ramo]))[2]
        ):
            continue  # chiudi lascia apposta il ramo remoto unito nei repository che non sono di Mattia
        if attiva and aperta:
            prese[numero] = (issue["legame"][0], presa, True)
        if not presa and aperta:
            esiti.append(Controllo(f"ramo {ramo}", "a-meta", "presa interrotta: ramo senza commento di presa", f"flow implement prendi {rif} --sessione <sigla>"))
        elif not presa or presa["ramo"] != ramo:
            esiti.append(Controllo(f"ramo {ramo}", "a-meta", f"nessuna presa della issue #{numero} nomina questo ramo", "manca la prova d'unione: decide Mattia"))
        elif not unione(f"ramo {ramo}", rif, presa, (punta, remoti.get(ramo, "")), "ramo ancora presente") and not aperta:
            esiti.append(Controllo(f"ramo {ramo}", "a-meta", f"la issue #{numero} e' chiusa ma il ramo non risulta unito", "manca la prova d'unione: decide Mattia"))
    for albero in wt.elenco(clone):
        if albero["potabile"]:
            esiti.append(Controllo(f"worktree {albero['percorso']}", "a-meta", "la cartella non c'e' piu' ma git lo ricorda", f"git -C {clone} worktree prune"))
    for issue in github.issue_aperte(repo):
        numero = issue["numero"]
        if not issue["legame"] or numero in con_ramo:
            continue
        presa, attiva, _ = stato_presa(github.issue(repo, numero)["commenti"], numero, autori)
        if attiva:
            prese[numero] = (issue["legame"][0], presa, False)
        if presa and unione(f"issue #{numero}", f"{repo}#{numero}", presa, ("",), "issue ancora aperta"):
            continue
        if attiva:
            esiti.append(
                Controllo(f"issue #{numero}", "avviso", f"presa dalla sessione {presa['sessione']}, ma il ramo {presa['ramo']} non e' in questo clone", "puo' essere su un altro computer; se e' abbandonata, decide Mattia")
            )
    if notion is not None and prese:
        try:
            lavori = {l.id: l for l in notion.elenco()}
        except ErroreFlow:
            lavori = {}  # Notion irraggiungibile: lo dice gia' il controllo di Notion
        for numero, (id_lavoro, presa, qui) in sorted(prese.items()):
            lavoro = lavori.get(id_lavoro)
            if lavoro and lavoro.fase in FASI_PRIMA_DI_IMPLEMENT:
                rimedio = f"flow implement prendi {repo}#{numero} --sessione {presa['sessione']}"
                if not qui:
                    rimedio += f", sul computer che ha il ramo {presa['ramo']}: qui il ramo non c'e', ne' su origin"
                esiti.append(Controllo(f"lavoro {id_lavoro}", "a-meta", f"fase indietro: «{lavoro.fase or 'vuota'}», ma {repo}#{numero} e' presa dalla sessione {presa['sessione']}", rimedio))
    if not esiti:
        esiti.append(Controllo(f"repository {repo}", "ok", "nessun ramo, worktree o issue rimasto a meta'"))
    return esiti


def riepilogo(esiti: list[Controllo]) -> dict:
    conta = {e.replace("-", "_"): sum(1 for c in esiti if c.esito == e) for e in ("ok", "avviso", "manca", "a-meta")}
    return {"controlli": [asdict(c) for c in esiti], "totale": len(esiti), **conta, "a_posto": conta["manca"] == 0 and conta["a_meta"] == 0}


SEGNI = {"ok": "ok    ", "avviso": "avviso", "manca": "MANCA ", "a-meta": "A META'"}


def come_testo(dati: dict, breve: bool = False) -> str:
    testa = f"doctor: {dati['totale']} controlli, {dati['ok']} ok, {dati['avviso']} avvisi, {dati['manca']} mancano, {dati['a_meta']} a meta'"
    if breve and dati["a_posto"] and not dati["avviso"]:
        return testa
    righe = [testa]
    for c in dati["controlli"]:
        if breve and c["esito"] == "ok":
            continue
        righe.append(f"  {SEGNI[c['esito']]}  {c['nome']}: {c['dettaglio']}")
        if c["rimedio"]:
            righe.append(f"          rimedio: {c['rimedio']}")
    parti = dati.get("parti") or ["ambiente"]
    righe.append(f"Controllato: {', '.join(parti)}." + ("" if len(parti) > 1 else " Per i rimasti a meta' in un repository: --repo OWNER/NOME."))
    return "\n".join(righe)
