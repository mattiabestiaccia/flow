"""I gesti delle fasi vibe e aim, e la lettura dello stato.

Ogni gesto e' riprendibile: prima controlla le precondizioni in sola lettura,
poi scrive in un ordine fisso, cercando ogni volta se la scrittura e' gia'
fatta; l'ultima scrittura e' il campo Fase. Rilanciato uguale, non cambia nulla.
"""
import datetime
import re
from pathlib import Path

from flow import github as gh
from flow.errori import PRECONDIZIONE, USO, ErroreFlow
from flow.notion import FASI

_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LIMITE_ELENCO = 20


class Passi:
    """Registro dei passi di un gesto. Con a_vuoto le scritture non partono."""

    def __init__(self, a_vuoto: bool = False):
        self.a_vuoto = a_vuoto
        self.voci: list[dict] = []

    def gia(self, che_cosa: str):
        self.voci.append({"passo": che_cosa, "esito": "gia' fatto"})

    def scrive(self, che_cosa: str, azione):
        if self.a_vuoto:
            self.voci.append({"passo": che_cosa, "esito": "a vuoto"})
            return None
        esito = azione()
        self.voci.append({"passo": che_cosa, "esito": "fatto"})
        return esito

    @property
    def cambiato(self) -> bool:
        return any(v["esito"] == "fatto" for v in self.voci)

    def come_testo(self, titolo: str) -> str:
        if not self.voci or all(v["esito"] == "gia' fatto" for v in self.voci):
            return f"{titolo}: gia' fatto, nulla e' cambiato"
        testa = f"{titolo}: prova a vuoto, nulla e' stato scritto" if self.a_vuoto else titolo
        return "\n".join([testa] + [f"  {v['esito']}: {v['passo']}" for v in self.voci])


def oggi() -> str:
    return datetime.date.today().isoformat()


def controlla_id(id_lavoro: str) -> str:
    if not _ID.fullmatch(id_lavoro) or len(id_lavoro) > 60:
        raise ErroreFlow(f"id del lavoro non valido: «{id_lavoro}»", "usa minuscole, cifre e trattini, al piu' 60 caratteri: per esempio pannello-pr-2", USO)
    return id_lavoro


def leggi_file(percorso: str, che_cosa: str) -> str:
    p = Path(percorso).expanduser()
    try:
        testo = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ErroreFlow(f"il file di {che_cosa} non si legge: {p} ({e.__class__.__name__})", "controlla il percorso e rilancia", PRECONDIZIONE) from e
    if not testo.strip():
        raise ErroreFlow(f"il file di {che_cosa} e' vuoto: {p}", "scrivi il documento e rilancia", PRECONDIZIONE)
    return testo


def _esiste(notion, id_lavoro: str):
    lavoro = notion.trova(id_lavoro)
    if lavoro is None:
        raise ErroreFlow(f"nella tabella «Lavori» non c'e' il lavoro «{id_lavoro}»", f'flow vibe apri {id_lavoro} --titolo "..."', PRECONDIZIONE)
    return lavoro


def _controlla_fase(lavoro):
    if lavoro.fase and lavoro.fase not in FASI:
        raise ErroreFlow(f"fase sconosciuta «{lavoro.fase}» per il lavoro «{lavoro.id}»", "riporta Fase a un valore valido in Notion: " + ", ".join(FASI), PRECONDIZIONE)


def _documento(notion, passi: Passi, lavoro, titolo: str, testo: str):
    if not passi.a_vuoto or lavoro.pagina:
        attuale = notion.leggi_documento(lavoro.pagina, titolo) if lavoro.pagina else None
        if attuale is not None and attuale.strip() == testo.strip():
            passi.gia(f"{titolo} in Notion")
            return
    passi.scrive(f"{titolo} in Notion", lambda: notion.scrivi_documento(lavoro.pagina, titolo, testo))


