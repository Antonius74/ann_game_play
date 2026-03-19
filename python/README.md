# Specifica Completa e Didattica della ANN Python (BuggyBoy)

Questo documento spiega **tutto** il sistema `python/ann_trainer.py` senza dare per scontato nessun termine.

Obiettivo del documento:
- spiegare il progetto in modo intuitivo (linguaggio semplice)
- spiegare il progetto in modo matematico (con formule leggibili)
- spiegare il progetto in modo programmatico (come e implementato nel codice)
- fornire una specifica che puoi usare come riferimento tecnico

Percorso file codice spiegato:
- `python/ann_trainer.py`

---

## 1) Prima di tutto: cosa stiamo costruendo

Stiamo costruendo un **agente AI** che impara a giocare BuggyBoy.

- Il gioco resta quello reale nel browser (non rifacciamo il gioco in Python).
- Python osserva lo stato del gioco.
- Python decide quali comandi inviare (muovi, corri, salta, attacca, cambia arma).
- Dopo molte prove, il modello migliora.

In termini semplici:
1. il gioco mostra una situazione
2. la rete neurale propone un'azione
3. vediamo il risultato
4. premiamo le azioni buone, penalizziamo le cattive
5. ripetiamo tante volte

---

## 2) Glossario minimo (nessuna parola lasciata implicita)

Questa sezione definisce i termini che useremo in tutto il documento.

### 2.1 Concetti generali AI

- **AI agent (agente AI)**: il "giocatore automatico".
- **ANN (Artificial Neural Network)**: modello matematico che trasforma input numerici in output numerici.
- **Feature**: un numero che descrive un pezzo di stato del gioco (es. energia, distanza nemico).
- **Observation (osservazione)**: il vettore completo di feature in un dato istante.
- **Policy**: la regola con cui, data un'osservazione, scegliamo un'azione.

### 2.2 Concetti temporali

- **Frame**: un aggiornamento grafico del gioco.
- **Tick**: un passo logico di simulazione che noi contiamo nel trainer.
- **Timestep**: sinonimo pratico di tick.
- **Episode (episodio)**: una partita dall'inizio fino a vittoria/sconfitta/stop.

### 2.3 Concetti di addestramento evolutivo

- **Population (popolazione)**: insieme di modelli candidati nella stessa generazione.
- **Genome (genoma)**: i parametri (pesi e bias) di una rete neurale candidata.
- **Generation (generazione)**: un ciclo completo valutazione + selezione + creazione nuovi candidati.
- **Fitness**: punteggio complessivo che misura quanto un candidato ha giocato bene.
- **Elite**: i candidati migliori copiati quasi identici nella generazione successiva.
- **Crossover**: mescolare parametri di due genitori per creare un figlio.
- **Mutation (mutazione)**: piccola modifica casuale ai parametri per esplorare nuove strategie.
- **Seed**: numero iniziale per il generatore casuale, utile per run piu ripetibili.

### 2.4 Concetti azioni (importantissimo)

- **Azione continua**: azione che ha intensita (es. `move=-0.7`, `move=+0.4`).
- **Azione evento**: azione che ha senso come impulso singolo (es. salto, sparo, cambio arma).
- **Spam di azioni**: inviare lo stesso evento troppe volte in pochi tick, in modo non utile o innaturale.
  - Esempio: inviare `jump=true` ogni tick puo causare comportamento caotico.
- **Cooldown**: tempo minimo da attendere prima di poter reinviare lo stesso evento.
  - Esempio: se cooldown salto = 10 tick, dopo un salto bisogna aspettare 10 tick prima del prossimo salto.

Quindi:
- "event-based con cooldown" significa: gli eventi (jump/attack/weapon) vengono controllati con un blocco temporale per evitare spam.

### 2.5 Concetti runtime/browser

- **Bridge**: interfaccia che collega Python al gioco JS (`window.BuddyBoyAI`).
- **Headless browser**: browser senza finestra grafica visibile.
- **Roundtrip**: viaggio dati Python -> browser -> Python.

---

## 3) Architettura del sistema (visione d'insieme)

Componenti:
1. **Gioco JS** (BuggyBoy): ambiente reale, fisica reale, collisioni reali.
2. **Bridge JS** (`window.BuddyBoyAI`): API per leggere stato e inviare comandi.
3. **Trainer Python** (`ann_trainer.py`): ANN + algoritmo evolutivo.
4. **File modello JSON**: salvataggio del miglior genoma.

