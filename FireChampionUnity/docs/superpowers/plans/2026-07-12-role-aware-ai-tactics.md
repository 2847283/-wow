# Role-Aware AI Tactics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make CORE, DASH, HEAVY, and TRICK opponents express distinct tactical shot choices and stop spending skills before a useful threat window.

**Architecture:** Store per-role tactical multipliers and skill-window distances in the balance JSON, resolve them through a small AI-style module, and keep the existing controller responsible only for applying the resolved probabilities. Add deterministic sampling and pure threat-window checks to the project validator.

**Tech Stack:** Unity 6000.4, C#, `JsonUtility`, deterministic `UnityEngine.Random`, existing AI simulation and validator.

---

### Task 1: Data-driven role styles

**Files:**
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`

- [x] **Step 1: Add serializable role-style entries**

Define `BalanceAiRoleStyle` with character code plus drop, lift, smash, close-threat skill, and reposition-skill multipliers. Add normalized defaults for all four roster codes.

- [x] **Step 2: Add shared threat-window tuning**

Add skill-use distance and reposition thresholds to `BalanceAi`, normalize invalid values, and author them in JSON so tuning remains outside gameplay code.

### Task 2: Focused role-style resolver

**Files:**
- Create: `Assets/Scripts/FireChampionAiRoleTactics.cs`
- Create: `Assets/Scripts/FireChampionAiRoleTactics.cs.meta`

- [x] **Step 1: Resolve stable role defaults**

Implement case-insensitive lookup by character code and return a neutral style for missing data.

- [x] **Step 2: Expose probability and skill-window helpers**

Clamp multiplied probabilities to `[0,1]` and provide a pure `IsUsefulSkillWindow` check based on incoming shuttle threat, racket distance, and displacement to target.

### Task 3: Controller integration and tests

**Files:**
- Modify: `Assets/Scripts/FireChampionAiController.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Apply role probabilities to tactical choices**

Use TRICK's stronger drop bias, HEAVY's stronger smash bias, DASH's pressure bias, and CORE's neutral profile without adding new player inputs or UI.

- [x] **Step 2: Gate skill spending by threat**

Allow skill presses only when the shuttle is incoming and either near the racket or the AI must reposition materially. Preserve ultimate-on-smash behavior.

- [x] **Step 3: Add deterministic validation**

Sample many seeded shot decisions for each role and require HEAVY to exceed CORE smash frequency and TRICK to exceed CORE drop frequency. Assert idle/far-away states reject skill use and incoming close/reposition states allow it.

- [x] **Step 4: Run AI simulation and build**

Expected: AI controller validation, AI simulation, full project validation, and Windows build all pass without clamp violations or lost rally coverage.

### Task 4: Documentation and review gate

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`

- [x] **Step 1: Record visible role behavior**

Document the four tactical profiles and the threat-aware skill rule, including exact JSON tuning ownership.

- [x] **Step 2: Review remaining AI risks**

Keep hands-on balance, recent-form habit decay, and long-session adaptation as explicit follow-up items unless current evidence proves them.
