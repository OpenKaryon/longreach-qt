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
