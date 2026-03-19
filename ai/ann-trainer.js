(() => {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  const annMode = (params.get("ann") || "").toLowerCase();
  const trainingEnabled = annMode === "1" || annMode === "train";
  const autoplayOnly = annMode === "play" || params.get("autoplay") === "1";
  if (!trainingEnabled && !autoplayOnly) {
    return;
  }

  const STORAGE_KEY = "buddyboy_ann_best_v1";

  const cfg = {
    population: clampInt(params.get("pop"), 24, 8, 80),
    generations: clampInt(params.get("gens"), 18, 1, 400),
    hidden: clampInt(params.get("hidden"), 18, 4, 64),
    maxTicks: clampInt(params.get("ticks"), 4200, 600, 20000),
    simSteps: clampInt(params.get("sim"), 3, 1, 20),
    stagnationTicks: clampInt(params.get("stale"), 700, 80, 4000),
    eliteRate: clampFloat(params.get("elite"), 0.2, 0.05, 0.6),
    mutationRate: clampFloat(params.get("mr"), 0.12, 0.01, 0.95),
    mutationScale: clampFloat(params.get("ms"), 0.24, 0.01, 1.5),
    difficulty: clampInt(params.get("difficulty"), 2, 1, 5),
  };

  let statusEl = null;

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function clampInt(value, fallback, min, max) {
    const num = Number.parseInt(value, 10);
    if (!Number.isFinite(num)) return fallback;
    return clamp(num, min, max);
  }

  function clampFloat(value, fallback, min, max) {
    const num = Number(value);
    if (!Number.isFinite(num)) return fallback;
    return clamp(num, min, max);
  }

  function randomSigned(scale = 1) {
    return (Math.random() * 2 - 1) * scale;
  }

  function softSign(x) {
    return x / (1 + Math.abs(x));
  }

  function gaussian() {
    let u = 0;
    let v = 0;
    while (u === 0) u = Math.random();
    while (v === 0) v = Math.random();
    return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
  }

  function createStatusPanel() {
    const panel = document.createElement("div");
    panel.setAttribute("aria-live", "polite");
    panel.style.position = "fixed";
    panel.style.left = "12px";
    panel.style.top = "12px";
    panel.style.zIndex = "9999";
    panel.style.maxWidth = "360px";
    panel.style.padding = "10px 12px";
    panel.style.border = "1px solid rgba(120, 196, 255, 0.5)";
    panel.style.borderRadius = "10px";
    panel.style.background = "rgba(7, 20, 32, 0.85)";
    panel.style.backdropFilter = "blur(4px)";
    panel.style.color = "#d9f2ff";
    panel.style.fontFamily = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    panel.style.fontSize = "12px";
    panel.style.lineHeight = "1.4";
    document.body.appendChild(panel);
    statusEl = panel;
  }

  function setStatus(text) {
    if (!statusEl) return;
    statusEl.textContent = text;
  }

  function makeGenome(inputSize, hiddenSize, outputSize) {
    const w1 = [];
    const b1 = [];
    const w2 = [];
    const b2 = [];

    for (let h = 0; h < hiddenSize; h += 1) {
      const row = [];
      for (let i = 0; i < inputSize; i += 1) {
        row.push(randomSigned(0.7));
      }
      w1.push(row);
      b1.push(randomSigned(0.2));
    }

    for (let o = 0; o < outputSize; o += 1) {
      const row = [];
      for (let h = 0; h < hiddenSize; h += 1) {
        row.push(randomSigned(0.7));
      }
      w2.push(row);
      b2.push(randomSigned(0.2));
    }

    return { inputSize, hiddenSize, outputSize, w1, b1, w2, b2 };
  }

  function cloneGenome(genome) {
    return {
      inputSize: genome.inputSize,
      hiddenSize: genome.hiddenSize,
      outputSize: genome.outputSize,
      w1: genome.w1.map((row) => row.slice()),
      b1: genome.b1.slice(),
      w2: genome.w2.map((row) => row.slice()),
      b2: genome.b2.slice(),
    };
  }

  function forward(genome, input) {
    const hidden = new Array(genome.hiddenSize);
    for (let h = 0; h < genome.hiddenSize; h += 1) {
      const row = genome.w1[h];
      let sum = genome.b1[h];
      for (let i = 0; i < genome.inputSize; i += 1) {
        sum += row[i] * input[i];
      }
      hidden[h] = Math.tanh(sum);
    }

    const output = new Array(genome.outputSize);
    for (let o = 0; o < genome.outputSize; o += 1) {
      const row = genome.w2[o];
      let sum = genome.b2[o];
      for (let h = 0; h < genome.hiddenSize; h += 1) {
        sum += row[h] * hidden[h];
      }
      output[o] = softSign(sum);
    }
    return output;
  }

  function crossover(a, b) {
    const child = cloneGenome(a);
    for (let h = 0; h < child.hiddenSize; h += 1) {
      for (let i = 0; i < child.inputSize; i += 1) {
        child.w1[h][i] = Math.random() < 0.5 ? a.w1[h][i] : b.w1[h][i];
      }
      child.b1[h] = Math.random() < 0.5 ? a.b1[h] : b.b1[h];
    }

    for (let o = 0; o < child.outputSize; o += 1) {
      for (let h = 0; h < child.hiddenSize; h += 1) {
        child.w2[o][h] = Math.random() < 0.5 ? a.w2[o][h] : b.w2[o][h];
      }
      child.b2[o] = Math.random() < 0.5 ? a.b2[o] : b.b2[o];
    }

    return child;
  }

  function mutate(genome, mutationRate, mutationScale) {
    for (let h = 0; h < genome.hiddenSize; h += 1) {
      for (let i = 0; i < genome.inputSize; i += 1) {
        if (Math.random() < mutationRate) {
          genome.w1[h][i] += gaussian() * mutationScale;
        }
      }
      if (Math.random() < mutationRate) {
        genome.b1[h] += gaussian() * mutationScale;
      }
    }

    for (let o = 0; o < genome.outputSize; o += 1) {
      for (let h = 0; h < genome.hiddenSize; h += 1) {
        if (Math.random() < mutationRate) {
          genome.w2[o][h] += gaussian() * mutationScale;
        }
      }
      if (Math.random() < mutationRate) {
        genome.b2[o] += gaussian() * mutationScale;
      }
    }

    return genome;
  }

  function pickParent(scored) {
    const poolSize = Math.max(2, Math.floor(scored.length * 0.55));
    let best = null;
    for (let i = 0; i < 3; i += 1) {
      const candidate = scored[Math.floor(Math.random() * poolSize)];
      if (!best || candidate.fitness > best.fitness) {
        best = candidate;
      }
    }
    return best;
  }

  function computeFitness(outcome, ticks) {
    const progress = Number(outcome?.progress || 0);
    const score = Number(outcome?.score || 0);
    const energy = Number(outcome?.energy || 0);
    const worldTime = Number(outcome?.worldTime || ticks / 60);
    const winBonus = outcome?.win ? 15000 : 0;
    const lossPenalty = outcome?.lost ? 500 : 0;

    return (
      score +
      progress * 9000 +
      worldTime * 65 +
      Math.max(0, energy) * 180 +
      winBonus -
      lossPenalty
    );
  }

  function saveBestModel(genome, meta) {
    const payload = {
      version: 1,
      createdAt: new Date().toISOString(),
      genome,
      meta,
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch (_error) {
      // Ignore storage failures in restricted contexts.
    }
  }

  function loadBestModel() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || !parsed.genome) return null;
      return parsed;
    } catch (_error) {
      return null;
    }
  }

  async function waitForAiApi(maxMs = 8000) {
    const start = performance.now();
    while (!window.BuddyBoyAI) {
      if (performance.now() - start > maxMs) {
        throw new Error("BuddyBoyAI API non disponibile");
      }
      await new Promise((resolve) => setTimeout(resolve, 30));
    }
    return window.BuddyBoyAI;
  }

  async function evaluateGenome(api, genome, generation, index, total) {
    await api.startEpisode({
      difficulty: cfg.difficulty,
      manualMode: true,
      disableServerCalls: true,
      mute: true,
      playerName: `ANN G${generation}`,
    });

    let ticks = 0;
    let bestProgress = 0;
    let stale = 0;
    let lastJumpTick = -999;
    let lastAttackTick = -999;
    let lastWeaponTick = -999;

    while (!api.isDone() && ticks < cfg.maxTicks) {
      const obs = api.getObservation();
      const out = forward(genome, obs);

      const jumpNow = out[2] > 0.52 && ticks - lastJumpTick > 10;
      const attackNow = out[3] > 0.12 && ticks - lastAttackTick > 5;
      const weaponNow = out[4] > 0.92 && ticks - lastWeaponTick > 90;

      if (jumpNow) lastJumpTick = ticks;
      if (attackNow) lastAttackTick = ticks;
      if (weaponNow) lastWeaponTick = ticks;

      api.setControl({
        move: out[0],
        run: out[1] > -0.05,
        jump: jumpNow,
        attack: attackNow,
        weapon: weaponNow,
      });

      const snapshot = api.step(cfg.simSteps, 1 / 60);
      ticks += cfg.simSteps;

      if (snapshot.progress > bestProgress + 0.0005) {
        bestProgress = snapshot.progress;
        stale = 0;
      } else {
        stale += cfg.simSteps;
      }

      if (stale >= cfg.stagnationTicks && snapshot.worldTime > 2.8) {
        break;
      }
    }

    api.clearControl();
    const outcome = api.getOutcome() || api.getSnapshot();
    const fitness = computeFitness(outcome, ticks);

    setStatus(
      `ANN train | gen ${generation}/${cfg.generations} | individuo ${index + 1}/${total} | fitness ${fitness.toFixed(1)} | score ${Math.round(outcome.score || 0)} | progress ${(100 * (outcome.progress || 0)).toFixed(1)}%`
    );

    return {
      genome,
      fitness,
      outcome,
    };
  }

  async function runAutoplay(api, genome, label = "MODEL") {
    let runCount = 0;
    while (true) {
      runCount += 1;
      await api.startEpisode({
        difficulty: cfg.difficulty,
        manualMode: false,
        disableServerCalls: true,
        mute: true,
        playerName: `${label} #${runCount}`,
      });

      let tick = 0;
      let lastJumpTick = -999;
      let lastAttackTick = -999;
      let lastWeaponTick = -999;

      while (!api.isDone()) {
        const obs = api.getObservation();
        const out = forward(genome, obs);
        const jumpNow = out[2] > 0.55 && tick - lastJumpTick > 14;
        const attackNow = out[3] > 0.15 && tick - lastAttackTick > 7;
        const weaponNow = out[4] > 0.95 && tick - lastWeaponTick > 130;

        if (jumpNow) lastJumpTick = tick;
        if (attackNow) lastAttackTick = tick;
        if (weaponNow) lastWeaponTick = tick;

        api.setControl({
          move: out[0],
          run: out[1] > -0.03,
          jump: jumpNow,
          attack: attackNow,
          weapon: weaponNow,
        });

        tick += 1;
        await new Promise((resolve) => requestAnimationFrame(resolve));
      }

      const end = api.getOutcome() || api.getSnapshot();
      setStatus(
        `ANN autoplay | run ${runCount} | score ${Math.round(end.score || 0)} | progress ${(100 * (end.progress || 0)).toFixed(1)}% | win ${end.win ? "si" : "no"}`
      );
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
  }

  async function train(api) {
    const inputSize = api.observationSize;
    const outputSize = 5;
    let population = [];

    for (let i = 0; i < cfg.population; i += 1) {
      population.push(makeGenome(inputSize, cfg.hidden, outputSize));
    }

    let bestEver = null;

    for (let generation = 1; generation <= cfg.generations; generation += 1) {
      const scored = [];
      for (let i = 0; i < population.length; i += 1) {
        const result = await evaluateGenome(api, population[i], generation, i, population.length);
        scored.push(result);
        await new Promise((resolve) => setTimeout(resolve, 0));
      }

      scored.sort((a, b) => b.fitness - a.fitness);
      const best = scored[0];

      if (!bestEver || best.fitness > bestEver.fitness) {
        bestEver = {
          fitness: best.fitness,
          outcome: best.outcome,
          genome: cloneGenome(best.genome),
          generation,
        };
        saveBestModel(bestEver.genome, {
          fitness: bestEver.fitness,
          generation: bestEver.generation,
          outcome: bestEver.outcome,
        });
      }

      const eliteCount = Math.max(2, Math.floor(cfg.population * cfg.eliteRate));
      const nextPopulation = [];

      for (let i = 0; i < eliteCount; i += 1) {
        nextPopulation.push(cloneGenome(scored[i].genome));
      }

      while (nextPopulation.length < cfg.population) {
        const parentA = pickParent(scored).genome;
        const parentB = pickParent(scored).genome;
        const child = mutate(crossover(parentA, parentB), cfg.mutationRate, cfg.mutationScale);
        nextPopulation.push(child);
      }

      population = nextPopulation;

      const summary = bestEver
        ? `best-ever ${bestEver.fitness.toFixed(1)} (gen ${bestEver.generation})`
        : "best-ever n/a";
      setStatus(
        `ANN train | gen ${generation}/${cfg.generations} completata | best ${best.fitness.toFixed(1)} | ${summary}`
      );
    }

    if (!bestEver) {
      throw new Error("Training senza risultati utili");
    }

    window.BuddyBoyANN = {
      bestGenome: bestEver.genome,
      bestFitness: bestEver.fitness,
      config: cfg,
      runAutoplay: () => runAutoplay(api, bestEver.genome, "ANN"),
    };

    setStatus(
      `ANN pronto | fitness ${bestEver.fitness.toFixed(1)} | avvio autoplay...`
    );

    await runAutoplay(api, bestEver.genome, "ANN");
  }

  async function main() {
    createStatusPanel();
    setStatus("ANN: inizializzazione...");

    const api = await waitForAiApi();

    if (autoplayOnly && !trainingEnabled) {
      const saved = loadBestModel();
      if (!saved?.genome) {
        setStatus("ANN autoplay: nessun modello salvato (usa ?ann=1 prima).");
        return;
      }
      setStatus("ANN autoplay: modello salvato caricato.");
      await runAutoplay(api, saved.genome, "ANN-SAVED");
      return;
    }

    await train(api);
  }

  main().catch((error) => {
    createStatusPanel();
    const message = error && error.message ? error.message : String(error);
    setStatus(`ANN errore: ${message}`);
    // eslint-disable-next-line no-console
    console.error(error);
  });
})();
