# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
#
# Settings shared by every app in the suite.
#
# Everything here is deliberately expressed against Qt${QT_VERSION_MAJOR}, so
# the same files build under Qt 5 and Qt 6. The version is resolved once in the
# top-level CMakeLists.txt.
#
# Qt 4 builds the suite with qmake instead (scripts/build/qt4-tests.sh).

# The CMake target for a module name, or "" when this Qt has none.
function(smoke_qt_target out_var module)
    set(${out_var} "Qt${QT_VERSION_MAJOR}::${module}" PARENT_SCOPE)
endfunction()

# Whether the SDK has a module, from the one find_package() at the top level
# (SMOKE_MODULES); a module not listed there counts as absent.
function(smoke_have_qt_module out_var module)
    if(NOT module IN_LIST SMOKE_MODULES)
        message(WARNING "smoke_have_qt_module(${module}): not in SMOKE_MODULES, "
                        "so it can never be found - add it there")
        set(${out_var} FALSE PARENT_SCOPE)
        return()
    endif()
    if(Qt${QT_VERSION_MAJOR}${module}_FOUND)
        set(${out_var} TRUE PARENT_SCOPE)
    else()
        set(${out_var} FALSE PARENT_SCOPE)
    endif()
endfunction()

# TRUE only when every named module is present; the missing ones are named
# in the configure log.
function(smoke_require_modules out_var)
    set(missing "")
    foreach(module IN LISTS ARGN)
        smoke_have_qt_module(have ${module})
        if(NOT have)
            list(APPEND missing ${module})
        endif()
    endforeach()
    if(missing)
        string(REPLACE ";" ", " pretty "${missing}")
        message(STATUS "qt-smoke: skipping an app, SDK has no: ${pretty}")
        set(${out_var} FALSE PARENT_SCOPE)
    else()
        set(${out_var} TRUE PARENT_SCOPE)
    endif()
endfunction()

# Import the QML plugins a static QML application needs (without them:
# "module \"QtQuick\" is not installed" at run time). The command is
# version-stamped, hence the function. Extra arguments are directories the
# scanner should also read, for QML generated into the build tree.
function(smoke_import_qml_plugins target)
    if(QT_VERSION_MAJOR EQUAL 5)
        qt5_import_qml_plugins(${target} PATH_TO_SCAN ${ARGN})
    else()
        qt6_import_qml_plugins(${target} PATH_TO_SCAN ${ARGN})
    endif()
endfunction()

