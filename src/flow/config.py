"""Configurazione di flow.

Un file TOML con soli dati non segreti, piu' variabili d'ambiente FLOW_*
che prevalgono sul file. Il token di Notion si legge dall'ambiente o, se
notion.token_sops lo indica, da un file cifrato con sops (modulo segreti); non
compare mai in un valore restituito da questo modulo: solo «presente» o «assente».
"""
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from flow import segreti
from flow.errori import PRECONDIZIONE, ErroreFlow

VARIABILE_TOKEN = "FLOW_NOTION_TOKEN"
VARIABILE_FILE = "FLOW_CONFIG"

# chiave -> (sezione, nome nel file, variabile d'ambiente, valore predefinito)
CHIAVI = {
    "notion.pagina_madre": ("notion", "pagina_madre", "FLOW_NOTION_PAGINA_MADRE", ""),
    "notion.tabella": ("notion", "tabella", "FLOW_NOTION_TABELLA", ""),
    # File cifrato con sops che ha la voce FLOW_NOTION_TOKEN; vuoto: il token si legge solo dall'ambiente.
    "notion.token_sops": ("notion", "token_sops", "FLOW_NOTION_TOKEN_SOPS", ""),
    "github.owner": ("github", "owner", "FLOW_GITHUB_OWNER", "mattiabestiaccia"),
    "github.ramo_base": ("github", "ramo_base", "FLOW_RAMO_BASE", "develop"),
    # Chi puo' aver aperto una issue-intento: il suo testo diventa istruzione per il gate.
    "github.autori": ("github", "autori", "FLOW_GITHUB_AUTORI", "mattiabestiaccia"),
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
    token_notion_fonte: str  # "ambiente", "segreti" oppure "" se manca

    @property
    def token_notion_presente(self) -> bool:
        return bool(self.token_notion_fonte)

    def __getitem__(self, chiave: str) -> str:
        return self.valori[chiave].valore

    def token_mancante(self) -> tuple[str, str]:
        """Causa e rimedio quando il token manca: con notion.token_sops nomina anche il file cercato."""
        file = self["notion.token_sops"].strip()
        if not file:
            return f"variabile {VARIABILE_TOKEN} assente", "lo crea Mattia: docs/notion-token.md"
        return f"variabile {VARIABILE_TOKEN} assente e il file sops {file} non c'e' o non ha la voce {VARIABILE_TOKEN}: a inizio riga (notion.token_sops vuole un percorso assoluto o che comincia con ~/)", segreti.RIMEDIO

    def come_dati(self) -> dict:
        return {
            "file": str(self.file),
            "file_presente": self.file_presente,
            "token_notion": "presente" if self.token_notion_presente else "assente",
            "token_notion_fonte": self.token_notion_fonte or None,
            "valori": {k: {"valore": v.valore, "fonte": v.fonte} for k, v in self.valori.items()},
        }


def percorso_file(ambiente: dict) -> Path:
    if ambiente.get(VARIABILE_FILE):
        return Path(ambiente[VARIABILE_FILE]).expanduser()
    base = ambiente.get("XDG_CONFIG_HOME") or str(Path(ambiente.get("HOME", "~")).expanduser() / ".config")
    return Path(base) / "flow" / "config.toml"


def carica(ambiente: dict | None = None) -> Configurazione:
    cfg, errore = risolvi(ambiente)
    if errore:
        raise errore
    return cfg


def risolvi(ambiente: dict | None = None) -> tuple[Configurazione, ErroreFlow | None]:
    """Configurazione risolta e primo errore trovato; le parti rotte valgono come predefinite. Serve a doctor."""
    ambiente = dict(os.environ) if ambiente is None else ambiente
    file = percorso_file(ambiente)
    errori: list[ErroreFlow] = []
    dal_file: dict = {}
    presente = True
    try:
        dal_file = tomllib.loads(file.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError):
        presente = False
    except OSError as e:
        errori.append(ErroreFlow(
            f"il file di configurazione {file} non si legge: {e.strerror or e}",
            "rendi leggibili il file e la sua cartella, oppure sposta il file e rilancia: flow config mostra",
            PRECONDIZIONE,
        ))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        errori.append(ErroreFlow(
            f"il file di configurazione {file} non si legge come TOML: {e}",
            "correggi il file, oppure spostalo e rilancia: flow config mostra",
            PRECONDIZIONE,
        ))
    for sezione in dict.fromkeys(sezione for sezione, _, _, _ in CHIAVI.values()):
        if not isinstance(dal_file.get(sezione, {}), dict):
            errori.append(ErroreFlow(
                f"nel file {file} la voce [{sezione}] deve essere una tabella",
                f"scrivi [{sezione}] su una riga e sotto le sue chiavi",
                PRECONDIZIONE,
            ))
    valori = {}
    for chiave, (sezione, nome, variabile, predefinito) in CHIAVI.items():
        nel_file = dal_file.get(sezione, {}) if isinstance(dal_file.get(sezione, {}), dict) else {}
        if ambiente.get(variabile):
            valori[chiave] = Valore(ambiente[variabile], "ambiente")
        elif isinstance(nel_file.get(nome), str):
            valori[chiave] = Valore(nel_file[nome], "file")
        else:
            if nome in nel_file:
                errori.append(ErroreFlow(
                    f"nel file {file} la chiave {chiave} deve essere un testo fra virgolette",
                    f'scrivi {nome} = "..." nella sezione [{sezione}]',
                    PRECONDIZIONE,
                ))
            valori[chiave] = Valore(predefinito, "predefinito")
    return Configurazione(file, presente, valori, _fonte_del_token(ambiente, valori)), (errori[0] if errori else None)


def _fonte_del_token(ambiente: dict, valori: dict) -> str:
    if ambiente.get(VARIABILE_TOKEN, "").strip():
        return "ambiente"
    file = segreti.percorso(valori["notion.token_sops"].valore, ambiente)
    if file and segreti.nomina_la_voce(file):
        return "segreti"
    return ""
