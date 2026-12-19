"""Riga di comando di flow.

Regole di forma (skill agents-tools del corredo): -h esce 0; un uso sbagliato
esce 2 con i valori validi; ogni errore dice causa e rimedio; nessuna
interazione; --json su ogni comando.
"""
import argparse
import sys

from flow import __version__, config, diagnostica
from flow.errori import DA_SISTEMARE, OK, PRECONDIZIONE, USO, ErroreFlow
from flow.uscita import stampa, stampa_errore

REPOSITORY = "https://github.com/mattiabestiaccia/flow"

DESCRIZIONE = """\
flow: il metodo di lavoro in quattro fasi, da un comando solo.

  vibe        brainstorming con Mattia; lascia vibe.md e reference.md in Notion
  aim         struttura il lavoro; lascia aim.md in Notion e apre la issue-intento
  implement   presa in carico di una issue: ramo da develop, worktree, pulizia
  no-mistake  revisione con il gate, fino alla richiesta di unione

Un lavoro e' una riga della tabella «Lavori» di Notion. Dentro un repository
lo stato sta in GitHub: issue, rami, richieste di unione, commenti.
Ogni passaggio di fase e' un comando solo, che si puo' rilanciare.
"""

ESEMPI = """\
esempi:
  flow doctor                 che cosa manca nell'ambiente
  flow doctor --breve --json  una riga, oppure dati per un aggancio
  flow config mostra          configurazione risolta e fonte di ogni valore

codici di uscita:
  0 fatto, o gia' fatto   1 doctor ha trovato qualcosa   2 uso sbagliato
  3 manca una precondizione   4 conflitto   5 errore di un servizio esterno

Il token di Notion si legge solo dalla variabile FLOW_NOTION_TOKEN.
Disegno: docs/disegno.md
"""

# fase -> (onda, issue, riga «Tocca», gesti previsti)
FASI = {
    "vibe": (2, 2, "Notion", ["apri <id> --titolo T", "registra <id> --vibe F --reference F", "leggi <id>"]),
    "aim": (2, 2, "Notion, GitHub", ["registra <id> --aim F", "issue <id> --repo O/N --onda N --titolo T --intento F"]),
    "stato": (2, 2, "nulla (sola lettura)", ["[<id>]"]),
    "notion": (2, 2, "Notion", ["prepara"]),
    "implement": (3, 3, "GitHub, Notion, disco", ["prendi <owner/nome>#<N>", "chiudi <owner/nome>#<N>"]),
    "no-mistake": (4, 4, "GitHub, gate no-mistakes", ["lancia", "stato"]),
    "artefatto": (5, 5, "nulla (stampa HTML)", ["quadro", "lavoro <id>", "doctor"]),
}


class _Uso(Exception):
    def __init__(self, messaggio: str, comando: str):
        self.messaggio = messaggio
        self.comando = comando


class _Parser(argparse.ArgumentParser):
    """argparse che non esce da solo sugli errori: li porta a main, che li stampa nella forma di flow."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def parse_known_args(self, args=None, namespace=None):
        ns, resto = super().parse_known_args(args, namespace)
        if resto:
            opzioni = ", ".join(s for a in self._actions for s in a.option_strings)
            raise _Uso(f"argomenti non riconosciuti: {' '.join(resto)}; opzioni valide di {self.prog}: {opzioni}", self.prog)
        return ns, resto

    def error(self, message):
        raise _Uso(message, self.prog)


def _comune() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    # SUPPRESS: l'opzione vale prima o dopo il sottocomando, senza che una azzeri l'altra.
    p.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="uscita in JSON, errori compresi")
    return p


def costruisci() -> argparse.ArgumentParser:
    comune = _comune()
    forma = argparse.RawDescriptionHelpFormatter
    p = _Parser(prog="flow", description=DESCRIZIONE, epilog=ESEMPI, formatter_class=forma, parents=[comune])
    p.add_argument("--version", action="version", version=f"flow {__version__}")
    sub = p.add_subparsers(dest="comando", metavar="<comando>", parser_class=_Parser)

    d = sub.add_parser(
        "doctor",
        parents=[comune],
        formatter_class=forma,
        help="diagnostica: ambiente e cose rimaste a meta'",
        description="Diagnostica in sola lettura. Esce 1 se manca qualcosa che blocca una fase.\nTocca: nulla.",
        epilog="esempi:\n  flow doctor\n  flow doctor --breve\n  flow doctor --json",
    )
    d.add_argument("--breve", action="store_true", help="una riga se tutto e' a posto, altrimenti solo cio' che non va")

    c = sub.add_parser(
        "config",
        parents=[comune],
        formatter_class=forma,
        help="configurazione risolta",
        description="Mostra la configurazione e da dove viene ogni valore. Il token non viene mai stampato.\nTocca: nulla.",
        epilog="esempi:\n  flow config mostra\n  flow config mostra --json",
    )
    csub = c.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    csub.add_parser("mostra", parents=[comune], help="valori, fonte di ogni valore, percorso del file")

    for nome, (onda, issue, tocca, gesti) in FASI.items():
        f = sub.add_parser(
            nome,
            parents=[comune],
            formatter_class=forma,
            help=f"(onda {onda}, non ancora costruito)",
            description=f"Non ancora costruito: arriva con l'onda {onda} ({REPOSITORY}/issues/{issue}).\nTocca: {tocca}.",
            epilog="gesti previsti:\n" + "\n".join(f"  flow {nome} {g}" for g in gesti),
        )
        f.add_argument("resto", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return p


def _doctor(args, come_json: bool) -> int:
    try:
        cfg, errore = config.carica(), None
    except ErroreFlow as e:
        cfg, errore = config.predefinita(), e
    dati = diagnostica.riepilogo(diagnostica.controlli_ambiente(cfg, errore_config=errore))
    stampa(dati, diagnostica.come_testo(dati, breve=args.breve), come_json)
    return OK if dati["a_posto"] else DA_SISTEMARE


def _config(args, come_json: bool) -> int:
    if args.gesto != "mostra":
        raise _Uso("manca il gesto; valori validi: mostra", "flow config")
    cfg = config.carica()
    dati = cfg.come_dati()
    righe = [
        f"file: {dati['file']} ({'presente' if dati['file_presente'] else 'assente'})",
        f"token di Notion: {dati['token_notion']} (variabile {config.VARIABILE_TOKEN})",
    ]
    for chiave, v in dati["valori"].items():
        righe.append(f"{chiave} = {v['valore'] or '(vuoto)'}  [{v['fonte']}]")
    stampa(dati, "\n".join(righe), come_json)
    return OK


def _fase(args, come_json: bool) -> int:
    onda, issue, _, _ = FASI[args.comando]
    raise ErroreFlow(
        f"il comando «{args.comando}» non e' ancora costruito: arriva con l'onda {onda}",
        f"segui {REPOSITORY}/issues/{issue}; i gesti previsti: flow {args.comando} -h",
        PRECONDIZIONE,
    )


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # Serve prima dell'analisi: anche un errore d'uso va stampato nella forma chiesta.
    come_json = "--json" in argv
    parser = costruisci()
    try:
        args = parser.parse_args(argv)
        if args.comando is None:
            parser.print_help()
            return OK
        if args.comando == "doctor":
            return _doctor(args, come_json)
        if args.comando == "config":
            return _config(args, come_json)
        return _fase(args, come_json)
    except _Uso as e:
        stampa_errore(ErroreFlow(e.messaggio, f"{e.comando} -h", USO), come_json)
        return USO
    except ErroreFlow as e:
        stampa_errore(e, come_json)
        return e.codice
