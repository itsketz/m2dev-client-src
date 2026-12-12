add_library(Python INTERFACE)
target_include_directories(Python INTERFACE "${CMAKE_SOURCE_DIR}/extern/include")

# CPython static library (built by the workflow job target=python-static).
# Split into two parts because GitHub rejects single files > 100 MiB.
set(PYTHON_STATIC_LIBS "${CMAKE_CURRENT_LIST_DIR}/python314_static.lib")
if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/python314_static_2.lib")
	list(APPEND PYTHON_STATIC_LIBS "${CMAKE_CURRENT_LIST_DIR}/python314_static_2.lib")
endif()

target_link_libraries(Python INTERFACE
	${PYTHON_STATIC_LIBS}
	pathcch
	bcrypt
)
