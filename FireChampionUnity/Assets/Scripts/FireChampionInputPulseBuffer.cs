using UnityEngine;

public sealed class FireChampionInputPulseBuffer
{
    private float jumpTimer;
    private float swingTimer;
    private float skillTimer;
    private bool swingDropIntent;

    public GameInput Apply(GameInput input, float deltaTime, BalanceSwingTuning tuning)
    {
        BalanceSwingTuning safeTuning = tuning ?? new BalanceSwingTuning();
        if (input.jumpPressed)
        {
            jumpTimer = safeTuning.networkJumpPulseTime;
        }

        if (input.swingPressed)
        {
            swingTimer = safeTuning.networkSwingPulseTime;
            swingDropIntent = input.dropIntent;
        }

        if (input.skillPressed)
        {
            skillTimer = safeTuning.networkSkillPulseTime;
        }

        float dt = Mathf.Max(0.0f, deltaTime);
        jumpTimer = Mathf.Max(0.0f, jumpTimer - dt);
        swingTimer = Mathf.Max(0.0f, swingTimer - dt);
        skillTimer = Mathf.Max(0.0f, skillTimer - dt);
        input.jumpPressed = jumpTimer > 0.0f;
        input.swingPressed = swingTimer > 0.0f;
        input.skillPressed = skillTimer > 0.0f;
        input.dropIntent = input.swingPressed && swingDropIntent;
        if (!input.swingPressed)
        {
            swingDropIntent = false;
        }

        return input;
    }

    public void Reset()
    {
        jumpTimer = 0.0f;
        swingTimer = 0.0f;
        skillTimer = 0.0f;
        swingDropIntent = false;
    }
}
