# Token di Notion per flow

Questi passi li fa Mattia: un agente non crea e non legge token.

## Che cosa serve

Un collegamento interno di Notion (internal integration) che vede **solo** la pagina madre «Lavori» e le sue figlie.

## Passi

1. In Notion apri «Developer tools», poi «Developer connections», e scegli «New connection».
   Così era l'interfaccia il 19 dicembre 2026; prima la voce si chiamava «integrations».
   1. Nome: `flow`.
   2. Spazio di lavoro: il tuo.
   3. Metodo: token dell'API. La scadenza si sceglie qui, alla creazione (per esempio 90 giorni), con la rotazione automatica spenta.
2. Dopo la creazione, nella scheda del collegamento:
   1. Capacità: leggere, aggiornare e inserire contenuto. Nessun commento e nessuna informazione sugli utenti (Notion propone «con email»: toglila).
   2. Scheda «Content access»: scegli solo la pagina «Lavori».
      Il collegamento vede quella pagina e tutto ciò che nasce lì sotto, e nient'altro.
3. Copia il token del collegamento nel tuo gestore dei segreti.
4. Fai arrivare il token agli agenti come variabile d'ambiente `FLOW_NOTION_TOKEN`, oppure da un file cifrato con `sops` (sezione «Dal file dei segreti»).
   Come farlo per ogni famiglia di agenti è una scelta di configurazione ancora aperta (disegno, sezione 16, punto 6).
5. Copia l'id della pagina «Lavori» (la parte finale del suo indirizzo) in `~/.config/flow/config.toml`:

```toml
[notion]
pagina_madre = "<id della pagina>"
```

6. Crea la tabella «Lavori» sotto la pagina madre, una volta sola: `bin/flow notion prepara`.
   Si può rilanciare: se la tabella c'è già, non cambia nulla.

## Dal file dei segreti

Se il token sta in un file cifrato con `sops`, `flow` lo prende da lì quando la variabile `FLOW_NOTION_TOKEN` manca.

1. Nel file cifrato la voce si chiama `FLOW_NOTION_TOKEN`, a inizio riga.
2. In `~/.config/flow/config.toml` indica il file:

```toml
[notion]
token_sops = "~/percorso/del/file.sops.yaml"
```

Il percorso deve essere assoluto o cominciare con `~/`: un percorso relativo o `~utente/...` non vale.

Che cosa fa `flow`:

- chiede a `sops` quella voce soltanto (`sops decrypt --extract`), e solo per i comandi che parlano con Notion;
- tiene il valore in memoria: non lo stampa, non lo scrive, non lo passa ad altri comandi;
- `config mostra` non decifra mai: guarda solo se il nome della voce c'è;
- `doctor` guarda il nome della voce e, se la pagina madre è configurata, decifra per i controlli di Notion; un errore di `sops` diventa una riga «manca» del rapporto, e gli altri controlli restano;
- a `sops` passano solo `HOME`, `PATH`, `XDG_CONFIG_HOME`, `SOPS_AGE_KEY_FILE` e `SOPS_AGE_KEY_CMD`. Le altre variabili, come `SOPS_AGE_KEY`, `SOPS_AGE_SSH_PRIVATE_KEY_FILE` e `GNUPGHOME`, non passano: la chiave va in un file (`SOPS_AGE_KEY_FILE` o `~/.config/sops/age/keys.txt`) o dietro un comando (`SOPS_AGE_KEY_CMD`).

Che cosa comporta: chi può lanciare `flow` con quella configurazione, e può usare la chiave di `sops`, può scrivere sotto la pagina «Lavori».
Senza `token_sops` nulla cambia: il token si legge solo dall'ambiente.

## Verifica

```sh
bin/flow doctor
```

La riga «token di Notion» deve dire «presente». Il valore non viene mai stampato.

## Quando scade

Alla scadenza Notion rifiuta il token e flow dice «Notion rifiuta il token».

1. In «Developer connections» apri il collegamento `flow`, rigenera il token e scegli di nuovo la scadenza.
2. Sostituisci il token nel tuo gestore dei segreti e in `FLOW_NOTION_TOKEN`, o nel file `sops` indicato da `token_sops`.
3. Aggiorna la scadenza nella voce dell'elenco dei token dei servizi (mai il valore).
4. Verifica con una chiamata vera: `bin/flow stato` legge la tabella «Lavori» da Notion e non scrive nulla.

## Per annullare

Cancella il collegamento da «Developer connections»: il token smette di valere subito.

## Da aggiornare

Quando il token esiste, aggiungi la sua voce all'elenco dei token dei servizi (nome, scopo, nascita, scadenza; mai il valore).
