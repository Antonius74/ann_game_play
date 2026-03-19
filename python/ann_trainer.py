#!/usr/bin/env python3
"""
ANN trainer in Python for BuggyBoy.

This script controls the existing browser game through `window.BuddyBoyAI`.
It does NOT reimplement physics/game rules in Python: it uses the real game engine.

Main phases implemented in code:
1) Open the game in a browser (Playwright).
2) Read observations from the game.
3) Run a feed-forward ANN to choose actions.
4) Evaluate many ANN candidates (genomes).
5) Evolve ANN weights with neuroevolution (elite + crossover + mutation).
6) Save the best model to JSON.
7) Optional autoplay with the saved model.

Usage examples:
- Train:
  python3 python/ann_trainer.py --mode train --url http://127.0.0.1:8080/ --generations 20 --population 28

- Autoplay using a trained model:
  python3 python/ann_trainer.py --mode autoplay --url http://127.0.0.1:8080/ --headless false
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# NOTE:
# Import Playwright lazily/fail-soft so the script can still be inspected/compiled
# even when Playwright is not installed yet.
try:
    from playwright.sync_api import Page, sync_playwright
except Exception:  # pragma: no cover - runtime dependency check only
    Page = Any  # type: ignore
    sync_playwright = None  # type: ignore


# ------------------------------
# Configuration data structures
# ------------------------------


@dataclass
class TrainConfig:
    """Hyperparameters that control the neuroevolution process."""

    population: int = 48
    generations: int = 36
    hidden_size: int = 36
    max_ticks: int = 4200
    sim_steps: int = 3
    stagnation_ticks: int = 700
    elite_rate: float = 0.2
    mutation_rate: float = 0.12
    mutation_scale: float = 0.24
    difficulty: int = 2
    seed: int = 42


@dataclass
class Genome:
    """
    A simple 1-hidden-layer feed-forward neural network.

    Shapes:
    - w1: [hidden_size][input_size]
    - b1: [hidden_size]
    - w2: [output_size][hidden_size]
    - b2: [output_size]
    """

    input_size: int
    hidden_size: int
    output_size: int
    w1: List[List[float]]
    b1: List[float]
    w2: List[List[float]]
    b2: List[float]


@dataclass
class EvalResult:
    """Result of one episode evaluation for one genome."""

    genome: Genome
    fitness: float
    outcome: Dict[str, Any]


# ---------------------------------
# Utility math + random helper funcs
# ---------------------------------


def clamp(value: float, low: float, high: float) -> float:
    """Clamp a float inside [low, high]."""
    return max(low, min(high, value))


def softsign(x: float) -> float:
    """Smooth bounded activation in [-1, 1]."""
    return x / (1.0 + abs(x))


def gaussian(rng: random.Random) -> float:
    """Generate Gaussian noise using Box-Muller."""
    # Avoid zero in log().
    u = 0.0
    v = 0.0
    while u == 0.0:
        u = rng.random()
    while v == 0.0:
        v = rng.random()
    return math.sqrt(-2.0 * math.log(u)) * math.cos(2.0 * math.pi * v)


# -------------------------------
# ANN creation / inference methods
# -------------------------------


def create_random_genome(
    rng: random.Random,
    input_size: int,
    hidden_size: int,
    output_size: int,
) -> Genome:
    """
    Create a random ANN candidate.

    Initialization ranges are intentionally small/moderate to avoid very unstable
    outputs in early generations.
    """
    w1: List[List[float]] = []
    b1: List[float] = []
    w2: List[List[float]] = []
    b2: List[float] = []

    for _ in range(hidden_size):
        row = [rng.uniform(-0.7, 0.7) for _ in range(input_size)]
        w1.append(row)
        b1.append(rng.uniform(-0.2, 0.2))

    for _ in range(output_size):
        row = [rng.uniform(-0.7, 0.7) for _ in range(hidden_size)]
        w2.append(row)
        b2.append(rng.uniform(-0.2, 0.2))

    return Genome(
        input_size=input_size,
        hidden_size=hidden_size,
        output_size=output_size,
        w1=w1,
        b1=b1,
        w2=w2,
        b2=b2,
    )


def clone_genome(genome: Genome) -> Genome:
    """Deep-copy a genome so mutations do not affect the original."""
    return Genome(
        input_size=genome.input_size,
        hidden_size=genome.hidden_size,
        output_size=genome.output_size,
        w1=[row[:] for row in genome.w1],
        b1=genome.b1[:],
        w2=[row[:] for row in genome.w2],
        b2=genome.b2[:],
    )


def forward(genome: Genome, observation: List[float]) -> List[float]:
    """
    Forward pass of the ANN:
    - hidden layer uses tanh
    - output layer uses softsign

    Output mapping used by this project:
    - out[0]: move direction (-1 left, +1 right)
    - out[1]: run preference
    - out[2]: jump trigger signal
    - out[3]: attack trigger signal
    - out[4]: switch weapon signal
    """
    hidden: List[float] = [0.0] * genome.hidden_size

    for h in range(genome.hidden_size):
        acc = genome.b1[h]
        row = genome.w1[h]
        for i in range(genome.input_size):
            acc += row[i] * observation[i]
        hidden[h] = math.tanh(acc)

    output: List[float] = [0.0] * genome.output_size
    for o in range(genome.output_size):
        acc = genome.b2[o]
        row = genome.w2[o]
        for h in range(genome.hidden_size):
            acc += row[h] * hidden[h]
        output[o] = softsign(acc)

    return output


# -----------------------------------
# Evolution operators (GA style setup)
# -----------------------------------


def crossover(rng: random.Random, parent_a: Genome, parent_b: Genome) -> Genome:
    """
    Uniform crossover:
    each weight/bias is independently inherited from parent A or B.
    """
    child = clone_genome(parent_a)

    for h in range(child.hidden_size):
        for i in range(child.input_size):
            child.w1[h][i] = parent_a.w1[h][i] if rng.random() < 0.5 else parent_b.w1[h][i]
        child.b1[h] = parent_a.b1[h] if rng.random() < 0.5 else parent_b.b1[h]

    for o in range(child.output_size):
        for h in range(child.hidden_size):
            child.w2[o][h] = parent_a.w2[o][h] if rng.random() < 0.5 else parent_b.w2[o][h]
        child.b2[o] = parent_a.b2[o] if rng.random() < 0.5 else parent_b.b2[o]

    return child


def mutate(rng: random.Random, genome: Genome, mutation_rate: float, mutation_scale: float) -> Genome:
    """
    Mutate a genome in-place using Gaussian perturbations.

    mutation_rate: probability to mutate each parameter.
    mutation_scale: standard magnitude of the mutation.
    """
    for h in range(genome.hidden_size):
        for i in range(genome.input_size):
            if rng.random() < mutation_rate:
                genome.w1[h][i] += gaussian(rng) * mutation_scale
        if rng.random() < mutation_rate:
            genome.b1[h] += gaussian(rng) * mutation_scale

    for o in range(genome.output_size):
        for h in range(genome.hidden_size):
            if rng.random() < mutation_rate:
                genome.w2[o][h] += gaussian(rng) * mutation_scale
        if rng.random() < mutation_rate:
            genome.b2[o] += gaussian(rng) * mutation_scale

    return genome


def pick_parent(rng: random.Random, scored: List[EvalResult]) -> EvalResult:
    """
    Tournament selection biased toward top performers.

    Strategy:
    - consider only top ~55% candidates
    - run 3-way tournament
    """
    pool_size = max(2, int(len(scored) * 0.55))
    best = None
    for _ in range(3):
        candidate = scored[rng.randrange(pool_size)]
        if best is None or candidate.fitness > best.fitness:
            best = candidate
    assert best is not None
    return best


# ------------------------------------------
# Fitness / model persistence helper methods
# ------------------------------------------


def compute_fitness(outcome: Dict[str, Any], ticks: int) -> float:
    """
    Reward shaping used in this project.

    What we reward:
    - score points
    - horizontal progress toward finish
    - survival time
    - remaining energy
    - large bonus for win

    What we penalize:
    - loss event
    """
    progress = float(outcome.get("progress", 0.0) or 0.0)
    score = float(outcome.get("score", 0.0) or 0.0)
    energy = float(outcome.get("energy", 0.0) or 0.0)
    world_time = float(outcome.get("worldTime", ticks / 60.0) or ticks / 60.0)
    win_bonus = 15000.0 if outcome.get("win") else 0.0
    loss_penalty = 500.0 if outcome.get("lost") else 0.0

    return (
        score
        + progress * 9000.0
        + world_time * 65.0
        + max(0.0, energy) * 180.0
        + win_bonus
        - loss_penalty
    )


def save_model(path: Path, genome: Genome, metadata: Dict[str, Any]) -> None:
    """Persist the best model as JSON for later autoplay/reuse."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "genome": asdict(genome),
        "metadata": metadata,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_model(path: Path) -> Tuple[Genome, Dict[str, Any]]:
    """Load a previously saved model JSON."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    genome_data = raw["genome"]
    genome = Genome(
        input_size=int(genome_data["input_size"]),
        hidden_size=int(genome_data["hidden_size"]),
        output_size=int(genome_data["output_size"]),
        w1=[[float(v) for v in row] for row in genome_data["w1"]],
        b1=[float(v) for v in genome_data["b1"]],
        w2=[[float(v) for v in row] for row in genome_data["w2"]],
        b2=[float(v) for v in genome_data["b2"]],
    )
    metadata = dict(raw.get("metadata") or {})
    return genome, metadata


# ------------------------------------
# Browser bridge: talks to BuddyBoyAI
# ------------------------------------


class BuddyBoyBridge:
    """
    Thin wrapper around Playwright `page.evaluate` calls.

    This keeps JS snippets in one place and gives us typed Python methods.
    """

    def __init__(self, page: Page):
        self.page = page

    def wait_ready(self, timeout_ms: int = 15000) -> None:
        """Wait until the game exposes `window.BuddyBoyAI`."""
        self.page.wait_for_function("() => Boolean(window.BuddyBoyAI)", timeout=timeout_ms)

    def get_observation_size(self) -> int:
        return int(self.page.evaluate("() => window.BuddyBoyAI.observationSize"))

    def start_episode(
        self,
        *,
        difficulty: int,
        player_name: str,
        manual_mode: bool,
        disable_server_calls: bool,
        mute: bool,
    ) -> Dict[str, Any]:
        """Start a fresh game episode through BuddyBoyAI bridge."""
        options = {
            "difficulty": int(difficulty),
            "playerName": player_name,
            "manualMode": bool(manual_mode),
            "disableServerCalls": bool(disable_server_calls),
            "mute": bool(mute),
        }
        return self.page.evaluate(
            """
            async (opts) => {
              return await window.BuddyBoyAI.startEpisode(opts);
            }
            """,
            options,
        )

    def get_observation(self) -> List[float]:
        return [float(v) for v in self.page.evaluate("() => window.BuddyBoyAI.getObservation()")]

    def get_snapshot(self) -> Dict[str, Any]:
        return dict(self.page.evaluate("() => window.BuddyBoyAI.getSnapshot()"))

    def get_outcome(self) -> Optional[Dict[str, Any]]:
        result = self.page.evaluate("() => window.BuddyBoyAI.getOutcome()")
        return None if result is None else dict(result)

    def is_done(self) -> bool:
        return bool(self.page.evaluate("() => window.BuddyBoyAI.isDone()"))

    def clear_control(self) -> Dict[str, Any]:
        return dict(self.page.evaluate("() => window.BuddyBoyAI.clearControl()"))

    def set_control(self, control: Dict[str, Any]) -> Dict[str, Any]:
        return dict(self.page.evaluate("(ctrl) => window.BuddyBoyAI.setControl(ctrl)", control))

    def step(self, control: Dict[str, Any], steps: int, dt: float) -> Dict[str, Any]:
        """
        Single call that both sets control and advances simulation.
        This reduces Python<->browser roundtrips during training.
        """
        payload = {"control": control, "steps": int(steps), "dt": float(dt)}
        return dict(
            self.page.evaluate(
                """
                ({control, steps, dt}) => {
                  const api = window.BuddyBoyAI;
                  api.setControl(control);
                  return api.step(steps, dt);
                }
                """,
                payload,
            )
        )


# ---------------------------------------------
# Action policy decoding + episode evaluation
# ---------------------------------------------


def decode_actions(
    outputs: List[float],
    tick: int,
    last_jump_tick: int,
    last_attack_tick: int,
    last_weapon_tick: int,
    *,
    jump_threshold: float,
    attack_threshold: float,
    weapon_threshold: float,
    jump_cooldown_ticks: int,
    attack_cooldown_ticks: int,
    weapon_cooldown_ticks: int,
    run_threshold: float,
) -> Tuple[Dict[str, Any], int, int, int]:
    """
    Convert ANN continuous outputs into concrete game actions.

    Important: jump/attack/weapon are event-like actions, so we gate them with
    cooldown counters to avoid unrealistic spamming.
    """
    jump_now = outputs[2] > jump_threshold and (tick - last_jump_tick) > jump_cooldown_ticks
    attack_now = outputs[3] > attack_threshold and (tick - last_attack_tick) > attack_cooldown_ticks
    weapon_now = outputs[4] > weapon_threshold and (tick - last_weapon_tick) > weapon_cooldown_ticks

    if jump_now:
        last_jump_tick = tick
    if attack_now:
        last_attack_tick = tick
    if weapon_now:
        last_weapon_tick = tick

    control = {
        "move": clamp(outputs[0], -1.0, 1.0),
        "run": outputs[1] > run_threshold,
        "jump": jump_now,
        "attack": attack_now,
        "weapon": weapon_now,
    }

    return control, last_jump_tick, last_attack_tick, last_weapon_tick


def evaluate_genome(
    bridge: BuddyBoyBridge,
    genome: Genome,
    cfg: TrainConfig,
    generation: int,
    index: int,
    total: int,
) -> EvalResult:
    """
    Evaluate one genome in one full game episode.

    Episode loop:
    - read observation
    - compute ANN outputs
    - convert outputs to actions
    - advance simulation by `sim_steps`
    - stop when done, max ticks, or stagnation
    """
    bridge.start_episode(
        difficulty=cfg.difficulty,
        player_name=f"PY-ANN G{generation}",
        manual_mode=True,
        disable_server_calls=True,
        mute=True,
    )

    ticks = 0
    best_progress = 0.0
    stale_ticks = 0

    last_jump_tick = -999999
    last_attack_tick = -999999
    last_weapon_tick = -999999

    while (not bridge.is_done()) and ticks < cfg.max_ticks:
        observation = bridge.get_observation()
        outputs = forward(genome, observation)

        control, last_jump_tick, last_attack_tick, last_weapon_tick = decode_actions(
            outputs,
            ticks,
            last_jump_tick,
            last_attack_tick,
            last_weapon_tick,
            jump_threshold=0.52,
            attack_threshold=0.12,
            weapon_threshold=0.92,
            jump_cooldown_ticks=10,
            attack_cooldown_ticks=5,
            weapon_cooldown_ticks=90,
            run_threshold=-0.05,
        )

        snapshot = bridge.step(control=control, steps=cfg.sim_steps, dt=1.0 / 60.0)
        ticks += cfg.sim_steps

        current_progress = float(snapshot.get("progress", 0.0) or 0.0)
        if current_progress > (best_progress + 0.0005):
            best_progress = current_progress
            stale_ticks = 0
        else:
            stale_ticks += cfg.sim_steps

        # Stagnation early stop avoids wasting compute on clearly stuck behaviors.
        if stale_ticks >= cfg.stagnation_ticks and float(snapshot.get("worldTime", 0.0) or 0.0) > 2.8:
            break

    bridge.clear_control()
    outcome = bridge.get_outcome() or bridge.get_snapshot()
    fitness = compute_fitness(outcome, ticks)

    print(
        (
            f"[TRAIN] gen {generation}/{cfg.generations} | "
            f"ind {index + 1}/{total} | "
            f"fitness {fitness:.1f} | "
            f"score {int(float(outcome.get('score', 0) or 0))} | "
            f"progress {100.0 * float(outcome.get('progress', 0.0) or 0.0):.1f}%"
        ),
        flush=True,
    )

    return EvalResult(genome=genome, fitness=fitness, outcome=outcome)


# -------------------------
# Training / autoplay flows
# -------------------------


def train_with_neuroevolution(
    bridge: BuddyBoyBridge,
    cfg: TrainConfig,
    model_path: Path,
) -> Tuple[Genome, Dict[str, Any]]:
    """Main training loop."""
    rng = random.Random(cfg.seed)

    input_size = bridge.get_observation_size()
    output_size = 5

    population: List[Genome] = [
        create_random_genome(rng, input_size, cfg.hidden_size, output_size)
        for _ in range(cfg.population)
    ]

    best_ever: Optional[EvalResult] = None
    best_generation = 0

    for generation in range(1, cfg.generations + 1):
        scored: List[EvalResult] = []

        for i, genome in enumerate(population):
            result = evaluate_genome(bridge, genome, cfg, generation, i, len(population))
            scored.append(result)

        scored.sort(key=lambda r: r.fitness, reverse=True)
        generation_best = scored[0]

        if best_ever is None or generation_best.fitness > best_ever.fitness:
            best_ever = EvalResult(
                genome=clone_genome(generation_best.genome),
                fitness=generation_best.fitness,
                outcome=dict(generation_best.outcome),
            )
            best_generation = generation

            metadata = {
                "best_fitness": best_ever.fitness,
                "best_generation": best_generation,
                "best_outcome": best_ever.outcome,
                "train_config": asdict(cfg),
            }
            save_model(model_path, best_ever.genome, metadata)

        print(
            (
                f"[GEN DONE] {generation}/{cfg.generations} | "
                f"best_gen {generation_best.fitness:.1f} | "
                f"best_ever {best_ever.fitness:.1f} (gen {best_generation})"
            ),
            flush=True,
        )

        # Build next generation:
        # 1) Copy elites untouched
        # 2) Fill rest with crossover + mutation children
        elite_count = max(2, int(cfg.population * cfg.elite_rate))
        next_population: List[Genome] = [clone_genome(scored[i].genome) for i in range(elite_count)]

        while len(next_population) < cfg.population:
            parent_a = pick_parent(rng, scored).genome
            parent_b = pick_parent(rng, scored).genome
            child = crossover(rng, parent_a, parent_b)
            child = mutate(rng, child, cfg.mutation_rate, cfg.mutation_scale)
            next_population.append(child)

        population = next_population

    assert best_ever is not None

    summary = {
        "best_fitness": best_ever.fitness,
        "best_generation": best_generation,
        "best_outcome": best_ever.outcome,
        "train_config": asdict(cfg),
    }
    save_model(model_path, best_ever.genome, summary)

    print(
        f"[TRAIN COMPLETE] best_fitness={best_ever.fitness:.1f} saved_model={model_path}",
        flush=True,
    )

    return best_ever.genome, summary


def run_autoplay(
    bridge: BuddyBoyBridge,
    genome: Genome,
    difficulty: int,
    rounds: int,
    poll_interval_seconds: float,
) -> None:
    """
    Run the trained policy in real-time mode (manual_mode=False).

    In this mode the game loop advances naturally in browser. Python only sends
    fresh controls at a fixed polling rate.
    """
    for run_idx in range(1, rounds + 1):
        bridge.start_episode(
            difficulty=difficulty,
            player_name=f"PY-ANN RUN {run_idx}",
            manual_mode=False,
            disable_server_calls=True,
            mute=True,
        )

        tick = 0
        last_jump_tick = -999999
        last_attack_tick = -999999
        last_weapon_tick = -999999

        while not bridge.is_done():
            observation = bridge.get_observation()
            outputs = forward(genome, observation)

            control, last_jump_tick, last_attack_tick, last_weapon_tick = decode_actions(
                outputs,
                tick,
                last_jump_tick,
                last_attack_tick,
                last_weapon_tick,
                jump_threshold=0.55,
                attack_threshold=0.15,
                weapon_threshold=0.95,
                jump_cooldown_ticks=14,
                attack_cooldown_ticks=7,
                weapon_cooldown_ticks=130,
                run_threshold=-0.03,
            )

            bridge.set_control(control)
            tick += 1
            time.sleep(poll_interval_seconds)

        outcome = bridge.get_outcome() or bridge.get_snapshot()
        print(
            (
                f"[AUTOPLAY] run {run_idx}/{rounds} | "
                f"score {int(float(outcome.get('score', 0) or 0))} | "
                f"progress {100.0 * float(outcome.get('progress', 0.0) or 0.0):.1f}% | "
                f"win {bool(outcome.get('win', False))}"
            ),
            flush=True,
        )


# -----------------
# CLI / entrypoint
# -----------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train or run a Python ANN agent on BuggyBoy via Playwright + BuddyBoyAI bridge."
    )

    parser.add_argument("--mode", choices=["train", "autoplay"], default="train")
    parser.add_argument("--url", default="http://127.0.0.1:8080/")
    parser.add_argument("--headless", choices=["true", "false"], default="true")
    parser.add_argument("--difficulty", type=int, default=2)
    parser.add_argument("--model-path", default="python/models/ann_python_best.json")

    # Training-only parameters.
    parser.add_argument("--population", type=int, default=48)
    parser.add_argument("--generations", type=int, default=36)
    parser.add_argument("--hidden-size", type=int, default=36)
    parser.add_argument("--max-ticks", type=int, default=4200)
    parser.add_argument("--sim-steps", type=int, default=3)
    parser.add_argument("--stagnation-ticks", type=int, default=700)
    parser.add_argument("--elite-rate", type=float, default=0.2)
    parser.add_argument("--mutation-rate", type=float, default=0.12)
    parser.add_argument("--mutation-scale", type=float, default=0.24)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--autoplay-rounds", type=int, default=3)
    parser.add_argument("--autoplay-after-train", choices=["true", "false"], default="true")
    parser.add_argument("--poll-interval", type=float, default=1.0 / 120.0)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if sync_playwright is None:
        raise SystemExit(
            "Playwright non trovato. Installa con: pip install playwright && python -m playwright install chromium"
        )

    model_path = Path(args.model_path).resolve()
    headless = args.headless.lower() == "true"

    cfg = TrainConfig(
        population=int(clamp(args.population, 8, 200)),
        generations=int(clamp(args.generations, 1, 10000)),
        hidden_size=int(clamp(args.hidden_size, 4, 256)),
        max_ticks=int(clamp(args.max_ticks, 200, 200000)),
        sim_steps=int(clamp(args.sim_steps, 1, 120)),
        stagnation_ticks=int(clamp(args.stagnation_ticks, 20, 200000)),
        elite_rate=clamp(float(args.elite_rate), 0.05, 0.8),
        mutation_rate=clamp(float(args.mutation_rate), 0.001, 1.0),
        mutation_scale=clamp(float(args.mutation_scale), 0.001, 5.0),
        difficulty=int(clamp(args.difficulty, 1, 5)),
        seed=int(args.seed),
    )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        context = browser.new_context(viewport={"width": 1365, "height": 900})
        page = context.new_page()

        print(f"[BOOT] opening {args.url}", flush=True)
        page.goto(args.url, wait_until="domcontentloaded")

        bridge = BuddyBoyBridge(page)
        bridge.wait_ready(timeout_ms=20000)

        if args.mode == "train":
            genome, summary = train_with_neuroevolution(bridge, cfg, model_path)

            if args.autoplay_after_train.lower() == "true":
                run_autoplay(
                    bridge,
                    genome,
                    difficulty=cfg.difficulty,
                    rounds=int(clamp(args.autoplay_rounds, 1, 9999)),
                    poll_interval_seconds=max(0.001, float(args.poll_interval)),
                )
            else:
                print(
                    f"[DONE] Training completato. Modello salvato in {model_path}.",
                    flush=True,
                )
                print(
                    f"[SUMMARY] best_fitness={summary['best_fitness']:.1f} generation={summary['best_generation']}",
                    flush=True,
                )

        else:
            if not model_path.exists():
                raise SystemExit(
                    f"Modello non trovato: {model_path}. Esegui prima la modalita train."
                )

            genome, metadata = load_model(model_path)
            print(
                (
                    f"[LOAD] model={model_path} | "
                    f"best_fitness={metadata.get('best_fitness', 'n/a')} | "
                    f"best_generation={metadata.get('best_generation', 'n/a')}"
                ),
                flush=True,
            )

            run_autoplay(
                bridge,
                genome,
                difficulty=int(clamp(args.difficulty, 1, 5)),
                rounds=int(clamp(args.autoplay_rounds, 1, 9999)),
                poll_interval_seconds=max(0.001, float(args.poll_interval)),
            )

        context.close()
        browser.close()


if __name__ == "__main__":
    main()
