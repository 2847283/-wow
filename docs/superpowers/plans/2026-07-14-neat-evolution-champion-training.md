# NEAT Evolution, Champion Persistence, and Training Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the two-population NEAT loop evolve real gen1 genomes, persist the champion from the last evaluated generation, pass the 40-test suite on a pinned compatible NEAT release, and produce an evidence-backed trained AI that works in play/watch.

**Architecture:** Keep the existing explicit dual-population loop, but mirror NEAT's reproduction state transition by assigning the returned population before speciation. Preserve the last evaluated champions before any later mutation and add a deterministic lifecycle regression test. Measure trained checkpoints on held-out mazes before and after one bounded optimization pass so longer training is justified by observed performance rather than generation count alone.

**Tech Stack:** Python 3.12, neat-python 2.0.0, pygame-ce, pytest, pickle checkpoints.

---

### Task 1: Pin and isolate the compatible runtime

**Files:**
- Modify: `requirements.txt`
- Use: `venv/`

- [ ] **Step 1: Pin NEAT without changing unrelated dependency policy**

```text
pygame-ce>=2.5.0
neat-python==2.0.0
numpy>=1.26
pytest>=8.0
```

- [ ] **Step 2: Create the project virtual environment and install dependencies**

Run: `python -m venv venv`

Run: `venv\Scripts\python.exe -m pip install -r requirements.txt`

Expected: `neat-python 2.0.0`, pygame-ce, NumPy, and pytest install inside `venv`; `python -m pip` outside the venv remains untouched.

- [ ] **Step 3: Verify the pinned version and initial suite count**

Run: `venv\Scripts\python.exe -c "import importlib.metadata; print(importlib.metadata.version('neat-python'))"`

Expected: `2.0.0`

Run: `venv\Scripts\python.exe -m pytest --collect-only -q -p no:cacheprovider`

Expected before the regression-test refactor: `40 tests collected`.

### Task 2: Add a failing two-generation lifecycle regression while preserving 40 tests

**Files:**
- Create: `tests/test_training_loop.py`
- Modify: `tests/test_neat_evaluator.py`

- [ ] **Step 1: Merge the finite-fitness assertion into the existing assignment test**

```python
def test_evaluate_assigns_finite_fitness_to_all():
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=123)
    ev = SelfPlayEvaluator(mazes, cfg)
    chasers = _fresh_genomes(cfg, 3)
    runners = _fresh_genomes(cfg, 3)
    ev.evaluate_generation(chasers, runners)
    for genome in chasers + runners:
        assert genome.fitness is not None
        assert genome.fitness >= 0
        assert math.isfinite(genome.fitness)
```

This removes one redundant test function before adding the lifecycle regression, so the total remains exactly 40.

- [ ] **Step 2: Add a deterministic full-loop regression**

```python
def _signature(genome):
    nodes = tuple(sorted((key, node.bias, node.response) for key, node in genome.nodes.items()))
    connections = tuple(sorted(
        (key, conn.weight, conn.enabled) for key, conn in genome.connections.items()
    ))
    return genome.key, nodes, connections


def test_two_generations_change_genomes_and_final_is_last_evaluated(tmp_path, monkeypatch):
    class FakeEvaluator:
        generation = 0

        def __init__(self, *args, **kwargs):
            pass

        def evaluate_generation(self, chasers, runners):
            for genomes in (chasers, runners):
                for index, genome in enumerate(genomes):
                    genome.fitness = self.generation * 100.0 + index
            self.generation += 1

    random.seed(7)
    monkeypatch.setattr(training_loop, "CKPT", str(tmp_path))
    monkeypatch.setattr(training_loop, "SelfPlayEvaluator", FakeEvaluator)
    training_loop.run(generations=2, neat_config_path=SMALL_CFG, seed=7)

    chaser_gen0 = _load(tmp_path / "chaser_gen0.pkl")
    chaser_gen1 = _load(tmp_path / "chaser_gen1.pkl")
    chaser_final = _load(tmp_path / "chaser_final.pkl")
    assert _signature(chaser_gen0) != _signature(chaser_gen1)
    assert _signature(chaser_final) == _signature(chaser_gen1)
    assert chaser_final.fitness == chaser_gen1.fitness
```

Mirror the final-equals-gen1 assertions for the runner checkpoint in the same test.

- [ ] **Step 3: Run the regression to verify the current code fails for the intended reasons**

Run: `venv\Scripts\python.exe -m pytest tests/test_training_loop.py -q -p no:cacheprovider`

Expected: FAIL because gen0/gen1 are the same population and/or `*_final.pkl` is selected from an unevaluated population.

### Task 3: Repair reproduction write-back and final champion semantics

**Files:**
- Modify: `src/training_loop.py`
- Modify: `main.py`

- [ ] **Step 1: Assign reproduction output before advancing/speciating**

