#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
set -euo pipefail
cat > /build/ios12.cmake <<'EOF'
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_OSX_SYSROOT /build/sdk/iPhoneSimulator.sdk CACHE PATH "Simulator SDK" FORCE)
set(CMAKE_OSX_ARCHITECTURES x86_64 CACHE STRING "Simulator architecture" FORCE)
set(CMAKE_OSX_DEPLOYMENT_TARGET 12.0 CACHE STRING "Qt5 source default" FORCE)
set(CMAKE_C_COMPILER /build/bin/ios-cc)
set(CMAKE_CXX_COMPILER /build/bin/ios-cxx)
set(CMAKE_OBJC_COMPILER /build/bin/ios-cc)
set(CMAKE_OBJCXX_COMPILER /build/bin/ios-cxx)
foreach(lang C CXX OBJC OBJCXX)
    set(CMAKE_${lang}_COMPILER_TARGET x86_64-apple-ios12.0-simulator)
endforeach()
set(CMAKE_AR /opt/llvm-21/bin/llvm-ar)
set(CMAKE_RANLIB /opt/llvm-21/bin/llvm-ranlib)
set(CMAKE_LINKER /opt/llvm-21/bin/ld64.lld)
set(CMAKE_INSTALL_NAME_TOOL /usr/local/osxcross/bin/x86_64-apple-darwin20.4-install_name_tool)
set(CMAKE_FIND_ROOT_PATH /build/sdk/iPhoneSimulator.sdk /build/qt5-sdk)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
foreach(kind LIBRARY INCLUDE PACKAGE)
    set(CMAKE_FIND_ROOT_PATH_MODE_${kind} ONLY)
endforeach()
EOF
