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
4. Fai arrivare il token agli agenti come variabile d'ambiente `FLOW_NOTION_TOKEN`.
   Come farlo per ogni famiglia di agenti è una scelta di configurazione ancora aperta (disegno, sezione 16, punto 6).
5. Copia l'id della pagina «Lavori» (la parte finale del suo indirizzo) in `~/.config/flow/config.toml`:

```toml
[notion]
pagina_madre = "<id della pagina>"
```

6. Crea la tabella «Lavori» sotto la pagina madre, una volta sola: `bin/flow notion prepara`.
   Si può rilanciare: se la tabella c'è già, non cambia nulla.

## Verifica

```sh
bin/flow doctor
```

La riga «token di Notion» deve dire «presente». Il valore non viene mai stampato.

## Quando scade

Alla scadenza Notion rifiuta il token e flow dice «Notion rifiuta il token».

1. In «Developer connections» apri il collegamento `flow`, rigenera il token e scegli di nuovo la scadenza.
2. Sostituisci il token nel tuo gestore dei segreti e in `FLOW_NOTION_TOKEN`.
3. Aggiorna la scadenza nella voce dell'elenco dei token dei servizi (mai il valore).
4. Verifica con una chiamata vera: `bin/flow stato` legge la tabella «Lavori» da Notion e non scrive nulla.
   `bin/flow doctor` non basta: dice «presente» anche con un token scaduto.

## Per annullare

Cancella il collegamento da «Developer connections»: il token smette di valere subito.

## Da aggiornare

Quando il token esiste, aggiungi la sua voce all'elenco dei token dei servizi (nome, scopo, nascita, scadenza; mai il valore).