Flusso:
1. Python apre il gioco nel browser con Playwright.
2. Python aspetta che il bridge sia pronto.
3. Python allena una popolazione di reti neurali.
4. Python salva il miglior modello su disco.
5. Opzionale: Python fa autoplay del miglior modello.

---

## 4) Contratto tecnico del bridge `window.BuddyBoyAI`

Il trainer usa queste funzioni JS:

- `startEpisode(options)`
- `getObservation()`
- `getSnapshot()`
- `getOutcome()`
- `isDone()`
- `setControl(control)`
- `clearControl()`
- `step(steps, dt)`
- proprieta `observationSize`

Significato:
- `startEpisode`: resetta/avvia una nuova partita.
- `getObservation`: legge lo stato numerico (input ANN).
- `setControl`: invia comandi al personaggio.
- `step`: fa avanzare la simulazione (in modalita manuale).
- `isDone`: dice se partita finita.
- `getOutcome`: risultato finale episodio (score, progress, win, ecc.).

---

## 5) Input della rete (observation vector)

La rete riceve un vettore numerico (dimensione `observationSize`, tipicamente 24).

### 5.1 Prime 8 feature globali

1. `progress` in [0,1]
2. `energy_ratio` in [0,1]
3. `on_ground` (0 o 1)
4. `vx_norm` in [-1,1]
5. `vy_norm` in [-1,1]
6. `attack_cooldown_norm` in [0,1]
7. `weapon_flag` (0 mail, 1 meeting)
8. `nearby_enemy_density` in [0,1]

### 5.2 Feature nemico vicino #1 (8 valori)

9. `dx_norm`
10. `dy_norm`
11. `enemy_vx_norm`
12. `enemy_vy_norm`
13. `enemy_hp_ratio`
14. `enemy_type_index`
15. `enemy_hazard_flag`
16. `enemy_airborne_flag`

### 5.3 Feature nemico vicino #2 (8 valori)

17. `dx_norm`
18. `dy_norm`
19. `enemy_vx_norm`
20. `enemy_vy_norm`
21. `enemy_hp_ratio`
22. `enemy_type_index`
23. `enemy_hazard_flag`
24. `enemy_airborne_flag`

Interpretazione intuitiva:
- Le prime feature dicono "come sto io".
- Le altre dicono "cosa fanno i nemici piu rilevanti".

---

## 6) Output della rete (azioni)

La rete produce 5 numeri:

1. `move` (continuo, -1 sinistra, +1 destra)
2. `run` (numero convertito in boolean con soglia)
3. `jump` (evento, con soglia + cooldown)
4. `attack` (evento, con soglia + cooldown)
5. `weapon` (evento, con soglia + cooldown)

Perche questa scelta:
- Movimento e una variabile continua: ha senso graduare intensita.
- Jump/attack/weapon sono impulsi discreti: hanno senso "a colpo".

---

## 7) Matematica della rete neurale (formule leggibili in LaTeX)

Notazione:
- \(I\): numero input
- \(H\): neuroni hidden
- \(O\): output (qui \(O=5\))
- \(x_i\): i-esimo input
- \(W^{(1)}, b^{(1)}\): pesi e bias layer input->hidden
- \(W^{(2)}, b^{(2)}\): pesi e bias layer hidden->output

### 7.1 Layer hidden

$$
h_j = \tanh\left(\sum_{i=1}^{I} W^{(1)}_{j,i} x_i + b^{(1)}_j\right), \quad j = 1,\dots,H
$$

Significato intuitivo:
- Ogni neurone hidden combina gli input pesati.
- Poi applica `tanh`, che comprime il risultato in [-1,1].

### 7.2 Layer output

$$
z_k = \sum_{j=1}^{H} W^{(2)}_{k,j} h_j + b^{(2)}_k, \quad k = 1,\dots,O
$$

$$
y_k = \operatorname{softsign}(z_k) = \frac{z_k}{1 + |z_k|}
$$

Significato intuitivo:
- `z_k` e il valore grezzo dell'output k.
- `softsign` lo rende stabile in [-1,1] senza tagli bruschi.

---

## 8) Matematica delle mutazioni (Box-Muller e rumore gaussiano)

Per mutare un parametro \(p\):

$$
p \leftarrow p + \epsilon, \quad \epsilon \sim \mathcal{N}(0, \sigma^2)
$$

dove \(\sigma\) corrisponde a `mutation_scale`.

Generazione di \(\epsilon\) (Box-Muller):

