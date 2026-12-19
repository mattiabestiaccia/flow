# Disegno di flow

Scritto il 19 dicembre 2026 dalla sessione M244 (Claude di meta), su mandato di Mattia nella sessione M212.
Fonte delle parole di Mattia: `~/vibes/brainstorming/strumento-revisione-fork/vibe.md`, sezione «Allargamento: il metodo di lavoro».

Ogni voce porta una sigla:

- **[M]** decisione o parola di Mattia, con il codice quando c'è;
- **[P]** proposta di questa sessione, non confermata: vale come punto di partenza e si cambia senza cerimonie.

## 1. Che cos'è

- **[M]** Una CLI sola per il metodo di lavoro in quattro fasi: `vibe` → `aim` → `implement` ⇄ `no-mistake`, fino alla richiesta di unione.
- **[M]** Vale per ogni famiglia di agenti (Claude, Codex, Pi, Antigravity) e per app desktop e CLI.
- **[M]** Ha comandi di diagnostica e un `-h` che spiega il contenuto.
- **[M]** Ha una modalità che produce artefatti HTML, su richiesta.
- **[M]** Lo strumento si chiama `flow`, in `~/Projects/flow`; il repository nasce pubblico (19 dicembre 2026).
- **[P]** La CLI tiene stato e passaggi di fase. Le skill `vibe` e `aim` restano per la conversazione e chiamano la CLI nei punti di registrazione.
- **[P]** La CLI non parla mai con Mattia e non fa domande: quando l'uscita non è un terminale non c'è nessuna interazione.

### Che cosa non è

- **[M]** Non è un nuovo sistema di tracciamento: i sistemi sono due, Notion e GitHub. Niente backlog locale, niente GitHub Projects per ora.
- **[M]** Non decide le regole della revisione: quelle sono del fork di no-mistakes, ancora in discussione fra Mattia e M212.
- **[P]** Non sostituisce oggi `atelier-ai`, `tasks-axi` e le skill vive: il passaggio lo decide Mattia. Fino ad allora i due mondi convivono.

## 2. Le quattro fasi

