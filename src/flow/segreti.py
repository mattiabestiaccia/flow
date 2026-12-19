"""Individua e decifra la voce del token di Notion in un file sops.

La ricerca della voce resta separata dalla decifratura, così la configurazione
può indicare la fonte senza accedere al token. Vedi docs/notion-token.md.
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
    """Il file indicato da notion.token_sops: solo un percorso assoluto o che comincia con «~/».

    Le altre forme (relativo, «~utente/...») danno None: la stessa funzione serve a chi controlla
    la presenza della voce e a chi decifra, cosi' i due guardano sempre lo stesso file.
    """
    v = valore.strip()
    if v.startswith("~/") and ambiente.get("HOME", "").startswith("/"):
        return Path(ambiente["HOME"]) / v[2:].lstrip("/")
    if v.startswith("/"):
        return Path(v)
    return None


def nomina_la_voce(file: Path) -> bool:
    """I nomi delle voci restano in chiaro e si possono cercare senza decifrare il file."""
    try:
        with open(file, encoding="utf-8", errors="replace") as f:
            return any(riga.startswith(VOCE + ":") for riga in f)
    except (OSError, ValueError):
        return False


def leggi_token(file: Path, ambiente: dict | None = None, esegui=subprocess.run) -> str:
    """Decifra la sola voce del token. Gli errori non riportano mai l'uscita di sops."""
    ambiente = os.environ if ambiente is None else ambiente
    env = {k: ambiente[k] for k in AMBIENTE_PASSATO if ambiente.get(k)}
    try:
        r = esegui(["sops", "decrypt", "--extract", f'["{VOCE}"]', str(file)], capture_output=True, env=env, timeout=ATTESA)
    except FileNotFoundError:
        raise ErroreFlow("sops non e' installato: non posso leggere il token dal file dei segreti", RIMEDIO, PRECONDIZIONE) from None
    except subprocess.TimeoutExpired:
        raise ErroreFlow(f"sops non risponde dopo {ATTESA} secondi", RIMEDIO, PRECONDIZIONE) from None
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        raise ErroreFlow(f"sops non parte ({type(e).__name__})", RIMEDIO, PRECONDIZIONE) from None
    if r.returncode != 0:
        raise ErroreFlow(f"sops non decifra la voce {VOCE} di {file} (uscita {r.returncode})", f"sops riceve solo {', '.join(AMBIENTE_PASSATO)}: {RIMEDIO}", PRECONDIZIONE)
    try:
        uscita = r.stdout if isinstance(r.stdout, str) else (r.stdout or b"").decode("utf-8")
    except UnicodeDecodeError:
        raise ErroreFlow(f"la voce {VOCE} di {file} non e' testo", RIMEDIO, PRECONDIZIONE) from None
    token = uscita.strip()
    if len(token.splitlines()) != 1:
        raise ErroreFlow(f"la voce {VOCE} di {file} e' vuota o non e' una riga sola", RIMEDIO, PRECONDIZIONE)
    return token