# Add one smoke-test application.
#
#   smoke_add_app(widgets-gallery
#       SOURCES  main.cpp gallery.cpp
#       MODULES  Core Gui Widgets
#       DEFINES  SMOKE_HAVE_WINEXTRAS)
#
# MODULES (without the Qt5/Qt6 prefix) must all exist; OPTIONAL_MODULES are
# linked when present.
function(smoke_add_app target)
    cmake_parse_arguments(ARG "IMPORT_QML_PLUGINS" ""
                          "SOURCES;MODULES;OPTIONAL_MODULES;DEFINES;LIBRARIES;QML_SCAN_PATHS" ${ARGN})

    if(ANDROID)
        if(QT_VERSION_MAJOR EQUAL 6)
            if(CMAKE_VERSION VERSION_LESS 3.19)
                message(FATAL_ERROR "Qt 6 Android examples require CMake 3.19 or newer")
            endif()
            # Qt defers finalization until the caller has added optional modules.
            qt_add_executable(${target}
                ${ARG_SOURCES} ${PROJECT_SOURCE_DIR}/android/main.cpp)
            if(DEFINED ANDROID_MIN_SDK_VERSION)
                set_property(TARGET ${target} PROPERTY
                    QT_ANDROID_MIN_SDK_VERSION "${ANDROID_MIN_SDK_VERSION}")
            endif()
            if(DEFINED ANDROID_TARGET_SDK_VERSION)
                set_property(TARGET ${target} PROPERTY
                    QT_ANDROID_TARGET_SDK_VERSION "${ANDROID_TARGET_SDK_VERSION}")
            endif()
        else()
            add_library(${target} SHARED ${ARG_SOURCES} ${PROJECT_SOURCE_DIR}/android/main.cpp)
        endif()
        target_compile_definitions(${target} PRIVATE
            main=longreachExampleMain LONGREACH_ANDROID_APK)
        # APKs expose only their native entry point. Collect unreachable code
        # and avoid consuming old Bionic's fixed DSO pool for unused modules.
        set_target_properties(${target} PROPERTIES CXX_VISIBILITY_PRESET hidden)
        target_compile_options(${target} PRIVATE -ffunction-sections -fdata-sections)
        set_property(TARGET ${target} APPEND_STRING PROPERTY
            LINK_FLAGS " -Wl,--gc-sections,--as-needed")
    elseif(CMAKE_SYSTEM_NAME STREQUAL "iOS" AND QT_VERSION_MAJOR EQUAL 6)
        if(CMAKE_VERSION VERSION_LESS 3.19)
            message(FATAL_ERROR "Qt 6 iOS examples require CMake 3.19 or newer")
        endif()
        # Defer finalization until the caller has added its optional modules.
        qt_add_executable(${target} ${ARG_SOURCES})
    else()
        add_executable(${target} ${ARG_SOURCES})
    endif()

    # A caller can select a newer language mode with -DCMAKE_CXX_STANDARD.
    # The default stays compatible with the Qt 4/5 suite's C++14 sources.
    set(smoke_cxx_standard 14)
    if(CMAKE_CXX_STANDARD)
        set(smoke_cxx_standard ${CMAKE_CXX_STANDARD})
    endif()

    set(smoke_apple_bundle FALSE)
    if(CMAKE_SYSTEM_NAME STREQUAL "iOS")
        set(smoke_apple_bundle TRUE)
    endif()

    # qmake ran moc, uic and rcc automatically; CMake has to be told to.
    set_target_properties(${target} PROPERTIES
        AUTOMOC ON
        AUTOUIC ON
        AUTORCC ON
        CXX_STANDARD ${smoke_cxx_standard}
        CXX_STANDARD_REQUIRED ON

        # iOS installs .app bundles; desktop extraction keeps plain executables.
        MACOSX_BUNDLE ${smoke_apple_bundle}

        # A console subsystem on Windows, so --selftest output reaches the terminal.
        WIN32_EXECUTABLE FALSE
    )

    if(smoke_apple_bundle)
        set(smoke_legacy_main_receipt FALSE)
        if(SMOKE_IOS_RECORD_MAIN_RETURN)
            # Keep every existing application source. Only its entry symbol is
            # renamed so the shared packaging glue can record the real return.
            set(smoke_main_sources 0)
            foreach(source IN LISTS ARG_SOURCES)
                get_filename_component(source_name "${source}" NAME)
                if(source_name STREQUAL "main.cpp")
                    get_filename_component(main_source "${source}" ABSOLUTE)
                    set_property(SOURCE "${main_source}" APPEND PROPERTY
                        COMPILE_DEFINITIONS main=longreachAppMain)
                    math(EXPR smoke_main_sources "${smoke_main_sources} + 1")
                endif()
            endforeach()
            if(NOT smoke_main_sources EQUAL 1)
                message(FATAL_ERROR "Recorded iOS entry requires one shared main.cpp")
            endif()
            set(smoke_main_receipt
                "${PROJECT_SOURCE_DIR}/../scripts/build/ios-qt4/application-entry.cpp")
            target_sources(${target} PRIVATE "${smoke_main_receipt}")
            if(CMAKE_OSX_DEPLOYMENT_TARGET VERSION_LESS "6.0")
                # crt1 calls the QPA's real main, which enters UIKit and then
                # calls qMain. Modern targets enter qt_main_wrapper directly.
                set(smoke_legacy_main_receipt TRUE)
                set_property(TARGET ${target} PROPERTY qt_no_entrypoint TRUE)
                set_property(SOURCE "${smoke_main_receipt}" PROPERTY
                    COMPILE_DEFINITIONS main=qMain)
            endif()
        endif()
        if(QT_VERSION_MAJOR EQUAL 5)
            # Match qmake's UIKit entry point and platform-registration flags.
            # Qt5's exported CMake targets do not carry these application flags.
            if(smoke_legacy_main_receipt)
                set_property(TARGET ${target} APPEND_STRING PROPERTY LINK_FLAGS
                    " -Wl,-u,_qt_registerPlatformPlugin")
            else()
                set_property(TARGET ${target} APPEND_STRING PROPERTY LINK_FLAGS
                    " -Wl,-e,_qt_main_wrapper -Wl,-u,_qt_registerPlatformPlugin")
            endif()
        endif()
        set(SMOKE_IOS_PLATFORM iPhoneOS)
        if(CMAKE_OSX_SYSROOT MATCHES "[sS]imulator")
            set(SMOKE_IOS_PLATFORM iPhoneSimulator)
        endif()
        configure_file("${PROJECT_SOURCE_DIR}/cmake/iOSInfo.plist.in"
                       "${CMAKE_CURRENT_BINARY_DIR}/${target}-Info.plist.in" @ONLY)
        set_target_properties(${target} PROPERTIES
            MACOSX_BUNDLE_GUI_IDENTIFIER "org.openkaryon.longreach-qt.qt${QT_VERSION_MAJOR}.${target}"
            MACOSX_BUNDLE_BUNDLE_NAME "${target} Qt${QT_VERSION_MAJOR}"
            MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_BINARY_DIR}/${target}-Info.plist.in")
    endif()

    if(SMOKE_NO_PRINTSUPPORT)
        list(REMOVE_ITEM ARG_MODULES PrintSupport)
        # With no PrintSupport package, its global header cannot export these
        # absence macros. Keep the existing shared source capability guards.
        target_compile_definitions(${target} PRIVATE QT_NO_PRINTER QT_NO_PRINTDIALOG
            QT_NO_PRINTPREVIEWDIALOG QT_NO_PRINTPREVIEWWIDGET)
    endif()

    # Modules were found at the top level, and smoke_require_modules() checked
    # them before an app gets here.
    set(smoke_ordered_modules ${ARG_MODULES})
    foreach(module IN LISTS smoke_ordered_modules)
        # GuiPrivate is not a package of its own: Qt5Gui and Qt6Gui define it.
        if(module STREQUAL "GuiPrivate")
            target_link_libraries(${target} PRIVATE Qt${QT_VERSION_MAJOR}::GuiPrivate)
            continue()
        endif()
        smoke_qt_target(tgt ${module})
        if(NOT tgt OR NOT TARGET ${tgt})
            message(FATAL_ERROR
                "${target} needs the ${module} module, which this Qt "
                "${QT_VERSION_MAJOR} SDK does not have. Guard the app with "
                "smoke_require_modules() in tests/CMakeLists.txt, or add the "
                "module to SMOKE_MODULES there.")
        endif()
        target_link_libraries(${target} PRIVATE ${tgt})
    endforeach()

    foreach(module IN LISTS ARG_OPTIONAL_MODULES)
        smoke_qt_target(tgt ${module})
        if(tgt AND TARGET ${tgt})
            target_link_libraries(${target} PRIVATE ${tgt})
        endif()
    endforeach()

    # The offscreen QPA plugin, so the Linux binaries run without a display: a
    # static build links only the plugins it imports, and qt_import_plugins() is
    # what registers one (linking the archive alone does not). INCLUDE keeps xcb;
    # QT_QPA_PLATFORM chooses at run time.
    set(smoke_plugin_include "")
    set(smoke_plugin_exclude "")
    if(UNIX AND NOT APPLE AND TARGET Qt${QT_VERSION_MAJOR}::QOffscreenIntegrationPlugin)
        list(APPEND smoke_plugin_include Qt${QT_VERSION_MAJOR}::QOffscreenIntegrationPlugin)
    endif()

    # qtwayland's generated import names
    # qt_static_plugin_QWaylandEglStreamBufferIntegrationPlugin(), but the archive
    # defines ...EglStreamClientBufferIntegrationPlugin(): a Qt bug, so the plugin
    # is kept out.
    if(TARGET Qt${QT_VERSION_MAJOR}::QWaylandEglStreamBufferIntegrationPlugin)
        list(APPEND smoke_plugin_exclude
             Qt${QT_VERSION_MAJOR}::QWaylandEglStreamBufferIntegrationPlugin)
    endif()

    # QtSensors' iio-sensor-proxy backend and QtNfc both carry moc output for
    # OrgFreedesktopDBusPropertiesInterface, which two static archives cannot share
    # in one link; the sensor checks do not need the backend.
    if(TARGET Qt${QT_VERSION_MAJOR}::IIOSensorProxySensorPlugin)
        list(APPEND smoke_plugin_exclude
             Qt${QT_VERSION_MAJOR}::IIOSensorProxySensorPlugin)
    endif()

    if(smoke_plugin_include OR smoke_plugin_exclude)
        set(smoke_plugin_args "")
        if(smoke_plugin_include)
            list(APPEND smoke_plugin_args INCLUDE ${smoke_plugin_include})
        endif()
        if(smoke_plugin_exclude)
            list(APPEND smoke_plugin_args EXCLUDE ${smoke_plugin_exclude})
        endif()
        if(QT_VERSION_MAJOR EQUAL 6)
            qt_import_plugins(${target} ${smoke_plugin_args})
        else()
            qt5_import_plugins(${target} ${smoke_plugin_args})
        endif()
    endif()

    if(ARG_LIBRARIES)
        target_link_libraries(${target} PRIVATE ${ARG_LIBRARIES})
    endif()

    if(ARG_DEFINES)
        target_compile_definitions(${target} PRIVATE ${ARG_DEFINES})
    endif()

    target_include_directories(${target} PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})

    # Before smoke_apply_platform_flags() closes the linker group: a QML plugin
    # imported later cannot resolve back into the Qt libraries.
    if(ARG_IMPORT_QML_PLUGINS)
        smoke_import_qml_plugins(${target} ${ARG_QML_SCAN_PATHS})
    endif()

    smoke_apply_platform_flags(${target})
