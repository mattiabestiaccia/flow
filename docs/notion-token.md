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
4. Imposta `FLOW_NOTION_TOKEN` oppure segui [Dal file dei segreti](#dal-file-dei-segreti).
   Come impostare la variabile per ogni famiglia di agenti è ancora aperto (disegno, sezione 16, punto 6).
5. Copia l'id della pagina «Lavori» (la parte finale del suo indirizzo) in `~/.config/flow/config.toml`:

```toml
[notion]
pagina_madre = "<id della pagina>"
```

6. Crea la tabella «Lavori» sotto la pagina madre, una volta sola: `bin/flow notion prepara`.
   Si può rilanciare: se la tabella c'è già, non cambia nulla.

## Dal file dei segreti

`FLOW_NOTION_TOKEN` ha la precedenza. Se la variabile è assente, vuota o contiene solo caratteri di spaziatura, `flow` cerca il token nel file configurato.

1. Verifica che `sops` sia disponibile nel `PATH`. Nel file cifrato la voce deve iniziare con `FLOW_NOTION_TOKEN:`, senza rientro.
2. In `~/.config/flow/config.toml` indica il file:

```toml
[notion]
token_sops = "~/percorso/del/file.sops.yaml"
```

Puoi sostituire il percorso del TOML con `FLOW_NOTION_TOKEN_SOPS`. Il percorso deve essere assoluto o cominciare con `~/`.

Che cosa fa `flow`:

- chiede a `sops` quella sola voce quando deve accedere a Notion. Accetta un valore di testo su una sola riga e omette l'uscita di `sops` dagli errori;
- tiene il valore in memoria per autenticarsi a Notion, senza stamparlo, scriverlo su disco o passarlo ad altri comandi;
- a `sops` passano solo `HOME`, `PATH`, `XDG_CONFIG_HOME`, `SOPS_AGE_KEY_FILE` e `SOPS_AGE_KEY_CMD`. Le altre variabili, come `SOPS_AGE_KEY`, `SOPS_AGE_SSH_PRIVATE_KEY_FILE` e `GNUPGHOME`, non passano: la chiave va in un file (`SOPS_AGE_KEY_FILE` o `~/.config/sops/age/keys.txt`) o dietro un comando (`SOPS_AGE_KEY_CMD`).

Che cosa comporta: chi può lanciare `flow` con quella configurazione, e può usare la chiave di `sops`, può scrivere sotto la pagina «Lavori».
Il percorso è vuoto per impostazione predefinita. In quel caso si usa solo `FLOW_NOTION_TOKEN`.

## Verifica

```sh
bin/flow config mostra
bin/flow doctor
```

`config mostra` indica la fonte del token. Per il file cifrato cerca solo il nome della voce, senza decifrarla.
Con `--json`, `token_notion_fonte` vale `ambiente`, `segreti` o `null` se il token è assente.

In `doctor`, «token di Notion» può risultare «presente» anche se `sops` non riesce a decifrarlo. Quando la pagina madre è configurata, il controllo «Notion» tenta la decifratura se la fonte è il file.
Un errore di `sops` compare nella riga «Notion» con esito «manca» e gli altri controlli restano nel rapporto.

## Quando scade

Alla scadenza Notion rifiuta il token e flow dice «Notion rifiuta il token». Usa `bin/flow config mostra` per individuare la fonte da aggiornare.

1. In «Developer connections» apri il collegamento `flow`, rigenera il token e scegli di nuovo la scadenza.
2. Sostituisci il token nel tuo gestore dei segreti e in `FLOW_NOTION_TOKEN`, o nel file `sops` indicato da `token_sops`.
3. Aggiorna la scadenza nella voce dell'elenco dei token dei servizi (mai il valore).
4. Verifica con una chiamata vera: `bin/flow stato` legge la tabella «Lavori» da Notion e non scrive nulla.

## Per annullare

Cancella il collegamento da «Developer connections»: il token smette di valere subito.

## Da aggiornare

Quando il token esiste, aggiungi la sua voce all'elenco dei token dei servizi (nome, scopo, nascita, scadenza; mai il valore).
