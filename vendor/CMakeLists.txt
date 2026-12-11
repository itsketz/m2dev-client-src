add_subdirectory(lzo-2.10)
add_subdirectory(mio)
add_subdirectory(libsodium)

## zstd is a bit tricky
set(ZSTD_BUILD_SHARED OFF CACHE BOOL "BUILD SHARED LIBRARIES" FORCE)
set(ZSTD_BUILD_PROGRAMS OFF CACHE BOOL "BUILD PROGRAMS" FORCE)
set(ZSTD_BUILD_TESTS OFF CACHE BOOL "BUILD TESTS" FORCE)
add_subdirectory(zstd-1.6.0/build/cmake zstd)
include_directories("zstd/lib")

## FreeType - disable optional dependencies we don't need
set(FT_DISABLE_HARFBUZZ ON CACHE BOOL "" FORCE)
set(FT_DISABLE_BROTLI ON CACHE BOOL "" FORCE)
set(FT_DISABLE_PNG ON CACHE BOOL "" FORCE)
set(FT_DISABLE_BZIP2 ON CACHE BOOL "" FORCE)
set(FT_DISABLE_ZLIB ON CACHE BOOL "" FORCE)
add_subdirectory(freetype-2.14.3)

if (WIN32)
	set_target_properties(lzo2 PROPERTIES FOLDER vendor)
	set_target_properties(sodium PROPERTIES FOLDER vendor)
	set_target_properties(freetype PROPERTIES FOLDER vendor)

	## zstd stuff
	set_target_properties(libzstd_static PROPERTIES FOLDER vendor/zstd)
	foreach(_zstd_aux clean-all uninstall)
		if(TARGET ${_zstd_aux})
			set_target_properties(${_zstd_aux} PROPERTIES FOLDER vendor/zstd)
		endif()
	endforeach()
endif()