endfunction()

# Flags for every app.
function(smoke_apply_platform_flags target)
    # Static libstdc++ and libgcc, which otherwise impose their own floor on the
    # target (not possible on macOS). LINK_FLAGS, as the Windows images' CMake
    # predates target_link_options().
    if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        set_property(TARGET ${target} APPEND_STRING PROPERTY
                     LINK_FLAGS " -static-libstdc++ -static-libgcc")
    endif()

    # Windows: -static, or the binaries import libgcc_s, libstdc++ and
    # libwinpthread and die at load time with 0xC0000139; with it the imports
    # match a qmake build.
    if(WIN32)
        set_property(TARGET ${target} APPEND_STRING PROPERTY LINK_FLAGS " -static")
    endif()

    # QtCore calls pthread_condattr_*, which some C libraries keep outside libc.
    if(Threads_FOUND)
        target_link_libraries(${target} PRIVATE Threads::Threads)
    endif()

    # Retained SDKs built before Qt5 patch29 can define the shader-language
    # metaobject in both QtGui and Qt3DRender. Keep their compatibility workaround;
    # fresh SDK ownership and strict links are checked separately without it.
    if(NOT APPLE AND CMAKE_CXX_COMPILER_ID MATCHES "Clang")
        set_property(TARGET ${target} APPEND_STRING PROPERTY
                     LINK_FLAGS " -Wl,--allow-multiple-definition")
    endif()

    # Retain addresses and local function names separately from stripped APK
    # libraries, so legacy debuggerd PCs can be resolved after a process exits.
    if(ANDROID)
        set_property(TARGET ${target} APPEND_STRING PROPERTY LINK_FLAGS
                     " -Wl,-Map,${CMAKE_CURRENT_BINARY_DIR}/${target}.map")
    endif()

    # Strip release binaries where the linker accepts -s. Darwin uses
    # -dead_strip in tests/CMakeLists.txt, and ld64.lld rejects -s.
    if(CMAKE_BUILD_TYPE STREQUAL "Release" AND NOT MSVC AND NOT APPLE)
        set_property(TARGET ${target} APPEND_STRING PROPERTY LINK_FLAGS " -Wl,-s")
    endif()
endfunction()
