# Token di Notion per filiera

Questi passi li fa Mattia: un agente non crea e non legge token.

## Che cosa serve

Un collegamento interno di Notion (internal integration) che vede **solo** la pagina madre «Lavori» e le sue figlie.

## Passi

1. Apri <https://www.notion.so/profile/integrations> e crea un collegamento interno nuovo.
   1. Nome: `filiera`.
   2. Spazio di lavoro: il tuo.
   3. Capacità: leggere, aggiornare e inserire contenuto. Nessuna capacità sugli utenti.
2. Apri la pagina «Lavori» in Notion. Dal menu «…» scegli «Connessioni» e aggiungi `filiera`.
   Il collegamento vede quella pagina e tutto ciò che nasce lì sotto, e nient'altro.
3. Copia il token del collegamento («Internal Integration Secret») nel tuo gestore dei segreti.
4. Fai arrivare il token agli agenti come variabile d'ambiente `FILIERA_NOTION_TOKEN`.
   Come farlo per ogni famiglia di agenti è una scelta di configurazione ancora aperta (disegno, sezione 16, punto 6).
5. Copia l'id della pagina «Lavori» (la parte finale del suo indirizzo) in `~/.config/filiera/config.toml`:

```toml
[notion]
pagina_madre = "<id della pagina>"
```

## Verifica

```sh
bin/filiera doctor
```

La riga «token di Notion» deve dire «presente». Il valore non viene mai stampato.

## Per annullare

Cancella il collegamento dalla pagina delle integrazioni: il token smette di valere subito.

## Da aggiornare

Quando il token esiste, aggiungi la sua voce all'elenco dei token dei servizi (nome, scopo, nascita, scadenza; mai il valore).
