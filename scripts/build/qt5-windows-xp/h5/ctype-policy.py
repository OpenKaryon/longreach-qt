#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep opaque LR locale handles out of MinGW native-layout ctype macros."""
import argparse
from pathlib import Path

NAMES = (
    "_chvalidchk_l", "_ischartype_l", "_isalpha_l", "_isupper_l",
    "_islower_l", "_isdigit_l", "_isxdigit_l", "_isspace_l", "_ispunct_l",
    "_isalnum_l", "_isprint_l", "_isgraph_l", "_iscntrl_l", "_isblank_l",
)
MARKER = "/* Longreach opaque locale: use external ctype_l providers. */"


def apply(path):
    text = path.read_text()
    if MARKER in text:
        return
    # MinGW 5 has no named _isblank_l macro; MinGW 13 does.
    required = tuple(name for name in NAMES if name != "_isblank_l")
    if ")->locinfo->" not in text or any(
            "#define " + name + "(" not in text for name in required):
        raise ValueError("Unexpected MinGW ctype macro layout")
    # Keep ordinary native ctype/table APIs. Only the locale-taking macros
    # know a foreign object layout and must defer to the verified LR symbols.
    text = text.rstrip() + "\n\n" + MARKER + "\n"
    text += "#ifndef LR_SDK_CTYPE_POLICY\n#define LR_SDK_CTYPE_POLICY 1\n"
    text += "".join("#undef " + name + "\n" for name in NAMES)
    text += '/* Generated forwarding glue: SPDX-License-Identifier: MIT */\n'
    text += '#ifdef __cplusplus\nextern "C" {\n#endif\n'
    masks = (
        ("_isalpha_l", "_ALPHA"), ("_isupper_l", "_UPPER"),
        ("_islower_l", "_LOWER"), ("_isdigit_l", "_DIGIT"),
        ("_isxdigit_l", "_HEX"), ("_isspace_l", "_SPACE"),
        ("_ispunct_l", "_PUNCT"), ("_isalnum_l", "_ALPHA | _DIGIT"),
        ("_isprint_l", "_BLANK | _PUNCT | _ALPHA | _DIGIT"),
        ("_isgraph_l", "_PUNCT | _ALPHA | _DIGIT"),
        ("_iscntrl_l", "_CONTROL"), ("_isblank_l", "_BLANK"),
    )
    for name, mask in masks:
        helper = "lr_sdk" + name
        call = "(_isctype_l)(c, " + mask + ", locale)"
        if name == "_isblank_l":
            call = "c == '\\t' || " + call
        text += ("static __inline int __cdecl " + helper
                 + "(int c, _locale_t locale) { return " + call + "; }\n")
    text += '#ifdef __cplusplus\n}\n#endif\n'
    for name, _ in masks:
        text += "#define " + name + " lr_sdk" + name + "\n"
    text += "#endif /* LR_SDK_CTYPE_POLICY */\n"
    path.write_text(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("header", type=Path)
    apply(parser.parse_args().header)