def _avanza(notion, passi: Passi, lavoro, fase: str, altri: dict | None = None):
    """Porta il lavoro a `fase` se e' piu' indietro; non lo fa mai tornare indietro."""
    campi = dict(altri or {})
    if FASI.index(lavoro.fase or "vibe") < FASI.index(fase):
        campi["Fase"] = fase
    if not campi and not passi.cambiato:
        return
    campi["Cambiato"] = oggi()
    descrizione = f"fase {fase}" if "Fase" in campi else "riga del lavoro aggiornata"
    passi.scrive(descrizione, lambda: notion.aggiorna(lavoro.pagina, campi))


def _nuovo(notion, passi: Passi, id_lavoro: str, titolo: str, fase: str, chi: dict):
    campi = {"Nome": titolo, "Id": id_lavoro, "Fase": fase, "Attesa": "nessuna", "Aperto": oggi(), "Cambiato": oggi()}
    if chi.get("agente"):
        campi["Agente"] = chi["agente"]
    if chi.get("sessione"):
        campi["Sessione"] = chi["sessione"]
    return passi.scrive(f"riga «{id_lavoro}» nella tabella Lavori, fase {fase}", lambda: notion.crea(campi))


def _esito(titolo: str, passi: Passi, **altro) -> tuple[dict, str]:
    return {"cambiato": passi.cambiato, "a_vuoto": passi.a_vuoto, "passi": passi.voci, **altro}, passi.come_testo(titolo)


# --- vibe ----------------------------------------------------------------


def vibe_apri(notion, id_lavoro: str, titolo: str, chi: dict, a_vuoto: bool = False):
    controlla_id(id_lavoro)
    passi = Passi(a_vuoto)
    lavoro = notion.trova(id_lavoro)
    if lavoro is not None:
        passi.gia(f"riga «{id_lavoro}»")
    else:
        lavoro = _nuovo(notion, passi, id_lavoro, titolo, "vibe", chi)
    return _esito(f"vibe apri {id_lavoro}", passi, lavoro=lavoro.come_dati() if lavoro else None)


def vibe_registra(notion, id_lavoro: str, file_vibe: str | None, file_reference: str | None, a_vuoto: bool = False):
    controlla_id(id_lavoro)
    if not file_vibe and not file_reference:
        raise ErroreFlow("manca il documento da registrare", "passa --vibe FILE, --reference FILE, o tutti e due", USO)
    testi = {}
    if file_vibe:
        testi["vibe.md"] = leggi_file(file_vibe, "vibe.md")
    if file_reference:
        testi["reference.md"] = leggi_file(file_reference, "reference.md")
    lavoro = _esiste(notion, id_lavoro)
    _controlla_fase(lavoro)
    passi = Passi(a_vuoto)
    for titolo, testo in testi.items():
        _documento(notion, passi, lavoro, titolo, testo)
    _avanza(notion, passi, lavoro, "vibe")
    return _esito(f"vibe registra {id_lavoro}", passi)


def leggi(notion, id_lavoro: str, titolo: str):
    controlla_id(id_lavoro)
    lavoro = _esiste(notion, id_lavoro)
    testo = notion.leggi_documento(lavoro.pagina, titolo)
    if testo is None:
        fase = "aim" if titolo == "aim.md" else "vibe"
        raise ErroreFlow(f"il lavoro «{id_lavoro}» non ha ancora {titolo}", f"flow {fase} registra {id_lavoro} -h", PRECONDIZIONE)
    return {"lavoro": id_lavoro, "documento": titolo, "markdown": testo}, testo


# --- aim -----------------------------------------------------------------


