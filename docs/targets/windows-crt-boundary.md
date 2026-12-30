# Windows compact CRT boundary

Qt5 XP x86/x64 and Qt6 Windows 7 x64 use the immutable public revision in
[scripts/build/qt5-windows-xp/h5/crt-source.json](../../scripts/build/qt5-windows-xp/h5/crt-source.json).
The layer calls the OS `msvcrt.dll`. It supplies neither an allocator nor
a printf engine, process launcher or thread manager. MinGW formatting
providers retained by libc++ are reported separately by the link-map audit.
Qt4 keeps its previous toolchain, including the Windows 95 route.

## Native and explicit locales

The system owns implicit `setlocale` state. The Win7 adapter copies the
native 88-byte `lconv` into the MinGW 152-byte layout, including wide strings
converted with the numeric and monetary category code pages. Its TLS-owned
result lasts until the next successful `localeconv`, detach or shutdown.
XP keeps its native `localeconv` layouts.

LR explicit locale handles are opaque and are not native `_locale_t`
objects. The SDK replaces MinGW's narrow locale-taking ctype macros with
small forwarding functions. The generic wide predicate calls the CRT's
existing classifier. libc++ and consumers must be compiled with the same
installed headers; combining old objects that inspect native handle fields
with these handles is invalid.

libc++ serializes its managed native locale scopes and restores the previous
selection. This does not isolate arbitrary C callers, plugins or other
images. They must coordinate process-global locale changes. LR
`_configthreadlocale` does not provide system CRT thread isolation.
The explicit LR locale set remains limited; an unsupported native snapshot
returns NULL/EINVAL, rather than silently selecting C.

## FILE positioning

Borrowed FILE objects use native positioning by default. A newly opened,
exclusive binary non-append `basic_filebuf` registers with
`lr_stream_use_binary_position` before I/O. Non-disk ESPIPE preserves the
native path; allocation and descriptor errors fail the open. Text and append
streams stay native and are limited to positions representable by that path.

The `boundary.exe` functional probe covers named C++ locales, native locale
restoration, wide classification, append and sparse binary files above 4 GiB.
It is exported with the other H5 probes. Its failure exit status is retained.

**Open libc++ text-stream issue:** on the current LLVM 21 implementation,
`tellg` with unread CRLF input can reposition to the wrong physical byte.
For the fixture `one\ntwo\n`, the next line becomes `wo`. The boundary
probe keeps `text-position-cookie` failing; this is a release qualification
blocker for that C++ text-stream operation, not a passing CRT test.
An independent native MSVCRT control reproduces the relative-seek algorithm's
logical/physical byte mismatch. No custom CRT text-I/O engine is added.
Qt's HANDLE-based QFile path and binary stream results do not prove this
text operation correct. Raw results distinguish these cases.

Host probes on Windows 11 do not qualify XP, Windows 7 or Wine. Repeat the
target runtime checks after building the final SDKs.
