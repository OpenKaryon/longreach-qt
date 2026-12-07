# SPDX-License-Identifier: GPL-3.0-or-later
"""Read a cache variable with CMake's if(variable) truth rules.

The NOTFOUND sentinel and suffix are case-sensitive; ordinary false constants
are case-insensitive. Cache types (BOOL, STRING, UNINITIALIZED, ...) do not
change the truth of a variable used by if(variable).
"""


def cmake_cache_bool(build, name):
    prefix = name + ":"
    for line in (build / "CMakeCache.txt").read_text().splitlines():
        if line.startswith(prefix) and "=" in line:
            value = line.split("=", 1)[1]
            return (value.upper() not in {"", "0", "OFF", "NO", "FALSE", "N", "IGNORE"}
                    and value != "NOTFOUND" and not value.endswith("-NOTFOUND"))
    return False
