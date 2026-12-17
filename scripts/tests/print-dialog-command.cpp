// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Exercise the real callback decision with synthetic Win32 handles.
#include <cassert>
#include <cstring>
typedef unsigned long DWORD;
struct Window { DWORD thread, pid; bool reassigned; };
typedef Window *HWND;
enum { WM_COMMAND = 273, IDCANCEL = 2 };
static int messages;
static DWORD GetCurrentProcessId() { return 11; }
static DWORD GetWindowThreadProcessId(HWND w, DWORD *pid) { *pid = w->pid; return w->thread; }
static void GetClassNameA(HWND, char *out, int) { std::strcpy(out, "#32770"); }
static bool IsWindowVisible(HWND) { return true; }
static bool GetDlgItem(HWND w, int) { if (w->reassigned) w->pid = 42; return true; }
static bool PostMessageA(HWND w, int message, int command, int)
{
    assert(w->pid == 11 && w->thread == 7 && message == WM_COMMAND && command == IDCANCEL);
    ++messages;
    return true;
}

#include "../../tests/painting-lab/print-dialog-command.h"

int main()
{
    Window own = {7, 11, false}, external = {7, 42, false};
    Window otherThread = {8, 11, false}, changed = {7, 11, true};
    assert(!postPrintDialogCommand(&external, 7, IDCANCEL));
    assert(!postPrintDialogCommand(&otherThread, 7, IDCANCEL));
    assert(!postPrintDialogCommand(&changed, 7, IDCANCEL));
    assert(postPrintDialogCommand(&own, 7, IDCANCEL));
    assert(messages == 1);
}
