"""Diagnostica dell'ambiente: sola lettura.

Ogni controllo ha un esito: «ok», «avviso» (non blocca) o «manca» (blocca
almeno una fase). I controlli «rimasti a meta'» arrivano con l'onda 3.
"""
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass

from flow import PYTHON_MINIMO
from flow.config import GESTORI, VARIABILE_TOKEN, Configurazione
from flow.errori import ErroreFlow


@dataclass(frozen=True)
class Controllo:
    nome: str
    esito: str  # ok | avviso | manca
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

    gestore = cfg["worktree.gestore"]
    if gestore not in GESTORI:
        esiti.append(Controllo("worktree", "manca", f"gestore «{gestore}» non valido: configurazione rotta", f"valori validi: {', '.join(GESTORI)}"))
    elif gestore == "git":
        esiti.append(Controllo("worktree", "ok", "gestore: git (git worktree)"))
    elif trova(gestore):
        codice, riga = esegue([gestore, "--version"])
        esiti.append(Controllo("worktree", "ok", f"gestore: {gestore}" + (f" ({riga})" if codice == 0 and riga else "")))
    else:
        esiti.append(Controllo("worktree", "manca", f"gestore «{gestore}» non trovato nel PATH", 'in config.toml scrivi [worktree] gestore = "git", oppure installa il gestore (lo decide Mattia)'))

    if errore_config:
        esiti.append(Controllo("configurazione", "manca", errore_config.causa, errore_config.rimedio))
    elif cfg.file_presente:
        esiti.append(Controllo("configurazione", "ok", str(cfg.file)))
    else:
        esiti.append(Controllo("configurazione", "avviso", f"{cfg.file} non c'e': valgono i valori predefiniti", "flow config mostra"))

    if cfg.token_notion_presente:
        esiti.append(Controllo("token di Notion", "ok", "presente"))
    else:
        esiti.append(Controllo("token di Notion", "manca", f"variabile {VARIABILE_TOKEN} assente: vibe e aim non possono registrare", "lo crea Mattia: docs/notion-token.md"))

    if cfg["notion.pagina_madre"]:
        esiti.append(Controllo("pagina madre di Notion", "ok", f"configurata (fonte: {cfg.valori['notion.pagina_madre'].fonte})"))
    else:
        esiti.append(Controllo("pagina madre di Notion", "manca", "notion.pagina_madre e' vuota", "scrivi l'id della pagina «Lavori» in config.toml: docs/notion-token.md"))
    return esiti


def riepilogo(esiti: list[Controllo]) -> dict:
    conta = {e: sum(1 for c in esiti if c.esito == e) for e in ("ok", "avviso", "manca")}
    return {"controlli": [asdict(c) for c in esiti], "totale": len(esiti), **conta, "a_posto": conta["manca"] == 0}


SEGNI = {"ok": "ok    ", "avviso": "avviso", "manca": "MANCA "}


def come_testo(dati: dict, breve: bool = False) -> str:
    testa = f"doctor: {dati['totale']} controlli, {dati['ok']} ok, {dati['avviso']} avvisi, {dati['manca']} mancano"
    if breve and dati["a_posto"] and not dati["avviso"]:
        return testa
    righe = [testa]
    for c in dati["controlli"]:
        if breve and c["esito"] == "ok":
            continue
        righe.append(f"  {SEGNI[c['esito']]}  {c['nome']}: {c['dettaglio']}")
        if c["rimedio"]:
            righe.append(f"          rimedio: {c['rimedio']}")
    righe.append("Rimasti a meta': controllo non ancora costruito (onda 3, issue #3).")
    return "\n".join(righe)
