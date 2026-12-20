"""Riga di comando di flow.

Regole di forma (skill agents-tools del corredo): -h esce 0; un uso sbagliato
esce 2 con i valori validi; ogni errore dice causa e rimedio; nessuna
interazione; --json su ogni comando.
"""
import argparse
import os
import sys

from flow import __version__, config, diagnostica, fasi, gate, implement, segreti, worktree
from flow.errori import DA_SISTEMARE, OK, PRECONDIZIONE, USO, ErroreFlow
from flow.github import GitHub
from flow.notion import AGENTI, FASI as FASI_DEL_LAVORO, Notion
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
  flow doctor                                   che cosa manca nell'ambiente
  flow stato                                    i lavori, per fase
  flow vibe apri pannello-pr --titolo "Pannello delle PR"
  flow vibe registra pannello-pr --vibe vibe.md --reference reference.md
  flow aim registra pannello-pr --aim aim.md
  flow aim issue pannello-pr --repo mattiabestiaccia/brudr --onda 1 --titolo "Onda 1" --intento intento.md
  flow implement prendi mattiabestiaccia/brudr#12 --sessione M244
  flow no-mistake lancia                        dal worktree: intento dalla issue, poi il gate
  flow implement chiudi mattiabestiaccia/brudr#12
  flow doctor --repo mattiabestiaccia/brudr     anche i rami e le issue rimasti a meta'

Ogni comando che scrive accetta --a-vuoto: dice i passi e non scrive nulla.

codici di uscita:
  0 fatto, o gia' fatto   1 doctor ha trovato qualcosa   2 uso sbagliato
  3 manca una precondizione   4 conflitto   5 errore di un servizio esterno

