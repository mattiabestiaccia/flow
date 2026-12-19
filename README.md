# flow

La CLI del metodo di lavoro di Mattia: `vibe` → `aim` → `implement` ⇄ `no-mistake`.

Il nome `flow` l'ha deciso Mattia il 19 dicembre 2026.

## Che cosa fa

Tiene lo stato di un lavoro mentre attraversa le quattro fasi, e fa i passaggi di fase con un comando solo:

- `vibe` e `aim` restano scritti in Notion;
- `implement` e `no-mistake` restano scritti in GitHub: issue, rami, richieste di unione, commenti;
- `doctor` trova ciò che è rimasto a metà o non registrato.

Vale per ogni famiglia di agenti (Claude, Codex, Pi, Antigravity). Non fa domande e non ha interfacce interattive.

## Stato

In costruzione, a onde. Il disegno è in [docs/disegno.md](docs/disegno.md); le onde sono le issue del repository.

## Uso

```sh
bin/flow -h
bin/flow doctor
```

Serve Python 3.11 o più recente. Nessuna dipendenza da installare.

## Prove

```sh
python3 -m unittest discover -s tests -t .
```

## Rami

- `main`: stabile.
- `develop`: integrazione. I rami di lavoro si staccano da qui e ci tornano con una richiesta di unione, dopo il gate `no-mistakes`.

## Accesso a Notion

La CLI legge il token dalla variabile d'ambiente `FLOW_NOTION_TOKEN` oppure, se `notion.token_sops` lo indica, da un file cifrato con `sops`. Non lo scrive e non lo stampa mai. Come crearlo: [docs/notion-token.md](docs/notion-token.md).
