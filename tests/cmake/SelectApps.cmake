# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# A staged SDK may build an explicit subset; the default still requires the full suite.
set(SMOKE_BUILD_APPS "" CACHE STRING "Example names to build; empty builds the complete suite")
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/expected-apps.txt" smoke_expected REGEX "^[a-z]")
foreach(smoke_requested IN LISTS SMOKE_BUILD_APPS)
    if(NOT smoke_requested IN_LIST smoke_expected)
        message(FATAL_ERROR "Unknown SMOKE_BUILD_APPS entry: ${smoke_requested}")
    endif()
endforeach()
foreach(smoke_app IN LISTS smoke_expected)
    string(MAKE_C_IDENTIFIER "${smoke_app}" smoke_key)
    if(NOT SMOKE_BUILD_APPS OR smoke_app IN_LIST SMOKE_BUILD_APPS)
        set(SMOKE_BUILD_${smoke_key} TRUE)
    else()
        set(SMOKE_BUILD_${smoke_key} FALSE)
    endif()
endforeach()
