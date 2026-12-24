file(GLOB_RECURSE FILE_SOURCES "*.h" "*.c" "*.cpp")

# [A-02] Build-Nummer und Commit zur Konfigurationszeit festhalten (lokal: -DM2_CLIENT_BUILD=<n>, sonst 0)
if(NOT DEFINED M2_CLIENT_BUILD)
	set(M2_CLIENT_BUILD "$ENV{GITHUB_RUN_NUMBER}")
endif()
if(NOT M2_CLIENT_BUILD MATCHES "^[0-9]+$")
	set(M2_CLIENT_BUILD 0)
endif()
string(SUBSTRING "${M2_CLIENT_BUILD}" 0 10 M2_CLIENT_BUILD)
math(EXPR M2_CLIENT_BUILD_WORD "${M2_CLIENT_BUILD} % 65536") # Feld in FILEVERSION ist 16 Bit

execute_process(COMMAND git rev-parse --short=7 HEAD
	WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
	OUTPUT_VARIABLE M2_CLIENT_COMMIT
	OUTPUT_STRIP_TRAILING_WHITESPACE
	ERROR_QUIET)
if(NOT M2_CLIENT_COMMIT MATCHES "^[0-9a-f]+$")
	set(M2_CLIENT_COMMIT "local")
endif()
string(SUBSTRING "${M2_CLIENT_COMMIT}" 0 7 M2_CLIENT_COMMIT)

configure_file(BuildInfo.h.in ${CMAKE_CURRENT_BINARY_DIR}/generated/BuildInfo.h @ONLY)
file(WRITE ${CMAKE_BINARY_DIR}/bin/VERSION.txt "1.0.28249.${M2_CLIENT_BUILD} (${M2_CLIENT_COMMIT})\n")
message(STATUS "Client-Version: 1.0.28249.${M2_CLIENT_BUILD} (${M2_CLIENT_COMMIT}), CLIENT_VERSION=1215955205-${M2_CLIENT_BUILD}-${M2_CLIENT_COMMIT}")

add_executable(UserInterface WIN32 ${FILE_SOURCES} ${CMAKE_SOURCE_DIR}/src/UserInterface/UserInterface.rc)
target_include_directories(UserInterface PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
set_target_properties(UserInterface PROPERTIES LINK_FLAGS "/level='requireAdministrator' /uiAccess='false'"
	RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin
	OUTPUT_NAME_DEBUG "Metin2_Debug"
	OUTPUT_NAME_RELEASE "Metin2_Release"
	OUTPUT_NAME_RELWITHDEBINFO "Metin2_RelWithDebInfo"
)

target_link_libraries(UserInterface 
	AudioLib
	EffectLib 
	EterBase 
	EterGrnLib 
	EterImageLib 
	EterLib
	EterLocale
	EterPythonLib
	GameLib
	PRTerrainLib
	PythonModules
	ScriptLib
	SpeedTreeLib
	SphereLib
	PackLib

	lzo2
	libzstd_static
	mio
	
	DirectX
	Granny
	SpeedTree
	Python
	WebView
	
	ws2_32 
	version
	Dbghelp
)

GroupSourcesByFolder(UserInterface)