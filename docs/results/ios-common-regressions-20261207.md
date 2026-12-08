<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# iOS validation: shared applications outside iOS

The [compact record](ios-common-regressions-20261207.json) binds frozen
common source files, exact SDK providers, native executable bytes, actual
post-run archived binaries, results and frames. Raw screenshots, logs and full
input manifests remain local. The filename follows the record date; actual Docker
engine run timestamps are recorded separately. This is a desktop control, not
new Android/iOS qualification.

## Independent audio directions

The common Qt5/Qt6 selftest now reports `multimedia/audioinput-construct` and
`multimedia/audiooutput-construct` separately. A missing input no longer prevents
constructing/configuring an available output, and vice versa. Each missing
direction gets an explicit named SKIP; a present direction must retain the set
volume. `multimedia/default-audio-routes` remains an observation. Qt4 is unchanged.
Construction/volume checks do not claim capture, streaming or audible sound.

This replaces one aggregate check with two checks, increasing the Qt5/Qt6 check
inventory by one. Do not copy historical totals or loosen SKIP budgets to make
new producers pass. New SDK/app/native profiles must qualify the actual names
and outcomes; the [original iOS snapshot](ios-qualification-20261207.md) remains
bound to its original sources and aggregate check.

The actual shared source group was also linked into an internal native probe:
Qt5 without an audio server produced two named SKIPs; with a software PulseAudio
null sink both directions passed. With a pipe source and **no sink**, input
passed while output explicitly skipped (routes `input=1 output=0`). This is the
one-direction regression that the former aggregate check skipped entirely.
An attempted ALSA output-only setup exposed neither direction and is retained
as an unsuccessful setup, not output-only qualification.

## Desktop regression (partial)

All eight common applications were freshly built and run, including compact
layout, CJK and verified TLS checks. Qt5 uses the freshly built SDK from the
[global Qt3D control](qt5-qt3d-shader-ownership-20261207.md); every common client
links without the permissive duplicate-definition flag. Qt4/Qt6 use immutable
retained SDK images and fresh clients. No Android guest or SDK build ran.

| Linux x86_64 control | Eight-app API PASS/FAIL/SKIP | Additional QML | Additional GL |
| --- | --- | --- | --- |
| Qt4 4.8.7, retained SDK | 396/0/129 | Common Qt4 QML API/compact checks included | Common Qt4 API included |
| Qt5 5.15.19, fresh SDK | 546/0/86 | 50/0/0 | 4/0/0 |
| Qt6 6.8.5, retained SDK | 561/0/52 | 50/0/0 | 4/0/0 |

Native environment: Debian12, Xvfb, Mesa software GL and Noto CJK fonts. This
does not qualify Linux minimum versions, physical GPUs or other ABIs. Qt6's
retained non-PIC Wayland resolver requires explicit non-PIE client linking;
its OpenSSL path and QA runtime XCB dependencies were supplied explicitly.
Initial configuration/link/loader failures are retained and distinguished from
application checks. Four representative Qt5/Qt6 compact Widgets and QML Controls
frames were visually reviewed; full case/frame hashes are in the compact record.

Qt5's optional `--selftest-playback` passed **12/0/0** using software PulseAudio.
The retained Qt6 SDK reports no QMediaPlayer backend. Its separate playback
control actually **failed** (1 fixture PASS, 1 completion-timeout FAIL), and its
audio-route probes exposed no devices. The complete Qt6 control container thus
exited **1**, despite successful ordinary API/QML/GL cases. This is open desktop
media coverage; no failure is converted to SKIP or PASS, and no new iOS playback
qualification follows from it.

Two scope corrections: `lifecycle/foreground-before-gl` waits only
under `Q_OS_IOS`; outside iOS it returns true immediately. `playback/*` runs only
under the opt-in `--selftest-playback`, not ordinary `--selftest`. The new common
QML/layout/CJK/TLS behavior still needs native qualification on Android and on
new iOS app producers. In particular Qt4 Android painting has a zero-SKIP budget,
so absence of CJK fonts must not be hidden by increasing that budget. Android coverage limits remain intact. The desktop regression is **partially addressed**, with
desktop controls now recorded and mobile gates still open.

## Related validation groups

- [global Qt3D patch and fresh non-iOS SDK control](qt5-qt3d-shader-ownership-20261207.md).
- [seven original iOS profiles and 56 application bindings](ios-qualification-20261207.md).
- [TLS fixture rotation and CI expiry/chain/key guard](../tls-loopback-fixture.md).
  The guard is CI-only; it was syntax-reviewed, not executed in the local lab.

Device/ARM/signing, physical hardware and complete UI/lifecycle support remain
separate gates. The same eight shared applications are used throughout.

## Native payload expectations after the audio split

The public legacy exporter now includes complete named expectations rather
than relying on local payload overlays. `scripts/run/ios-legacy/native-expectations.json`
retains the original Qt5 SDK4.0/4.3 and Qt6 SDK5.0 baseline maps, with hashes bound
to the historical snapshot. The Qt5 maps match exactly across both SDK profiles.
The explicit inventory transformation uses the original hash-bound native route
observations: Qt5 input1/output1, Qt6 input0/output1. Each available direction
must now PASS independently; absent input on Qt6 remains one named SKIP.

Predicted new API contracts are Qt5 **507/0/103** and Qt6 **500/0/86**. These
are expectations, not new runtime results. All other names/statuses remain the
original independent contract. Fresh SDK/app/native checks must confirm them;
do not change the contract to fit an unexpected result. Functional unit tests
verify the historical bindings, exact inventory delta and supported SDK profiles.

The exporter also emits focused QML/GL payloads using the newly built common
bundles and the original independently bound named requirements (50 and 4 PASS).
Qt5 additionally emits the 12-check WAV contract from the original SDK4.0 run;
its SDK4.3 branch still requires its own new native confirmation. Qt6 gets no
invented WAV qualification profile. The focused result hashes and source profile
are retained in each expectation lineage.

The expectation lineage preserves the original **CRLF authoring bytes** of the
public snapshot JSON. Git stores its LF representation. The focused functional
test reconstructs the explicit LF/CRLF representations and requires the recorded
SHA to match exactly one; it does not replace any producer fingerprint with a
normalized hash. Both native SDK input bytes and snapshot metadata byte variants
remain explicitly distinguishable.
