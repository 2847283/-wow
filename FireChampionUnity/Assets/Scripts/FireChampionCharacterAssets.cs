using UnityEngine;

public sealed class FireChampionCharacterAssets
{
    public const int CutoutWidth = 512;
    public const int CutoutHeight = 512;

    public static readonly string[] RequiredResourcePaths =
    {
        "FireChampion/Characters/character_core_cutout",
        "FireChampion/Characters/character_dash_cutout",
        "FireChampion/Characters/character_heavy_cutout",
        "FireChampion/Characters/character_trick_cutout"
    };

    private readonly Texture2D[] cutouts;

    private FireChampionCharacterAssets(Texture2D[] cutouts)
    {
        this.cutouts = cutouts;
    }

    public static FireChampionCharacterAssets Load()
    {
        Texture2D[] loaded = new Texture2D[RequiredResourcePaths.Length];
        for (int i = 0; i < RequiredResourcePaths.Length; i++)
        {
            loaded[i] = Resources.Load<Texture2D>(RequiredResourcePaths[i]);
        }

        return new FireChampionCharacterAssets(loaded);
    }

    public Texture2D Cutout(int index)
    {
        if (cutouts == null || index < 0 || index >= cutouts.Length)
        {
            return null;
        }

        return cutouts[index];
    }
}
