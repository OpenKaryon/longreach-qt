# Windows compact CRT boundary

Qt5 XP x86/x64 and Qt6 Windows 7 x64 use the immutable public revision in
[scripts/build/qt5-windows-xp/h5/crt-source.json](../../scripts/build/qt5-windows-xp/h5/crt-source.json).
The CRT implementation uses freestanding C++23 without exceptions, RTTI
or the C++ standard library. The C ABI and client flags stay unchanged.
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

### Windows text positions in libc++

In unpatched LLVM 21, the relative seek during input synchronization
subtracts the number of unread logical bytes from a physical position.
For `one\r\ntwo\r\n`, the offset after the first line becomes 6 instead
of 5. The next read returns `wo`. The original `text-position-cookie` test
retains a native MSVCRT control on failure.

The H5 patch records the native start and translated byte count of the
current and preceding input blocks. When synchronizing unread input, it
seeks back to the relevant start and replays the consumed external bytes
through MSVCRT's text-mode `_read`. This costs an extra read on positioning.
Native translation handles bare LF and CRLF in the same file. Even
unbuffered `fread` can read ahead into CRLF on a one-byte request.
The binary path continues to use `fread`. Native text position limits
still apply.

**Rebuild the runtime and all consumers together.** The added checkpoints
change the layout of H5 `basic_filebuf` and streams containing it. Keep
pre-patch objects, static libraries and headers out of the new SDK.

Run the exported `boundary.exe` on each target. Its fixtures include raw
mixed endings, a lone CR, DOS EOF, wide ASCII, putback across a refill,
move and swap, and updating a file after a seek. QFile uses Windows handles
and needs separate checks.

Host probes on Windows 11 do not qualify XP, Windows 7 or Wine. Repeat the
target runtime checks after building the final SDKs.
