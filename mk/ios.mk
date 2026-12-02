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
IOS_SDK ?= $(IOS_CORE_SDK)
IOS_SDK_SHA256 ?= $(IOS_CORE_SDK_SHA256)
IOS_OPTIONS = --profile "$(IOS_PROFILE)" --jobs "$(IOS_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 $(if $(IOS_APPS),--apps "$(IOS_APPS)",) $(if $(IOS_IMAGE),--image "$(IOS_IMAGE)",) \
 $(if $(IOS_SDK),--sdk-archive "$(IOS_SDK)",) $(if $(IOS_SDK_SHA256),--sdk-sha256 "$(IOS_SDK_SHA256)",)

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


# Legacy Qt4 uses the same shared apps, with a separate i386/SDK4.3 kit.
IOS4_DOWNLOADS ?= $(DOWNLOAD_DIR)
IOS4_IMAGE ?= qt4-ios-i386-llvm21:toolchain
IOS4_SDK ?=
IOS4_SDK_SHA256 ?=
IOS4_HOST_ARCHIVE ?=
IOS4_HOST_MANIFEST ?=
IOS4_OPTIONS = --downloads "$(IOS4_DOWNLOADS)" --image "$(IOS4_IMAGE)" --jobs "$(IOS_JOBS)" --license-profile "$(LICENSE_PROFILE)" \
 $(if $(IOS4_SDK),--sdk-archive "$(IOS4_SDK)",) $(if $(IOS4_SDK_SHA256),--sdk-sha256 "$(IOS4_SDK_SHA256)",) \
 $(if $(IOS4_HOST_ARCHIVE),--host-archive "$(IOS4_HOST_ARCHIVE)",) $(if $(IOS4_HOST_MANIFEST),--host-manifest "$(IOS4_HOST_MANIFEST)",)
.PHONY: qt4-ios-simulator-toolchain qt4-ios-simulator qt4-ios-simulator-examples
qt4-ios-simulator-toolchain:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage toolchain $(IOS4_OPTIONS)
qt4-ios-simulator:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage sdk $(IOS4_OPTIONS)
qt4-ios-simulator-examples:
	$(PYTHON) scripts/build/ios-qt4/run.py --stage examples $(IOS4_OPTIONS) $(if $(IOS_APPS),--apps "$(IOS_APPS)",)
