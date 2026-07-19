using UnityEngine;

public struct TutorialProgressResult
{
    public bool advanced;
    public bool completed;
    public string message;
}

public sealed class TutorialProgressTracker
{
    private float stuckHintDelaySeconds = 7.5f;

    public int Step { get; private set; }
    public int LeftHits { get; private set; }
    public int SkillBaseline { get; private set; }
    public float StepTimer { get; private set; }
    public string RecoveryHint { get; private set; }
    public string FailureReason { get; private set; }
    public bool Moved { get; private set; }
    public bool Jumped { get; private set; }
    public ShotType LastLeftShot { get; private set; }

    public bool IsComplete
    {
        get { return Step >= TutorialCoachData.StepCount; }
    }

    public void Configure(float requestedStuckHintDelaySeconds)
    {
        if (!float.IsNaN(requestedStuckHintDelaySeconds)
            && !float.IsInfinity(requestedStuckHintDelaySeconds)
            && requestedStuckHintDelaySeconds > 0.0f)
        {
            stuckHintDelaySeconds = requestedStuckHintDelaySeconds;
        }
    }

    public TutorialCoachStep CurrentStep
    {
        get { return TutorialCoachData.Step(Step); }
    }

    public void Reset(int currentSkillUses)
    {
        Step = 0;
        LeftHits = 0;
        SkillBaseline = currentSkillUses;
        StepTimer = 0.0f;
        RecoveryHint = "";
        FailureReason = "";
        Moved = false;
        Jumped = false;
        LastLeftShot = ShotType.Flat;
    }

    public void RecordInput(GameInput input)
    {
        Moved = Moved || Mathf.Abs(input.horizontal) > 0;
        Jumped = Jumped || input.jumpPressed;
    }

    public void RecordLeftHit(ShotType shot)
    {
        LeftHits++;
        LastLeftShot = shot;
    }

    public void MarkFailure(string reason)
    {
        FailureReason = string.IsNullOrEmpty(reason) ? "回合中断" : reason;
        StepTimer = stuckHintDelaySeconds;
    }

    public void ClearTransientHints()
    {
        RecoveryHint = "";
        FailureReason = "";
    }

    public void UpdateCoachTimer(float dt)
    {
        if (IsComplete)
        {
            ClearTransientHints();
            return;
        }

        StepTimer += Mathf.Max(0.0f, dt);
        TutorialCoachStep step = TutorialCoachData.Step(Step);
        if (!string.IsNullOrEmpty(FailureReason))
        {
            RecoveryHint = "刚才" + FailureReason + "。 " + step.stuckHint;
        }
        else
        {
            RecoveryHint = StepTimer >= stuckHintDelaySeconds ? step.stuckHint : "";
        }
    }

    public TutorialProgressResult Evaluate(bool waitingForServe, Side lastHitter, int currentSkillUses)
    {
        if (IsComplete)
        {
            return new TutorialProgressResult();
        }

        if (Step == 0 && Moved && Jumped)
        {
            return Advance("移动和跳跃完成");
        }

        if (Step == 1 && !waitingForServe && lastHitter == Side.Left)
        {
            return Advance("发球完成");
        }

        if (Step == 2 && LeftHits > 0)
        {
            return Advance("成功击球");
        }

        if (Step == 3 && LastLeftShot == ShotType.Smash)
        {
            return Advance("扣杀完成");
        }

        if (Step == 4 && currentSkillUses > SkillBaseline)
        {
            Step = TutorialCoachData.StepCount;
            StepTimer = 0.0f;
            ClearTransientHints();
            return new TutorialProgressResult
            {
                advanced = true,
                completed = true,
                message = "教程完成，可以自由练习或返回主菜单"
            };
        }

        return new TutorialProgressResult();
    }

    public TutorialProgressResult Advance(string message)
    {
        Step = Mathf.Min(Step + 1, TutorialCoachData.StepCount);
        StepTimer = 0.0f;
        ClearTransientHints();
        return new TutorialProgressResult
        {
            advanced = true,
            completed = IsComplete,
            message = message
        };
    }

    public string InstructionText()
    {
        if (!IsComplete)
        {
            return TutorialCoachData.Step(Step).instruction;
        }

        return "教程完成。继续练习回合，或返回主菜单进入快速比赛/本地双人。";
    }

    public string ProgressText(bool waitingForServe, int currentSkillUses, float currentEnergy, float maxEnergy)
    {
        if (Step == 0)
        {
            return "进度: 移动 " + DoneText(Moved) + " · 跳跃 " + DoneText(Jumped);
        }

        if (Step == 1)
        {
            return waitingForServe ? "进度: 等待发球，按 F 出球" : "进度: 发球已完成";
        }

        if (Step == 2)
        {
            return "进度: 已成功击球 " + LeftHits + " 次";
        }

        if (Step == 3)
        {
            return "进度: 最近一次击球 " + ShotLabel(LastLeftShot);
        }

        if (Step == 4)
        {
            int skillUses = Mathf.Max(0, currentSkillUses - SkillBaseline);
            return "进度: 技能使用 " + skillUses + " 次 · 当前能量 " + currentEnergy.ToString("0.0") + "/" + maxEnergy.ToString("0.#");
        }

        return "进度: 教程完成";
    }

    public string HintText()
    {
        if (!IsComplete)
        {
            return TutorialCoachData.Step(Step).hint;
        }

        return "可以继续练习，也可以返回主菜单开始快速比赛或本地双人。";
    }

    private static string DoneText(bool done)
    {
        return done ? "完成" : "未完成";
    }

    private static string ShotLabel(ShotType shot)
    {
        if (shot == ShotType.High) return "高远/挑高";
        if (shot == ShotType.Drop) return "短吊";
        if (shot == ShotType.Smash) return "扣杀";
        return "平抽";
    }
}
