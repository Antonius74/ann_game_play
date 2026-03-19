# Installazione e Gestione - BuggyBoy + ANN Python

Questo documento e operativo: spiega come installare, avviare, allenare (training), testare (testing/autoplay) e mantenere il progetto.

Percorsi principali:
- root progetto: `/Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy`
- trainer Python: `python/ann_trainer.py`
- modello salvato (default): `python/models/ann_python_best.json`

---

## 1) Requisiti

Servono:
- Node.js + npm (per servire il gioco)
- Python 3 (per il trainer ANN)
- Playwright + browser Chromium (controllo browser da Python)

Verifica veloce:

```bash
node -v
npm -v
python3 --version
```

---

## 2) Installazione iniziale (una volta sola)

Vai nella cartella progetto:

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
```

Installa dipendenze Python:

```bash
python3 -m pip install -r python/requirements.txt
python3 -m playwright install chromium
```

Nota:
- `requirements.txt` contiene `playwright`
- il comando `playwright install chromium` scarica il browser controllato dal trainer

---

## 3) Avvio servizi locali

### 3.1 Avvio gioco (obbligatorio)

In un terminale dedicato:

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
npm run serve:game
```

URL gioco:
- `http://127.0.0.1:8080/`

### 3.2 Avvio API classifica (opzionale)

Solo se vuoi classifica server-side:

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
npm run serve:api
```

Nota:
- durante training Python, le chiamate server classifica vengono disattivate automaticamente per velocita.

---

## 4) Training ANN Python

Apri un secondo terminale (lasciando attivo `serve:game`) e lancia:

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
python3 python/ann_trainer.py --mode train --url http://127.0.0.1:8080/
```

Cosa succede:
- crea una popolazione iniziale di reti
- valuta i candidati episodio per episodio
- evolve i pesi per generazioni
- salva il miglior modello in JSON

Output modello (default):
- `python/models/ann_python_best.json`

---

## 5) Testing (autoplay del modello)

### 5.1 Testing visivo (consigliato)

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
python3 python/ann_trainer.py --mode autoplay --url http://127.0.0.1:8080/ --headless false --autoplay-rounds 5
```

### 5.2 Testing rapido non visivo

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
python3 python/ann_trainer.py --mode autoplay --url http://127.0.0.1:8080/ --headless true --autoplay-rounds 1
```

Interpretazione base risultati:
- `score`: punti ottenuti
- `progress`: percentuale avanzamento livello
- `win`: vittoria episodio (`True`/`False`)

---

## 6) Profili pronti (comandi pratici)

### 6.1 Training veloce (debug)

```bash
python3 python/ann_trainer.py \
  --mode train \
  --url http://127.0.0.1:8080/ \
  --population 12 \
  --generations 5 \
  --hidden-size 12 \
  --sim-steps 4
```

### 6.2 Training standard (consigliato)

```bash
python3 python/ann_trainer.py \
  --mode train \
  --url http://127.0.0.1:8080/ \
  --population 24 \
  --generations 18 \
  --hidden-size 18 \
  --difficulty 2 \
  --sim-steps 3
```

### 6.3 Training intenso (piu lento)

```bash
python3 python/ann_trainer.py \
  --mode train \
  --url http://127.0.0.1:8080/ \
  --population 30 \
  --generations 25 \
  --hidden-size 24 \
  --difficulty 3 \
  --sim-steps 4
```

---

## 7) Gestione modello (save, reset, versioning)

### 7.1 Salvataggio automatico
Il trainer salva automaticamente il best model in:
- `python/models/ann_python_best.json`

### 7.2 Backup manuale modello

```bash
cp python/models/ann_python_best.json python/models/ann_python_best_backup_$(date +%Y%m%d_%H%M%S).json
```

### 7.3 Usare un path modello custom

```bash
python3 python/ann_trainer.py \
  --mode train \
  --url http://127.0.0.1:8080/ \
  --model-path python/models/exp_difficulty3_gen25.json
```

Poi in testing:

```bash
python3 python/ann_trainer.py \
  --mode autoplay \
  --url http://127.0.0.1:8080/ \
  --model-path python/models/exp_difficulty3_gen25.json \
  --headless false
```

### 7.4 Reset modello

Se vuoi ricominciare da zero:

```bash
rm -f python/models/ann_python_best.json
```

---

## 8) Gestione processi e porte

### 8.1 Chiudere servizi
- nel terminale del servizio: `Ctrl+C`

### 8.2 Se porta 8080 occupata
Avvia su porta diversa:

```bash
PORT=8081 npm run serve:game
```

Poi usa lo stesso URL nel trainer:

```bash
python3 python/ann_trainer.py --mode train --url http://127.0.0.1:8081/
```

---

## 9) Troubleshooting rapido

### Errore: Playwright non trovato

```bash
python3 -m pip install -r python/requirements.txt
python3 -m playwright install chromium
```

### Errore: BuddyBoyAI non disponibile
Controlla:
1. `npm run serve:game` attivo
2. URL corretto (`http://127.0.0.1:8080/`)
3. file `game.js` caricato correttamente

### Training troppo lento
Prova:
- riduci `--population`
- riduci `--generations`
- aumenta leggermente `--sim-steps`

### Modello non trovato in autoplay
Lancia prima training o punta `--model-path` corretto.

---

## 10) Flusso consigliato giornaliero

1. Avvia gioco: `npm run serve:game`
2. Esegui training (profilo standard)
3. Fai testing visivo (`--headless false`)
4. Se migliore, fai backup JSON modello
5. Annota parametri usati (`population`, `generations`, `difficulty`)

---

## 11) Riferimenti documentazione interna

- guida tecnica ANN completa: `python/README.md`
- trainer Python: `python/ann_trainer.py`
- README generale progetto: `README.md`
