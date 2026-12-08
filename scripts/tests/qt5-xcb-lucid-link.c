// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include <stdio.h>
#include <xcb/xcb.h>
#include <xcb/xinput.h>

/* Pull the actual bundled xinput.o from libQt5XcbQpa, including its original
 * xcb_str_sizeof reference. Do not satisfy this with libxcb-xinput.a. */
int main(void)
{
    unsigned char string[256] = {0};
    const unsigned lengths[] = {0, 1, 2, 3, 127, 254, 255};
    xcb_input_list_input_devices_reply_t reply = {0};
    unsigned i;
    for (i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
        string[0] = lengths[i];
        if (xcb_str_sizeof(string) != (int)(1 + lengths[i]))
            return 1;
    }
    if (xcb_input_list_input_devices_sizeof(&reply) != sizeof(reply))
        return 2;
    puts("PASS: bundled Qt XInput links against Lucid libxcb; string sizes and empty reply match");
    return 0;
}
