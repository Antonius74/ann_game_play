# BuggyBoy + ANN Trainer

Questo progetto usa il gioco `buggyboy` esistente e aggiunge una ANN che impara a giocare via neuroevoluzione.

## Installazione e Gestione

Guida operativa completa (setup, training, testing, gestione modelli, troubleshooting):

- `INSTALLAZIONE_E_GESTIONE.md`

## Avvio rapido

1. Avvia il server statico:

```bash
npm run serve:game
```

2. Apri il gioco:

- Modalita normale: `http://localhost:8080/`
- Training ANN: `http://localhost:8080/?ann=1`
- Autoplay con modello salvato: `http://localhost:8080/?ann=play`

## Parametri training (opzionali)

Puoi regolare l'allenamento dalla query string.

Esempio:

```text
http://localhost:8080/?ann=1&pop=30&gens=25&hidden=20&difficulty=3&sim=4
```

Parametri principali:

- `pop`: popolazione (default `24`)
- `gens`: generazioni (default `18`)
- `hidden`: neuroni hidden layer (default `18`)
- `difficulty`: difficolta gioco 1-5 (default `2`)
- `sim`: step simulazione per ciclo ANN (default `3`)
- `ticks`: limite step per episodio (default `4200`)
- `stale`: stop anticipato se non progredisce (default `700`)
- `elite`: quota elite (default `0.2`)
- `mr`: mutation rate (default `0.12`)
- `ms`: mutation scale (default `0.24`)

## Come funziona

- `game.js` espone `window.BuddyBoyAI` (stato + azioni + step simulazione)
- `ai/ann-trainer.js` allena una ANN feed-forward
- il miglior modello viene salvato in `localStorage` (chiave `buddyboy_ann_best_v1`)

## ANN in Python

Se vuoi allenare la rete in Python (con commenti dettagliati nel codice):

```bash
python3 python/ann_trainer.py --mode train --url http://127.0.0.1:8080/
```

Documentazione Python completa:

- `python/README.md`

## Classifica server (opzionale)

Se vuoi anche la classifica:

```bash
npm run serve:api
```

L'ANN durante training disattiva le chiamate server per velocizzare gli episodi.
