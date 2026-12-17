// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#pragma once

// The caller passes complete marker lines from one client interval.
template<class Lines>
static bool hasShellEvents(const Lines &lines, bool v6)
{
    return lines.contains("CLIENT") && lines.contains(v6 ? "TOPLEVEL_V6" : "TOPLEVEL")
           && lines.contains(v6 ? "POPUP_V6" : "POPUP");
}
