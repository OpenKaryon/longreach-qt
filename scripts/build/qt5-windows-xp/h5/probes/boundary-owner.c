// SPDX-License-Identifier: GPL-3.0-or-later
/* Keep GNU and private LR locale declarations in separate translation units. */
#include <longreach/locale.h>
static int numeric(lr_locale_t locale)
{
    char *end = 0;
    double value = _strtod_l("1,5", &end, locale);
    return value == 1.5 && end && *end == 0 ? 0 : 1;
}
int h5_boundary_snapshot(void)
{
    lr_locale_t locale = _get_current_locale();
    if (!locale) return 2;
    int result = numeric(locale);
    _free_locale(locale);
    return result;
}
int h5_boundary_explicit(void)
{
    lr_locale_t locale = _create_locale(0, "Russian_Russia.1251");
    if (!locale) return 2;
    int result = numeric(locale);
    _free_locale(locale);
    return result;
}
