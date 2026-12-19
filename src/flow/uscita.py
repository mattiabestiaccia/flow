"""Uscita di flow: testo breve di default, JSON con --json.

Con --json anche gli errori vanno su stdout, strutturati; in testo vanno su stderr.
"""
import json
import sys

from flow.errori import ErroreFlow


def stampa(dati: dict, testo: str, come_json: bool, flusso=None) -> None:
    flusso = flusso or sys.stdout
    if come_json:
        json.dump(dati, flusso, ensure_ascii=False, indent=2)
        flusso.write("\n")
    else:
        flusso.write(testo.rstrip("\n") + "\n")


def stampa_errore(errore: ErroreFlow, come_json: bool, out=None, err=None) -> None:
    if come_json:
        stampa(errore.come_dati(), "", True, out or sys.stdout)
    else:
        (err or sys.stderr).write(f"errore: {errore.causa}\nrimedio: {errore.rimedio}\n")
