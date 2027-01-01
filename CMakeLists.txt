cmake_minimum_required(VERSION 3.13)
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/version.txt" SUPERWHIZKID_VERSION
	LIMIT_COUNT 1)
string(STRIP "${SUPERWHIZKID_VERSION}" SUPERWHIZKID_VERSION)
if(NOT SUPERWHIZKID_VERSION MATCHES "^[0-9]+\\.[0-9]+\\.[0-9]+$")
	message(FATAL_ERROR "version.txt must contain a semantic version such as 1.2.3")
endif()
project(superwhizkid VERSION "${SUPERWHIZKID_VERSION}" LANGUAGES C)

include(GNUInstallDirs)
include(CTest)
find_package(ZLIB REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

option(SUPERWHIZKID_ENABLE_COVERAGE "Instrument C targets for gcov coverage reports" OFF)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_EXTENSIONS ON)
if(NOT CMAKE_BUILD_TYPE)
	set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
add_compile_options(-Wall -Wextra -Wno-unused-parameter)
if(SUPERWHIZKID_ENABLE_COVERAGE)
	if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
		add_compile_options(--coverage -O0 -g)
		add_link_options(--coverage)
	else()
		message(FATAL_ERROR "Coverage instrumentation requires GCC or Clang")
	endif()
endif()

add_library(superwhizkid STATIC src/core/gamate.c src/core/cpu.c src/core/disassembler.c)
target_include_directories(superwhizkid PUBLIC src)
target_compile_options(superwhizkid PRIVATE -O3)

add_library(superwhizkid_presentation STATIC
	src/shared/auto-profiles.c
	src/shared/audio-presentation.c
	src/shared/bios-boot.c
	src/shared/debug-presentation.c
	src/shared/input-presentation.c
	src/shared/lcd-presentation.c
	src/shared/palette.c)
target_include_directories(superwhizkid_presentation PUBLIC src src/shared)

add_library(superwhizkid_zip STATIC src/shared/zip-rom.c)
target_include_directories(superwhizkid_zip PUBLIC src src/shared)
target_link_libraries(superwhizkid_zip PUBLIC ZLIB::ZLIB)

add_executable(gamatezipromtest tests/zipromtest.c)
target_link_libraries(gamatezipromtest superwhizkid_zip)
target_compile_options(gamatezipromtest PRIVATE -UNDEBUG)
add_test(NAME gamate-zip-rom COMMAND gamatezipromtest)

add_executable(gamatepresentationtest tests/presentationtest.c)
target_link_libraries(gamatepresentationtest superwhizkid_presentation)
target_compile_options(gamatepresentationtest PRIVATE -UNDEBUG)
add_test(NAME gamate-presentation COMMAND gamatepresentationtest)

add_executable(gamateruntimetest
	tests/libretromoduletest.c
	src/libretro/bios-selection.c
	src/libretro/input-mapping.c
	src/libretro/link-transport.c)
target_include_directories(gamateruntimetest PRIVATE src/libretro)
target_link_libraries(gamateruntimetest superwhizkid_presentation)
target_compile_options(gamateruntimetest PRIVATE -UNDEBUG)
add_test(NAME gamate-libretro-modules COMMAND gamateruntimetest)

add_executable(gamatebrowsertest tests/browsertest.c src/standalone/browser.c)
target_include_directories(gamatebrowsertest PRIVATE src src/standalone)
target_compile_options(gamatebrowsertest PRIVATE -UNDEBUG)
add_test(NAME gamate-standalone-browser COMMAND gamatebrowsertest)