def aim_registra(notion, id_lavoro: str, file_aim: str, titolo: str | None, chi: dict, a_vuoto: bool = False):
    controlla_id(id_lavoro)
    testo = leggi_file(file_aim, "aim.md")
    passi = Passi(a_vuoto)
    lavoro = notion.trova(id_lavoro)
    if lavoro is not None:
        _controlla_fase(lavoro)
    else:
        # Un lavoro puo' cominciare da aim, senza vibe: allora serve il titolo.
        if not titolo:
            raise ErroreFlow(
                f"nella tabella «Lavori» non c'e' il lavoro «{id_lavoro}»",
                f'se il lavoro comincia da aim, aggiungi --titolo "..."; altrimenti: flow vibe apri {id_lavoro} --titolo "..."',
                PRECONDIZIONE,
            )
        lavoro = _nuovo(notion, passi, id_lavoro, titolo, "aim", chi)
        if lavoro is None:  # a vuoto: la riga non esiste, i passi dopo si descrivono soltanto
            passi.scrive("aim.md in Notion", lambda: None)
            return _esito(f"aim registra {id_lavoro}", passi)
    _documento(notion, passi, lavoro, "aim.md", testo)
    _avanza(notion, passi, lavoro, "aim")
    return _esito(f"aim registra {id_lavoro}", passi)


def aim_issue(notion, github, id_lavoro: str, repo: str, onda: int, titolo: str, file_intento: str, a_vuoto: bool = False):
    controlla_id(id_lavoro)
    gh.controlla_repo(repo)
    if onda < 1:
        raise ErroreFlow(f"onda non valida: {onda}", "le onde si contano da 1", USO)
    intento = leggi_file(file_intento, "intento").rstrip() + "\n"
    if gh.leggi_marca(intento):
        raise ErroreFlow("il file dell'intento contiene gia' la riga nascosta di flow", "togli la riga «<!-- flow ... -->»: la aggiunge il comando", PRECONDIZIONE)
    corpo = f"{intento}\n{gh.marca(id_lavoro, onda)}\n"
    if len(corpo.encode()) > gh.LIMITE_INTENTO:
        raise ErroreFlow(
            f"l'intento e' di {len(corpo.encode())} byte: il gate ne accetta al piu' {gh.LIMITE_INTENTO}", "accorcia l'intento: il dettaglio sta in aim.md", PRECONDIZIONE
        )
    lavoro = _esiste(notion, id_lavoro)
    if "aim.md" not in notion.documenti(lavoro.pagina):
        raise ErroreFlow(f"il lavoro «{id_lavoro}» non ha ancora aim.md", f"flow aim registra {id_lavoro} --aim FILE", PRECONDIZIONE)

    passi = Passi(a_vuoto)
    esistenti = [i for i in github.issue_del_lavoro(repo, id_lavoro) if i["onda"] == onda]
    if not esistenti:
        # L'elenco di GitHub puo' non mostrare ancora una issue appena aperta (provato sul servizio vero il
        # 19 dicembre 2026: un rilancio dopo un secondo apriva un doppione). La riga del lavoro la conosce gia'.
        esistenti = _legate_alla_riga(github, repo, id_lavoro, onda, lavoro.issue)
    if esistenti:
        issue = esistenti[0]
        passi.gia(f"issue dell'onda {onda} in {repo}: {issue['url']}")
    else:
        issue = passi.scrive(f"issue «{titolo}» in {repo}", lambda: github.apri_issue(repo, titolo, corpo))

    campi = {}
    repository = [r.strip() for r in lavoro.repository.split(",") if r.strip()]
    if repo not in repository:
        campi["Repository"] = ", ".join(repository + [repo])
    righe = [r for r in lavoro.issue.splitlines() if r.strip()]
    if issue and issue["url"] not in righe:
        campi["Issue"] = "\n".join(righe + [issue["url"]])
    if campi or (a_vuoto and not esistenti):
        campi["Cambiato"] = oggi()
        passi.scrive("issue legata alla riga del lavoro", lambda: notion.aggiorna(lavoro.pagina, campi))
    else:
        passi.gia("issue legata alla riga del lavoro")
    return _esito(f"aim issue {id_lavoro} onda {onda}", passi, issue=issue)


