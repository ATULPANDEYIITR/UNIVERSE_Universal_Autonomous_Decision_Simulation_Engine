cmake_minimum_required(VERSION 3.20)

project(UNIVERSE_Universal_Autonomous_Decision_Simulation_Engine VERSION 1.0.0 LANGUAGES CXX)

add_executable(universe_native main.cpp)
target_compile_features(universe_native PRIVATE cxx_std_17)

if(MSVC)
    target_compile_options(universe_native PRIVATE /W4 /WX /permissive-)
else()
    target_compile_options(universe_native PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

enable_testing()
add_test(NAME native_reproducibility COMMAND universe_native --self-test)
add_test(NAME native_rejects_invalid_iterations COMMAND universe_native --iterations 0)
set_tests_properties(native_rejects_invalid_iterations PROPERTIES WILL_FAIL TRUE)
