set(Python_FIND_STRATEGY LOCATION)
find_package(Python REQUIRED COMPONENTS Interpreter Development.Module NumPy)
find_package(F90Wrap REQUIRED)

execute_process(
  COMMAND "${Python_EXECUTABLE}" -c "import numpy; print(numpy.get_include())"
  OUTPUT_VARIABLE NumPy_INCLUDE_DIRS
  OUTPUT_STRIP_TRAILING_WHITESPACE
)
execute_process(
  COMMAND "${Python_EXECUTABLE}" -c "import numpy.f2py; print(numpy.f2py.get_include())"
  OUTPUT_VARIABLE F2PY_INCLUDE_DIRS
  OUTPUT_STRIP_TRAILING_WHITESPACE
)

if (NOT DEFINED PYTHON_EXTENSION_MODULE_SUFFIX OR "${PYTHON_EXTENSION_MODULE_SUFFIX}" STREQUAL "")
  execute_process(
    COMMAND "${Python_EXECUTABLE}" -c "import sysconfig; print(sysconfig.get_config_var('EXT_SUFFIX') or '')"
    OUTPUT_VARIABLE PYTHON_EXTENSION_MODULE_SUFFIX
    OUTPUT_STRIP_TRAILING_WHITESPACE
  )
endif()

set(fortran_src_files ${CMAKE_CURRENT_SOURCE_DIR}/../fortran/neo_pywrap_mod.f90)
set(kind_map_file ${CMAKE_CURRENT_SOURCE_DIR}/kind_map)
set(python_mod_name neo_f90wrap)
set(python_mod_file ${CMAKE_CURRENT_BINARY_DIR}/${python_mod_name}.py)

set(f90wrap_output_files
  ${CMAKE_CURRENT_BINARY_DIR}/f90wrap_neo_pywrap_mod.f90
)

add_custom_command(
  OUTPUT ${python_mod_file} ${f90wrap_output_files}
  COMMAND "${F90Wrap_EXECUTABLE}" -m "${python_mod_name}" ${fortran_src_files} -k "${kind_map_file}"
  DEPENDS ${fortran_src_files} ${kind_map_file}
  COMMENT "Generating f90wrap wrappers for NEO"
  VERBATIM
)

add_custom_target(neo_f90wrap_pymod DEPENDS ${python_mod_file} ${f90wrap_output_files})

set(f2py_module_name "_neo_f90wrap")
set(f2py_module_c "${f2py_module_name}module.c")

add_custom_command(
  OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/${f2py_module_c}"
  COMMAND "${Python_EXECUTABLE}" -m numpy.f2py
          -m "${f2py_module_name}"
          --build-dir ${CMAKE_CURRENT_BINARY_DIR}
          --lower
          "${f90wrap_output_files}"
  DEPENDS ${f90wrap_output_files}
  WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}
  COMMAND_EXPAND_LISTS
)

add_library(${f2py_module_name} MODULE
  "${CMAKE_CURRENT_BINARY_DIR}/${f2py_module_c}"
  "${F2PY_INCLUDE_DIRS}/fortranobject.c"
  ${f90wrap_output_files}
)

add_dependencies(${f2py_module_name} neo_f90wrap_pymod)

target_include_directories(${f2py_module_name} PUBLIC
  ${F2PY_INCLUDE_DIRS}
  ${NumPy_INCLUDE_DIRS}
  ${Python_INCLUDE_DIRS}
  ${CMAKE_Fortran_MODULE_DIRECTORY}
  ${CMAKE_Fortran_MODULE_DIRECTORY}/neo_core
)

target_link_libraries(${f2py_module_name} neo_core)

set_target_properties(${f2py_module_name} PROPERTIES
  SUFFIX "${PYTHON_EXTENSION_MODULE_SUFFIX}"
  PREFIX ""
)

# Disable all RPATH handling to avoid duplicate LC_RPATH issues on macOS
set_target_properties(${f2py_module_name} PROPERTIES
  SKIP_BUILD_RPATH TRUE
  BUILD_WITH_INSTALL_RPATH TRUE
  INSTALL_RPATH ""
  INSTALL_RPATH_USE_LINK_PATH FALSE
)
if (APPLE)
  set_target_properties(${f2py_module_name} PROPERTIES MACOSX_RPATH OFF)
endif()

if (UNIX)
  if (APPLE)
    set_target_properties(${f2py_module_name} PROPERTIES
      LINK_FLAGS "-Wl,-dylib,-undefined,dynamic_lookup"
    )
  else()
    set_target_properties(${f2py_module_name} PROPERTIES
      LINK_FLAGS "-Wl,--allow-shlib-undefined"
    )
  endif()
endif()

add_custom_command(TARGET ${f2py_module_name} POST_BUILD
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          "$<TARGET_FILE:${f2py_module_name}>"
          "${CMAKE_CURRENT_SOURCE_DIR}/neo"
  COMMAND ${CMAKE_COMMAND} -E copy_if_different
          "${python_mod_file}"
          "${CMAKE_CURRENT_SOURCE_DIR}/neo/neo_f90wrap.py"
  COMMENT "Copying built extension and f90wrap Python shim into package"
)

install(FILES ${python_mod_file} DESTINATION python/neo)
install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/neo/__init__.py
              ${CMAKE_CURRENT_SOURCE_DIR}/neo/context.py
              ${CMAKE_CURRENT_SOURCE_DIR}/neo/lowlevel.py
              ${CMAKE_CURRENT_SOURCE_DIR}/neo/boozer.py
        DESTINATION python/neo)
install(TARGETS ${f2py_module_name} DESTINATION python/neo)