$$
r = \sqrt{-2\ln u}, \quad \theta = 2\pi v, \quad \epsilon = r\cos(\theta)
$$

con \(u,v\sim U(0,1)\).

Intuizione:
- molte mutazioni piccole
- poche mutazioni grandi
- ottimo compromesso esplorazione/stabilita

---

## 9) Fitness: formula completa e significato

Formula implementata:

$$
\text{fitness} = \text{score}
+ 9000 \cdot \text{progress}
+ 65 \cdot \text{worldTime}
+ 180 \cdot \max(\text{energy}, 0)
+ \text{winBonus}
- \text{lossPenalty}
$$

dove:

$$
\text{winBonus} =
\begin{cases}
15000 & \text{se win}\\
0 & \text{altrimenti}
\end{cases}
\qquad
\text{lossPenalty} =
\begin{cases}
500 & \text{se lost}\\
0 & \text{altrimenti}
\end{cases}
$$

Lettura intuitiva:
- `progress` pesa tanto: vogliamo arrivare alla fine livello.
- `score` premia combattimento utile.
- `energy` premia sopravvivenza pulita.
- `worldTime` evita strategie troppo "suicide" immediate.
- bonus vittoria spinge forte verso completamento livello.

---

## 10) Neuroevoluzione: processo passo passo

Per ogni generazione:

1. Valuta tutti i genomi (1 episodio per genoma).
2. Ordina i risultati per fitness decrescente.
3. Salva il migliore globale se migliora.
4. Copia una quota elite senza modificarla.
5. Genera nuovi figli con crossover + mutazione.
6. Ripeti.

### 10.1 Selezione parentale (tournament)
- Considera top ~55% popolazione.
- Estrae 3 candidati casuali in quel sottoinsieme.
- Sceglie il migliore dei 3.

Perche funziona:
- mantiene pressione verso candidati forti
- ma non sempre sceglie il top assoluto
- conserva diversita

---

## 11) Eventi, spam e cooldown (spiegazione didattica completa)

### 11.1 Cosa e un evento nel nostro contesto
Un evento e un comando impulsivo che ha senso in un istante:
- salto
- attacco
- cambio arma

### 11.2 Cosa significa spam
Spam = inviare lo stesso evento in modo eccessivo e continuo.
Esempio:
- ogni tick `jump=true`
- il personaggio prova a saltare continuamente
- comportamento inefficiente e instabile

### 11.3 Cosa e cooldown
Cooldown = numero minimo di tick da attendere prima di riattivare quell'evento.

Esempio salto:
- salto al tick 100
- cooldown salto = 10
- il prossimo salto e permesso solo dopo tick 110

### 11.4 Beneficio pratico
- comandi piu "umani" e puliti
- meno rumore di controllo
- migliore apprendimento

---

## 12) Modalita di simulazione

### 12.1 Training (manual mode)
- `manual_mode=True`
- Python decide e poi avanza la simulazione con `step()`

Vantaggio:
- controllo preciso del numero di step
- ripetibilita migliore

### 12.2 Autoplay (real-time mode)
- `manual_mode=False`
- il gioco avanza con il loop normale del browser
- Python aggiorna i comandi periodicamente

Vantaggio:
- visione naturale della performance del modello

---

## 13) Specifica completa del codice, funzione per funzione

In questa sezione non tralasciamo nulla.
Per ogni blocco: scopo, input, output, logica interna, nota matematica.

## 13.1 `TrainConfig` (dataclass)

Scopo:
- contenere tutti gli iperparametri in un unico oggetto.

Campi:
- `population`: numero candidati per generazione
- `generations`: numero generazioni
- `hidden_size`: neuroni hidden
- `max_ticks`: limite step per episodio
- `sim_steps`: step gioco avanzati a ogni iterazione policy
- `stagnation_ticks`: soglia stop anticipato se nessun progresso
- `elite_rate`: quota elite
- `mutation_rate`: probabilita mutazione per parametro
- `mutation_scale`: intensita mutazione
- `difficulty`: difficolta gioco (1..5)
- `seed`: seed random

## 13.2 `Genome` (dataclass)

Scopo:
- rappresentare una rete neurale completa candidata.

Contenuto:
- `input_size`, `hidden_size`, `output_size`
- `w1`, `b1`, `w2`, `b2`

Proprieta:
- serializzabile in JSON
- modificabile da mutazione

## 13.3 `EvalResult` (dataclass)

Scopo:
- rappresentare il risultato di valutazione di un genoma.

Campi:
- `genome`
- `fitness`
- `outcome`

