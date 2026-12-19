"""Il token di Notion preso da un file cifrato con sops, quando non e' nell'ambiente.

flow chiede a `sops` la sola voce FLOW_NOTION_TOKEN del file indicato da
notion.token_sops. Il valore resta in memoria: non viene stampato, non va in un
file, non passa dagli argomenti di un comando. Senza notion.token_sops questo
modulo non fa nulla e il token si legge solo dall'ambiente.
"""
import os
import subprocess
from pathlib import Path

from flow.errori import PRECONDIZIONE, ErroreFlow

VOCE = "FLOW_NOTION_TOKEN"
ATTESA = 15  # secondi
# Solo cio' che serve a sops per trovare se stesso e la chiave: nient'altro dell'ambiente di chi chiama.
AMBIENTE_PASSATO = ("HOME", "PATH", "XDG_CONFIG_HOME", "SOPS_AGE_KEY_FILE", "SOPS_AGE_KEY_CMD")
RIMEDIO = "docs/notion-token.md, sezione «Dal file dei segreti»; oppure metti il token in FLOW_NOTION_TOKEN"


def percorso(valore: str, ambiente: dict) -> Path | None:
    if not valore.strip():
        return None
    p = Path(valore.strip())
    if valore.strip().startswith("~"):
        p = Path(ambiente.get("HOME", "~")).expanduser() / valore.strip()[1:].lstrip("/")
    return p


def nomina_la_voce(file: Path) -> bool:
    """Vero se il file ha la voce del token. In un file sops i nomi restano in chiaro: nessun valore viene letto."""
    try:
        with open(file, encoding="utf-8", errors="replace") as f:
            return any(riga.startswith(VOCE + ":") for riga in f)
    except OSError:
        return False


def leggi_token(file: Path, ambiente: dict | None = None, esegui=subprocess.run) -> str:
    """Decifra la sola voce del token. Gli errori non riportano mai l'uscita di sops."""
    ambiente = os.environ if ambiente is None else ambiente
    env = {k: ambiente[k] for k in AMBIENTE_PASSATO if ambiente.get(k)}
    try:
        r = esegui(["sops", "decrypt", "--extract", f'["{VOCE}"]', str(file)], capture_output=True, text=True, env=env, timeout=ATTESA)
    except FileNotFoundError:
        raise ErroreFlow("sops non e' installato: non posso leggere il token dal file dei segreti", RIMEDIO, PRECONDIZIONE) from None
    except subprocess.TimeoutExpired:
        raise ErroreFlow(f"sops non risponde dopo {ATTESA} secondi", RIMEDIO, PRECONDIZIONE) from None
    except OSError as e:
        raise ErroreFlow(f"sops non parte ({type(e).__name__})", RIMEDIO, PRECONDIZIONE) from None
    if r.returncode != 0:
        raise ErroreFlow(f"sops non decifra la voce {VOCE} di {file} (uscita {r.returncode})", f"sops riceve solo {', '.join(AMBIENTE_PASSATO)}: {RIMEDIO}", PRECONDIZIONE)
    token = (r.stdout or "").strip()
    if not token or "\n" in token:
        raise ErroreFlow(f"la voce {VOCE} di {file} e' vuota o non e' una riga sola", RIMEDIO, PRECONDIZIONE)
    return token