| Fase | Che cosa succede | Che cosa lascia | Dove resta |
|---|---|---|---|
| `vibe` **[M]** | Brainstorming con Mattia | `vibe.md` (distillato, l'attuale `report.md`) e `reference.md` (versione estesa, con i cambi di direzione) | Notion |
| `aim` **[M]** | Struttura del lavoro: condizioni di riuscita, budget, vincoli, onde, sequenza e parallelo a grandi linee | `aim.md`; una issue-intento per ogni pezzo di lavoro (M212-S36) | Notion; GitHub |
| `implement` **[M]** | Un agente prende in carico, fa poche domande, poi parte. Strategia secondo il tipo di sessione; per ora sessioni di meta con sessioni annidate e subagenti | Ramo, worktree, commit, commenti sulla issue | GitHub |
| `no-mistake` **[M]** | Revisione; si alterna con `implement` fino alla richiesta di unione | Corsa del gate, richiesta di unione | GitHub |

- **[M]** Ogni repository di lavoro ha `main` (stabile) e `develop`. I rami di lavoro si staccano da `develop`.
- **[P]** Una richiesta di unione di un ramo di lavoro punta a `develop`. Il passaggio `develop` → `main` è un gesto a parte (`flow rilascia`, non ancora disegnato): è una delle domande aperte di Mattia nel vibe.

## 3. Oggetti

### Lavoro

- **[P]** È l'unità che attraversa le fasi. Ha un id corto (`minuscole-con-trattini`), unico nella tabella «Lavori».
- **[P]** È una riga della tabella «Lavori» di Notion. Vive sopra i repository: può toccarne zero, uno o più.
- **[P]** La riga è l'unica fonte dello stato di fase. GitHub è la fonte dello stato dentro un repository.

### Vibe

- **[M]** Due documenti: `vibe.md` e `reference.md`.
- **[P]** Sono due pagine figlie della riga del lavoro, con questi titoli. L'agente le scrive in locale mentre conduce, poi `flow vibe registra` le carica. La copia locale si può cancellare: la CLI le riscarica con `flow vibe leggi`.

### Aim

- **[M]** Un documento: `aim.md`.
- **[P]** È una pagina figlia della riga del lavoro. Contiene: fatto quando, prova, vincoli, budget, onde, che cosa va in sequenza e che cosa in parallelo.
- **[P]** Ogni onda che tocca un repository GitHub diventa una issue-intento.

### Issue-intento

- **[M]** L'intento di un pezzo di lavoro è il testo della issue, che apre `aim` (M212-S36).
- **[M]** Per il gate il testo viene scaricato, consumato e non tenuto in locale.
- **[P]** Forma del testo, presa da «Come scrivere l'intent» di `tools/pr-revisione/README.md` di agents-kit: `## Richiesta`, `## Scelte di disegno`, `## Perimetro`, `## Prova`. Niente tabelle.
- **[P]** In fondo al testo una riga nascosta lega la issue al lavoro: `<!-- flow lavoro=<id> onda=<n> -->`. Serve alla diagnostica e non si vede nella pagina.
- **[P]** Etichetta `flow` su ogni issue aperta dalla CLI.
- **[P]** Un lavoro senza repository GitHub non ha issue: l'intento resta nella pagina `aim.md`.
- **[P]** Sicurezza: il testo di una issue diventa istruzione per il gate. In un repository pubblico chiunque può aprire una issue, quindi `implement` e `no-mistake` accettano solo le issue aperte da un autore ammesso (`github.autori`, predefinito `mattiabestiaccia`). Anche l'utente di `gh` che scrive i commenti di presa e di chiusura deve essere in `github.autori`, altrimenti la presa non si rileggerebbe: se non c'è, `prendi`, `chiudi` e `lascia` escono 3 prima di scrivere. Chi può modificare il testo di una issue ha già accesso in scrittura al repository.

## 4. Sottocomandi

Forma generale: `flow <fase> <gesto> [argomenti]`. Tutti accettano `--json`.

| Comando | Che cosa fa | Tocca l'esterno |
|---|---|---|
| `flow -h`, `flow <fase> -h` | Aiuto con il contenuto del metodo e due o tre esempi **[M]** | no |
| `flow doctor [--repo o/n]` | Diagnostica: ambiente, Notion e, con `--repo`, rami e issue rimasti a metà **[M]** | no, sola lettura |
| `flow config mostra` | Configurazione risolta e da dove viene ogni valore **[P]** | no |
| `flow stato [<lavoro>]` | Elenco dei lavori per fase, oppure un lavoro con issue, rami e richieste di unione **[P]** | no, sola lettura |
| `flow vibe apri <id> --titolo …` | Crea la riga del lavoro in fase `vibe` **[P]** | Notion |
| `flow vibe registra <id> --vibe f --reference f` | Carica o sostituisce le due pagine **[P]** | Notion |
| `flow vibe leggi <id>`, `flow aim leggi <id>` | Stampa un documento in Markdown **[P]** | no, sola lettura |
| `flow aim registra <id> --aim f` | Carica `aim.md` e porta il lavoro in fase `aim`. Con `--titolo` il lavoro può cominciare da qui, senza vibe **[P]** | Notion |
| `flow aim issue <id> --repo o/n --onda N --titolo … --intento f` | Apre la issue-intento e la lega alla riga **[M]** il che cosa, **[P]** la forma | GitHub, Notion |
| `flow implement prendi <o/n>#<N>` | Presa in carico: ramo da `develop`, worktree, commento sulla issue, fase `implement` **[P]** | GitHub, Notion, disco |
| `flow implement chiudi <o/n>#<N>` | Dopo l'unione: chiude la issue, cancella ramo locale e remoto, rilascia il worktree **[M]** la pulizia, **[P]** il gesto | GitHub, Notion, disco |
| `flow implement lascia <o/n>#<N>` | Restituisce una presa su cui non c'è lavoro **[P]** | GitHub, Notion, disco |
| `flow no-mistake lancia` | Dal worktree: scarica l'intento dalla issue del ramo, lancia `no-mistakes axi run` con `develop` come base, cancella la copia **[M]**. Uscita e codice sono quelli del gate. Mai `--yes`, nessuna opzione inoltrata **[P]** | GitHub, gate, Notion |
| `flow no-mistake stato` | Stato della corsa del ramo **[P]** | no |
| `flow artefatto <che-cosa>` | Stampa una pagina HTML autonoma **[M]** la modalità, **[P]** i soggetti | no |
| `flow notion prepara` | Crea la tabella «Lavori» sotto la pagina madre, una volta **[P]** | Notion |

- **[P]** Ogni comando che tocca l'esterno lo dichiara nel suo `-h` (riga «Tocca:»).
- **[P]** `--a-vuoto` su ogni comando che scrive: stampa i passi senza eseguirli.

### Uscita

- **[P]** Testo breve di default; `--json` per dati strutturati. Gli errori vanno su stderr con due righe: `errore:` (la causa) e `rimedio:` (il comando che lo risolve).
- **[P]** Le liste dicono «N di M», hanno un limite predefinito di 20 e `--limit` o `--full`. Una lista vuota lo dice.

| Codice | Significato |
|---|---|
| 0 | Fatto, oppure già fatto e nulla è cambiato |
| 1 | `doctor` ha trovato qualcosa da sistemare |
| 2 | Uso sbagliato: argomento o opzione sconosciuti, con i valori validi |
| 3 | Manca una precondizione: configurazione, token, strumento, fase sbagliata |
| 4 | Conflitto: il lavoro è già preso da un'altra sessione |
| 5 | Un servizio esterno ha risposto con un errore |

## 5. Passaggi di fase atomici

- **[M]** Nessuna fase deve restare non registrata; nessun agente deve perdere un pezzo per strada.
- **[P]** Un passaggio di fase è **un comando solo**. L'agente non compone mai da sé più scritture.
- **[P]** Un comando non può essere atomico fra Notion, GitHub e disco. Lo rendiamo **riprendibile**:
  1. prima controlla tutte le precondizioni, in sola lettura; se una manca non scrive nulla;
  2. poi scrive in un ordine fisso, e ogni scrittura prima cerca se è già fatta (issue per riga nascosta, oppure, se l'elenco di GitHub non la mostra ancora, per gli indirizzi nel campo Issue della riga; ramo per nome; pagina per titolo);
  3. l'ultima scrittura è sempre il campo «Fase» della riga di Notion;
  4. se il comando muore a metà, rilanciarlo uguale lo completa; `doctor` vede il passaggio a metà perché «Fase» è rimasta indietro rispetto ai fatti.
- **[P]** Nessuno stato locale: ciò che serve per riprendere si rilegge da Notion, GitHub e git.

| Passaggio | Comando | Ordine delle scritture |
|---|---|---|
| nulla → `vibe` | `vibe apri` | riga del lavoro |
| `vibe` → `aim` | `aim registra` | pagina `aim.md`; fase |
| `aim` → `implement` | `implement prendi` | ramo locale da `origin/develop` con il suo worktree (se il ramo esiste già, qui o su origin, si riprende quello, sempre con un worktree del gestore); commento «presa» sulla issue; campi Sessione e Agente; fase |
| `implement` → `no-mistake` | `no-mistake lancia` | corsa del gate; fase |
| `no-mistake` → `implement` | automatico, se la corsa chiede correzioni | fase |
| `no-mistake` → `unito` | `implement chiudi` | verifica della prova d'unione; issue chiusa; worktree; ramo locale; ramo remoto; campi PR e Sessione; fase |
| presa → nulla | `implement lascia` | worktree; ramo locale (solo se senza commit); commento «lasciata»; campo Sessione |

- **[P]** La prova d'unione è quella della regola `pulizia-rami-uniti`: antenato di `develop`, oppure richiesta di unione che risulta unita. Senza prova `chiudi` non cancella nulla ed esce 3.
- **[P]** Un ramo appena staccato è «dentro» `develop` per forza: non vale come prova. Per questo la presa scrive nel commento il commit di partenza, e `chiudi` accetta l'antenato solo se dopo quel commit il ramo ha commit propri, cioè fuori dalla prima linea di `develop` (decisione di Mattia). Un ramo solo portato avanti su `develop`, oppure unito in `develop` con un fast-forward, non vale come prova: serve la richiesta di unione unita, o un'unione `--no-ff`.
- **[P]** Eccezione alla regola di non tornare indietro: `prendi` riporta a `implement` anche un lavoro già `unito`, perché un'onda nuova lo riapre (decisione di Mattia).
- **[P]** La presa non invia il ramo: lo invia il gate. La presa si vede da ogni computer perché sta nel commento della issue (riga nascosta con ramo, sessione e commit di partenza) e nella riga di Notion.
- **[P]** Una issue già presa da un'altra sessione fa uscire `prendi` con codice 4. Una presa abbandonata la scioglie Mattia.
- **[P]** Finché un lavoro ha altre onde aperte, `chiudi` non cambia la fase; con l'ultima onda la porta a `unito`.
- **[P]** Una issue non si chiude da sola quando la richiesta di unione entra in `develop`: GitHub chiude con «Closes #N» solo sul ramo predefinito. Per questo la chiude `implement chiudi`.

## 6. Notion

- **[M]** Notion è il luogo di `vibe` e `aim`. L'accesso degli agenti è autonomo e coerente, senza interpellare Mattia.
- **[M]** Fatto verificato (Context7 `/websites/developers_notion_guides`): un collegamento interno vede solo le pagine condivise con lui e le loro figlie. Una pagina si scarica con `GET /v1/pages/{id}/markdown`.
- **[P]** Una sola pagina madre, «Lavori», condivisa con il collegamento. Tutto ciò che la CLI scrive sta lì sotto: così l'accesso è limitato senza dover aprire tutto il Notion.
- **[P]** La CLI parla con l'API di Notion direttamente, con il token letto dall'ambiente o da un file `sops` (sezione 12). Così funziona uguale in ogni famiglia di agenti; il connettore di Claude resta un comodo, non la strada.

### Struttura

```text
Lavori (pagina madre, condivisa con il collegamento)
└── Lavori (tabella)
    └── <riga del lavoro>
        ├── vibe.md       (pagina)
        ├── reference.md  (pagina)
        └── aim.md        (pagina)
```

### Tabella «Lavori» [P]

| Proprietà | Tipo | Contenuto |
|---|---|---|
| Nome | titolo | Titolo leggibile del lavoro |
| Id | testo | Id corto, unico: è la chiave che usa la CLI |
| Fase | selezione | `vibe`, `aim`, `implement`, `no-mistake`, `unito`, `chiuso`, `scartato` |
| Attesa | selezione | `nessuna`, `Mattia`, `quota`, `altro lavoro` |
| Repository | testo | `owner/nome`, separati da virgola; vuoto se il lavoro non ha un remoto |
| Issue | testo | Indirizzi delle issue-intento, una per riga |
| PR | testo | Indirizzi delle richieste di unione |
| Agente | selezione | `claude`, `codex`, `pi`, `antigravity` |
| Sessione | testo | Sigla della sessione che ha il lavoro (per esempio `M244`) |
| Aperto | data | Giorno di `vibe apri` |
| Cambiato | data | Ultimo passaggio di fase |

- **[P]** Issue e PR sono testo e non relazioni: la fonte resta GitHub, in Notion c'è solo il rimando.
- **[P]** Versione dell'API: `2026-03-11`, con Markdown `v2`. Chiamate usate: crea pagina, aggiorna proprietà, interroga la sorgente dati, leggi e scrivi Markdown.
- Documentato (Context7 `/websites/developers_notion_guides`, 19 dicembre 2026): una pagina si crea con il suo Markdown in una chiamata (`POST /v1/pages`, campo `markdown`) e si sostituisce per intero con `PATCH /v1/pages/{id}/markdown`, tipo `replace_content`.
- Provato sul servizio vero (19 dicembre 2026): alla creazione Notion toglie dal testo il primo titolo «# …», alla sostituzione no. Per questo `scrivi_documento`, se il testo comincia con un titolo, dopo la creazione lo riscrive per intero con una sostituzione.
- **Da provare con il token vero:** tutte le chiamate, e in particolare la creazione della tabella (`POST /v1/databases` con `initial_data_source`), di cui non ho letto la pagina di riferimento. Fino ad allora le prove usano un Notion finto in memoria.
- **[P]** L'id della tabella non si scrive a mano: la CLI la trova sotto la pagina madre a ogni comando. `notion.tabella` in configurazione serve solo a risparmiare due chiamate.

## 7. GitHub

- **[M]** Issue, richieste di unione e commenti tengono traccia di implementazione e revisione dentro un repository.
- **[P]** La CLI usa `gh`, già installato e già autenticato: non tocca token.

| Primitiva | Uso |
|---|---|
| Issue | L'intento di un'onda. La apre `aim issue`, la chiude `implement chiudi` |
| Etichetta `flow` | Riconosce le issue del metodo |
| Commento sulla issue | Ogni evento: presa in carico (agente, sessione, ramo), corsa del gate, esito |
| Ramo | `<N>-<slug>`, staccato da `develop`: il numero della issue lega ramo e intento |
| Richiesta di unione | Verso `develop`; la apre il gate. Nel testo: «Intento: #N» |
| Sotto-issue | **[P]**, più avanti: un lavoro con più onde nello stesso repository ha una issue madre |

## 8. Diagnostica

- **[M]** La CLI ha comandi di diagnostica.
- **[P]** Un comando solo, `flow doctor`, in sola lettura, con due parti. Esce 1 se trova qualcosa.

### Ambiente

Python, `git`, `gh` (presente e autenticato), `no-mistakes`, gestore dei worktree, file di configurazione, token di Notion (presente o assente, mai il valore), pagina madre raggiungibile.

### Rimasti a metà

| Controllo | Che cosa trova | Rimedio che propone |
|---|---|---|
| Fase indietro | Riga in `vibe`, `aim`, `unito` o senza fase, con una presa attiva (commento «presa») | rilanciare `implement prendi` |
| Issue orfana | Issue con etichetta `flow` senza riga di Notion che la cita | `flow aim issue` uguale, che la lega |
| Riga senza documenti | Lavoro in `aim` o oltre senza `vibe.md` o `aim.md` | `vibe registra`, `aim registra` |
| Unito non pulito | Richiesta di unione unita con issue aperta, ramo o worktree ancora presenti | `implement chiudi` |
| Worktree abbandonato | Worktree senza ramo vivo o senza issue aperta | rilascio dal gestore |
| Ramo senza issue | Ramo `<N>-…` la cui issue non esiste o è chiusa | `implement chiudi`, oppure a Mattia se manca la prova d'unione |
| Lavoro fermo | Riga in `implement` o `no-mistake` non cambiata da più di sette giorni | solo segnalazione |
| Intento locale | File di intento rimasto nella cartella temporanea | cancellarlo |

- **[P]** In questa onda `doctor` fa «Fase indietro» (con Notion), «Unito non pulito» (anche con il ramo rimasto solo su origin, o senza ramo, dalla richiesta di unione unita), «Worktree abbandonato» per le cartelle sparite, «Ramo senza issue», «Lavoro fermo» e, di «Riga senza documenti», solo `aim.md`. «Issue orfana», «Intento locale» e il controllo di `vibe.md` arrivano in un'onda successiva.
- **[P]** `doctor` non ripara. Dice il comando esatto; chi ripara è il comando di fase, che è riprendibile.
- **[P]** `doctor --breve` stampa una riga sola quando tutto è a posto: è la forma per un aggancio di avvio.

## 9. Artefatti HTML

- **[M]** La CLI ha una modalità che produce rappresentazioni delle sue cose negli artefatti, su richiesta.
- **[P]** `flow artefatto <che-cosa>` stampa una pagina HTML autonoma (un file, nessuna risorsa esterna) su stdout o in `--out`.
- **[P]** La CLI non pubblica: la pubblicazione dipende dalla famiglia. Claude pubblica un artefatto, gli altri aprono il file nel browser degli agenti.
- **[P]** Soggetti previsti: `quadro` (tutti i lavori per fase), `lavoro <id>` (un lavoro con documenti, issue e corse), `doctor` (la diagnostica come pagina).
- **[P]** La veste grafica passa da Impeccable quando si disegna il primo artefatto vero (regola `frontend-impeccable`).

## 10. Worktree

- **[M]** Gestione unica e centralizzata sul computer, valida per ogni agente e app.
- **[M]** `treehouse` è lo standard per Claude, Codex, Antigravity e Pi; ogni worktree nasce nel luogo centralizzato (19 dicembre 2026, sessione M212).
- **[P]** Nel codice c'è un confine solo, `worktree.py`, con tre gesti: `prendi` (`treehouse get --lease --base develop -b <ramo>`), `apri` (`treehouse get --lease --base develop`, poi `git switch <ramo>`, per un ramo che esiste già) e `rilascia` (`treehouse return <percorso>`). Nessuna scelta del gestore in configurazione.
- **[P]** Dopo `return` il worktree resta nel pool in HEAD staccato: il ramo lo cancella `implement chiudi`.
- Fatto osservato: `treehouse` lancia un controllo aggiornamenti a ogni comando, da un processo staccato.
- **[P]** Dove `treehouse` non c'è (la CI) le prove usano un sostituto con `git worktree`; il giro con `treehouse` vero è provato dove è installato.

## 11. Dove un aggancio aiuterebbe

- **[M]** Domanda di Mattia: usare gli agganci (hook) per non perdere passaggi.
- **[P]** Sì, ma pochi, e solo per **ricordare**: chi registra resta la CLI. Un aggancio che scrive su Notion o GitHub da solo sarebbe un secondo attore da tenere coerente.
- **[P]** Il contenuto lo dà la CLI (`flow doctor --breve`); l'installazione la decide il corredo, per ogni famiglia. Questo progetto contiene solo bozze, in `bozze/`.

| Momento | Che cosa farebbe | Perché |
|---|---|---|
| Avvio della sessione | Mostra i lavori della sessione e i rimasti a metà | Sostituisce la lettura del backlog all'avvio |
| Fine del turno | Avvisa se la sessione ha un lavoro in `implement` con commit non inviati, o un vibe non registrato | È il punto in cui un pezzo si perde |
| Dopo `git merge` o `gh pr merge` | Ricorda `implement chiudi` | Pulizia dopo l'unione |
| Prima di `git worktree add` a mano | Ricorda `implement prendi` | Tiene unico il gestore dei worktree |

- **[P]** Le famiglie senza agganci (oggi Pi li fa con un'estensione) ricevono lo stesso testo dalla loro regola di avvio.
- Gli agganci toccano la configurazione degli agenti: tema delicato, decide e applica Mattia.

## 12. Configurazione

- **[P]** File: `~/.config/flow/config.toml`. Contiene solo dati non segreti. Il percorso si risolve in quest'ordine: la variabile `FLOW_CONFIG`, se c'è; poi `$XDG_CONFIG_HOME/flow/config.toml`, se `XDG_CONFIG_HOME` c'è; infine `~/.config/flow/config.toml`. `flow config mostra` stampa il percorso scelto.
- **[P]** Il token di Notion si legge dalla variabile d'ambiente `FLOW_NOTION_TOKEN`. Se manca e `notion.token_sops` indica un file cifrato con `sops`, la CLI chiede a `sops` la sola voce `FLOW_NOTION_TOKEN` (Mattia, 19 dicembre 2026, M244-S31). La CLI non lo scrive, non lo stampa e non lo mette in nessun file.
- **[P]** Ogni valore del file si può sostituire con una variabile `FLOW_…`. `flow config mostra` dice da dove viene ogni valore.

```toml
[notion]
pagina_madre = ""     # id della pagina «Lavori»
tabella = ""          # facoltativo: id della sorgente dati, per risparmiare due chiamate
token_sops = ""       # facoltativo: file sops con la voce FLOW_NOTION_TOKEN, letto se la variabile manca

[github]
owner = "mattiabestiaccia"
ramo_base = "develop"
autori = "mattiabestiaccia"   # chi può aver aperto una issue-intento, separati da virgola
```

## 13. Identità di chi chiama

- **[P]** Famiglia e sessione servono per i campi Agente e Sessione e per i commenti. Si leggono da `FLOW_AGENTE` e `FLOW_SESSIONE`, oppure da `--agente` e `--sessione`.
- **[P]** Se mancano, le colonne Agente e Sessione restano vuote: flow non deduce la famiglia da altre variabili d'ambiente.

## 14. Linguaggio e dipendenze

- **[P]** Python, sola libreria standard: nessuna installazione, nessun lockfile. Serve Python 3.11 o più recente (`tomllib`).
- **[P]** Prove con `unittest`. Notion, GitHub e worktree hanno ciascuno una realizzazione finta per le prove.
- Segue la skill `agents-tools`: `--help` esce 0, opzioni sconosciute escono 2, errori con causa e rimedio, liste «N di M», niente interazione, modifiche ripetibili.

## 15. Onde

| Onda | Contenuto | Fatto quando |
|---|---|---|
| 1 | Ossatura: `-h`, `doctor` (ambiente), `config mostra`, uscita per agenti, codici | prove verdi, unita in `develop` |
| 2 | `vibe` e `aim` verso Notion e GitHub, `stato`, `notion prepara` | prove con servizi finti; prova vera quando c'è il token |
| 3 | `implement`: presa in carico, ramo, worktree, pulizia; `doctor` (rimasti a metà) | prova su un repository temporaneo |
| 4 | `no-mistake` come involucro minimo di `no-mistakes` installato | intento scaricato e cancellato; corsa lanciata |
| 5 | `artefatto` | una pagina `quadro` autonoma |

## 16. Aperte

Non decise da nessuno; le più importanti vanno a Mattia quando servono.

1. Quando e come `develop` passa in `main`.
2. Come le app (Claude desktop, Codex, Antigravity) entrano in un worktree di treehouse invece di crearne uno loro.
3. Se e quando spegnere `atelier-ai` e `tasks-axi`, e che cosa migrare.
4. Come le skill `vibe` e `aim` chiamano la CLI: bozze in `bozze/`, da proporre come ramo di agents-kit.
5. Nome definitivo del comando; la convenzione del corredo vorrebbe un suffisso (`-ai`).
6. Come ogni famiglia di agenti riceve il token di Notion nel suo ambiente.
