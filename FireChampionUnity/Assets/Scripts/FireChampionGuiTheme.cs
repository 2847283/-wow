using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class FireChampionGuiTheme : IDisposable
{
    private const int SliceTextureSize = 16;

    private readonly List<UnityEngine.Object> ownedObjects = new List<UnityEngine.Object>();
    private GUISkin regularSkin;
    private GUISkin highContrastSkin;

    public bool IsReady
    {
        get { return regularSkin != null && highContrastSkin != null; }
    }

    public void Apply(GUISkin source, BalanceUiThemeTuning tuning, bool highContrast, Font uiFont)
    {
        if (!IsReady && source != null)
        {
            BalanceUiThemeTuning safeTuning = tuning ?? new BalanceUiThemeTuning();
            regularSkin = BuildSkin(source, safeTuning, false, uiFont);
            highContrastSkin = BuildSkin(source, safeTuning, true, uiFont);
        }

        GUISkin selected = highContrast ? highContrastSkin : regularSkin;
        if (selected != null)
        {
            GUI.skin = selected;
        }
    }

    public static Color InfoPanelColor(BalanceUiThemeTuning tuning, bool highContrast)
    {
        if (highContrast)
        {
            return new Color(0.0f, 0.0f, 0.0f, 0.985f);
        }

        return tuning == null
            ? new Color(0.035f, 0.045f, 0.055f, 0.97f)
            : tuning.infoPanel.ToColor(new Color(0.035f, 0.045f, 0.055f, 0.97f));
    }

    public static Color InfoTextColor(BalanceUiThemeTuning tuning, bool highContrast)
    {
        if (highContrast)
        {
            return Color.white;
        }

        return tuning == null
            ? new Color(0.94f, 0.96f, 0.98f, 1.0f)
            : tuning.textPrimary.ToColor(new Color(0.94f, 0.96f, 0.98f, 1.0f));
    }

    public static Color AccentPrimaryColor(BalanceUiThemeTuning tuning)
    {
        return tuning == null
            ? new Color(0.98f, 0.74f, 0.25f, 1.0f)
            : tuning.accentPrimary.ToColor(new Color(0.98f, 0.74f, 0.25f, 1.0f));
    }

    public static Color AccentSecondaryColor(BalanceUiThemeTuning tuning)
    {
        return tuning == null
            ? new Color(0.22f, 0.83f, 0.95f, 1.0f)
            : tuning.accentSecondary.ToColor(new Color(0.22f, 0.83f, 0.95f, 1.0f));
    }

    public static float ContrastRatio(Color first, Color second)
    {
        float firstLuminance = RelativeLuminance(first);
        float secondLuminance = RelativeLuminance(second);
        float brighter = Mathf.Max(firstLuminance, secondLuminance);
        float darker = Mathf.Min(firstLuminance, secondLuminance);
        return (brighter + 0.05f) / (darker + 0.05f);
    }

    public void Dispose()
    {
        for (int i = ownedObjects.Count - 1; i >= 0; i--)
        {
            UnityEngine.Object owned = ownedObjects[i];
            if (owned == null)
            {
                continue;
            }

            if (Application.isPlaying)
            {
                UnityEngine.Object.Destroy(owned);
            }
            else
            {
                UnityEngine.Object.DestroyImmediate(owned);
            }
        }

        ownedObjects.Clear();
        regularSkin = null;
        highContrastSkin = null;
    }

    private GUISkin BuildSkin(GUISkin source, BalanceUiThemeTuning tuning, bool highContrast, Font uiFont)
    {
        GUISkin skin = UnityEngine.Object.Instantiate(source);
        skin.name = highContrast ? "Fire Champion High Contrast" : "Fire Champion";
        ownedObjects.Add(skin);
        ApplyFont(skin, uiFont);

        Color text = highContrast ? Color.white : tuning.textPrimary.ToColor(Color.white);
        Color muted = highContrast ? new Color(0.84f, 0.86f, 0.88f, 1.0f) : tuning.textMuted.ToColor(text);
        Color normal = highContrast ? new Color(0.015f, 0.015f, 0.015f, 1.0f) : tuning.controlNormal.ToColor(Color.black);
        Color hover = highContrast
            ? new Color(0.07f, 0.19f, 0.22f, 1.0f)
            : tuning.controlHover.ToColor(normal);
        Color active = highContrast
            ? new Color(0.16f, 0.32f, 0.35f, 1.0f)
            : tuning.controlActive.ToColor(hover);
        Color field = highContrast ? Color.black : tuning.fieldNormal.ToColor(Color.black);
        Color accentPrimary = AccentPrimaryColor(tuning);
        Color accentSecondary = AccentSecondaryColor(tuning);
        Color track = highContrast ? Color.black : tuning.sliderTrack.ToColor(normal);
        Color border = highContrast ? Color.white : Color.Lerp(muted, accentSecondary, 0.28f);
        int radius = Mathf.Clamp(tuning.cornerRadius, 0, 8);
        int borderWidth = Mathf.Clamp(tuning.borderWidth, 1, 3);
        RectOffset sliceBorder = new RectOffset(radius + 1, radius + 1, radius + 1, radius + 1);

        ConfigureLabel(skin.label, tuning.labelFontSize, text, true);
        ConfigureLabel(skin.box, tuning.buttonFontSize, text, true);
        skin.box.border = sliceBorder;
        skin.box.normal.background = CreateRoundedTexture(normal, border, radius, borderWidth, "box");

        ConfigureButton(
            skin.button,
            tuning,
            text,
            CreateRoundedTexture(normal, border, radius, borderWidth, "button-normal"),
            CreateRoundedTexture(hover, accentSecondary, radius, borderWidth, "button-hover"),
            CreateRoundedTexture(active, accentPrimary, radius, borderWidth, "button-active"),
            sliceBorder);

        Texture2D fieldNormal = CreateRoundedTexture(field, border, radius, borderWidth, "field-normal");
        Texture2D fieldFocused = CreateRoundedTexture(field, accentSecondary, radius, borderWidth, "field-focused");
        ConfigureTextInput(skin.textField, tuning, text, fieldNormal, fieldFocused, sliceBorder, false);
        ConfigureTextInput(skin.textArea, tuning, text, fieldNormal, fieldFocused, sliceBorder, true);

        ConfigureLabel(skin.toggle, tuning.labelFontSize, text, false);
        skin.toggle.onNormal.textColor = accentPrimary;
        skin.toggle.onHover.textColor = accentPrimary;
        skin.toggle.onFocused.textColor = accentPrimary;

        ConfigureSlider(
            skin.horizontalSlider,
            skin.horizontalSliderThumb,
            tuning,
            CreateRoundedTexture(track, border, 3, 1, "slider-track"),
            CreateRoundedTexture(accentSecondary, accentSecondary, radius, 1, "slider-thumb"),
            CreateRoundedTexture(accentPrimary, accentPrimary, radius, 1, "slider-thumb-hover"));

        ConfigureScrollbars(skin, track, normal, hover, accentPrimary, border, radius, borderWidth);

        skin.settings.cursorColor = accentPrimary;
        skin.settings.selectionColor = new Color(accentSecondary.r, accentSecondary.g, accentSecondary.b, 0.52f);
        return skin;
    }

    public static void ApplyFont(GUISkin skin, Font uiFont)
    {
        if (skin == null || uiFont == null)
        {
            return;
        }

        skin.font = uiFont;
        skin.label.font = uiFont;
        skin.box.font = uiFont;
        skin.button.font = uiFont;
        skin.toggle.font = uiFont;
        skin.textField.font = uiFont;
        skin.textArea.font = uiFont;
        skin.horizontalSlider.font = uiFont;
        skin.horizontalSliderThumb.font = uiFont;
        skin.verticalSlider.font = uiFont;
        skin.verticalSliderThumb.font = uiFont;
        skin.horizontalScrollbar.font = uiFont;
        skin.horizontalScrollbarThumb.font = uiFont;
        skin.verticalScrollbar.font = uiFont;
        skin.verticalScrollbarThumb.font = uiFont;
        skin.scrollView.font = uiFont;

        GUIStyle[] customStyles = skin.customStyles;
        if (customStyles == null)
        {
            return;
        }

        for (int i = 0; i < customStyles.Length; i++)
        {
            if (customStyles[i] != null)
            {
                customStyles[i].font = uiFont;
            }
        }
    }

    private static void ConfigureLabel(GUIStyle style, int fontSize, Color text, bool wordWrap)
    {
        style.fontSize = fontSize;
        style.richText = true;
        style.wordWrap = wordWrap;
        ApplyTextColors(style, text);
    }

    private static void ConfigureButton(
        GUIStyle style,
        BalanceUiThemeTuning tuning,
        Color text,
        Texture2D normal,
        Texture2D hover,
        Texture2D active,
        RectOffset border)
    {
        style.fontSize = tuning.buttonFontSize;
        style.richText = true;
        style.wordWrap = true;
        style.alignment = TextAnchor.MiddleCenter;
        style.padding = new RectOffset(
            tuning.horizontalPadding,
            tuning.horizontalPadding,
            tuning.verticalPadding,
            tuning.verticalPadding);
        style.border = border;
        style.normal.background = normal;
        style.hover.background = hover;
        style.active.background = active;
        style.focused.background = hover;
        style.onNormal.background = active;
        style.onHover.background = hover;
        style.onActive.background = active;
        style.onFocused.background = hover;
        ApplyTextColors(style, text);
    }

    private static void ConfigureTextInput(
        GUIStyle style,
        BalanceUiThemeTuning tuning,
        Color text,
        Texture2D normal,
        Texture2D focused,
        RectOffset border,
        bool wordWrap)
    {
        style.fontSize = tuning.textFieldFontSize;
        style.wordWrap = wordWrap;
        style.alignment = wordWrap ? TextAnchor.UpperLeft : TextAnchor.MiddleLeft;
        style.padding = new RectOffset(
            tuning.horizontalPadding,
            tuning.horizontalPadding,
            tuning.verticalPadding,
            tuning.verticalPadding);
        style.border = border;
        style.normal.background = normal;
        style.hover.background = focused;
        style.focused.background = focused;
        style.active.background = focused;
        style.onNormal.background = normal;
        style.onHover.background = focused;
        style.onFocused.background = focused;
        style.onActive.background = focused;
        ApplyTextColors(style, text);
    }

    private static void ConfigureSlider(
        GUIStyle trackStyle,
        GUIStyle thumbStyle,
        BalanceUiThemeTuning tuning,
        Texture2D track,
        Texture2D thumb,
        Texture2D thumbHover)
    {
        trackStyle.normal.background = track;
        trackStyle.hover.background = track;
        trackStyle.active.background = track;
        trackStyle.fixedHeight = 8.0f;
        trackStyle.border = new RectOffset(4, 4, 4, 4);
        trackStyle.margin = new RectOffset(trackStyle.margin.left, trackStyle.margin.right, 7, 7);

        thumbStyle.normal.background = thumb;
        thumbStyle.hover.background = thumbHover;
        thumbStyle.active.background = thumbHover;
        thumbStyle.focused.background = thumbHover;
        thumbStyle.fixedWidth = tuning.sliderThumbWidth;
        thumbStyle.fixedHeight = tuning.sliderThumbHeight;
        thumbStyle.border = new RectOffset(4, 4, 4, 4);
    }

    private void ConfigureScrollbars(
        GUISkin skin,
        Color track,
        Color normal,
        Color hover,
        Color accent,
        Color border,
        int radius,
        int borderWidth)
    {
        Texture2D scrollTrack = CreateRoundedTexture(track, border, radius, borderWidth, "scroll-track");
        Texture2D scrollThumb = CreateRoundedTexture(normal, border, radius, borderWidth, "scroll-thumb");
        Texture2D scrollThumbHover = CreateRoundedTexture(hover, accent, radius, borderWidth, "scroll-thumb-hover");
        ConfigureScrollbarStyle(skin.verticalScrollbar, scrollTrack, 14.0f, 0.0f);
        ConfigureScrollbarStyle(skin.horizontalScrollbar, scrollTrack, 0.0f, 14.0f);
        ConfigureScrollbarThumb(skin.verticalScrollbarThumb, scrollThumb, scrollThumbHover, 14.0f, 0.0f);
        ConfigureScrollbarThumb(skin.horizontalScrollbarThumb, scrollThumb, scrollThumbHover, 0.0f, 14.0f);
    }

    private static void ConfigureScrollbarStyle(GUIStyle style, Texture2D background, float width, float height)
    {
        style.normal.background = background;
        style.hover.background = background;
        style.active.background = background;
        style.border = new RectOffset(4, 4, 4, 4);
        if (width > 0.0f) style.fixedWidth = width;
        if (height > 0.0f) style.fixedHeight = height;
    }

    private static void ConfigureScrollbarThumb(GUIStyle style, Texture2D normal, Texture2D hover, float width, float height)
    {
        style.normal.background = normal;
        style.hover.background = hover;
        style.active.background = hover;
        style.focused.background = hover;
        style.border = new RectOffset(4, 4, 4, 4);
        if (width > 0.0f) style.fixedWidth = width;
        if (height > 0.0f) style.fixedHeight = height;
    }

    private static void ApplyTextColors(GUIStyle style, Color text)
    {
        style.normal.textColor = text;
        style.hover.textColor = text;
        style.active.textColor = text;
        style.focused.textColor = text;
        style.onNormal.textColor = text;
        style.onHover.textColor = text;
        style.onActive.textColor = text;
        style.onFocused.textColor = text;
    }

    private Texture2D CreateRoundedTexture(Color fill, Color border, int radius, int borderWidth, string suffix)
    {
        Texture2D texture = new Texture2D(SliceTextureSize, SliceTextureSize, TextureFormat.RGBA32, false);
        texture.name = "FireChampionGui-" + suffix;
        texture.hideFlags = HideFlags.HideAndDontSave;
        texture.wrapMode = TextureWrapMode.Clamp;
        texture.filterMode = FilterMode.Bilinear;
        Color transparent = new Color(0.0f, 0.0f, 0.0f, 0.0f);

        for (int y = 0; y < SliceTextureSize; y++)
        {
            for (int x = 0; x < SliceTextureSize; x++)
            {
                bool outer = RoundedContains(x, y, SliceTextureSize, radius);
                bool inner = RoundedContains(
                    x - borderWidth,
                    y - borderWidth,
                    SliceTextureSize - borderWidth * 2,
                    Mathf.Max(0, radius - borderWidth));
                texture.SetPixel(x, y, !outer ? transparent : (inner ? fill : border));
            }
        }

        texture.Apply(false, true);
        ownedObjects.Add(texture);
        return texture;
    }

    private static bool RoundedContains(int x, int y, int size, int radius)
    {
        if (size <= 0 || x < 0 || y < 0 || x >= size || y >= size)
        {
            return false;
        }

        if (radius <= 0)
        {
            return true;
        }

        float px = x + 0.5f;
        float py = y + 0.5f;
        float nearestX = Mathf.Clamp(px, radius, size - radius);
        float nearestY = Mathf.Clamp(py, radius, size - radius);
        float dx = px - nearestX;
        float dy = py - nearestY;
        return dx * dx + dy * dy <= radius * radius;
    }

    private static float RelativeLuminance(Color color)
    {
        return 0.2126f * LinearChannel(color.r)
            + 0.7152f * LinearChannel(color.g)
            + 0.0722f * LinearChannel(color.b);
    }

    private static float LinearChannel(float channel)
    {
        channel = Mathf.Clamp01(channel);
        return channel <= 0.03928f
            ? channel / 12.92f
            : Mathf.Pow((channel + 0.055f) / 1.055f, 2.4f);
    }
}
