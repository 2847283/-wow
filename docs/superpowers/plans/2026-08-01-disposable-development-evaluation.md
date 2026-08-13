# Disposable Development Evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep a native fault during `evaluate-run` or a forced current-sensor probe from terminating the supervising Python process or leaving a result that can be mistaken for valid metrics.

**Architecture:** Add a development-only supervisor module that launches one disposable Python worker, receives metrics through an atomically written JSON file in a temporary directory, validates the request identity and reconstructs `MatchSummary` objects. The public `evaluate-run` CLI keeps its name/output but delegates to this supervisor. A worker failure or timeout is attempted once, returns a clear `EvaluationWorkerError`, and never writes into the evaluated run. This isolates the known system fault without claiming to fix it or silently retrying it.

**Tech Stack:** Python 3.12, subprocess, tempfile, JSON, pygame-ce 2.5.7, neat-python 2.0.0, pytest.

---

### Task 1: Specify native-exit containment

**Files:**
- Create: `tests/test_disposable_evaluation.py`
- Create: `src/disposable_evaluation.py`

- [ ] **Step 1: Write one failing public supervisor test**

```python
def test_native_worker_exit_is_contained_without_retry_or_result(tmp_path):
    launches = []

    def native_exit(command):
        launches.append(command)
        return subprocess.CompletedProcess(command, 0xC0000005)

    with pytest.raises(
        EvaluationWorkerError,
        match="exit 3221225477.*no valid metrics",
    ):
        evaluate_run_generation_isolated(
            tmp_path / "run",
            generation=2,
            maze_count=24,
            seed=2026080101,
            launch=native_exit,
            temporary_parent=tmp_path,
        )

    assert len(launches) == 1
    assert list(tmp_path.iterdir()) == []
```

Run only this test through the guarded pytest command. Expected RED: module
`src.disposable_evaluation` does not exist.

- [ ] **Step 2: Implement the minimum one-attempt supervisor**

Create `src/disposable_evaluation.py` with:

```python
DEVELOPMENT_WORKER_TIMEOUT_SECONDS = 300


class EvaluationWorkerError(RuntimeError):
    pass


def evaluate_run_generation_isolated(
        run_root: str | Path,
        *,
        generation: int,
        maze_count: int = 24,
        seed: int = DEVELOPMENT_SEED,
        sensor_version: str | None = None,
        launch: Callable[[list[str]], subprocess.CompletedProcess]
        = _launch_worker,
        temporary_parent: str | Path | None = None,
        ) -> dict[str, MatchSummary]:
```

Use `TemporaryDirectory(prefix="ai-nav-development-",
dir=temporary_parent)`, build one worker command, call `launch` exactly once,
and read `result.json`. If the worker times out, exits non-zero, omits the
file, produces invalid JSON, or fails identity/metric validation, raise
`EvaluationWorkerError` with the exit/timeout status and the phrase
`no valid metrics committed`.

`_launch_worker` must set `PYTHONFAULTHANDLER=1`, call the existing
`suppress_windows_crash_dialogs()` before spawning so the child inherits the
Windows error mode, use project root as `cwd`, use a 300-second timeout, and
set `check=False`. Do not add automatic retry.

- [ ] **Step 3: Run the single test and verify GREEN**

The parent test process must remain alive, exactly one launch must be observed,
and the temporary directory must be removed.

### Task 2: Accept only an atomic, request-matching result

**Files:**
- Modify: `tests/test_disposable_evaluation.py`
- Modify: `src/disposable_evaluation.py`
- Modify: `src/performance_eval.py`

- [ ] **Step 1: Add one failing successful-result test**

The fake launcher extracts `--result-path`, writes a complete payload for all
five evaluator matchups, and returns zero:

```python
result = evaluate_run_generation_isolated(
    tmp_path / "run",
    generation=7,
    maze_count=24,
    seed=2026080112,
    sensor_version="cell-traversal-policy-v14",
    launch=write_valid_result,
    temporary_parent=tmp_path,
)

assert result["ai_self_play"].games == 1
assert result["ai_self_play"].runner_survival_rate == 1.0
assert "--sensor-version" in launched_command
```

Expected RED: the initial supervisor has no worker-result validator or summary
reconstruction.

- [ ] **Step 2: Implement payload identity and metric validation**

Require payload fields:

```python
{
    "kind": "development-generation",
    "run_root": str(Path(run_root).resolve()),
    "generation": generation,
    "seed": seed,
    "maze_count": maze_count,
    "sensor_version": actual_sensor_version,
    "metrics": {...},
}
```

Require the five names `ai_self_play`, `chaser_vs_stationary`,
`chaser_vs_random`, `route_greedy_vs_runner`, and
`route_greedy_vs_stationary`. Reconstruct only the declared dataclass fields
of `MatchSummary`; derived `capture_rate`/`survival_rate` fields are ignored.

