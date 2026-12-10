// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
#include "../common/smokecheck.h"
#include "../common/moderncpp_checks.h"
#include "checks.h"

void checkModernCpp(SmokeReporter &reporter)
{
    SmokeModernCpp::printConfiguration();
    // Keep compile-time library identity in the isolated report as well as
    // stdout; concurrent application diagnostics can interleave console text.
#if defined(_LIBCPP_VERSION)
    reporter.observe(QString::fromLatin1("compile/cxx-library"),
                     QString::fromLatin1("libc++:%1").arg(_LIBCPP_VERSION));
#elif defined(__GLIBCXX__)
    reporter.observe(QString::fromLatin1("compile/cxx-library"),
                     QString::fromLatin1("libstdc++:%1").arg(__GLIBCXX__));
#endif
    reporter.observe(QString::fromLatin1("compile/cxx-language"),
                     QString::number(static_cast<qulonglong>(SMOKE_CXX_LEVEL)));
    SmokeModernCpp::run([&](const char *name, auto function) {
        reporter.check(QString::fromLatin1(name), [&](QString &detail) {
            const SmokeModernCpp::Result result = SmokeModernCpp::evaluate(function);
            detail = QString::fromUtf8(result.detail.c_str());
            if (result.status == SmokeModernCpp::Result::Unavailable) {
#ifndef SMOKE_REQUIRE_CXX23
                reporter.skip(detail, detail);
#endif
                return false;
            }
            return result.status == SmokeModernCpp::Result::Passed;
        });
    });
}