## 13.4 `clamp(value, low, high)`

Scopo:
- impedire valori fuori range.

Uso:
- sanitizzazione argomenti CLI
- controllo output azioni

## 13.5 `softsign(x)`

Scopo:
- attivazione output stabile in [-1,1].

Perche non output lineare puro:
- output non limitato puo generare comandi troppo estremi.

## 13.6 `gaussian(rng)`

Scopo:
- generare rumore normale per mutazioni.

Metodo:
- Box-Muller.

## 13.7 `create_random_genome(...)`

Scopo:
- inizializzare un individuo casuale.

Passi interni:
1. crea `w1` e `b1`
2. crea `w2` e `b2`
3. ritorna `Genome`

## 13.8 `clone_genome(genome)`

Scopo:
- copia profonda del genoma.

Perche necessaria:
- evitare che mutazioni su un figlio alterino il genitore.

## 13.9 `forward(genome, observation)`

Scopo:
- trasformare osservazione in output azioni ANN.

Input:
- `genome`
- `observation` (lista float)

Output:
- lista 5 float in [-1,1]

Passi:
1. calcolo hidden con `tanh`
2. calcolo output grezzo
3. compressione output con `softsign`

## 13.10 `crossover(rng, parent_a, parent_b)`

Scopo:
- creare figlio mescolando parametri dei due genitori.

Dettaglio:
- ogni parametro viene scelto da A o B con probabilita 0.5.

## 13.11 `mutate(rng, genome, mutation_rate, mutation_scale)`

Scopo:
- introdurre variabilita genetica.

Dettaglio:
- per ogni peso/bias:
  - con probabilita `mutation_rate`
  - aggiunge rumore gaussiano con scala `mutation_scale`

## 13.12 `pick_parent(rng, scored)`

Scopo:
- scegliere un genitore dalla popolazione ordinata.

Dettaglio:
- restringe al top 55%
- torneo a 3
- prende il migliore del torneo

## 13.13 `compute_fitness(outcome, ticks)`

Scopo:
- convertire una partita in un singolo punteggio.

Input:
- `outcome` con `progress`, `score`, `energy`, `worldTime`, `win`, `lost`
- `ticks`

Output:
- fitness float

## 13.14 `save_model(path, genome, metadata)`

Scopo:
- salvare best model in JSON.

Output file include:
- versione
- timestamp
- parametri ANN
- metadati training

## 13.15 `load_model(path)`

Scopo:
- caricare modello JSON in memoria.

Output:
- `Genome`
- `metadata`

## 13.16 Classe `BuddyBoyBridge`

Scopo:
- astrarre chiamate Playwright/JS in metodi Python leggibili.

Metodi principali:
- `wait_ready`: attende bridge JS
- `get_observation_size`: legge dimensione input
- `start_episode`: avvia episodio
- `get_observation`: legge stato
- `set_control`: invia controllo
- `step`: set_control + avanzamento simulazione in un roundtrip
- `is_done/get_outcome/get_snapshot/clear_control`

Perche `step` combina due operazioni:
- riduce overhead Python<->JS
- migliora throughput training

## 13.17 `decode_actions(...)`

Scopo:
- convertire output continui in comandi pratici col sistema di cooldown.

Input:
- output ANN
- tick corrente
- ultimo tick di jump/attack/weapon
- soglie e cooldown

Output:
- dizionario `control`
- ultimi tick aggiornati

Regola base:
- un evento parte solo se supera soglia e cooldown scaduto.

## 13.18 `evaluate_genome(...)`

Scopo:
- misurare la qualita di un singolo genoma.

Flusso interno:
1. avvia episodio manuale
2. loop fino a fine episodio o stop
3. observation -> forward -> decode_actions -> step
4. aggiornamento contatori stagnazione
5. stop anticipato se bloccato
6. calcolo fitness
7. ritorno `EvalResult`

### 13.18.1 Stop anticipato per stagnazione (spiegato semplice)
Se per tanti tick non c'e progresso reale, continuiamo a consumare tempo senza imparare nulla.
Per questo interrompiamo quell'episodio e passiamo al prossimo candidato.

## 13.19 `train_with_neuroevolution(...)`

Scopo:
- orchestrare tutte le generazioni.

Per generazione:
1. valuta tutti
2. ordina per fitness
3. aggiorna best_ever
4. salva modello se migliora
5. costruisce nuova popolazione

## 13.20 `run_autoplay(...)`

Scopo:
- far giocare il modello gia addestrato.

