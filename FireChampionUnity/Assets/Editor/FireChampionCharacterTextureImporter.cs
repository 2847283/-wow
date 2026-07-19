#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public sealed class FireChampionCharacterTextureImporter : AssetPostprocessor
{
    private const string RuntimeAnimationFolder = "Assets/Resources/FireChampion/Characters/Animations/";

    private void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith(RuntimeAnimationFolder) || assetPath.Contains("/_sources/"))
        {
            return;
        }

        TextureImporter importer = (TextureImporter)assetImporter;
        importer.textureType = TextureImporterType.Default;
        importer.sRGBTexture = true;
        importer.alphaSource = TextureImporterAlphaSource.FromInput;
        importer.alphaIsTransparency = true;
        importer.mipmapEnabled = false;
        importer.isReadable = false;
        importer.npotScale = TextureImporterNPOTScale.None;
        importer.wrapMode = TextureWrapMode.Clamp;
        importer.filterMode = FilterMode.Bilinear;
        importer.textureCompression = TextureImporterCompression.Uncompressed;
        importer.maxTextureSize = FireChampionCharacterAnimationAssets.SheetWidth;
    }
}
#endif
