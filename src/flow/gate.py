"""Fase no-mistake: involucro minimo del `no-mistakes` installato.

Fa tre cose e nient'altro: scarica l'intento dalla issue del ramo, lo passa al
gate per file, cancella il file. Le regole della revisione sono del gate, non
di flow. Non passa mai --yes e non inoltra opzioni al gate.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

from flow import github as gh
from flow import worktree as wt
from flow.errori import PRECONDIZIONE, ErroreFlow
from flow.fasi import _esiste, oggi

_RAMO = re.compile(r"^(\d+)(-|$)")
_ORIGINE = re.compile(r"[:/]([A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+?)(?:\.git)?/?$")


def _no_mistakes(argomenti: list[str], cartella: Path) -> int:
    """Lancia il gate con ingresso e uscita di chi chiama: la sua uscita arriva tale e quale."""
    try:
        return subprocess.run(["no-mistakes", *argomenti], cwd=str(cartella), check=False).returncode
    except FileNotFoundError as e:
        raise ErroreFlow("no-mistakes non e' nel PATH", "flow doctor", PRECONDIZIONE) from e


def contesto(cartella: str | None) -> tuple[Path, str, str, int]:
    """Dalla cartella di lavoro: radice, repository, ramo e numero della issue."""
    qui = Path(cartella or ".").expanduser()
    r = wt.git(qui, "rev-parse", "--show-toplevel", controlla=False)
    if r.returncode != 0:
        raise ErroreFlow(f"{qui.resolve()} non e' dentro un repository git", "lancia il comando dal worktree del lavoro, oppure indica --cartella", PRECONDIZIONE)
    radice = Path(r.stdout.strip())
    origine = _ORIGINE.search(wt.git(radice, "remote", "get-url", "origin", controlla=False).stdout.strip())
    if not origine:
        raise ErroreFlow("il repository non ha un remoto origin con la forma owner/nome", "il gate lavora su repository con un remoto: git remote -v", PRECONDIZIONE)
    ramo = wt.git(radice, "branch", "--show-current").stdout.strip()
    numero = _RAMO.match(ramo)
    if not numero:
        raise ErroreFlow(
            f"il ramo «{ramo or 'staccato'}» non e' legato a una issue: i rami di flow si chiamano <numero>-<titolo>",
            "prendi il lavoro con: flow implement prendi <owner/nome>#<N>, e lancia il gate dal suo worktree",
            PRECONDIZIONE,
        )
    return radice, origine.group(1), ramo, int(numero.group(1))


def lancia(notion, github, cartella: str | None, ramo_base: str, autori: str, riprendi: bool = False, gate=_no_mistakes, cartella_tmp: str | None = None):
    radice, repo, ramo, numero = contesto(cartella)
    issue = gh.issue_di_flow(github, repo, numero, autori)
    lavoro = _esiste(notion, issue["legame"][0])
    if not wt.pulito(radice):
        raise ErroreFlow("ci sono modifiche non registrate: il gate guarda solo i commit", "registra il lavoro con un commit, poi rilancia", PRECONDIZIONE)

    if riprendi:
        codice = gate(["axi", "run"], radice)
    else:
        # L'intento e' il testo della issue, senza la riga nascosta. Sta in un file privato
        # per il solo tempo della chiamata: si cancella anche se il gate fallisce o si interrompe.
        intento = gh._MARCA.sub("", issue["corpo"]).strip() + "\n"
        descrittore, percorso = tempfile.mkstemp(prefix="flow-intento-", suffix=".md", dir=cartella_tmp)
        try:
            with os.fdopen(descrittore, "w", encoding="utf-8") as f:
                f.write(intento)
            codice = gate(["axi", "run", "--intent-file", percorso, "--base-branch", ramo_base], radice)
        finally:
            Path(percorso).unlink(missing_ok=True)

    if lavoro.fase in ("vibe", "aim", "implement", ""):
        notion.aggiorna(lavoro.pagina, {"Fase": "no-mistake", "Cambiato": oggi()})
    return codice


def stato(cartella: str | None, gate=_no_mistakes) -> int:
    radice, _, _, _ = contesto(cartella)
    return gate(["axi", "status"], radice)
