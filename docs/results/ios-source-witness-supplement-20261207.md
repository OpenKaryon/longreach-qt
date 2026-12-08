<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Additional exact iOS source-file witness

The [reconstruction record](ios-source-witness-supplement-20261207.json) resolves
one input previously listed as lacking a published Git witness in the
[original snapshot](ios-qualification-20261207.md). It identifies the original
raw `patches/qt5/ios-legacy-modules/01-avfoundation-legacy.patch` bytes in three
SDK ledgers: Qt5/iOS4.3, the inherited parent of final Qt5/iOS4.0 AVFoundation,
and Qt5/iOS17.2.

The retained patch has mixed endings: 378 lines use CRLF, the rest LF. Its text
matches the published `c4e3729` Git blob exactly. Reading that LF blob and
inserting CR immediately before LF at the listed one-based line numbers
reconstructs **every original byte** and SHA256
`f491d5c9644e751ef3883ced52c5e93227989582206ebe06f346f285ffd275d6`.
This is an exact selected-file witness with an explicit byte transformation.

Original SDK fingerprints, installed manifests, snapshot JSON, native results
and failures stay unchanged. The supplementary record gives both the retained
CRLF authoring hash and the Git LF hash of the snapshot metadata. No producer
ID is replaced by a normalized hash. The expectation fixture's functional test
likewise reconstructs the explicit snapshot byte variants, so it works with a
normal LF Git checkout as well as the retained Windows copy.

The old SDK4.0 AVFoundation03 input and the unused Qt6 helper recorded by the
modern Qt5 producer still lack exact published file witnesses. Plugin-only
continuation layers retain their separate identities. This evidence recovery
does not identify a whole-tree clean producer, execute a new Simulator run,
or qualify current shared HEAD.