Dettaglio:
- avvio episodio in real-time
- loop observation -> forward -> decode -> set_control
- stampa risultato a fine run

## 13.21 `parse_args()`

Scopo:
- definire l'interfaccia CLI e i parametri disponibili.

## 13.22 `main()`

Scopo:
- entrypoint completo del programma.

Passi:
1. parsing argomenti
2. verifica Playwright
3. costruzione config
4. avvio browser e pagina
5. inizializzazione bridge
6. branch train/autoplay
7. chiusura risorse

---

## 14) Parametri CLI spiegati uno per uno

### 14.1 Parametri generali

- `--mode`: `train` o `autoplay`.
- `--url`: indirizzo del gioco.
- `--headless`: `true` (senza finestra) o `false` (con finestra).
- `--difficulty`: difficolta 1..5.
- `--model-path`: file JSON modello.

### 14.2 Parametri training

- `--population`: quanti candidati per generazione.
- `--generations`: quante generazioni totali.
- `--hidden-size`: neuroni layer nascosto.
- `--max-ticks`: durata massima episodio.
- `--sim-steps`: avanzamento simulazione per ciclo decisionale.
- `--stagnation-ticks`: soglia stop se non avanza.
- `--elite-rate`: percentuale elite.
- `--mutation-rate`: probabilita mutazione parametro.
- `--mutation-scale`: ampiezza mutazione.
- `--seed`: seed random.
- `--autoplay-after-train`: autoplay automatico dopo training.

### 14.3 Parametri autoplay

- `--autoplay-rounds`: numero partite autoplay.
- `--poll-interval`: intervallo tra invii controllo (secondi).

---

## 15) Formato file modello (`ann_python_best.json`)

Struttura:

- `version`
- `saved_at`
- `genome`
  - `input_size`
  - `hidden_size`
  - `output_size`
  - `w1`
  - `b1`
  - `w2`
  - `b2`
- `metadata`
  - `best_fitness`
  - `best_generation`
  - `best_outcome`
  - `train_config`

---

## 16) Esecuzione passo passo (operativa)

### 16.1 Avvio gioco

```bash
cd /Users/antoniolatela/Documents/tetris/ann_gaming/buggyboy
npm run serve:game
```

### 16.2 Installazione dipendenze Python

```bash
python3 -m pip install -r python/requirements.txt
python3 -m playwright install chromium
```

### 16.3 Training base

```bash
python3 python/ann_trainer.py --mode train --url http://127.0.0.1:8080/
```

### 16.4 Training piu intenso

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

### 16.5 Autoplay

```bash
python3 python/ann_trainer.py --mode autoplay --url http://127.0.0.1:8080/ --headless false
```

---

## 17) Lettura log e interpretazione

Esempio training:
- `gen 3/18 | ind 7/24 | fitness 8123.4 | score 950 | progress 48.2%`

Significa:
- generazione 3 su 18
- individuo 7 su 24
- fitness totale 8123.4
- score episodio 950
- avanzamento livello 48.2%

Esempio autoplay:
- `run 2/3 | score 2100 | progress 86.1% | win True`

---

## 18) Complessita, limiti, trade-off

### 18.1 Complessita
Costo grosso modo proporzionale a:
- generazioni
- popolazione
- tick medi per episodio
- costo roundtrip browser

### 18.2 Collo di bottiglia
Nel setup attuale, spesso il collo di bottiglia e la comunicazione Python<->browser, non il forward ANN.

### 18.3 Perche non usare subito PyTorch
Qui l'obiettivo e chiarezza totale del processo.
La rete e semplice e leggibile al 100%.

---

## 19) Debug: problemi comuni e soluzioni

- Errore Playwright mancante:
  - installa `python/requirements.txt`
  - poi `python3 -m playwright install chromium`

- Bridge non trovato:
  - verifica che il gioco sia raggiungibile su URL giusto
  - verifica che `game.js` esponga `window.BuddyBoyAI`

- Training lento:
  - riduci `population`
  - riduci `generations`
  - aumenta `sim-steps` con cautela

- Nessun file modello:
  - verifica permessi cartella `python/models`
  - controlla crash prima del salvataggio

---

## 20) Checklist di verifica (documento + codice)

Questa checklist serve a verificare che nulla sia implicito.

1. Tutti i termini critici sono definiti nel glossario.
2. `cooldown` e `spam` sono spiegati con esempi pratici.
3. Le formule ANN sono in blocchi LaTeX leggibili.
4. La formula fitness e in LaTeX leggibile.
5. Ogni funzione del trainer ha una sezione esplicativa dedicata.
6. Esiste una guida operativa completa da zero a autoplay.

