# Bozza: le skill vibe e aim con flow

Le skill vive stanno in agents-kit e non sono state toccate. Qui c'è solo che cosa cambierebbe.

## vibe

| Oggi | Con flow |
|---|---|
| `atelier-ai put <id> --tipo brainstorming --titolo …` | `flow vibe apri <id> --titolo …` |
| `vibe.md` è il registro dei giri; `report.md` è l'intent | `reference.md` è il registro dei giri; `vibe.md` è il distillato (decisione di Mattia, M212) |
| I file restano in `~/vibes/brainstorming/<id>/` | L'agente li scrive in una cartella temporanea e li carica: `flow vibe registra <id> --vibe … --reference …` |
| Ripresa: `atelier-ai show <id>` | Ripresa: `flow vibe leggi <id> --documento reference` |
| A fine giro: `atelier-ai put <id>` | A fine giro: `flow vibe registra`, che non scrive se nulla è cambiato |

## aim

| Oggi | Con flow |
|---|---|
| Scheda `traguardo.md` di sei righe | `aim.md`: fatto quando, prova, vincoli, budget, onde, sequenza e parallelo (decisione di Mattia, M212) |
| `atelier-ai put <id> --stato pronta` | `flow aim registra <id> --aim aim.md` |
| La riga da incollare cita il percorso della scheda | Una issue-intento per onda: `flow aim issue <id> --repo … --onda N --titolo … --intento …` |
| `atelier-ai take` e voce di backlog | `flow implement prendi <owner/nome>#<N>` |
| `atelier-ai close` | `flow implement chiudi <owner/nome>#<N>` |

## Passaggio

1. Prima il token di Notion e una prova vera su un lavoro piccolo.
2. Poi un ramo di agents-kit con le due skill aggiornate.
3. Che cosa fare delle voci già nel registro Atelier e nel backlog di meta lo decide Mattia: questa bozza non migra nulla.
