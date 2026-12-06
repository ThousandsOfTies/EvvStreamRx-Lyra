# Compatibility include; the selected board owns the toolchain definition.
if("$ENV{GAR_BOARD_TOOLCHAIN_FILE}" STREQUAL "")
    message(FATAL_ERROR "Use scripts/product-target-build.sh to select the pinned board profile")
endif()
include("$ENV{GAR_BOARD_TOOLCHAIN_FILE}")
