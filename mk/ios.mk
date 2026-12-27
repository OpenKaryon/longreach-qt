# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Experimental controls have no -examples/SDK image phase; keep them out of build-all.
IOS_CORE_TARGETS := qt5-ios-simulator-core qt6-ios-simulator-core
IOS_CORE_JOBS ?= 3
IOS_CORE_IMAGE ?=
IOS_CORE_SDK ?=
IOS_CORE_SDK_SHA256 ?=
IOS_CORE_OPTIONS = --jobs "$(IOS_CORE_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 $(if $(IOS_CORE_IMAGE),--image "$(IOS_CORE_IMAGE)",) \
 $(if $(IOS_CORE_SDK),--sdk-archive "$(IOS_CORE_SDK)",) \
 $(if $(IOS_CORE_SDK_SHA256),--sdk-sha256 "$(IOS_CORE_SDK_SHA256)",)

ifneq ($(LICENSE_PROFILE),gpl-enabled)
ifneq ($(filter $(IOS_CORE_TARGETS),$(MAKECMDGOALS)),)
$(error iOS QtCore controls currently support LICENSE_PROFILE=gpl-enabled only)
endif
endif

.PHONY: $(IOS_CORE_TARGETS)
qt5-ios-simulator-core:
	$(PYTHON) scripts/build/ios-qtcore/run.py qt5 $(IOS_CORE_OPTIONS)
qt6-ios-simulator-core:
	$(PYTHON) scripts/build/ios-qtcore/run.py qt6 $(IOS_CORE_OPTIONS)


# The SDK is retained in a named Docker volume. Examples consume it read-only.
IOS_SIMULATOR_TARGETS := qt5-ios-simulator qt6-ios-simulator
IOS_PROFILE ?= full
IOS_APPS ?=
IOS_JOBS ?= 3
IOS_IMAGE ?=
IOS_CACHE_SALT ?=
IOS_LEGACY_BACKPORTS ?=
IOS_SDK ?= $(IOS_CORE_SDK)
IOS_SDK_SHA256 ?= $(IOS_CORE_SDK_SHA256)
IOS_OPTIONS = --profile "$(IOS_PROFILE)" --jobs "$(IOS_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 $(if $(IOS_APPS),--apps "$(IOS_APPS)",) $(if $(IOS_IMAGE),--image "$(IOS_IMAGE)",) \
 $(if $(IOS_SDK),--sdk-archive "$(IOS_SDK)",) $(if $(IOS_SDK_SHA256),--sdk-sha256 "$(IOS_SDK_SHA256)",) $(if $(IOS_CACHE_SALT),--cache-salt "$(IOS_CACHE_SALT)",) $(if $(filter 1,$(IOS_LEGACY_BACKPORTS)),--legacy-backports,)

ifneq ($(LICENSE_PROFILE),gpl-enabled)
ifneq ($(filter $(IOS_SIMULATOR_TARGETS) $(addsuffix -examples,$(IOS_SIMULATOR_TARGETS)),$(MAKECMDGOALS)),)
$(error iOS Simulator recipes currently support LICENSE_PROFILE=gpl-enabled only)
endif
endif

define ios-simulator-target
.PHONY: $(1) $(1)-examples
$(1):
	$$(PYTHON) scripts/build/ios-examples/run.py $(2) --stage sdk $$(IOS_OPTIONS)
$(1)-examples:
	$$(PYTHON) scripts/build/ios-examples/run.py $(2) --stage examples $$(IOS_OPTIONS)
endef
$(eval $(call ios-simulator-target,qt5-ios-simulator,qt5))
$(eval $(call ios-simulator-target,qt6-ios-simulator,qt6))


# Legacy Qt4 uses the same shared apps, with original i386 SDK3.2/4.3 kits.
IOS4_DOWNLOADS ?= $(DOWNLOAD_DIR)
IOS4_IMAGE ?= qt4-ios-i386-llvm21:toolchain
IOS4_SDK ?=
IOS4_SDK_SHA256 ?=
IOS4_HOST_ARCHIVE ?=
IOS4_HOST_MANIFEST ?=
IOS4_CACHE_SALT ?=
IOS4_VERSION ?= 4.3
IOS4_STORAGE ?= volume
IOS4_OUTPUT ?=
IOS4_NATIVE_SDK_PATH ?=
IOS4_APPLICATION_DATA_VERSION ?=
IOS4_OPTIONS = --downloads "$(IOS4_DOWNLOADS)" --image "$(IOS4_IMAGE)" --jobs "$(IOS_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 --sdk-version "$(IOS4_VERSION)" --storage "$(IOS4_STORAGE)" $(if $(IOS4_OUTPUT),--output "$(IOS4_OUTPUT)",) \
 $(if $(IOS4_APPLICATION_DATA_VERSION),--application-data-version "$(IOS4_APPLICATION_DATA_VERSION)",) \
 $(if $(IOS4_NATIVE_SDK_PATH),--native-sdk-path "$(IOS4_NATIVE_SDK_PATH)",) \
 $(if $(IOS4_SDK),--sdk-archive "$(IOS4_SDK)",) $(if $(IOS4_SDK_SHA256),--sdk-sha256 "$(IOS4_SDK_SHA256)",) \
 $(if $(IOS4_HOST_ARCHIVE),--host-archive "$(IOS4_HOST_ARCHIVE)",) $(if $(IOS4_HOST_MANIFEST),--host-manifest "$(IOS4_HOST_MANIFEST)",) $(if $(IOS4_CACHE_SALT),--cache-salt "$(IOS4_CACHE_SALT)",)
