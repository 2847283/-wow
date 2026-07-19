using UnityEngine;

public sealed class FireChampionFontAssets
{
    public const string UiFontResourcePath = "FireChampion/Fonts/NotoSansSC-Regular";
    public const string LicenseResourcePath = "FireChampion/Fonts/NotoSansSC-LICENSE";
    public const string GlyphWarmupResourcePath = "FireChampion/Fonts/fire_champion_font_glyphs";

    public static readonly int[] WarmupSizes = { 11, 12, 13, 14, 16, 17, 18, 22, 26, 28, 29, 30 };

    public Font UiFont { get; private set; }
    public TextAsset LicenseText { get; private set; }
    public TextAsset GlyphWarmupText { get; private set; }

    public bool IsReady
    {
        get { return UiFont != null && LicenseText != null && GlyphWarmupText != null; }
    }

    public static FireChampionFontAssets Load()
    {
        return new FireChampionFontAssets
        {
            UiFont = Resources.Load<Font>(UiFontResourcePath),
            LicenseText = Resources.Load<TextAsset>(LicenseResourcePath),
            GlyphWarmupText = Resources.Load<TextAsset>(GlyphWarmupResourcePath)
        };
    }

    public bool WarmUp()
    {
        if (UiFont == null || GlyphWarmupText == null || string.IsNullOrEmpty(GlyphWarmupText.text))
        {
            return false;
        }

        string glyphs = GlyphWarmupText.text;
        for (int i = 0; i < WarmupSizes.Length; i++)
        {
            int size = WarmupSizes[i];
            UiFont.RequestCharactersInTexture(glyphs, size, FontStyle.Normal);
            UiFont.RequestCharactersInTexture(glyphs, size, FontStyle.Bold);
        }

        return true;
    }
}
