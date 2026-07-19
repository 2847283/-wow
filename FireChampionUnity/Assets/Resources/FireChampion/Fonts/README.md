# Fire Champion Bundled Font

- Runtime font: `NotoSansSC-Regular.otf`
- Upstream: `https://github.com/notofonts/noto-cjk/tree/main/Sans/SubsetOTF/SC`
- Upstream file: `https://github.com/notofonts/noto-cjk/blob/main/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf`
- License: SIL Open Font License 1.1, preserved in `NotoSansSC-LICENSE.txt`
- Download date: 2026-07-14
- Font SHA256: `FAA6C9DF652116DDE789D351359F3D7E5D2285A2B2A1F04A2D7244DF706D5EA9`
- License SHA256: `6A73F9541C2DE74158C0E7CF6B0A58EF774F5A780BF191F2D7EC9CC53EFE2BF2`

`FireChampionFontAssets` loads the font through Unity Resources. The project-authored `fire_champion_font_glyphs.txt` contains the runtime ASCII/CJK coverage set, and startup requests those glyphs at all current GUI sizes before the first screen is drawn. `FireChampionProjectValidator` checks the font, license text, theme binding, warmup call, and CJK coverage against gameplay scripts and balance data.
