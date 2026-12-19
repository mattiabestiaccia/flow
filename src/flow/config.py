"""Configurazione di flow.

Un file TOML con soli dati non segreti, piu' variabili d'ambiente FLOW_*
che prevalgono sul file. Il token di Notion si legge solo dall'ambiente e non
compare mai in un valore restituito da questo modulo: solo «presente» o «assente».
"""
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from flow.errori import PRECONDIZIONE, ErroreFlow

VARIABILE_TOKEN = "FLOW_NOTION_TOKEN"
VARIABILE_FILE = "FLOW_CONFIG"
GESTORI = ("treehouse", "git")

# chiave -> (sezione, nome nel file, variabile d'ambiente, valore predefinito)
CHIAVI = {
    "notion.pagina_madre": ("notion", "pagina_madre", "FLOW_NOTION_PAGINA_MADRE", ""),
    "notion.tabella": ("notion", "tabella", "FLOW_NOTION_TABELLA", ""),
    "github.owner": ("github", "owner", "FLOW_GITHUB_OWNER", "mattiabestiaccia"),
    "github.ramo_base": ("github", "ramo_base", "FLOW_RAMO_BASE", "develop"),
    "worktree.gestore": ("worktree", "gestore", "FLOW_WORKTREE_GESTORE", "treehouse"),
}


@dataclass(frozen=True)
class Valore:
    valore: str
    fonte: str  # "ambiente", "file", "predefinito"


@dataclass(frozen=True)
class Configurazione:
    file: Path
    file_presente: bool
    valori: dict
    token_notion_presente: bool

    def __getitem__(self, chiave: str) -> str:
        return self.valori[chiave].valore

    def come_dati(self) -> dict:
        return {
            "file": str(self.file),
            "file_presente": self.file_presente,
            "token_notion": "presente" if self.token_notion_presente else "assente",
            "valori": {k: {"valore": v.valore, "fonte": v.fonte} for k, v in self.valori.items()},
        }


def percorso_file(ambiente: dict) -> Path:
    if ambiente.get(VARIABILE_FILE):
        return Path(ambiente[VARIABILE_FILE]).expanduser()
    base = ambiente.get("XDG_CONFIG_HOME") or str(Path(ambiente.get("HOME", "~")).expanduser() / ".config")
    return Path(base) / "flow" / "config.toml"


def carica(ambiente: dict | None = None) -> Configurazione:
    ambiente = dict(os.environ) if ambiente is None else ambiente
    file = percorso_file(ambiente)
    dal_file: dict = {}
    presente = True
    try:
        dal_file = tomllib.loads(file.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError):
        presente = False
    except OSError as e:
        raise ErroreFlow(
            f"il file di configurazione {file} non si legge: {e.strerror or e}",
            "rendi leggibili il file e la sua cartella, oppure sposta il file e rilancia: flow config mostra",
            PRECONDIZIONE,
        ) from e
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise ErroreFlow(
            f"il file di configurazione {file} non si legge come TOML: {e}",
            "correggi il file, oppure spostalo e rilancia: flow config mostra",
            PRECONDIZIONE,
        ) from e
    valori = _valori(ambiente, file, dal_file)
    gestore = valori["worktree.gestore"].valore
    if gestore not in GESTORI:
        raise ErroreFlow(
            f"gestore dei worktree sconosciuto: «{gestore}» (fonte: {valori['worktree.gestore'].fonte})",
            f"valori validi: {', '.join(GESTORI)}",
            PRECONDIZIONE,
        )
    return Configurazione(file, presente, valori, _token_presente(ambiente))


def senza_file(ambiente: dict | None = None) -> Configurazione:
    """Ambiente e valori predefiniti, senza il file ne' la verifica del gestore: serve a doctor quando la configurazione e' rotta."""
    ambiente = dict(os.environ) if ambiente is None else ambiente
    file = percorso_file(ambiente)
    return Configurazione(file, False, _valori(ambiente, file, {}), _token_presente(ambiente))


def _valori(ambiente: dict, file: Path, dal_file: dict) -> dict:
    valori = {}
    for chiave, (sezione, nome, variabile, predefinito) in CHIAVI.items():
        nel_file = dal_file.get(sezione, {}) if isinstance(dal_file.get(sezione, {}), dict) else {}
        if ambiente.get(variabile):
            valori[chiave] = Valore(ambiente[variabile], "ambiente")
        elif nome in nel_file:
            grezzo = nel_file[nome]
            if not isinstance(grezzo, str):
                raise ErroreFlow(
                    f"nel file {file} la chiave {chiave} deve essere un testo fra virgolette",
                    f'scrivi {nome} = "..." nella sezione [{sezione}]',
                    PRECONDIZIONE,
                )
            valori[chiave] = Valore(grezzo, "file")
        else:
            valori[chiave] = Valore(predefinito, "predefinito")
    return valori


def _token_presente(ambiente: dict) -> bool:
    return bool(ambiente.get(VARIABILE_TOKEN, "").strip())
