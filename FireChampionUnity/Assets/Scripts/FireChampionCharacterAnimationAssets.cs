using System;
using UnityEngine;

public sealed class FireChampionCharacterAnimationAssets
{
    public const int SheetWidth = 1024;
    public const int SheetHeight = 1024;
    public const int CellSize = 256;
    public const int Columns = 4;
    public const int Rows = 4;
    public static readonly Vector2 FootAnchor = new Vector2(128.0f, 232.0f);

    public static readonly string[] RoleCodes =
    {
        "CORE",
        "DASH",
        "HEAVY",
        "TRICK"
    };

    public static readonly string[] RequiredResourcePaths =
    {
        "FireChampion/Characters/Animations/character_core_animation_v1",
        "FireChampion/Characters/Animations/character_dash_animation_v1",
        "FireChampion/Characters/Animations/character_heavy_animation_v1",
        "FireChampion/Characters/Animations/character_trick_animation_v1"
    };

    private readonly Texture2D[] sheets;

    private FireChampionCharacterAnimationAssets(Texture2D[] sheets)
    {
        this.sheets = sheets;
    }

    public static FireChampionCharacterAnimationAssets Load()
    {
        Texture2D[] loaded = new Texture2D[RequiredResourcePaths.Length];
        for (int i = 0; i < RequiredResourcePaths.Length; i++)
        {
            loaded[i] = Resources.Load<Texture2D>(RequiredResourcePaths[i]);
        }

        return new FireChampionCharacterAnimationAssets(loaded);
    }

    public Texture2D Sheet(string roleCode)
    {
        int index = RoleIndex(roleCode);
        if (sheets == null || index < 0 || index >= sheets.Length)
        {
            return null;
        }

        return sheets[index];
    }

    public bool HasSheet(string roleCode)
    {
        return Sheet(roleCode) != null;
    }

    public static int RoleIndex(string roleCode)
    {
        if (string.IsNullOrEmpty(roleCode))
        {
            return -1;
        }

        string normalized = roleCode.Trim().ToUpperInvariant();
        for (int i = 0; i < RoleCodes.Length; i++)
        {
            if (string.Equals(RoleCodes[i], normalized, StringComparison.Ordinal))
            {
                return i;
            }
        }

        return -1;
    }
}
