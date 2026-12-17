# smoke-runner: drives every app above with --selftest and writes a report.
#
# QT = core only, and no GUI: it just spawns the others as child processes, so
# it is the one app that needs no display and no platform plugin.
smoke_add_app(smoke-runner
    MODULES Core
    SOURCES main.cpp
)

if(SMOKE_LICENSE_PROFILE STREQUAL "lgpl-friendly")
    target_compile_definitions(smoke-runner PRIVATE SMOKE_OMIT_GL_HEAVY)
endif()
