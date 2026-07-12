using System.Collections.Generic;
using UnityEngine;

public struct FireChampionWorldSceneContext
{
    public FireChampionWorldRenderContext world;
    public PlayerActor leftPlayer;
    public PlayerActor rightPlayer;
    public Color leftAccent;
    public Color rightAccent;
    public Vector2 leftRacketWorld;
    public Vector2 rightRacketWorld;
    public IReadOnlyList<FireChampionVfxEvent> vfxEvents;
    public bool showServePrompt;
    public Side servingSide;
    public bool rightSideIsAi;
}

public static class FireChampionWorldSceneRenderer
{
    private const float ServePromptWidth = 180.0f;
    private const float ServePromptHeight = 36.0f;
    private const float ServePromptY = 116.0f;

    public static void Draw(FireChampionWorldSceneContext context)
    {
        FireChampionWorldRenderContext world = context.world;
        FireChampionMatchRenderer.DrawBackground(world);

        Vector2 leftBase = FireChampionMatchRenderer.WorldToScreen(world, new Vector2(-world.courtHalfWidth, 0.0f));
        Vector2 rightBase = FireChampionMatchRenderer.WorldToScreen(world, new Vector2(world.courtHalfWidth, 0.0f));
        FireChampionMatchRenderer.DrawCourtSurface(world, leftBase, rightBase);
        FireChampionMatchRenderer.DrawNet(world);
        FireChampionMatchRenderer.DrawPracticeTarget(world);
        FireChampionMatchRenderer.DrawTutorialTargetMarker(world);

        FireChampionMatchRenderer.DrawPlayer(world, context.leftPlayer, context.leftAccent, context.leftRacketWorld);
        FireChampionMatchRenderer.DrawPlayer(world, context.rightPlayer, context.rightAccent, context.rightRacketWorld);
        FireChampionVfxRenderer.Draw(world, context.vfxEvents);
        FireChampionMatchRenderer.DrawShuttle(world);

        if (context.showServePrompt)
        {
            DrawServePrompt(world.pixel, context.servingSide, context.rightSideIsAi);
        }
    }

    public static bool ShouldShowServePrompt(ScreenState screen, bool waitingForServe)
    {
        return screen == ScreenState.Playing && waitingForServe;
    }

    public static string ServePromptText(Side side, bool rightSideIsAi)
    {
        if (side == Side.Left)
        {
            return "P1 发球";
        }

        return rightSideIsAi ? "P2/AI 发球" : "P2 发球";
    }

    public static Rect ServePromptRect(float screenWidth)
    {
        return new Rect(screenWidth * 0.5f - ServePromptWidth * 0.5f, ServePromptY, ServePromptWidth, ServePromptHeight);
    }

    private static void DrawServePrompt(Texture2D pixel, Side servingSide, bool rightSideIsAi)
    {
        Rect prompt = ServePromptRect(Screen.width);
        FireChampionGuiDrawing.DrawPanel(pixel, prompt.x, prompt.y, prompt.width, prompt.height, new Color(0.0f, 0.0f, 0.0f, 0.72f));
        GUI.Label(new Rect(prompt.x + 18.0f, prompt.y + 7.0f, prompt.width - 28.0f, 24.0f), "<color=white>" + ServePromptText(servingSide, rightSideIsAi) + "</color>");
    }
}
