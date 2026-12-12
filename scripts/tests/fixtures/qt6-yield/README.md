# Original Qt6 yield header

`qyieldcpu.h` is copied byte for byte from Qt 6.8.5 qtbase commit
`feb9556bde250306b5a1157aaccb76106844909e`, path
`src/corelib/thread/qyieldcpu.h`:
[upstream source](https://github.com/qt/qtbase/blob/feb9556bde250306b5a1157aaccb76106844909e/src/corelib/thread/qyieldcpu.h).

SHA-256: `1e7e609f6e1b88051349c8aa804cc56cfcdaa7b6d07e4ce5755c316229e33412`.
The original copyright and SPDX alternatives remain in the file.

The offline test applies all patches that edit this header in the public
modern, modern-with-legacy and legacy SDK recipe orders, then requires the
ARM builtin branch before the generic ACLE fallback. Missing common changes
and later rollback controls run in CI. No compiler, Apple SDK or target
execution is involved; target object checks remain separate.