---

## 21) Appendice A: esempio numerico completo (prima intuitivo, poi matematico)

Questa appendice mostra un esempio completo "a mano" con numeri reali.

Importante:
- il trainer reale usa in genere 24 input, 18 hidden, 5 output
- per leggere bene i passaggi, qui usiamo prima una rete ridotta 4->3->5
- poi mostriamo come la stessa logica si estende 24->18->5

---

### 21.1 Lettura intuitiva dell esempio

Immagina questo stato semplificato del gioco:
- il personaggio e a meta livello
- l energia e alta
- sta gia correndo verso destra
- c e un nemico vicino davanti

La rete deve decidere:
- continuare a muoversi a destra?
- correre?
- saltare ora oppure no?
- attaccare ora oppure no?
- cambiare arma oppure no?

La rete non "ragiona con parole".
Riceve numeri in input e produce numeri in output.
Poi il codice converte quei numeri in azioni.

---

### 21.2 Setup numerico didattico (rete piccola 4->3->5)

Definiamo:
- input: \(I=4\)
- hidden: \(H=3\)
- output: \(O=5\)

Input osservazione (normalizzati):

$$
x = [x_1, x_2, x_3, x_4] = [0.60, 0.80, 1.00, 0.25]
$$

Che cosa significa "normalizzati" in modo semplice:
- vuol dire che i numeri sono stati trasformati in scale comparabili (tipicamente [0,1] oppure [-1,1]).
- senza normalizzazione, una feature con valori grandi (es. 1000) dominerebbe altre feature piccole (es. 0.2).
- con normalizzazione, ogni feature contribuisce in modo piu equilibrato.

Esempio intuitivo:
- se `energia` fosse in [0,10] e `velocita` in [0,300], la velocita avrebbe numeri molto piu grandi.
- portando entrambe in [0,1], la rete le confronta meglio.

Esempio matematico classico (min-max):

$$
x_{norm} = \frac{x - x_{min}}{x_{max} - x_{min}}
$$

Interpretazione intuitiva possibile:
- \(x_1=0.60\): progresso medio-alto
- \(x_2=0.80\): energia buona
- \(x_3=1.00\): on_ground vero
- \(x_4=0.25\): pressione nemici moderata

### 21.2.1 Come leggere i simboli della matrice (nessuna notazione implicita)

Regola generale:
- una **matrice** e una tabella di numeri (righe x colonne)
- un **vettore** e una lista ordinata di numeri

Nel nostro esempio:
- \(x\) e un vettore con 4 elementi -> dimensione \(4\)
- \(W^{(1)}\) collega input->hidden, quindi ha forma \(3 \times 4\)
  - 3 righe: una per ogni neurone hidden
  - 4 colonne: una per ogni input
- \(b^{(1)}\) ha 3 elementi (uno per neurone hidden)

Come leggere \(W^{(1)}_{j,i}\):
- \(j\) indica **quale neurone hidden** stiamo calcolando
- \(i\) indica **quale input** stiamo pesando
- quindi \(W^{(1)}_{j,i}\) e il "peso" dall input \(i\) al neurone hidden \(j\)

Come leggere la sintassi LaTeX della matrice:
- `&` separa le colonne
- `\\` va a capo e passa alla riga successiva
- `\begin{bmatrix} ... \end{bmatrix}` disegna la matrice con parentesi quadre

Pesi layer 1 (input->hidden):

$$
W^{(1)} =
\begin{bmatrix}
0.20 & -0.40 & 0.70 & 0.10 \\
-0.10 & 0.30 & 0.20 & -0.50 \\
0.60 & 0.10 & -0.30 & 0.40
\end{bmatrix}
$$

Versione equivalente in formato lista (fallback se il renderer matematico non supporta la matrice):
- riga 1: `[0.20, -0.40, 0.70, 0.10]`
- riga 2: `[-0.10, 0.30, 0.20, -0.50]`
- riga 3: `[0.60, 0.10, -0.30, 0.40]`

Bias layer 1:

$$
b^{(1)} = [0.05, -0.02, 0.10]
$$

Pesi layer 2 (hidden->output):

$$
W^{(2)} =
\begin{bmatrix}
0.50 & -0.20 & 0.10 \\
0.30 & 0.40 & -0.10 \\
0.20 & 0.10 & 0.60 \\
-0.40 & 0.30 & 0.20 \\
0.10 & -0.50 & 0.40
\end{bmatrix}
$$