def _legate_alla_riga(github, repo: str, id_lavoro: str, onda: int, campo_issue: str) -> list[dict]:
    """Le issue di questa onda scritte nel campo Issue della riga, lette una per una da GitHub."""
    trovate = []
    for riga in campo_issue.splitlines():
        m = re.fullmatch(rf"https://github\.com/{re.escape(repo)}/issues/(\d+)", riga.strip(), re.IGNORECASE)
        if not m:
            continue
        try:
            i = github.issue(repo, int(m.group(1)))
        except ErroreFlow as e:
            if e.codice != PRECONDIZIONE:
                raise
            continue
        if i["legame"] == (id_lavoro, onda):
            trovate.append({"numero": i["numero"], "url": i["url"], "titolo": i["titolo"], "stato": i["stato"], "onda": onda})
    return trovate


# --- stato e tabella -----------------------------------------------------


def stato_elenco(notion, fase: str = "", limite: int | None = LIMITE_ELENCO):
    lavori = sorted(notion.elenco(fase), key=lambda l: (FASI.index(l.fase) if l.fase in FASI else 99, l.id))
    totale = len(lavori)
    mostrati = lavori if limite is None else lavori[:limite]
    dati = {"totale": totale, "mostrati": len(mostrati), "fase": fase or None, "lavori": [l.come_dati() for l in mostrati]}
    filtro = f" in fase {fase}" if fase else ""
    if not totale:
        return dati, f"Nessun lavoro{filtro}."
    righe = [f"{len(mostrati)} di {totale} lavori{filtro}"]
    for l in mostrati:
        coda = [x for x in (l.repository, f"attesa: {l.attesa}" if l.attesa and l.attesa != "nessuna" else "", l.sessione) if x]
        righe.append(f"  {l.fase or '?':<10} {l.id}  {l.nome}" + (f"  ({'; '.join(coda)})" if coda else ""))
    if len(mostrati) < totale:
        righe.append(f"Altri {totale - len(mostrati)}: --limit N, --full, oppure --fase <fase>.")
    return dati, "\n".join(righe)


def stato_lavoro(notion, github, id_lavoro: str):
    controlla_id(id_lavoro)
    lavoro = _esiste(notion, id_lavoro)
    lavoro.documenti = sorted(notion.documenti(lavoro.pagina))
    dati = lavoro.come_dati()
    dati["issue_github"] = []
    for repo in [r.strip() for r in lavoro.repository.split(",") if r.strip()]:
        for i in github.issue_del_lavoro(repo, id_lavoro):
            dati["issue_github"].append({"repository": repo, **i})
    righe = [
        f"{lavoro.id}: {lavoro.nome}",
        f"  fase: {lavoro.fase}   attesa: {lavoro.attesa or 'nessuna'}   cambiato: {lavoro.cambiato or '?'}",
        f"  agente: {lavoro.agente or '?'}   sessione: {lavoro.sessione or '?'}",
        f"  documenti: {', '.join(lavoro.documenti) or 'nessuno'}",
        f"  Notion: {lavoro.url}",
    ]
    for i in dati["issue_github"]:
        righe.append(f"  onda {i['onda']} [{i['stato']}] {i['repository']}#{i['numero']} {i['titolo']}")
    if not dati["issue_github"]:
        righe.append("  issue: nessuna")
    return dati, "\n".join(righe)


def notion_prepara(notion, a_vuoto: bool = False):
    passi = Passi(a_vuoto)
    gia = notion.cerca_tabella()
    if gia:
        passi.gia("tabella «Lavori» sotto la pagina madre")
        tabella = gia
    else:
        esito = passi.scrive("tabella «Lavori» sotto la pagina madre", notion.prepara_tabella)
        tabella = esito[0] if esito else None
    return _esito("notion prepara", passi, tabella=tabella)
