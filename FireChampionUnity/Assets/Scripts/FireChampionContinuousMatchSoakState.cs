using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class FireChampionContinuousMatchSoakQaResult
{
    public const float MaximumActiveStallSeconds = 12.0f;
    public const float MaximumSummaryTransitionSeconds = 2.0f;
    public const float MaximumMatchDurationSeconds = 300.0f;
    public const long MaximumAllocatedMemoryGrowthBytes = 64L * 1024L * 1024L;
    public const int MemoryWarmupMatches = 2;

    private readonly List<string> failures = new List<string>();
    private bool hasLastSample;
    private FireChampionContinuousMatchSoakSample lastSample;
    private int currentFixtureIndex;
    private int expectedFixtureIndex;
    private bool awaitingRestart;
    private float summaryTransitionSeconds;
    private float activeStallSeconds;
    private float currentMatchSeconds;
    private bool normalCompletion;

    public float targetDurationSeconds;
    public int minimumMatches;
    public int roleCount;
    public int courtCount;
    public float measuredDurationSeconds;
    public int frameCount;
    public int activityEvents;
    public int scoreEvents;
    public int completedMatches;
    public int restartRequests;
    public int confirmedRestarts;
    public int leftRoleMask;
    public int rightRoleMask;
    public int courtMask;
    public int maxLongestRally;
    public float maxActiveStallSeconds;
    public float maxSummaryTransitionSeconds;
    public long baselineAllocatedMemoryBytes;
    public long finalAllocatedMemoryBytes;
    public long peakAllocatedMemoryBytes;
    public long allocatedMemoryGrowthBytes;
    public bool durationReached;
    public bool minimumMatchesReached;
    public bool fullRoleCoverage;
    public bool fullCourtCoverage;
    public bool finiteState = true;
    public bool physicsWithinBounds = true;
    public bool resetIntegrity = true;
    public bool transitionIntegrity = true;
    public bool matchDurationWithinLimit = true;
    public bool noLongStall = true;
    public bool memorySamplingAvailable = true;
    public bool memoryWithinBudget = true;
    public bool profileSaveSuppressed;
    public bool profileFileUnchanged;
    public bool inMemoryProfileRestored;
    public string failure = "";
    public readonly List<FireChampionSoakMatchRecord> matches = new List<FireChampionSoakMatchRecord>();

    public int ExpectedFixtureIndex
    {
        get { return expectedFixtureIndex; }
    }

    public bool Passed
    {
        get
        {
            return durationReached
                && minimumMatchesReached
                && fullRoleCoverage
                && fullCourtCoverage
                && finiteState
                && physicsWithinBounds
                && resetIntegrity
                && transitionIntegrity
                && matchDurationWithinLimit
                && noLongStall
                && memorySamplingAvailable
                && memoryWithinBudget
                && profileSaveSuppressed
                && profileFileUnchanged
                && inMemoryProfileRestored
                && normalCompletion
                && string.IsNullOrEmpty(failure);
        }
    }

    public void Configure(float durationSeconds, int requiredMatches, int availableRoles, int availableCourts)
    {
        targetDurationSeconds = FireChampionContinuousMatchSoakQa.ClampDuration(durationSeconds);
        minimumMatches = Mathf.Clamp(requiredMatches, 1, 10000);
        roleCount = Mathf.Clamp(availableRoles, 1, 30);
        courtCount = Mathf.Clamp(availableCourts, 1, 30);
    }

    public FireChampionContinuousMatchSoakAction Observe(FireChampionContinuousMatchSoakSample sample, float deltaSeconds)
    {
        float safeDelta = Mathf.Max(0.0f, deltaSeconds);
        measuredDurationSeconds += safeDelta;
        frameCount++;
        finalAllocatedMemoryBytes = Math.Max(0L, sample.allocatedMemoryBytes);
        finiteState = finiteState && sample.Finite;
        physicsWithinBounds = physicsWithinBounds && sample.PhysicsWithinBounds;

        if (!sample.Finite)
        {
            AddFailure("finite-state");
        }
        else if (!sample.PhysicsWithinBounds)
        {
            AddFailure("physics-bounds");
        }

        if (!sample.runtimeReady || sample.mode != GameMode.QuickAi || !sample.qaAutoPlay)
        {
            AddFailure("runtime-state");
        }

        if (!sample.profileSaveSuppressed)
        {
            AddFailure("save-suppression");
        }

        if (!hasLastSample)
        {
            hasLastSample = true;
            currentFixtureIndex = sample.fixtureIndex;
            expectedFixtureIndex = sample.fixtureIndex;
            RegisterFixture(sample);
            ValidateFixture(sample);
            ValidateFreshMatch(sample);
            lastSample = sample;
            return HasTerminalFailure ? FireChampionContinuousMatchSoakAction.Finish : FireChampionContinuousMatchSoakAction.None;
        }

        if (awaitingRestart)
        {
            FireChampionContinuousMatchSoakAction transitionAction = ObserveRestartTransition(sample, safeDelta);
            lastSample = sample;
            return transitionAction;
        }

        if (sample.fixtureIndex != currentFixtureIndex)
        {
            transitionIntegrity = false;
            AddFailure("fixture-sequence");
            lastSample = sample;
            return FireChampionContinuousMatchSoakAction.Finish;
        }

        currentMatchSeconds += safeDelta;
        if (currentMatchSeconds > MaximumMatchDurationSeconds)
        {
            matchDurationWithinLimit = false;
            AddFailure("match-timeout");
            lastSample = sample;
            return FireChampionContinuousMatchSoakAction.Finish;
        }
        RegisterMemory(sample);

        if (sample.screen == ScreenState.Playing && !sample.matchOver)
        {
            ObserveActiveMatch(sample, safeDelta);
        }
        else if (sample.screen == ScreenState.Summary && sample.matchOver)
        {
            FireChampionContinuousMatchSoakAction summaryAction = ObserveCompletedMatch(sample);
            lastSample = sample;
            return summaryAction;
        }
        else
        {
            transitionIntegrity = false;
            AddFailure("screen-state");
        }

        lastSample = sample;
        return HasTerminalFailure ? FireChampionContinuousMatchSoakAction.Finish : FireChampionContinuousMatchSoakAction.None;
    }

    public void SetProfileIsolation(bool saveSuppressed, bool fileUnchanged, bool memoryRestored)
    {
        profileSaveSuppressed = saveSuppressed;
        profileFileUnchanged = fileUnchanged;
        inMemoryProfileRestored = memoryRestored;
    }

    public void AddExternalFailure(string label)
    {
        AddFailure(label);
    }

    public void FinalizeAssessment()
    {
        durationReached = measuredDurationSeconds + 0.001f >= targetDurationSeconds;
        minimumMatchesReached = completedMatches >= minimumMatches;
        fullRoleCoverage = HasFullMask(leftRoleMask, roleCount) && HasFullMask(rightRoleMask, roleCount);
        fullCourtCoverage = HasFullMask(courtMask, courtCount);
        noLongStall = maxActiveStallSeconds <= MaximumActiveStallSeconds;
        allocatedMemoryGrowthBytes = baselineAllocatedMemoryBytes <= 0L
            ? 0L
            : Math.Max(0L, peakAllocatedMemoryBytes - baselineAllocatedMemoryBytes);
        memoryWithinBudget = baselineAllocatedMemoryBytes > 0L
            && allocatedMemoryGrowthBytes <= MaximumAllocatedMemoryGrowthBytes;

        AddRequiredFailure(durationReached, "duration");
        AddRequiredFailure(minimumMatchesReached, "minimum-matches");
        AddRequiredFailure(fullRoleCoverage, "role-coverage");
        AddRequiredFailure(fullCourtCoverage, "court-coverage");
        AddRequiredFailure(finiteState, "finite-state");
        AddRequiredFailure(physicsWithinBounds, "physics-bounds");
        AddRequiredFailure(resetIntegrity, "match-reset");
        AddRequiredFailure(transitionIntegrity, "summary-transition");
        AddRequiredFailure(matchDurationWithinLimit, "match-timeout");
        AddRequiredFailure(noLongStall, "active-stall");
        AddRequiredFailure(memorySamplingAvailable, "memory-sample");
        AddRequiredFailure(memoryWithinBudget, "memory-growth");
        AddRequiredFailure(profileSaveSuppressed, "save-suppression");
        AddRequiredFailure(profileFileUnchanged, "profile-file");
        AddRequiredFailure(inMemoryProfileRestored, "profile-memory");
        AddRequiredFailure(normalCompletion, "normal-completion");
        failure = string.Join(",", failures.ToArray());
    }

    private bool HasTerminalFailure
    {
        get
        {
            return !finiteState
                || !physicsWithinBounds
                || !resetIntegrity
                || !transitionIntegrity
                || !matchDurationWithinLimit
                || maxActiveStallSeconds > MaximumActiveStallSeconds
                || !memorySamplingAvailable
                || (baselineAllocatedMemoryBytes > 0L
                    && peakAllocatedMemoryBytes - baselineAllocatedMemoryBytes > MaximumAllocatedMemoryGrowthBytes)
                || failures.Contains("runtime-state")
                || failures.Contains("save-suppression");
        }
    }

    private FireChampionContinuousMatchSoakAction ObserveRestartTransition(FireChampionContinuousMatchSoakSample sample, float deltaSeconds)
    {
        summaryTransitionSeconds += deltaSeconds;
        maxSummaryTransitionSeconds = Mathf.Max(maxSummaryTransitionSeconds, summaryTransitionSeconds);
        if (sample.fixtureIndex == expectedFixtureIndex
            && sample.screen == ScreenState.Playing
            && !sample.matchOver)
        {
            awaitingRestart = false;
            summaryTransitionSeconds = 0.0f;
            currentFixtureIndex = sample.fixtureIndex;
            currentMatchSeconds = 0.0f;
            activeStallSeconds = 0.0f;
            confirmedRestarts++;
            RegisterFixture(sample);
            ValidateFixture(sample);
            ValidateFreshMatch(sample);
            return HasTerminalFailure ? FireChampionContinuousMatchSoakAction.Finish : FireChampionContinuousMatchSoakAction.None;
        }

        if (summaryTransitionSeconds > MaximumSummaryTransitionSeconds)
        {
            transitionIntegrity = false;
            AddFailure("summary-transition");
            return FireChampionContinuousMatchSoakAction.Finish;
        }

        return FireChampionContinuousMatchSoakAction.None;
    }

    private void ObserveActiveMatch(FireChampionContinuousMatchSoakSample sample, float deltaSeconds)
    {
        if (sample.paused)
        {
            transitionIntegrity = false;
            AddFailure("paused");
            return;
        }

        bool scoreAdvanced = sample.TotalScore > lastSample.TotalScore;
        if (sample.TotalScore < lastSample.TotalScore)
        {
            resetIntegrity = false;
            AddFailure("score-regression");
        }

        bool activity = scoreAdvanced
            || sample.rallyHits != lastSample.rallyHits
            || sample.longestRally != lastSample.longestRally
            || sample.waitingForServe != lastSample.waitingForServe
            || Moved(sample, lastSample);
        if (scoreAdvanced)
        {
            scoreEvents++;
        }

        if (activity)
        {
            activityEvents++;
            activeStallSeconds = 0.0f;
        }
        else
        {
            activeStallSeconds += deltaSeconds;
            maxActiveStallSeconds = Mathf.Max(maxActiveStallSeconds, activeStallSeconds);
            if (maxActiveStallSeconds > MaximumActiveStallSeconds)
            {
                AddFailure("active-stall");
            }
        }

        maxLongestRally = Mathf.Max(maxLongestRally, sample.longestRally);
    }

    private FireChampionContinuousMatchSoakAction ObserveCompletedMatch(FireChampionContinuousMatchSoakSample sample)
    {
        if (!ValidCompletedMatchState(sample))
        {
            resetIntegrity = false;
            AddFailure("completion-score");
            return FireChampionContinuousMatchSoakAction.Finish;
        }

        FireChampionSoakMatchRecord record = new FireChampionSoakMatchRecord();
        record.fixtureIndex = sample.fixtureIndex;
        record.leftRole = sample.leftRole;
        record.rightRole = sample.rightRole;
        record.court = sample.court;
        record.leftScore = sample.leftScore;
        record.rightScore = sample.rightScore;
        record.leftGames = sample.leftGames;
        record.rightGames = sample.rightGames;
        record.longestRally = sample.longestRally;
        record.errors = sample.errors;
        record.skillsUsed = sample.skillsUsed;
        record.serveFaults = sample.serveFaults;
        record.elapsedSeconds = currentMatchSeconds;
        matches.Add(record);
        completedMatches++;
        maxLongestRally = Mathf.Max(maxLongestRally, sample.longestRally);

        bool enoughDuration = measuredDurationSeconds + 0.001f >= targetDurationSeconds;
        bool enoughMatches = completedMatches >= minimumMatches;
        bool enoughCoverage = HasFullMask(leftRoleMask, roleCount)
            && HasFullMask(rightRoleMask, roleCount)
            && HasFullMask(courtMask, courtCount);
        bool memoryBaselineReady = baselineAllocatedMemoryBytes > 0L;
        if (enoughDuration && enoughMatches && enoughCoverage && memoryBaselineReady)
        {
            normalCompletion = true;
            return FireChampionContinuousMatchSoakAction.Finish;
        }

        expectedFixtureIndex = currentFixtureIndex + 1;
        awaitingRestart = true;
        summaryTransitionSeconds = 0.0f;
        restartRequests++;
        return FireChampionContinuousMatchSoakAction.StartNextMatch;
    }

    private void RegisterFixture(FireChampionContinuousMatchSoakSample sample)
    {
        if (sample.leftRole >= 0 && sample.leftRole < roleCount)
        {
            leftRoleMask |= 1 << sample.leftRole;
        }
        if (sample.rightRole >= 0 && sample.rightRole < roleCount)
        {
            rightRoleMask |= 1 << sample.rightRole;
        }
        if (sample.court >= 0 && sample.court < courtCount)
        {
            courtMask |= 1 << sample.court;
        }
    }

    private void ValidateFixture(FireChampionContinuousMatchSoakSample sample)
    {
        FireChampionSoakFixture expected = FireChampionContinuousMatchSoakQa.Fixture(sample.fixtureIndex, roleCount, courtCount);
        if (sample.leftRole != expected.leftRole || sample.rightRole != expected.rightRole || sample.court != expected.court)
        {
            resetIntegrity = false;
            AddFailure("fixture-rotation");
        }
    }

    private void ValidateFreshMatch(FireChampionContinuousMatchSoakSample sample)
    {
        bool fresh = sample.screen == ScreenState.Playing
            && sample.mode == GameMode.QuickAi
            && sample.leftScore == 0
            && sample.rightScore == 0
            && sample.leftGames == 0
            && sample.rightGames == 0
            && sample.rallyHits == 0
            && sample.longestRally == 0
            && sample.errors == 0
            && sample.skillsUsed == 0
            && sample.serveFaults == 0
            && !sample.matchOver
            && !sample.paused
            && sample.qaAutoPlay;
        if (!fresh)
        {
            resetIntegrity = false;
            AddFailure("match-reset");
        }
    }

    private void RegisterMemory(FireChampionContinuousMatchSoakSample sample)
    {
        if (completedMatches < MemoryWarmupMatches)
        {
            return;
        }

        if (sample.allocatedMemoryBytes <= 0L)
        {
            memorySamplingAvailable = false;
            AddFailure("memory-sample");
            return;
        }

        if (baselineAllocatedMemoryBytes <= 0L)
        {
            baselineAllocatedMemoryBytes = sample.allocatedMemoryBytes;
            peakAllocatedMemoryBytes = sample.allocatedMemoryBytes;
        }
        else
        {
            peakAllocatedMemoryBytes = Math.Max(peakAllocatedMemoryBytes, sample.allocatedMemoryBytes);
            if (peakAllocatedMemoryBytes - baselineAllocatedMemoryBytes > MaximumAllocatedMemoryGrowthBytes)
            {
                AddFailure("memory-growth");
            }
        }
    }

    private void AddRequiredFailure(bool condition, string label)
    {
        if (!condition)
        {
            AddFailure(label);
        }
    }

    private void AddFailure(string label)
    {
        if (!string.IsNullOrEmpty(label) && !failures.Contains(label))
        {
            failures.Add(label);
        }
    }

    private static bool ValidCompletedScore(int leftScore, int rightScore)
    {
        if (leftScore == rightScore)
        {
            return false;
        }

        int winner = Mathf.Max(leftScore, rightScore);
        int loser = Mathf.Min(leftScore, rightScore);
        return loser >= 0
            && winner >= 7
            && winner <= 11
            && loser <= 10
            && (winner == 11 || winner - loser >= 2);
    }

    private static bool ValidCompletedMatchState(FireChampionContinuousMatchSoakSample sample)
    {
        if (!ValidCompletedScore(sample.leftScore, sample.rightScore))
        {
            return false;
        }

        bool leftWon = sample.leftScore > sample.rightScore;
        return leftWon
            ? sample.leftGames == 1 && sample.rightGames == 0
            : sample.leftGames == 0 && sample.rightGames == 1;
    }

    private static bool HasFullMask(int mask, int count)
    {
        int expected = (1 << Mathf.Clamp(count, 1, 30)) - 1;
        return (mask & expected) == expected;
    }

    private static bool Moved(FireChampionContinuousMatchSoakSample current, FireChampionContinuousMatchSoakSample previous)
    {
        float shuttleDelta = Mathf.Abs(current.shuttleX - previous.shuttleX) + Mathf.Abs(current.shuttleY - previous.shuttleY);
        float leftDelta = Mathf.Abs(current.leftX - previous.leftX) + Mathf.Abs(current.leftY - previous.leftY);
        float rightDelta = Mathf.Abs(current.rightX - previous.rightX) + Mathf.Abs(current.rightY - previous.rightY);
        return shuttleDelta > 0.02f || leftDelta > 0.02f || rightDelta > 0.02f;
    }
}
