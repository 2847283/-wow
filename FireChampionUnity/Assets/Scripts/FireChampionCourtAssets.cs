using UnityEngine;

public sealed class FireChampionCourtAssets
{
    public const int BackgroundWidth = 1280;
    public const int BackgroundHeight = 720;

    public static readonly string[] RequiredResourcePaths =
    {
        "FireChampion/Courts/court_dojo_background",
        "FireChampion/Courts/court_rooftop_background",
        "FireChampion/Courts/court_future_background"
    };

    private readonly Texture2D[] backgrounds;

    private FireChampionCourtAssets(Texture2D[] backgrounds)
    {
        this.backgrounds = backgrounds;
    }

    public static FireChampionCourtAssets Load()
    {
        Texture2D[] loaded = new Texture2D[RequiredResourcePaths.Length];
        for (int i = 0; i < RequiredResourcePaths.Length; i++)
        {
            loaded[i] = Resources.Load<Texture2D>(RequiredResourcePaths[i]);
        }

        return new FireChampionCourtAssets(loaded);
    }

    public Texture2D Background(int index)
    {
        if (backgrounds == null || backgrounds.Length == 0)
        {
            return null;
        }

        int selectedIndex = Mathf.Clamp(index, 0, backgrounds.Length - 1);
        Texture2D selected = LoadAt(selectedIndex);
        if (selected != null)
        {
            return selected;
        }

        for (int i = 0; i < backgrounds.Length; i++)
        {
            Texture2D fallback = LoadAt(i);
            if (fallback != null)
            {
                return fallback;
            }
        }

        return null;
    }

    private Texture2D LoadAt(int index)
    {
        if (index < 0 || index >= backgrounds.Length)
        {
            return null;
        }

        if (backgrounds[index] == null && index < RequiredResourcePaths.Length)
        {
            backgrounds[index] = Resources.Load<Texture2D>(RequiredResourcePaths[index]);
        }

        return backgrounds[index];
    }
}
