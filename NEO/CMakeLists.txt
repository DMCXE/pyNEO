set(neo_core_sources
  ${CMAKE_CURRENT_SOURCE_DIR}/../fortran/safe_open_mod.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/nrtype.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_precision.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_units.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_control.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_input.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_work.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_exchange.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_output.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_parameters.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_spline.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/sizey_bo.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/sizey_cur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/partpa_bo.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/partpa_cur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_rhsbo.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_rk4dbo.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_rhscur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_rk4dcur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/spfper.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/splper.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/splreg.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/spl2d.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/poi2d.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/eva2d.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/eva2d_fd.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/eva2d_sd.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_bderiv.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_eval.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_zeros2d.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_fourier.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_spline2d.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_spline_test.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_init_s.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/neo_prep.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/rhs_bo1.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/rk4d_bo1.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/flint_bo.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/rhs_cur1.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/rk4d_cur1.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/calccur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/Sources/flint_cur.f90
  ${CMAKE_CURRENT_SOURCE_DIR}/../fortran/neo_pywrap_mod.f90
)

add_library(neo_core STATIC ${neo_core_sources})
if (SKBUILD)
  set_target_properties(neo_core PROPERTIES POSITION_INDEPENDENT_CODE ON)
endif()

set_target_properties(neo_core PROPERTIES
  Fortran_MODULE_DIRECTORY ${CMAKE_Fortran_MODULE_DIRECTORY}/neo_core
)

target_include_directories(neo_core PUBLIC
  ${CMAKE_Fortran_MODULE_DIRECTORY}
  ${CMAKE_Fortran_MODULE_DIRECTORY}/neo_core
)

install(TARGETS neo_core ARCHIVE DESTINATION lib)