# Kept out of the default build: the fork uses a separate ARM toolchain and build system.
find_program(SUPERWHIZKID_NEO6502_MAKE NAMES gmake make)
if(SUPERWHIZKID_NEO6502_MAKE)
	add_custom_target(neo6502-firmware
		COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build-neo6502-firmware.py"
			--source "${CMAKE_CURRENT_SOURCE_DIR}/third_party/neo6502-firmware"
			--workspace "${CMAKE_CURRENT_BINARY_DIR}/neo6502-firmware"
			--make "${SUPERWHIZKID_NEO6502_MAKE}"
		USES_TERMINAL VERBATIM)
	add_custom_target(neo6502-probe-firmware
		COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build-neo6502-firmware.py"
			--source "${CMAKE_CURRENT_SOURCE_DIR}/third_party/neo6502-firmware"
			--overlay "${CMAKE_CURRENT_SOURCE_DIR}/src/neo6502/firmware/probe"
			--workspace "${CMAKE_CURRENT_BINARY_DIR}/neo6502-probe-firmware"
			--make "${SUPERWHIZKID_NEO6502_MAKE}"
		USES_TERMINAL VERBATIM)
endif()

option(SUPERWHIZKID_STANDALONE "Build the SDL2 standalone frontend" OFF)
if(SUPERWHIZKID_STANDALONE)
	if(SUPERWHIZKID_SDL2_ROOT)
		if(NOT EXISTS "${SUPERWHIZKID_SDL2_ROOT}/lib/libSDL2.so" OR
			NOT EXISTS "${SUPERWHIZKID_SDL2_ROOT}/include/SDL2/SDL.h")
			message(FATAL_ERROR "SDL2 library or headers not found under SUPERWHIZKID_SDL2_ROOT")
		endif()
		add_library(SDL2::SDL2 SHARED IMPORTED)
		set_target_properties(SDL2::SDL2 PROPERTIES
			IMPORTED_LOCATION "${SUPERWHIZKID_SDL2_ROOT}/lib/libSDL2.so"
			INTERFACE_INCLUDE_DIRECTORIES
				"${SUPERWHIZKID_SDL2_ROOT}/include;${SUPERWHIZKID_SDL2_ROOT}/include/SDL2")
	else()
		find_package(SDL2 REQUIRED)
	endif()
	if(NOT TARGET SDL2::SDL2)
		add_library(SDL2::SDL2 INTERFACE IMPORTED)
		set_target_properties(SDL2::SDL2 PROPERTIES
			INTERFACE_INCLUDE_DIRECTORIES "${SDL2_INCLUDE_DIRS}"
			INTERFACE_LINK_LIBRARIES "${SDL2_LIBRARIES}")
	endif()
	set(SUPERWHIZKID_SDL2_MAIN_TARGET)
	if(WIN32 AND TARGET SDL2::SDL2main)
		set(SUPERWHIZKID_SDL2_MAIN_TARGET SDL2::SDL2main)
	endif()
	set(TERMINUS_FONT_FILES
		assets/fonts/terminus/ter-u12n.bdf
		assets/fonts/terminus/ter-u14n.bdf
		assets/fonts/terminus/ter-u14b.bdf
		assets/fonts/terminus/ter-u16n.bdf
		assets/fonts/terminus/ter-u16b.bdf
		assets/fonts/terminus/ter-u18n.bdf
		assets/fonts/terminus/ter-u18b.bdf
		assets/fonts/terminus/ter-u20n.bdf
		assets/fonts/terminus/ter-u20b.bdf)
	set(TERMINUS_BDF_EMBEDDED "${CMAKE_CURRENT_BINARY_DIR}/terminus-bdf-data.c")
	add_custom_command(OUTPUT "${TERMINUS_BDF_EMBEDDED}"
		COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/embed-terminus-bdf.py"
			"${TERMINUS_BDF_EMBEDDED}"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u12n.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u14n.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u14b.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u16n.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u16b.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u18n.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u18b.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u20n.bdf"
			"${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts/terminus/ter-u20b.bdf"
		DEPENDS tools/embed-terminus-bdf.py ${TERMINUS_FONT_FILES}
		VERBATIM)
	add_executable(superwhizkid-standalone
		src/standalone/main.c
		src/standalone/browser.c
		src/standalone/font.c
		src/standalone/terminus-font.c
		src/standalone/memorymap.c
		src/standalone/vrammap.c
		src/standalone/registers.c
		src/standalone/controls.c
		src/standalone/menubar.c
		src/standalone/link-mode.c
		"${TERMINUS_BDF_EMBEDDED}")
	target_include_directories(superwhizkid-standalone PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
	target_compile_definitions(superwhizkid-standalone PRIVATE
		SUPERWHIZKID_VERSION="${SUPERWHIZKID_VERSION}")
	target_link_libraries(superwhizkid-standalone PRIVATE
		superwhizkid superwhizkid_presentation superwhizkid_zip
		${SUPERWHIZKID_SDL2_MAIN_TARGET} SDL2::SDL2)
	add_executable(gamatesuitest
		tests/standaloneuitest.c
		src/standalone/controls.c
		src/standalone/font.c
		src/standalone/menubar.c
		src/standalone/terminus-font.c
		src/standalone/memorymap.c
		src/standalone/vrammap.c
		src/standalone/registers.c
		src/standalone/link-mode.c
		"${TERMINUS_BDF_EMBEDDED}")
	target_include_directories(gamatesuitest PRIVATE src src/standalone src/shared
	"${CMAKE_CURRENT_BINARY_DIR}")
	target_link_libraries(gamatesuitest superwhizkid
		${SUPERWHIZKID_SDL2_MAIN_TARGET} SDL2::SDL2)
	target_compile_options(gamatesuitest PRIVATE -UNDEBUG)
	add_test(NAME gamate-standalone-ui COMMAND gamatesuitest)
endif()

# Heavy VRAM access instrumentation is compiled only into diagnostic executables. Keeping its checks
# out of the normal library preserves the LCD hot path used by the libretro core.
add_library(superwhizkid_diagnostics STATIC
	src/core/gamate.c src/core/cpu.c src/core/disassembler.c)
target_include_directories(superwhizkid_diagnostics PUBLIC src)
target_compile_definitions(superwhizkid_diagnostics PUBLIC GAMATE_ACCESS_DIAGNOSTICS)
target_compile_options(superwhizkid_diagnostics PRIVATE -O3)

add_executable(gamate-replay-trace tools/gamate-replay-trace.c)
target_link_libraries(gamate-replay-trace superwhizkid_diagnostics superwhizkid_presentation)
add_executable(gamate-mirror-trace tools/gamate-mirror-trace.c)
target_link_libraries(gamate-mirror-trace superwhizkid_diagnostics)
add_test(NAME gamate-input-replay COMMAND ${Python3_EXECUTABLE}
	${CMAKE_CURRENT_SOURCE_DIR}/tests/test_input_replay.py $<TARGET_FILE:gamate-replay-trace>)
add_test(NAME gamate-rom-address-ranges COMMAND ${Python3_EXECUTABLE}
	${CMAKE_CURRENT_SOURCE_DIR}/tests/test_rom_address_ranges.py)

add_executable(gamatetest tests/gamatetest.c)
target_link_libraries(gamatetest superwhizkid_diagnostics)
target_compile_options(gamatetest PRIVATE -UNDEBUG)
add_test(NAME gamate-unit COMMAND gamatetest)

add_library(superwhizkid_neo6502_bus STATIC src/neo6502/bus.c)
target_include_directories(superwhizkid_neo6502_bus PUBLIC src)
target_link_libraries(superwhizkid_neo6502_bus PUBLIC superwhizkid)
add_executable(neo6502bustest tests/neo6502bustest.c)
target_link_libraries(neo6502bustest superwhizkid_neo6502_bus)
target_compile_options(neo6502bustest PRIVATE -UNDEBUG)
add_test(NAME neo6502-bus COMMAND neo6502bustest)

add_executable(neo6502-cpu-reference tools/neo6502-cpu-reference.c src/core/cpu.c)
target_include_directories(neo6502-cpu-reference PRIVATE src
	src/neo6502/firmware/probe/core/firmware/include)
target_compile_options(neo6502-cpu-reference PRIVATE -UNDEBUG)
add_test(NAME neo6502-probe COMMAND neo6502-cpu-reference --firmware-test)
add_test(NAME neo6502-stress COMMAND neo6502-cpu-reference --stress-test)

add_executable(gamate-6502test tests/6502test.c src/core/cpu.c)
target_include_directories(gamate-6502test PRIVATE src)

add_executable(gamateboot tests/gamateboot.c)
target_link_libraries(gamateboot superwhizkid_diagnostics)

add_executable(gamatebootpolicytest tests/gamatebootpolicytest.c)
target_link_libraries(gamatebootpolicytest superwhizkid_diagnostics)
target_compile_options(gamatebootpolicytest PRIVATE -UNDEBUG)
add_test(NAME gamate-boot-policy COMMAND gamatebootpolicytest)

add_executable(gamatebioscalls tests/gamatebioscalls.c)
target_link_libraries(gamatebioscalls superwhizkid)

add_executable(gamatebiosprobe tests/gamatebiosprobe.c)
target_link_libraries(gamatebiosprobe superwhizkid_diagnostics)

add_executable(gamatebioscompare tests/gamatebioscompare.c)
target_link_libraries(gamatebioscompare superwhizkid_diagnostics)

add_executable(gamatebiosf024matrix tests/gamatebiosf024matrix.c)
target_link_libraries(gamatebiosf024matrix superwhizkid_diagnostics)

add_executable(gamatebioscomparetest tests/gamatebioscomparetest.c)
target_link_libraries(gamatebioscomparetest superwhizkid_diagnostics)
target_compile_options(gamatebioscomparetest PRIVATE -UNDEBUG)
add_test(NAME gamate-bios-compare COMMAND gamatebioscomparetest)

add_executable(gamatebiosf00c tests/gamatebiosf00c.c)
target_link_libraries(gamatebiosf00c superwhizkid_diagnostics)

add_executable(gamatebiosf012 tests/gamatebiosf012.c)
target_link_libraries(gamatebiosf012 superwhizkid_diagnostics)
add_executable(gamatebiosf027 tests/gamatebiosf027.c)
target_link_libraries(gamatebiosf027 superwhizkid_diagnostics)
add_executable(gamatebiosf027fields tests/gamatebiosf027fields.c)
target_link_libraries(gamatebiosf027fields superwhizkid_diagnostics)
add_executable(gamatebiosf027impact tests/gamatebiosimpact.c)
target_link_libraries(gamatebiosf027impact superwhizkid_diagnostics)
target_compile_options(gamatebiosf027impact PRIVATE -UNDEBUG)
add_executable(gamatebiosf01eimpact tests/gamatebiosimpact.c)
target_compile_definitions(gamatebiosf01eimpact PRIVATE GAMATE_BIOS_IMPACT_ENTRY=0xF01E)
target_link_libraries(gamatebiosf01eimpact superwhizkid_diagnostics)
target_compile_options(gamatebiosf01eimpact PRIVATE -UNDEBUG)
add_executable(gamatebiosf027phase tests/gamatebiosf027phase.c)
target_link_libraries(gamatebiosf027phase superwhizkid_diagnostics)
target_compile_options(gamatebiosf027phase PRIVATE -UNDEBUG)
add_executable(gamatebiosrowstream tests/gamatebiosrowstream.c)
target_link_libraries(gamatebiosrowstream superwhizkid_diagnostics)
add_executable(gamatebiosbrk tests/gamatebiosbrk.c)
target_link_libraries(gamatebiosbrk superwhizkid_diagnostics)

add_executable(gamatebiosf018 tests/gamatebiostilestream.c)
target_link_libraries(gamatebiosf018 superwhizkid_diagnostics)

add_executable(gamatebiosf01e tests/gamatebiostilestream.c)
target_compile_definitions(gamatebiosf01e PRIVATE GAMATE_BIOS_F01E=1)
target_link_libraries(gamatebiosf01e superwhizkid_diagnostics)

add_executable(gamatebiosf01econsumers tests/gamatebiosf01econsumers.c)
target_link_libraries(gamatebiosf01econsumers superwhizkid_diagnostics)

add_executable(gamatebiosf030 tests/gamatebiosf030.c)
target_link_libraries(gamatebiosf030 superwhizkid_diagnostics)

add_executable(gamatebiosf033 tests/gamatebiosf033.c)
target_link_libraries(gamatebiosf033 superwhizkid_diagnostics)

option(SUPERWHIZKID_REPLACEMENT_BIOS "Build the independent replacement firmware" OFF)
find_program(SUPERWHIZKID_CA65 ca65)
find_program(SUPERWHIZKID_LD65 ld65)
if(SUPERWHIZKID_REPLACEMENT_BIOS AND (NOT SUPERWHIZKID_CA65 OR NOT SUPERWHIZKID_LD65))
	message(FATAL_ERROR "Replacement firmware requires ca65 and ld65 from cc65")
endif()
if(SUPERWHIZKID_REPLACEMENT_BIOS)
	set(REPLACEMENT_BIOS "${CMAKE_CURRENT_BINARY_DIR}/gamate_bios_swk.bin")
	set(REPLACEMENT_BIOS_OBJECT "${CMAKE_CURRENT_BINARY_DIR}/replacement-gamate-bios.o")
	add_custom_command(OUTPUT "${REPLACEMENT_BIOS}"
		COMMAND "${SUPERWHIZKID_CA65}" -o "${REPLACEMENT_BIOS_OBJECT}"
			"${CMAKE_CURRENT_SOURCE_DIR}/src/bios/gamate_bios.s"
		COMMAND "${SUPERWHIZKID_LD65}" -C
			"${CMAKE_CURRENT_SOURCE_DIR}/src/bios/gamate_bios.cfg"
			-o "${REPLACEMENT_BIOS}" "${REPLACEMENT_BIOS_OBJECT}"
		DEPENDS src/bios/gamate_bios.s src/bios/gamate_bios.cfg
		BYPRODUCTS "${REPLACEMENT_BIOS_OBJECT}"
		VERBATIM)
	add_custom_target(gamate-replacement-bios DEPENDS "${REPLACEMENT_BIOS}")
	add_dependencies(gamatebiosf024matrix gamate-replacement-bios)
	add_test(NAME gamate-bios-f024-matrix-self
		COMMAND gamatebiosf024matrix "${REPLACEMENT_BIOS}" "${REPLACEMENT_BIOS}")
	add_executable(gamatebiosprototypetest tests/gamatebiosprototypetest.c)
	target_link_libraries(gamatebiosprototypetest superwhizkid_diagnostics)
	target_compile_options(gamatebiosprototypetest PRIVATE -UNDEBUG)
	add_dependencies(gamatebiosprototypetest gamate-replacement-bios)
	add_test(NAME gamate-bios-prototype
		COMMAND gamatebiosprototypetest "${REPLACEMENT_BIOS}")
endif()

# The standalone and libretro builds carry the independently authored SWK BIOS as a fallback.
# Cross-build workflows may generate this C source on the host and pass it into toolchain
# containers that do not include cc65 or Python.
set(SUPERWHIZKID_SWK_BIOS_C "" CACHE FILEPATH
	"Pre-generated C source containing the embedded SWK BIOS")
set(EMBEDDED_SWK_BIOS "${CMAKE_CURRENT_BINARY_DIR}/gamate_bios_swk_embedded.c")
if(SUPERWHIZKID_SWK_BIOS_C)
	if(NOT EXISTS "${SUPERWHIZKID_SWK_BIOS_C}")
		message(FATAL_ERROR "SUPERWHIZKID_SWK_BIOS_C does not exist: ${SUPERWHIZKID_SWK_BIOS_C}")
	endif()
	set(EMBEDDED_SWK_BIOS "${SUPERWHIZKID_SWK_BIOS_C}")
else()
	if(NOT SUPERWHIZKID_CA65)
		find_program(SUPERWHIZKID_CA65 ca65)
	endif()
	if(NOT SUPERWHIZKID_LD65)
		find_program(SUPERWHIZKID_LD65 ld65)
	endif()
	if(NOT SUPERWHIZKID_CA65 OR NOT SUPERWHIZKID_LD65)
		message(FATAL_ERROR "Building libretro cores requires ca65 and ld65 from cc65, or SUPERWHIZKID_SWK_BIOS_C")
	endif()
	set(EMBEDDED_SWK_BIN "${CMAKE_CURRENT_BINARY_DIR}/gamate_bios_swk_embedded.bin")
	set(EMBEDDED_SWK_OBJECT "${CMAKE_CURRENT_BINARY_DIR}/embedded-gamate-bios.o")
	add_custom_command(OUTPUT "${EMBEDDED_SWK_BIOS}"
		COMMAND "${SUPERWHIZKID_CA65}" -o "${EMBEDDED_SWK_OBJECT}"
			"${CMAKE_CURRENT_SOURCE_DIR}/src/bios/gamate_bios.s"
		COMMAND "${SUPERWHIZKID_LD65}" -C "${CMAKE_CURRENT_SOURCE_DIR}/src/bios/gamate_bios.cfg"
			-o "${EMBEDDED_SWK_BIN}" "${EMBEDDED_SWK_OBJECT}"
		COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/embed-binary.py"
			"${EMBEDDED_SWK_BIN}" "${EMBEDDED_SWK_BIOS}"
		DEPENDS src/bios/gamate_bios.s src/bios/gamate_bios.cfg tools/embed-binary.py
		BYPRODUCTS "${EMBEDDED_SWK_BIN}" "${EMBEDDED_SWK_OBJECT}"
		VERBATIM)
endif()

if(SUPERWHIZKID_STANDALONE)
	target_sources(superwhizkid-standalone PRIVATE "${EMBEDDED_SWK_BIOS}")
endif()

add_library(superwhizkid_libretro SHARED
	src/libretro/gamate.c
	src/libretro/bios-selection.c
	src/libretro/link-transport.c
	src/libretro/input-mapping.c
	src/libretro/video-presentation.c
	"${EMBEDDED_SWK_BIOS}")
target_include_directories(superwhizkid_libretro PRIVATE src/libretro)
target_compile_definitions(superwhizkid_libretro PRIVATE
	SUPERWHIZKID_VERSION="${SUPERWHIZKID_VERSION}")
target_link_libraries(superwhizkid_libretro
	superwhizkid superwhizkid_presentation superwhizkid_zip)
set_target_properties(superwhizkid_libretro PROPERTIES PREFIX "")
target_link_options(superwhizkid_libretro PRIVATE
	-Wl,--version-script=${CMAKE_CURRENT_SOURCE_DIR}/src/libretro/link.T
	-Wl,--no-undefined)

add_executable(gamatecoretest tests/gamatecoretest.c)
target_include_directories(gamatecoretest PRIVATE src/libretro)
if(WIN32)
	target_link_libraries(gamatecoretest ZLIB::ZLIB)
else()
	target_link_libraries(gamatecoretest dl ZLIB::ZLIB)
endif()
target_compile_options(gamatecoretest PRIVATE -UNDEBUG)
add_test(NAME gamate-libretro
	COMMAND gamatecoretest $<TARGET_FILE:superwhizkid_libretro>)

add_executable(gamatevideopresentationtest
	tests/videopresentationtest.c src/libretro/video-presentation.c)
target_include_directories(gamatevideopresentationtest PRIVATE src src/libretro)
target_compile_options(gamatevideopresentationtest PRIVATE -UNDEBUG)
add_test(NAME gamate-libretro-video-presentation COMMAND gamatevideopresentationtest)

set(LIBRETRO_CORE_INSTALL_DIR "${CMAKE_INSTALL_LIBDIR}/libretro" CACHE PATH
	"Installation directory for libretro core shared libraries")
set(LIBRETRO_INFO_INSTALL_DIR "${CMAKE_INSTALL_DATADIR}/libretro/info" CACHE PATH
	"Installation directory for libretro core info files")
install(TARGETS superwhizkid_libretro LIBRARY DESTINATION "${LIBRETRO_CORE_INSTALL_DIR}")
configure_file(src/libretro/superwhizkid_libretro.info.in
	"${CMAKE_CURRENT_BINARY_DIR}/superwhizkid_libretro.info" @ONLY)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/superwhizkid_libretro.info"
	DESTINATION "${LIBRETRO_INFO_INSTALL_DIR}")
