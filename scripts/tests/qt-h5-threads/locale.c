// SPDX-License-Identifier: GPL-3.0-or-later
// Keep the H5 ABI separate from MinGW's native locale and calendar headers.
#include <longreach/calendar.h>
#include <longreach/locale.h>
#include <longreach/h5.h>

struct lr_tm *__cdecl _gmtime64(const lr_time64_t *);
__declspec(dllimport) void *__stdcall TlsGetValue(unsigned long);
__declspec(dllimport) void __stdcall SetLastError(unsigned long);
__declspec(dllimport) unsigned long __stdcall GetLastError(void);

// White-box checks for the pinned kit only. Never allocate or free these slots here.
extern unsigned long lr_calendar_slot, lr_locale_slot;
static int empty(unsigned long slot)
{
    return slot != ~0UL && TlsGetValue(slot) == 0 && GetLastError() == 0;
}

static int selection(const char *name)
{
    const char *current = lr_set_ctype(0);
    return current && !__builtin_strcmp(current, name);
}

static const struct sample {
    const char *name, *bytes, *number;
    int count, code;
} samples[] = {
    {"C", "A", "1.5", 1, 65},
    {"en-US.1252", "\x80", "1.5", 1, 0x20ac},
    {"ru-RU.1251", "\xdf", "1,5", 1, 0x42f},
    {"ja-JP.932", "\x82\xa0", "1.5", 2, 0x3042},
    {"en-US.UTF-8", "\xc3\xa9", "1.5", 2, 0xe9},
    {"ru-RU.UTF-8", "\xd0\xaf", "1,5", 2, 0x42f},
    {"ja-JP.UTF-8", "\xe3\x81\x82", "1.5", 3, 0x3042}
};

int h5_explicit_locales(void)
{
    for (unsigned i = 0; i < sizeof samples / sizeof samples[0]; ++i) {
        const struct sample *s = &samples[i];
        lr_locale_t locale = _create_locale(LR_LC_ALL, s->name);
        if (!locale)
            return 10 + i;
        lr_wchar_t wc = 0;
        char *end = 0;
        int n = _mbtowc_l(&wc, s->bytes, s->count, locale);
        double value = _strtod_l(s->number, &end, locale);
        _free_locale(locale);
        if (n != s->count || wc != s->code)
            return 20 + i;
        if (value != 1.5 || end != s->number + 3)
            return 30 + i;
    }
    return 0;
}

static struct lr_tm *epoch(void)
{
    const lr_time64_t zero = 0;
    struct lr_tm *tm = _gmtime64(&zero);
    return tm && tm->tm_year == 70 && tm->tm_mon == 0 && tm->tm_mday == 1 ? tm : 0;
}

int h5_inherited(void)
{
    return _configthreadlocale(0) == _DISABLE_PER_THREAD_LOCALE && selection("C");
}

void *h5_owner_record(void)
{
    return h5_inherited() ? epoch() : 0;
}

// A reused worker keeps its own calendar record until its final detach.
int h5_enter_task(int index, void *owner, void **saved)
{
    const char *name = samples[index].name;
    if (!h5_inherited() || !empty(lr_locale_slot))
        return 41;
    if (*saved ? TlsGetValue(lr_calendar_slot) != *saved : !empty(lr_calendar_slot))
        return 41;
    if (_configthreadlocale(_ENABLE_PER_THREAD_LOCALE) != _DISABLE_PER_THREAD_LOCALE
        || !lr_set_ctype(name) || !selection(name) || lr_set_ctype("unknown-locale")
        || !selection(name))
        return 42;
    void *record = epoch();
    if (!record || record == owner || (*saved && record != *saved))
        return 43;
    *saved = record;
    return 0;
}

int h5_enter(int index, void *owner)
{
    void *record = 0;
    return h5_enter_task(index, owner, &record);
}

int h5_restore_inherited(void)
{
    return _configthreadlocale(_DISABLE_PER_THREAD_LOCALE) == _ENABLE_PER_THREAD_LOCALE
        && h5_inherited() && empty(lr_locale_slot);
}

int h5_live(int index)
{
    return selection(samples[index].name) && _configthreadlocale(0) == _ENABLE_PER_THREAD_LOCALE
        && !empty(lr_calendar_slot) && !empty(lr_locale_slot);
}

int h5_leave(void)
{
    SetLastError(771);
    lr_thread_detach();
    return GetLastError() == 771 && empty(lr_calendar_slot) && empty(lr_locale_slot)
        && h5_inherited();
}

int h5_released(void)
{
    return lr_calendar_slot == ~0UL && lr_locale_slot == ~0UL;
}
