cmake_minimum_required(VERSION 3.22)
project(HospitalNativeBim LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Separate experimental host target; never included in the Studio plugin build.
set(AIVERSE_ROOT "" CACHE PATH "Compatible AIVERSE checkout")
if(NOT EXISTS "${AIVERSE_ROOT}/engine/buildings/BuildingWorldRuntime.h")
    message(FATAL_ERROR "Set AIVERSE_ROOT to the native BIM engine checkout")
endif()
set(AIVERSE_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_CLIENT OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_HEADLESS OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_EDITOR OFF CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_STUDIO_HTML5 OFF CACHE BOOL "" FORCE)
set(AIVERSE_ENABLE_PHYSICS ON CACHE BOOL "" FORCE)
set(AIVERSE_BUILD_PHYSICS_DEMO OFF CACHE BOOL "" FORCE)
set(AIVERSE_FETCH_TEMPLATES OFF CACHE BOOL "" FORCE)

add_subdirectory("${AIVERSE_ROOT}" engine-build EXCLUDE_FROM_ALL)
add_executable(hospital_lift_host_smoke lift_host_smoke.cpp)
target_include_directories(hospital_lift_host_smoke PRIVATE "${AIVERSE_ROOT}")
target_link_libraries(hospital_lift_host_smoke PRIVATE
    AIVERSE::lib_building_style aiverse_engine aiverse_world
    aiverse_models aiverse_zstd_dec aiverse_net_replica aiverse_pack)
