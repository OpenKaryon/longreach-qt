// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#pragma once

// Only an unavailable renderer can skip. Once the requested renderer is
// active, allocation, frame completion and the native handle must all work.
inline int nativeTextureResult(bool active, bool error, bool complete, bool succeeded)
{
    if (!active)
        return 77;
    return !error && complete && succeeded ? 0 : 4;
}
