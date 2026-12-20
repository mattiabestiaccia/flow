"""flow: la CLI del metodo di lavoro vibe -> aim -> implement <-> no-mistake."""

__version__ = "0.5.0"
PYTHON_MINIMO = (3, 11)


def richiede_python() -> None:
    """Sui Python troppo vecchi esce 3 nella forma di flow, prima di importare cio' che non c'e'."""
    import sys

    if sys.version_info[:2] >= PYTHON_MINIMO:
        return
    from flow.errori import PRECONDIZIONE, ErroreFlow
    from flow.uscita import stampa_errore

    versione = ".".join(map(str, sys.version_info[:3]))
    stampa_errore(
        ErroreFlow(
            f"flow richiede Python 3.11 o piu' recente; questo e' {versione}",
            "lancia flow con Python 3.11 o piu' recente (l'installazione la decide Mattia)",
            PRECONDIZIONE,
        ),
        "--json" in sys.argv[1:],
    )
    sys.exit(PRECONDIZIONE)