Versione equivalente in formato lista (fallback se il renderer matematico non supporta la matrice):
- riga 1: `[0.50, -0.20, 0.10]`
- riga 2: `[0.30, 0.40, -0.10]`
- riga 3: `[0.20, 0.10, 0.60]`
- riga 4: `[-0.40, 0.30, 0.20]`
- riga 5: `[0.10, -0.50, 0.40]`

Bias layer 2:

$$
b^{(2)} = [0.00, 0.05, -0.03, 0.02, -0.01]
$$

---

### 21.3 Calcolo hidden step-by-step (matematica esplicita)

Formula hidden:

$$
h_j = \tanh\left(\sum_{i=1}^{I} W^{(1)}_{j,i}x_i + b^{(1)}_j\right)
$$

#### Neurone hidden 1

Pre-attivazione:

$$
a_1 = 0.20\cdot0.60 + (-0.40)\cdot0.80 + 0.70\cdot1.00 + 0.10\cdot0.25 + 0.05
$$

$$
a_1 = 0.12 - 0.32 + 0.70 + 0.025 + 0.05 = 0.575
$$

Attivazione:

$$
h_1 = \tanh(0.575) \approx 0.519
$$

#### Neurone hidden 2

Pre-attivazione:

$$
a_2 = (-0.10)\cdot0.60 + 0.30\cdot0.80 + 0.20\cdot1.00 + (-0.50)\cdot0.25 - 0.02
$$

$$
a_2 = -0.06 + 0.24 + 0.20 - 0.125 - 0.02 = 0.235
$$

Attivazione:

$$
h_2 = \tanh(0.235) \approx 0.231
$$

#### Neurone hidden 3

Pre-attivazione:

$$
a_3 = 0.60\cdot0.60 + 0.10\cdot0.80 + (-0.30)\cdot1.00 + 0.40\cdot0.25 + 0.10
$$

$$
a_3 = 0.36 + 0.08 - 0.30 + 0.10 + 0.10 = 0.34
$$

Attivazione:

$$
h_3 = \tanh(0.34) \approx 0.328
$$

Quindi:

$$
h = [0.519, 0.231, 0.328]
$$

---

### 21.4 Calcolo output step-by-step (matematica esplicita)

Formula output grezzo:

$$
z_k = \sum_{j=1}^{H} W^{(2)}_{k,j}h_j + b^{(2)}_k
$$

Compressione output:

$$
y_k = \frac{z_k}{1+|z_k|}
$$

#### Output 1 (move)

$$
z_1 = 0.50\cdot0.519 + (-0.20)\cdot0.231 + 0.10\cdot0.328 + 0.00
$$

$$
z_1 = 0.2595 - 0.0462 + 0.0328 = 0.2461
$$

$$
y_1 = \frac{0.2461}{1+0.2461} \approx 0.1975
$$

#### Output 2 (run)

$$
z_2 = 0.30\cdot0.519 + 0.40\cdot0.231 + (-0.10)\cdot0.328 + 0.05
$$

$$
z_2 = 0.1557 + 0.0924 - 0.0328 + 0.05 = 0.2653
$$

$$
y_2 = \frac{0.2653}{1+0.2653} \approx 0.2097
$$

#### Output 3 (jump)

$$
z_3 = 0.20\cdot0.519 + 0.10\cdot0.231 + 0.60\cdot0.328 - 0.03
$$

$$
z_3 = 0.1038 + 0.0231 + 0.1968 - 0.03 = 0.2937
$$

$$
y_3 = \frac{0.2937}{1+0.2937} \approx 0.2270
$$

#### Output 4 (attack)

$$
z_4 = (-0.40)\cdot0.519 + 0.30\cdot0.231 + 0.20\cdot0.328 + 0.02
$$

$$
z_4 = -0.2076 + 0.0693 + 0.0656 + 0.02 = -0.0527
$$

$$
y_4 = \frac{-0.0527}{1+0.0527} \approx -0.0501
$$

#### Output 5 (weapon)

$$
z_5 = 0.10\cdot0.519 + (-0.50)\cdot0.231 + 0.40\cdot0.328 - 0.01
$$

$$
z_5 = 0.0519 - 0.1155 + 0.1312 - 0.01 = 0.0576
$$

$$
y_5 = \frac{0.0576}{1+0.0576} \approx 0.0545
$$

Output finale ANN:

$$
y \approx [0.1975, 0.2097, 0.2270, -0.0501, 0.0545]
$$