Il token di Notion si legge dalla variabile FLOW_NOTION_TOKEN o, con notion.token_sops, da un file sops.
Disegno: docs/disegno.md
"""

# fase -> (onda, issue, riga «Tocca», gesti previsti)
FASI = {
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
        description="Diagnostica in sola lettura: l'ambiente, poi cio' che e' rimasto a meta' (in Notion se c'e' il token,\nin un repository con --repo). Esce 1 se manca qualcosa o se qualcosa e' rimasto a meta'.\nNon ripara: dice il comando che ripara.\nTocca: nulla.",
        epilog="esempi:\n  flow doctor\n  flow doctor --breve\n  flow doctor --repo mattiabestiaccia/flow --json",
    )
    d.add_argument("--breve", action="store_true", help="una riga se tutto e' a posto, altrimenti solo cio' che non va")
    d.add_argument("--repo", metavar="OWNER/NOME", help="controlla anche rami, worktree e issue rimasti a meta' in questo repository")
    d.add_argument("--cartella", metavar="DIR", help="clone locale del repository (predefinito: cartella corrente, poi ~/Projects/<nome>)")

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

    _fasi_notion(sub, comune, forma)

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


def _fasi_notion(sub, comune, forma) -> None:
    scrive = argparse.ArgumentParser(add_help=False)
    scrive.add_argument("--a-vuoto", action="store_true", help="dice i passi e non scrive nulla")
    chi = argparse.ArgumentParser(add_help=False)
    chi.add_argument("--agente", choices=AGENTI, help="famiglia di chi chiama (predefinito: FLOW_AGENTE)")
    chi.add_argument("--sessione", help="sigla della sessione, per esempio M244 (predefinito: FLOW_SESSIONE)")

    v = sub.add_parser(
        "vibe",
        parents=[comune],
        formatter_class=forma,
        help="brainstorming: riga del lavoro, vibe.md e reference.md",
        description="Fase vibe. Il lavoro nasce come riga della tabella «Lavori»; vibe.md (il distillato) e\nreference.md (la versione estesa) sono pagine figlie della riga.\nTocca: Notion.",
        epilog='esempi:\n  flow vibe apri pannello-pr --titolo "Pannello delle PR"\n  flow vibe registra pannello-pr --vibe vibe.md --reference reference.md\n  flow vibe leggi pannello-pr --documento reference',
    )
    vs = v.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    g = vs.add_parser("apri", parents=[comune, scrive, chi], help="crea la riga del lavoro in fase vibe")
    g.add_argument("id_lavoro", metavar="<id>", help="id corto: minuscole, cifre, trattini")
    g.add_argument("--titolo", required=True, help="titolo leggibile del lavoro")
    g = vs.add_parser("registra", parents=[comune, scrive], help="carica o sostituisce vibe.md e reference.md")
    g.add_argument("id_lavoro", metavar="<id>")
    g.add_argument("--vibe", metavar="FILE", help="file Markdown del distillato")
    g.add_argument("--reference", metavar="FILE", help="file Markdown della versione estesa")
    g = vs.add_parser("leggi", parents=[comune], help="stampa un documento in Markdown")
    g.add_argument("id_lavoro", metavar="<id>")
    g.add_argument("--documento", choices=("vibe", "reference"), default="vibe", help="quale documento (predefinito: vibe)")

    a = sub.add_parser(
        "aim",
        parents=[comune],
        formatter_class=forma,
        help="struttura del lavoro: aim.md e issue-intento",
        description="Fase aim. aim.md e' una pagina figlia della riga del lavoro. Ogni onda che tocca un\nrepository GitHub diventa una issue: il testo della issue e' l'intento per il gate.\nTocca: Notion, GitHub.",
        epilog='esempi:\n  flow aim registra pannello-pr --aim aim.md\n  flow aim issue pannello-pr --repo mattiabestiaccia/brudr --onda 1 --titolo "Onda 1: ossatura" --intento intento.md\n  flow aim leggi pannello-pr',
    )
    as_ = a.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    g = as_.add_parser("registra", parents=[comune, scrive, chi], help="carica aim.md e porta il lavoro in fase aim")
    g.add_argument("id_lavoro", metavar="<id>")
    g.add_argument("--aim", required=True, metavar="FILE", help="file Markdown di aim")
    g.add_argument("--titolo", help="solo se il lavoro comincia da aim, senza vibe")
    g = as_.add_parser("issue", parents=[comune, scrive], help="apre la issue-intento di un'onda e la lega al lavoro")
    g.add_argument("id_lavoro", metavar="<id>")
    g.add_argument("--repo", required=True, metavar="OWNER/NOME")
    g.add_argument("--onda", required=True, type=int, metavar="N")
    g.add_argument("--titolo", required=True, help="titolo della issue")
    g.add_argument("--intento", required=True, metavar="FILE", help="testo dell'intento: Richiesta, Scelte di disegno, Perimetro, Prova")
    g = as_.add_parser("leggi", parents=[comune], help="stampa aim.md")
    g.add_argument("id_lavoro", metavar="<id>")

    im = sub.add_parser(
        "implement",
        parents=[comune],
        formatter_class=forma,
        help="presa in carico di una issue, pulizia dopo l'unione",
        description="Fase implement. La presa crea il ramo <N>-<titolo> da origin/develop e un worktree dal gestore\ncentrale, e lo scrive sulla issue e in Notion. Dopo l'unione, chiudi pulisce tutto.\nTocca: GitHub (commenti, issue, ramo remoto), Notion, disco (rami e worktree).\nchiudi cancella rami: lo fa solo con la prova d'unione.",
        epilog="esempi:\n  flow implement prendi mattiabestiaccia/brudr#12 --sessione M244\n  flow implement chiudi mattiabestiaccia/brudr#12 --a-vuoto\n  flow implement lascia mattiabestiaccia/brudr#12 --sessione M244",
    )
    ims = im.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    for nome, aiuto, genitori in (
        ("prendi", "ramo da develop, worktree, commento sulla issue, fase implement", [comune, scrive, chi]),
        ("chiudi", "dopo l'unione: chiude la issue, cancella ramo e worktree", [comune, scrive]),
        ("lascia", "restituisce una presa su cui non c'e' lavoro", [comune, scrive, chi]),
    ):
        g = ims.add_parser(nome, parents=genitori, help=aiuto)
        g.add_argument("riferimento", metavar="<owner/nome>#<N>", help="la issue-intento")
        g.add_argument("--cartella", metavar="DIR", help="clone locale (predefinito: cartella corrente, poi ~/Projects/<nome>)")

    nm = sub.add_parser(
        "no-mistake",
        parents=[comune],
        formatter_class=forma,
        help="revisione con il gate no-mistakes",
        description="Fase no-mistake: involucro minimo del gate no-mistakes installato. Dal worktree del lavoro\nscarica l'intento dalla issue del ramo, lo passa al gate e cancella la copia.\nL'uscita e il codice di uscita sono quelli di no-mistakes, tali e quali.\nNon passa mai --yes: le domande del revisore restano a Mattia.\nTocca: GitHub (il gate invia il ramo e apre la richiesta di unione), Notion (fase).",
        epilog="esempi:\n  flow no-mistake lancia\n  flow no-mistake stato --cartella ~/Projects/brudr-worktrees/12-pannello",
    )
    nms = nm.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    g = nms.add_parser("lancia", parents=[comune], help="intento dalla issue, corsa del gate, copia cancellata")
    g.add_argument("--cartella", metavar="DIR", help="worktree del lavoro (predefinito: cartella corrente)")
    g = nms.add_parser("stato", parents=[comune], help="stato della corsa del ramo")
    g.add_argument("--cartella", metavar="DIR", help="worktree del lavoro (predefinito: cartella corrente)")

    st = sub.add_parser(
        "stato",
        parents=[comune],
        formatter_class=forma,
        help="i lavori per fase, oppure un lavoro con documenti e issue",
        description="Senza argomenti elenca i lavori (20 al piu', «N di M»). Con un id mostra un lavoro.\nTocca: nulla (sola lettura di Notion e GitHub).",
        epilog="esempi:\n  flow stato\n  flow stato --fase implement --full\n  flow stato pannello-pr --json",
    )
    st.add_argument("id_lavoro", nargs="?", metavar="<id>")
    st.add_argument("--fase", choices=FASI_DEL_LAVORO, help="solo i lavori in questa fase")
    st.add_argument("--limit", type=int, default=fasi.LIMITE_ELENCO, metavar="N", help=f"quanti mostrarne (predefinito {fasi.LIMITE_ELENCO})")
    st.add_argument("--full", action="store_true", help="tutti")

    n = sub.add_parser(
        "notion",
        parents=[comune],
        formatter_class=forma,
        help="prepara la tabella «Lavori»",
        description="Crea la tabella «Lavori» sotto la pagina madre, se manca. Si lancia una volta.\nTocca: Notion.",
        epilog="esempi:\n  flow notion prepara --a-vuoto\n  flow notion prepara",
    )
    ns = n.add_subparsers(dest="gesto", metavar="<gesto>", parser_class=_Parser)
    ns.add_parser("prepara", parents=[comune, scrive], help="crea la tabella se manca")


def _chi(args, ambiente) -> dict:
    agente = getattr(args, "agente", None) or ambiente.get("FLOW_AGENTE", "")
    if agente and agente not in AGENTI:
        raise ErroreFlow(f"FLOW_AGENTE non valido: «{agente}»", f"valori validi: {', '.join(AGENTI)}", USO)
    return {"agente": agente, "sessione": getattr(args, "sessione", None) or ambiente.get("FLOW_SESSIONE", "")}


def _notion(servizi: dict) -> Notion:
    if "notion" in servizi:
        return servizi["notion"]
    cfg = config.carica()
    token = os.environ.get(config.VARIABILE_TOKEN, "").strip()
    if not token and cfg.token_notion_fonte == "segreti":
        token = segreti.leggi_token(segreti.percorso(cfg["notion.token_sops"], os.environ))
    if not token:
        causa, rimedio = cfg.token_mancante()
        raise ErroreFlow(f"manca il token di Notion: {causa}", rimedio, PRECONDIZIONE)
    if not cfg["notion.pagina_madre"]:
        raise ErroreFlow("notion.pagina_madre e' vuota", "scrivi l'id della pagina «Lavori» in config.toml: docs/notion-token.md", PRECONDIZIONE)
    return Notion(token, cfg["notion.pagina_madre"], cfg["notion.tabella"])


def _gesto(args, validi: tuple) -> str:
    if getattr(args, "gesto", None) not in validi:
        raise _Uso(f"manca il gesto; valori validi: {', '.join(validi)}", f"flow {args.comando}")
    return args.gesto


def _notion_e_github(args, come_json: bool, servizi: dict) -> int:
    a_vuoto = getattr(args, "a_vuoto", False)
    github = servizi.get("github") or GitHub()
    if args.comando == "vibe":
        gesto = _gesto(args, ("apri", "registra", "leggi"))
        if gesto == "apri":
            dati, testo = fasi.vibe_apri(_notion(servizi), args.id_lavoro, args.titolo, _chi(args, os.environ), a_vuoto)
        elif gesto == "registra":
            dati, testo = fasi.vibe_registra(_notion(servizi), args.id_lavoro, args.vibe, args.reference, a_vuoto)
        else:
            dati, testo = fasi.leggi(_notion(servizi), args.id_lavoro, f"{args.documento}.md")
    elif args.comando == "aim":
        gesto = _gesto(args, ("registra", "issue", "leggi"))
        if gesto == "registra":
            dati, testo = fasi.aim_registra(_notion(servizi), args.id_lavoro, args.aim, args.titolo, _chi(args, os.environ), a_vuoto)
        elif gesto == "issue":
            dati, testo = fasi.aim_issue(_notion(servizi), github, args.id_lavoro, args.repo, args.onda, args.titolo, args.intento, a_vuoto)
        else:
            dati, testo = fasi.leggi(_notion(servizi), args.id_lavoro, "aim.md")
    elif args.comando == "stato":
        if args.id_lavoro:
            dati, testo = fasi.stato_lavoro(_notion(servizi), github, args.id_lavoro)
        else:
            if args.limit < 1:
                raise _Uso("--limit vuole un numero da 1 in su", "flow stato")
            dati, testo = fasi.stato_elenco(_notion(servizi), args.fase or "", None if args.full else args.limit)
    else:
        _gesto(args, ("prepara",))
        dati, testo = fasi.notion_prepara(_notion(servizi), a_vuoto)
    stampa(dati, testo, come_json)
    return OK


def _implement(args, come_json: bool, servizi: dict) -> int:
    gesto = _gesto(args, ("prendi", "chiudi", "lascia"))
    implement.analizza(args.riferimento)  # un riferimento sbagliato esce 2 prima di ogni altra cosa
    cfg = config.carica()
    github = servizi.get("github") or GitHub()
    gestore = servizi.get("gestore") or worktree.GestoreTreehouse()
    comuni = dict(ramo_base=cfg["github.ramo_base"], autori=cfg["github.autori"], cartella=args.cartella, a_vuoto=args.a_vuoto)
    if gesto == "prendi":
        dati, testo = implement.prendi(_notion(servizi), github, gestore, args.riferimento, _chi(args, os.environ), **comuni)
    elif gesto == "chiudi":
        dati, testo = implement.chiudi(_notion(servizi), github, gestore, args.riferimento, **comuni)
    else:
        dati, testo = implement.lascia(_notion(servizi), github, gestore, args.riferimento, _chi(args, os.environ), **comuni)
    stampa(dati, testo, come_json)
    return OK


def _no_mistake(args, servizi: dict) -> int:
    gesto = _gesto(args, ("lancia", "stato"))
    altro = {"gate": servizi["gate"]} if "gate" in servizi else {}
    if gesto == "stato":
        return gate.stato(args.cartella, **altro)
    cfg = config.carica()
    return gate.lancia(_notion(servizi), servizi.get("github") or GitHub(), args.cartella, cfg["github.ramo_base"], cfg["github.autori"], **altro)


def _doctor(args, come_json: bool, servizi: dict) -> int:
    cfg, errore = config.risolvi()
    esiti = diagnostica.controlli_ambiente(cfg, errore_config=errore)
    parti = ["ambiente"]
    notion = None
    if "notion" in servizi or (cfg.token_notion_presente and cfg["notion.pagina_madre"]):
        try:
            notion = _notion(servizi)
        except ErroreFlow as e:
            esiti.append(diagnostica.Controllo("Notion", "manca", e.causa, e.rimedio))
        else:
            esiti += diagnostica.controlli_notion(notion)
        parti.append("Notion")
    if args.repo:
        from flow.github import controlla_repo

        clone = implement.trova_cartella(controlla_repo(args.repo), args.cartella)
        esiti += diagnostica.controlli_repo(clone, args.repo, servizi.get("github") or GitHub(), cfg["github.ramo_base"], cfg["github.autori"], notion)
        parti.append(args.repo)
    dati = diagnostica.riepilogo(esiti)
    dati["parti"] = parti
    stampa(dati, diagnostica.come_testo(dati, breve=args.breve), come_json)
    return OK if dati["a_posto"] else DA_SISTEMARE


def _da_dove(cfg) -> str:
    if cfg.token_notion_fonte == "segreti":
        return f"voce {config.VARIABILE_TOKEN} del file sops {cfg['notion.token_sops']}"
    if cfg.token_notion_fonte == "ambiente":
        return f"variabile {config.VARIABILE_TOKEN}"
    return cfg.token_mancante()[0]


def _config(args, come_json: bool) -> int:
    if args.gesto != "mostra":
        raise _Uso("manca il gesto; valori validi: mostra", "flow config")
    cfg = config.carica()
    dati = cfg.come_dati()
    righe = [
        f"file: {dati['file']} ({'presente' if dati['file_presente'] else 'assente'})",
        f"token di Notion: {dati['token_notion']} ({_da_dove(cfg)})",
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


def main(argv: list[str] | None = None, servizi: dict | None = None) -> int:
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
            return _doctor(args, come_json, servizi or {})
        if args.comando == "config":
            return _config(args, come_json)
        if args.comando == "no-mistake":
            return _no_mistake(args, servizi or {})
        if args.comando == "implement":
            return _implement(args, come_json, servizi or {})
        if args.comando in ("vibe", "aim", "stato", "notion"):
            return _notion_e_github(args, come_json, servizi or {})
        return _fase(args, come_json)
    except _Uso as e:
        stampa_errore(ErroreFlow(e.messaggio, f"{e.comando} -h", USO), come_json)
        return USO
    except ErroreFlow as e:
        stampa_errore(e, come_json)
        return e.codice