Extend `performance_eval.evaluate_run_generation` with optional
`sensor_version: str | None = None`. Use the supplied version for the bundle
when present, otherwise use the committed manifest version exactly as before.

- [ ] **Step 3: Implement the disposable worker entry point**

The command uses:

```powershell
python -X faulthandler -m src.disposable_evaluation --worker ...
```

The worker calls `suppress_windows_crash_dialogs()`, evaluates exactly one
generation through `performance_eval.evaluate_run_generation`, converts each
summary with `to_dict()`, and calls `atomic_json_dump(payload, result_path)`
only after every matchup finishes. It never writes into `run_root`.

- [ ] **Step 4: Reject stale or malformed success files**

Add a test whose launcher writes a zero-exit payload with the wrong generation
or missing `runner_max_recovery_frames`. Assert the supervisor raises
`EvaluationWorkerError` and does not return partial summaries. Verify RED then
GREEN.

### Task 3: Route the CLI through the supervisor

**Files:**
- Modify: `tests/test_disposable_evaluation.py`
- Modify: `main.py`

- [ ] **Step 1: Add one failing CLI delegation test**

Create a temporary run root containing a placeholder `manifest.json`, set
`sys.argv` to:

```python
[
    "main.py",
    "--state-path", str(run_root / "training_state.pkl"),
    "--generation", "2",
    "--seed", "2026080112",
    "--force-current-sensor",
    "evaluate-run", "24",
]
```

Monkeypatch `evaluate_run_generation_isolated` to return five lightweight
summary objects. Assert it receives the resolved run root, generation 2,
24 maps, seed `2026080112`, and
`sensor_version=CURRENT_SENSOR_VERSION`. Expected RED: CLI has no
`--force-current-sensor` and still calls the in-process evaluator.

- [ ] **Step 2: Implement version-local CLI delegation**

Add global flag:

```python
parser.add_argument(
    "--force-current-sensor",
    action="store_true",
    help="development evaluate-run only: apply current sensor semantics",
)
```

Reject the flag for every command other than `evaluate-run`. In the
`evaluate-run` branch import `evaluate_run_generation_isolated` and pass
`CURRENT_SENSOR_VERSION` only when the flag is present; otherwise pass `None`.
Keep the current printed metrics unchanged.

- [ ] **Step 3: Run disposable-evaluation and performance tests**

Require all tests in `tests/test_disposable_evaluation.py` and
`tests/test_performance_eval.py` to pass.

### Task 4: Verify isolation before resuming behavior work

**Files:**
- Modify: `reports/2026-08-01-navigation-runner-v20-probe-abort.md`

- [ ] **Step 1: Run complete gates serially**

Run directly related pytest, full pytest, `pip check`, `compileall`, and
`git diff --check` as separate guarded processes. A native exit in the
supervisor test process stops here.

- [ ] **Step 2: Run the forced v14 causal probe through the new CLI once**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080101 --run-id navigation-runner-action-history-smoke-20260801-v1 --generation 2 --force-current-sensor evaluate-run 24
```

There is exactly one disposable worker attempt. If it crashes, the outer
command must exit normally through `EvaluationWorkerError`, no modal must
appear, and no result may survive. Do not retry it. If it succeeds, compare
against the already-recorded native-v13 gen2 metrics and apply the v20 safety
probe: runner blocked-30 and wall-event rates must remain zero in self-play and
route-greedy.

- [ ] **Step 3: Resume v20 smoke only after a normal worker result**

If and only if the isolated probe returns valid metrics and passes the safety
probe, return to Task 5 of
`docs/superpowers/plans/2026-08-01-cell-traversal-policy-v20.md`. Otherwise
update the abort report and leave the fresh v20 run absent.

## Self-review

- Spec coverage: this plan does not narrow the gameplay goal; it supplies the
  missing crash boundary needed to obtain trustworthy development evidence.
- Interface stability: `evaluate-run` retains its command, arguments, and
  printed summaries. The optional force flag is explicitly development-only.
- Failure integrity: non-zero exit, timeout, malformed JSON, stale identity,
  and partial metric data all produce no accepted result.
- Retry policy: one worker attempt only; unlike training/selection, a read-only
  diagnostic is never silently retried.
- Run safety: result JSON exists only inside a temporary directory and no
  existing run, manifest, checkpoint, selection, or final file is modified.
- Placeholder scan: every file, symbol, flag, command, seed, timeout, payload,
  and pass/fail branch is explicit.
- System boundary: the implementation suppresses modal faults and contains
  damage but does not claim to locate or fix the underlying memory corruption;
  BIOS, voltage, registry, driver, dump, and stress-test changes remain out of
  scope without user authorization.