---

### 21.5 Dal numero all azione (decoding con soglie e cooldown)

Regole (training mode, nel codice):
- `move = y1` (clampato in [-1,1])
- `run = (y2 > -0.05)`
- `jump = (y3 > 0.52)` e cooldown jump rispettato
- `attack = (y4 > 0.12)` e cooldown attack rispettato
- `weapon = (y5 > 0.92)` e cooldown weapon rispettato

Con i numeri calcolati:
- `move = +0.1975` -> movimento leggero a destra
- `run = (0.2097 > -0.05)` -> `True`
- `jump = (0.2270 > 0.52)` -> `False`
- `attack = (-0.0501 > 0.12)` -> `False`
- `weapon = (0.0545 > 0.92)` -> `False`

Decisione intuitiva:
- continua ad avanzare a destra correndo
- niente salto e niente attacco in questo istante

---

### 21.6 Esempio cooldown su piu tick (tabella concreta)

Supponi:
- `jump_threshold = 0.52`
- `jump_cooldown = 10 tick`
- ultimo salto eseguito al tick 100

Caso:
- al tick 104 l output jump vale `0.80` (soglia superata)
- al tick 111 l output jump vale `0.80` (soglia superata)

Valutazione:

| Tick | Output jump | Soglia superata? | Cooldown scaduto? | Jump eseguito? |
|---|---:|---|---|---|
| 104 | 0.80 | Si | No (104-100=4 < 10) | No |
| 111 | 0.80 | Si | Si (111-100=11 >= 10) | Si |

Questo e il cuore del concetto "evento con cooldown":
anche se la rete chiede jump, il sistema protegge da spam.

---

### 21.7 Dal caso didattico al caso reale 24->18->5

Nel trainer reale:
- \(I=24\)
- \(H=18\)
- \(O=5\)

Le formule sono identiche, cambia solo la dimensione delle somme:

$$
h_j = \tanh\left(\sum_{i=1}^{24} W^{(1)}_{j,i}x_i + b^{(1)}_j\right), \quad j=1,\dots,18
$$

$$
z_k = \sum_{j=1}^{18} W^{(2)}_{k,j}h_j + b^{(2)}_k, \quad k=1,\dots,5
$$

$$
y_k = \frac{z_k}{1+|z_k|}
$$

Quindi la differenza non e concettuale, e solo "scala" (piu input e piu neuroni).

---

## 22) Appendice B: esempio numerico di crossover e mutazione

### 22.1 Crossover (singolo parametro)

Due genitori:
- padre A: peso `0.42`
- padre B: peso `-0.15`

Con crossover uniforme:
- si tira una moneta
- se testa -> figlio prende `0.42`
- se croce -> figlio prende `-0.15`

### 22.2 Mutazione (singolo parametro)

Supponi:
- parametro iniziale `p = 0.42`
- `mutation_rate = 0.12`
- estrazione Bernoulli -> muta (evento positivo)
- rumore gaussiano estratto: `epsilon = -0.07`

Aggiornamento:

$$
p' = p + \epsilon = 0.42 + (-0.07) = 0.35
$$

Interpretazione intuitiva:
- il parametro si sposta di poco
- il comportamento del modello puo cambiare in modo graduale

---

## 23) Appendice C: mini validazione manuale (sanity checks)

Questi check aiutano a verificare che il codice faccia quello che pensiamo.

### 23.1 Check forward
- se tutti i pesi e bias sono zero
- allora tutti gli output devono essere zero

Perche:
- somme lineari zero
- `tanh(0)=0`
- `softsign(0)=0`

### 23.2 Check decode azioni
- se `y3` supera soglia ma cooldown non scaduto
- `jump` deve restare `False`

### 23.3 Check mutazione
- con `mutation_rate=0`
- nessun parametro deve cambiare

### 23.4 Check serializzazione
- salva modello JSON
- ricarica modello
- i tensori devono coincidere valore per valore

---

## 24) Chiusura della specifica

Con questa appendice hai:
- lettura intuitiva concreta
- calcolo matematico completo passo-passo
- collegamento preciso tra numeri e comportamento runtime
- ponte diretto tra esempio didattico ridotto e rete reale del progetto

Se vuoi, nel prossimo step aggiungo una **Appendice D** con un episodio completo multi-step (10-20 tick) dove tracciamo:
- osservazioni reali sintetiche
- output ANN a ogni tick
- decisioni finali dopo cooldown
- fitness parziale cumulata step-by-step
