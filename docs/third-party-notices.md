# Sharing terms and third-party notices

The [GNU General Public License v3.0 or later](../LICENSE) (GPL-3.0-or-later) covers
AppForKids code, documentation and original materials, including the synthetic
worksheet sample, to the extent the project holds rights in them. Include the
LICENSE file when you share the source or a build. When you distribute a build, you
must also offer its corresponding source under the GPL. Versions released before the
switch to GPL-3.0-or-later remain under the MIT License.

- **OpenMoji symbols** come from OpenMoji 17.0.0 under CC BY-SA 4.0. AppForKids
  recoloured them and converted them to Android vector drawables. Keep the
  in-app credit and license reference and share adapted symbols under the same
  license. [Source and changes](symbols.md), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
- **OpenMoji counting pictures** (`app/src/main/assets/art/games/pl-*.webp`) also come from
  OpenMoji 17.0.0 under CC BY-SA 4.0. Changes: each drawing is repeated one to four times in a row,
  cropped and converted to WebP, with its colours kept. The adapted pictures stay under CC BY-SA 4.0.
  The art manifest names each drawing's code.
- **Clay art, snail logo and read-aloud recordings** are Gemini-generated outputs.
  Google's Gemini API terms say Google does not claim ownership of original
  generated content. You may reuse and redistribute the bundled outputs with
  your build to the extent the project can grant rights in them. [Gemini API terms](https://ai.google.dev/gemini-api/terms#use-generated)
- **Andika font** (`scripts/fonts/Andika-Bold.ttf`) comes from SIL International under the
  SIL Open Font License 1.1. It stays an unmodified, separate file with its
  [license](../scripts/fonts/OFL.txt). Only the diagram script uses it; the APK ships the
  pictures it draws, not the font.
- **Baloo 2 font** (`app/src/main/res/font/baloo2_bold.ttf`) comes from the Baloo 2 Project Authors
  under the SIL Open Font License 1.1 ([license](licenses/OFL-Baloo2.txt),
  [source](https://github.com/google/fonts/tree/main/ofl/baloo2)). Changes: only the bold weight and
  the Latin letters are kept, and the line height is reduced. The APK ships it for titles.
- **AndroidX and Kotlin runtime libraries** come from the Android Open Source
  Project and from JetBrains and its contributors. Include the Apache 2.0
  license with your APK and retain any upstream notices. [Apache License 2.0](licenses/Apache-2.0.txt),
  [AndroidX source](https://android.googlesource.com/platform/frameworks/support/),
  [Kotlin license](https://github.com/JetBrains/kotlin/blob/master/license/LICENSE.txt)

- **Google Play Asset Delivery library** is only in the Google Play version. It comes from Google under
  the [Play Core SDK terms](https://developer.android.com/guide/playcore/license), not an open-source
  license, and uses Google Play services libraries under the
  [Android SDK license](https://developer.android.com/studio/terms).

Use the invented sample for builds you share while learning. Before you distribute
other material, check that you have permission to share the worksheet content,
pictures and recordings you added. Keep private worksheets and family data out of
the files you distribute.

Where the bundled game content comes from is recorded in
[content provenance](content-provenance.md).

## Agent skills

The skills listed in `skills-lock.json` are development tools for agents and are not part of any app. They
come from `hershalpandya/skills`. Those by Matt Pocock and Cloudflare are under the MIT License, and each
folder under `.agents/skills/` holds its `LICENSE`. The test audit in `harden` is adapted from OpenClaw
(MIT, `LICENSE-openclaw`). Matt Pocock's come from commit `558baad362af1352fb24c7998d758ba15ed8d581`, Cloudflare's from `ff8913ca900023b4b50b7d0db54fb9c321d7d29f`,
and OpenClaw's was last compared at `2c02f45278be9921fa69f04e3e793952977fed0e`.
