// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#ifndef PRINT_DIALOG_COMMAND_H
#define PRINT_DIALOG_COMMAND_H

#include <cstring>

// Include after qt_windows.h. An external print host can serve other applications.
static bool postPrintDialogCommand(HWND window, DWORD guiThread, int command)
{
    DWORD pid = 0;
    if (GetWindowThreadProcessId(window, &pid) != guiThread || pid != GetCurrentProcessId())
        return false;
    char name[32] = {};
    GetClassNameA(window, name, sizeof(name));
    if (!IsWindowVisible(window) || std::strcmp(name, "#32770") != 0 || !GetDlgItem(window, command))
        return false;
    return GetWindowThreadProcessId(window, &pid) == guiThread && pid == GetCurrentProcessId()
           && PostMessageA(window, WM_COMMAND, command, 0);
}

#endif