```python
def _next_generation(pop: neat.Population, cfg: neat.Config) -> neat.Population:
    next_population = pop.reproduction.reproduce(
        cfg, pop.species, cfg.pop_size, pop.generation
    )
    if not pop.species.species:
        if cfg.reset_on_extinction:
            next_population = pop.reproduction.create_new(
                cfg.genome_type, cfg.genome_config, cfg.pop_size
            )
        else:
            raise neat.CompleteExtinctionException()
    pop.population = next_population
    pop.generation += 1
    pop.species.speciate(cfg, pop.population, pop.generation)
    return pop
```

- [ ] **Step 2: Reproduce only between evaluated generations and save final from the last evaluated lists**

```python
last_chaser_genomes = None
last_runner_genomes = None
for gen in range(generations):
    chaser_genomes = list(chaser_pop.population.values())
    runner_genomes = list(runner_pop.population.values())
    evaluator.evaluate_generation(chaser_genomes, runner_genomes)
    last_chaser_genomes = chaser_genomes
    last_runner_genomes = runner_genomes
    _save_champion(chaser_genomes, chaser_generation_path)
    _save_champion(runner_genomes, runner_generation_path)
    if gen + 1 < generations:
        _next_generation(chaser_pop, cfg)
        _next_generation(runner_pop, cfg)

_save_champion(last_chaser_genomes, chaser_final_path)
_save_champion(last_runner_genomes, runner_final_path)
```

Reject `generations < 1` with `ValueError`, because there is no evaluated champion to save.

- [ ] **Step 3: Seed both project and NEAT randomness**

```python
import random

GLOBAL_RNG.seed(args.seed)
random.seed(args.seed)
```

- [ ] **Step 4: Run the lifecycle regression and full suite**

Run: `venv\Scripts\python.exe -m pytest tests/test_training_loop.py -q -p no:cacheprovider`

Expected: `1 passed`

Run: `venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`

Expected: `40 passed`.

### Task 4: Add repeatable held-out performance evaluation

**Files:**
- Create: `src/performance_eval.py`
- Modify: `main.py`
- Modify: `tests/test_neat_evaluator.py` only by extending an existing test if an invariant needs coverage; do not increase the 40-test contract.

- [ ] **Step 1: Implement deterministic policies and match metrics**

```python
@dataclass(frozen=True)
class MatchSummary:
    games: int
    chaser_wins: int
    runner_wins: int
    mean_frames: float

    @property
    def chaser_capture_rate(self) -> float:
        return self.chaser_wins / self.games if self.games else 0.0


def run_match(chaser_policy, runner_policy, maze) -> StepResult:
    env = GameEnv(maze)
    while not env.done:
        result = env.step(chaser_policy(env), runner_policy(env))
    return result
```

Provide stationary, seeded-random, and direct-greedy policies, plus genome-backed policies using `controller_from_genome`.

- [ ] **Step 2: Evaluate held-out mazes, never the training snapshot**

```python
def evaluate_checkpoints(maze_count: int = 12, seed: int = 20260714) -> dict[str, MatchSummary]:
    mazes = make_maze_set(maze_count, seed=seed)
    return {
        "ai_self_play": evaluate_pair(ai_chaser, ai_runner, mazes),
        "chaser_vs_stationary": evaluate_pair(ai_chaser, stationary, mazes),
        "chaser_vs_random": evaluate_pair(ai_chaser, seeded_random(seed), mazes),
        "greedy_vs_runner": evaluate_pair(greedy_chaser, ai_runner, mazes),
    }
```

- [ ] **Step 3: Add an `evaluate` CLI command**

Run: `venv\Scripts\python.exe main.py evaluate 12`

Expected: a compact table with games, capture/escape counts, rates, and mean frames for each scenario.

### Task 5: Smoke train and verify play/watch

**Files:**
- Generate only ignored artifacts under: `checkpoints/`

- [ ] **Step 1: Run the three-generation smoke train**

Run: `venv\Scripts\python.exe main.py --seed 7 train 3`

Expected: gen0, gen1, and gen2 logs; `chaser_gen0.pkl` differs from `chaser_gen1.pkl`; both final checkpoints equal the corresponding gen2 champion and have finite fitness.

- [ ] **Step 2: Run a non-interactive checkpoint/network preflight**

Run: `venv\Scripts\python.exe -c "from src.play_loop import _load_checkpoints,_load_neat_config; from src.controller import controller_from_genome; m,c,r=_load_checkpoints(); cfg=_load_neat_config(); print(controller_from_genome(c,cfg).act([0.0]*11), controller_from_genome(r,cfg).act([0.0]*11))"`

Expected: two legal action IDs from 0 through 4.

- [ ] **Step 3: Manually open and close both render loops**

Run: `venv\Scripts\python.exe main.py watch`, observe movement and HUD, press `N`, `R`, then `ESC`.

Run: `venv\Scripts\python.exe main.py play chaser`, move with WASD/arrow keys, then press `ESC`.

