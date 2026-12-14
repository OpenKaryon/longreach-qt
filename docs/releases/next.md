# Next Longreach Qt release (unreleased)

These notes describe release preparation after the published 0.3.0
pre-release. They do not change the historical validation of 0.3.0.

## Scope and limits

- Qt4 Android CJK font fallback is outside this release's coverage. The
  measured API21 x86_64 painting profile permits only the named
  `painting/cjk-font-fallback` omission; the sixteen ordinary painting checks
  remain mandatory. Gates for other Qt4 ABIs are not expanded in advance.
  [Qt4 Android scope](../targets/qt4-android-lollipop.md#release-scope-cjk-fonts).
- The stock API21 x86_64 emulator's Pico TTS provider crashes at shutdown.
  This is an emulator-provider limitation, not the location of a Qt or
  Longreach patch crash. Qt6's state/input protocol passed 8/0/0, but the
  complete TTS diagnostic remains FAILED and `qualification=false`. The
  global fatal gate is unchanged and Pico crashes are never filtered out.
  Audible output remains unqualified.
  [Qt6 Android scope](../targets/qt6-android-lollipop.md#release-scope-stock-pico64-tts).