.PHONY: qt4-ios-simulator-toolchain qt4-ios-simulator qt4-ios-simulator-examples
qt4-ios-simulator-toolchain:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage toolchain $(IOS4_OPTIONS)
qt4-ios-simulator:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage sdk $(IOS4_OPTIONS)
qt4-ios-simulator-examples:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage examples $(IOS4_OPTIONS) $(if $(IOS_APPS),--apps "$(IOS_APPS)",)

# Original i386 Simulator SDK4.3/5.0 profiles; selected SDK modules and common apps.
IOS_LEGACY_TARGETS := qt5-ios-legacy-simulator qt6-ios-legacy-simulator
IOS_LEGACY_SDK43 ?=
IOS_LEGACY_SDK43_SHA256 ?=
IOS_LEGACY_SDK50 ?=
IOS_LEGACY_SDK50_SHA256 ?=
IOS_LEGACY_HOST_ARCHIVE ?=
IOS_LEGACY_HOST_MANIFEST ?=
IOS_LEGACY_IMAGE ?=
IOS_LEGACY_CACHE_SALT ?=
IOS_LEGACY_VERSION ?=
IOS_LEGACY_STORAGE ?= volume
IOS_LEGACY_OUTPUT ?=
IOS_LEGACY_NATIVE_SDK_PATH ?=
IOS_LEGACY_NATIVE_DEVELOPER_DIRECTORY ?=
IOS_LEGACY_APPLICATION_DATA_VERSION ?=
IOS_LEGACY_OPTIONS = --downloads "$(DOWNLOAD_DIR)" --jobs "$(IOS_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 --storage "$(IOS_LEGACY_STORAGE)" $(if $(IOS_LEGACY_OUTPUT),--output "$(IOS_LEGACY_OUTPUT)",) \
 $(if $(IOS_LEGACY_VERSION),--sdk-version "$(IOS_LEGACY_VERSION)",) \
 $(if $(IOS_LEGACY_SDK43),--sdk43 "$(IOS_LEGACY_SDK43)",) \
 $(if $(IOS_LEGACY_SDK43_SHA256),--sdk43-sha256 "$(IOS_LEGACY_SDK43_SHA256)",) \
 $(if $(IOS_LEGACY_SDK50),--sdk50 "$(IOS_LEGACY_SDK50)",) \
 $(if $(IOS_LEGACY_SDK50_SHA256),--sdk50-sha256 "$(IOS_LEGACY_SDK50_SHA256)",) \
 $(if $(IOS_LEGACY_HOST_ARCHIVE),--host-archive "$(IOS_LEGACY_HOST_ARCHIVE)",) \
 $(if $(IOS_LEGACY_HOST_MANIFEST),--host-manifest "$(IOS_LEGACY_HOST_MANIFEST)",) \
 $(if $(IOS_LEGACY_IMAGE),--image "$(IOS_LEGACY_IMAGE)",) \
 $(if $(IOS_LEGACY_CACHE_SALT),--cache-salt "$(IOS_LEGACY_CACHE_SALT)",) \
 $(if $(IOS_LEGACY_NATIVE_SDK_PATH),--native-sdk-path "$(IOS_LEGACY_NATIVE_SDK_PATH)",) \
 $(if $(IOS_LEGACY_NATIVE_DEVELOPER_DIRECTORY),--native-developer-directory "$(IOS_LEGACY_NATIVE_DEVELOPER_DIRECTORY)",) \
 $(if $(IOS_LEGACY_APPLICATION_DATA_VERSION),--application-data-version "$(IOS_LEGACY_APPLICATION_DATA_VERSION)",)
ifneq ($(LICENSE_PROFILE),gpl-enabled)
ifneq ($(filter $(IOS_LEGACY_TARGETS) $(addsuffix -examples,$(IOS_LEGACY_TARGETS)),$(MAKECMDGOALS)),)
$(error Legacy iOS Simulator recipes currently support LICENSE_PROFILE=gpl-enabled only)
endif
endif
define ios-legacy-target
.PHONY: $(1) $(1)-examples
$(1):
	$$(PYTHON) scripts/build/ios-legacy/run.py $(2) --stage sdk $$(IOS_LEGACY_OPTIONS)
$(1)-examples:
	$$(PYTHON) scripts/build/ios-legacy/run.py $(2) --stage examples $$(IOS_LEGACY_OPTIONS) $$(if $$(IOS_APPS),--apps "$$(IOS_APPS)",)
endef
$(eval $(call ios-legacy-target,qt5-ios-legacy-simulator,qt5))
$(eval $(call ios-legacy-target,qt6-ios-legacy-simulator,qt6))