Expected: no load, network-construction, rendering, or input errors.

### Task 6: Long train, evaluate, and make one evidence-driven optimization pass

**Files:**
- Modify only if the benchmark shows a concrete failure: `src/neat_evaluator.py`, `config/neat_config.txt`, or `config/game_config.py`
- Generate ignored artifacts under: `checkpoints/`

- [ ] **Step 1: Establish the three-generation held-out baseline**

Run: `venv\Scripts\python.exe main.py evaluate 12`

Record all four scenario summaries before overwriting checkpoints.

- [ ] **Step 2: Train 100 evaluated generations with a fixed seed**

Run: `venv\Scripts\python.exe main.py --seed 20260714 train 100`

Expected: gen0 through gen99 are evaluated, `*_final.pkl` equals `*_gen99.pkl`, and no generation silently reuses the previous population.

- [ ] **Step 3: Evaluate on the same held-out suite and choose at most one optimization family**

Run: `venv\Scripts\python.exe main.py evaluate 12`

Acceptance gates:
- Final checkpoint fitness is finite and comes from gen99.
- Chaser capture rate versus stationary and seeded-random baselines does not regress from the 3-generation baseline.
- Runner survival rate versus greedy chaser does not regress from the 3-generation baseline.
- At least one role improves on a held-out outcome rate or mean-frame objective; otherwise the run is reported as non-learning instead of being called successful.

If chaser fitness is mostly zero, add bounded distance-progress shaping below the capture reward; if runner wins by standing still, add bounded distance-maintenance shaping; if both learn but overfit, increase maze/opponent diversity rather than reward magnitude. Do not combine these families in one pass.

- [ ] **Step 4: Re-run the 40 tests, a 20-generation comparison train, and held-out evaluation after any optimization**

Run: `venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`

Run: `venv\Scripts\python.exe main.py --seed 20260714 train 20`

Run: `venv\Scripts\python.exe main.py evaluate 12`

Expected: `40 passed`, checkpoint semantics remain correct, and the targeted held-out metric improves. Keep the optimization only if it does.

---

## Self-Review

- Spec coverage: reproduction write-back, last-evaluated champion persistence, gen0/gen1 change proof, pinned NEAT install, exactly 40 tests, three-generation smoke, play/watch manual checks, long training, held-out evaluation, and bounded optimization are each assigned to a task.
- Placeholder scan: no implementation step contains TBD/TODO/fill-later language; the adaptive optimization gate names the exact allowed change families and commands.
- Type consistency: all genomes are `neat.DefaultGenome`; `_next_generation` consumes and mutates `neat.Population`; saved champions remain pickle-compatible with `play_loop` and `watch_loop`; performance policies return existing integer action IDs.

---

## Execution Record (2026-07-15)

The checkboxes above preserve the original proposal. The implementation and
verification completed with the following evidence and bounded deviations:

- Runtime: migrated from crash-prone Python 3.14.0 to the official Python
  3.12.1 interpreter in `venv312`; `neat-python==2.0.0` is pinned. The safe
  worker also suppresses Windows native-fault dialogs and retries only the
  uncommitted generation.
- Lifecycle: reproduction output is written back before speciation, reproduction
  occurs only between evaluated generations, and `*_final.pkl` is saved from
  the last evaluated genome lists. The full-loop gen0/gen1 regression covers
  both roles while the suite remains exactly 40 tests.
- Recovery: training state v5 persists both populations, species, innovation
  trackers, shared node counter, and both random-source states. The main run
  committed 60 evaluated generations (`next_generation=60`).
- Determinism: the low-allocation NEAT executor sorts graph layers and
  connection keys. Two independent processes now produce byte-for-byte
  identical evaluation tables without relying on `PYTHONHASHSEED`.
- Smoke: a fresh isolated safe run completed gen0 through gen2. All role/gen
  hashes changed, and both final files exactly matched gen2. One native worker
  breakpoint was discarded and retried without a modal popup, proving the
  recovery path as well as the normal path.
- Selection: deterministic held-out scanning of gen0 through gen59 selected
  chaser gen18 and runner gen16 into separate `*_best.pkl` files. Final remains
  strictly last-evaluated gen59.
- New held-out set (24 mazes, seed 20260715): selected chaser captured 19/24
  stationary runners (79.2%) and 12/24 seeded-random runners (50.0%). Selected
  runner survived 24/24 route-greedy chasers. Route-greedy captured 24/24
  stationary runners, validating that the benchmark itself can solve the maps.
- GUI: real Python 3.12 Pygame windows were inspected. `watch` rendered live
  self-play, `N` changed the maze, and `R` reset the frame counter. `play`
  accepted short `D` taps and visibly moved the human chaser roughly 300 screen
  pixels while the AI runner continued acting. Both windows closed cleanly.
- Final suite: `40 passed in 2.62s` on Python 3.12 after all changes.
