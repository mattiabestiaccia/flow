"""Worktree: li crea solo treehouse, nel suo luogo centralizzato.

Decisione di Mattia del 19 dicembre 2026: treehouse e' lo standard per ogni agente,
e ogni worktree nasce nel pool centrale. Questo modulo e' il confine: il resto del
codice chiede `prendi`, `apri` e `rilascia` e non sa come sono fatti.
"""
import shutil
import subprocess
from pathlib import Path

from flow.errori import PRECONDIZIONE, SERVIZIO, ErroreFlow


def git(cartella, *argomenti, controlla: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(cartella), *argomenti], capture_output=True, text=True, check=False)
    if controlla and r.returncode != 0:
        ultima = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["nessun messaggio"]
        raise ErroreFlow(f"git {' '.join(argomenti[:2])} e' fallito in {cartella}: {ultima[0]}", "guarda lo stato con: git status; poi rilancia lo stesso comando", SERVIZIO)
    return r


def elenco(cartella) -> list[dict]:
    """I worktree del repository: percorso, ramo (vuoto se staccato), principale."""
    voci, corrente = [], {}
    for riga in git(cartella, "worktree", "list", "--porcelain").stdout.splitlines() + [""]:
        if not riga:
            if corrente:
                voci.append(corrente)
            corrente = {}
        elif riga.startswith("worktree "):
            corrente = {"percorso": riga[9:], "ramo": "", "principale": not voci, "potabile": False}
        elif riga.startswith("branch refs/heads/"):
            corrente["ramo"] = riga[18:]
        elif riga.startswith("prunable"):
            corrente["potabile"] = True
    return voci


def del_ramo(cartella, ramo: str) -> dict | None:
    return next((w for w in elenco(cartella) if w["ramo"] == ramo), None)


def pulito(percorso) -> bool:
    return not git(percorso, "status", "--porcelain").stdout.strip()


class GestoreTreehouse:
    nome = "treehouse"

    def __init__(self, radice: str = ""):
        self._radice = ["--root", radice] if radice else []

    def integro(self) -> tuple[bool, str]:
        return (True, "treehouse") if shutil.which("treehouse") else (False, "treehouse non e' nel PATH")

    def _th(self, cartella, *argomenti) -> str:
        try:
            r = subprocess.run(["treehouse", *self._radice, *argomenti], cwd=str(cartella), capture_output=True, text=True, timeout=300, check=False)
        except FileNotFoundError as e:
            raise ErroreFlow("treehouse non e' nel PATH", "flow doctor", PRECONDIZIONE) from e
        except subprocess.TimeoutExpired as e:
            raise ErroreFlow(f"treehouse {argomenti[0]} non ha finito in cinque minuti", "guarda il pool con: treehouse status; poi rilancia lo stesso comando", SERVIZIO) from e
        if r.returncode != 0:
            ultima = r.stderr.strip().splitlines()[-1:] or ["nessun messaggio"]
            raise ErroreFlow(f"treehouse {argomenti[0]} e' fallito: {ultima[0]}", "guarda il pool con: treehouse status; poi rilancia lo stesso comando", SERVIZIO)
        return r.stdout.strip()

    def _get(self, cartella, base: str, chi: str, *altro: str) -> Path:
        # treehouse vuole il nome di un ramo, non origin/<ramo>: il fetch lo fa lui.
        base = base.removeprefix("origin/")
        chi_tiene = ["--lease-holder", chi] if chi else []
        righe = self._th(cartella, "get", "--lease", "--base", base, *altro, *chi_tiene).splitlines()
        if not righe or not Path(righe[-1]).is_dir():
            raise ErroreFlow("treehouse non ha restituito la cartella del worktree", "guarda il pool con: treehouse status; poi rilancia lo stesso comando", SERVIZIO)
        return Path(righe[-1])

    def prendi(self, cartella, ramo: str, base: str, chi: str = "") -> Path:
        """Un worktree dal pool con un ramo nuovo `ramo`, staccato da `base`."""
        return self._get(cartella, base, chi, "-b", ramo)

    def apri(self, cartella, ramo: str, base: str, chi: str = "") -> Path:
        """Un worktree dal pool per un ramo locale che esiste gia'."""
        percorso = self._get(cartella, base, chi)
        r = git(percorso, "switch", ramo, controlla=False)
        if r.returncode != 0:
            self.rilascia(cartella, percorso)
            ultima = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["nessun messaggio"]
            raise ErroreFlow(f"il worktree del pool non passa al ramo {ramo}: {ultima[0]}", "guarda il ramo con: git branch -vv; poi rilancia lo stesso comando", SERVIZIO)
        return percorso

    def rilascia(self, cartella, percorso) -> None:
        self._th(cartella, "return", str(percorso))
