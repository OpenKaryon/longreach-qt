# SPDX-License-Identifier: GPL-3.0-or-later
# Qt5 XP with the compact public CRT. Qt4 retains its dedicated toolchain.
ARG SDK_IMAGE=sdk
ARG LLVM_COMPILER_IMAGE=longreach-llvm:21.1.8-compiler
ARG BASE_REGISTRY=ghcr.io/openkaryonlab
FROM ${LLVM_COMPILER_IMAGE} AS compiler
FROM ${BASE_REGISTRY}/debian:12@sha256:2c037a04925515fdd6ea85ea14a682d0e79931f5e9f5d07b6dbfc6ba12f9e858 AS host
ARG APT_SNAPSHOT
ENV DEBIAN_FRONTEND=noninteractive
RUN --mount=type=bind,source=scripts/build/apt-snapshot.sh,target=/tmp/apt-snapshot.sh \
    sh /tmp/apt-snapshot.sh "$APT_SNAPSHOT" && apt-get update -qq && \
    apt-get install -y --no-install-recommends build-essential cmake ninja-build python3 \
        perl pkg-config git ca-certificates bison flex xz-utils libxml2 libexpat1 && \
    rm -rf /var/lib/apt/lists/*
COPY --from=compiler /opt/llvm-21 /opt/llvm-21
ARG XP_ARCH=i386
ARG QT_FULL_VERSION=5.15.19
ARG LICENSE_PROFILE=gpl-enabled
ENV LICENSE_PROFILE=${LICENSE_PROFILE} SMOKE_LICENSE_PROFILE=${LICENSE_PROFILE}
ENV PATH=/opt/llvm-21/bin:${PATH} QT_INSTALL_DIR=/opt/qt5-win-${XP_ARCH}-llvm
RUN case "$XP_ARCH" in i386) echo xp-x86 ;; amd64) echo xp-x64 ;; *) exit 2 ;; esac > /opt/h5-profile
COPY scripts/build/qt5-windows-xp/h5 /recipe
RUN python3 -B /recipe/public-crt.py fetch --source /project
RUN --network=none \
    python3 -B /recipe/public-crt.py build --source /project --profile "$(cat /opt/h5-profile)"

FROM host AS runtime
ARG PARALLEL_JOBS=4
RUN --network=none \
    --mount=type=bind,source=cmake/qt5,target=/src/cmake/qt5 \
    --mount=type=bind,source=scripts/build,target=/src/scripts/build \
    --mount=type=bind,source=patches/llvm/windows-xp,target=/src/patches/llvm/windows-xp \
    --mount=type=bind,source=downloads/llvm-project-21.1.8.src.tar.xz,target=/src/llvm.tar.xz \
    --mount=type=bind,source=downloads/openssl-3.5.7.tar.gz,target=/src/openssl.tar.gz \
    --mount=type=bind,source=downloads/mingw-5.0.3.tar.gz,target=/src/mingw-5.0.3.tar.gz \
    H5_PROFILE=$(cat /opt/h5-profile) bash /recipe/prepare.sh

FROM host AS toolchain
COPY --from=runtime /opt/sysroot-xp /opt/sysroot-xp
COPY --from=runtime /opt/llvm-runtime-xp /opt/llvm-runtime-xp
COPY --from=runtime /opt/openssl-3 /opt/openssl-3
ENV PATH=/opt/llvm-runtime-xp/bin:${PATH}

FROM toolchain AS qt
ARG PARALLEL_JOBS=4
ARG QT_FULL_VERSION
ARG LICENSE_PROFILE
ARG QT_OPENGL_CONFIG="-opengl desktop"
ARG QT_SHA256=173c2326dae138bbb0d98921e9d911e55c00163d93a6db29f294b5e19ff306ae
RUN --network=none \
    --mount=type=bind,source=scripts/build/qt5-windows-xp/build-qt.sh,target=/src/build-qt.sh \
    --mount=type=bind,source=patches/qt5,target=/src/patches/qt5 \
    --mount=type=bind,source=downloads/qt-everywhere-opensource-src-5.15.19.tar.xz,target=/src/qt.tar.xz \
    ln -s patches/qt5/linux-lucid-llvm/01-qml-x86-register-enum.patch /src/qml-x86.patch && \
    ln -s patches/qt5/linux-arm64-llvm/02-mapbox-clang21.patch /src/mapbox-clang21.patch && \
    H5_PROFILE=$(cat /opt/h5-profile) QT_FULL_VERSION="$QT_FULL_VERSION" \
        LICENSE_PROFILE="$LICENSE_PROFILE" QT_OPENGL_CONFIG="$QT_OPENGL_CONFIG" bash /recipe/qt.sh

FROM toolchain AS sdk
COPY --from=qt ${QT_INSTALL_DIR} ${QT_INSTALL_DIR}
RUN bash -ec 'H5_PROFILE=$(cat /opt/h5-profile); source /recipe/profile.sh; ln -s "$cross-clang" /opt/llvm-runtime-xp/bin/target-cc; ln -s "$cross-clang++" /opt/llvm-runtime-xp/bin/target-cxx'
ENV PATH=${QT_INSTALL_DIR}/bin:${PATH} CC=/opt/llvm-runtime-xp/bin/target-cc CXX=/opt/llvm-runtime-xp/bin/target-cxx
ENTRYPOINT ["/bin/bash", "-c"]
CMD ["qmake -query QT_VERSION"]

FROM ${SDK_IMAGE} AS examples
ARG PARALLEL_JOBS=4
RUN --network=none --mount=type=bind,source=tests,target=/src/tests \
    --mount=type=bind,source=scripts,target=/src/scripts \
    H5_PROFILE=$(cat /opt/h5-profile) bash /recipe/check.sh /opt/h5-checks && \
    ln -s /opt/h5-checks/examples /opt/qt-smoke-bin
