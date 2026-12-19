# Bozza: agganci per non perdere passaggi

Domanda di Mattia (M212, 19 dicembre 2026): «potremmo per esempio fare uso di hook per evitare che certi passaggi si perdano per strada?»

## Proposta

Sì, ma pochi e solo per **ricordare**. Chi registra resta la CLI: un aggancio che scrive da solo su Notion o GitHub sarebbe un secondo attore da tenere coerente con il primo.

Il contenuto lo dà sempre la CLI; l'installazione la decide il corredo, per ogni famiglia (skill `agents-tools`: «niente setup hooks dei singoli strumenti»).

| Momento | Comando | Che cosa vede l'agente |
|---|---|---|
| Avvio della sessione | `flow doctor --breve` e `flow stato --fase implement` | I lavori in corso e ciò che è rimasto a metà |
| Fine del turno | `flow doctor --breve --repo <repository della sessione>` | Un ramo unito e non pulito, una presa senza commit |
| Dopo `gh pr merge` o `git merge` | nessun comando: una riga fissa | «Ramo unito: lancia `flow implement chiudi <owner/nome>#<N>`» |
| Prima di `git worktree add` | nessun comando: una riga fissa | «I worktree li dà `flow implement prendi`» |

## Esempio per Claude Code

Da mettere nelle impostazioni solo dopo la decisione di Mattia. `doctor --breve` esce 1 quando trova qualcosa: l'aggancio non deve bloccare, quindi il codice si ignora.

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command", "command": "flow doctor --breve || true" } ] }
    ]
  }
}
```

## Le altre famiglie

- **Codex e Antigravity**: lo stesso comando nella regola di avvio (`AGENTS.md`), come istruzione.
- **Pi**: un'estensione che lancia lo stesso comando all'avvio.

## Che cosa non fare

- Nessun aggancio che blocca un comando: un blocco sbagliato ferma il lavoro, e toglierlo chiede Mattia.
- Nessun aggancio che scrive: la scrittura resta nei comandi di fase, che si possono rilanciare.

## Da decidere

Gli agganci sono un tema delicato (regola `delega-da-designer`): due revisioni, poi la scelta di Mattia.
