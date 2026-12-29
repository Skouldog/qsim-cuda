cmake_minimum_required(VERSION 3.25)



project(qsim-cuda LANGUAGES CXX)

option(QSIM_USE_CUDA "Build with CUDA backend" OFF)
option(QSIM_COVERAGE "Enable coverage instrumentation" OFF)
option(QSIM_BENCHMARK "Build benchmarks" OFF)
set(QSIM_GPU_BLOCK_SIZE "64" CACHE STRING "Block Size for Kernel")
set(QSIM_PRECISION "float" CACHE STRING "Variable type to store Amplitudes: double or float")


set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(FetchContent)
#Version 1.17.0
FetchContent_Declare(
  googletest
  URL https://github.com/google/googletest/archive/52eb8108c5bdec04579160ae17225d66034bd723.zip
)

FetchContent_Declare(
  json
  URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
)

if(QSIM_BENCHMARK)
  FetchContent_Declare(
    googlebenchmark
        URL https://github.com/google/benchmark/archive/refs/tags/v1.9.2.zip )
  set(BENCHMARK_ENABLE_TESTING OFF)
  set(BENCHMARK_ENABLE_INSTALL OFF)
  set(BENCHMARK_ENABLE_WERROR OFF)
  FetchContent_MakeAvailable(googlebenchmark)
  
  add_custom_target(bench
    COMMAND $<TARGET_FILE:qsim_bench>
            --benchmark_repetitions=5
            --benchmark_report_aggregates_only=true
            --benchmark_out_format=json
            --benchmark_out=${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/results/latest.json
            --benchmark_context=precision=${QSIM_PRECISION}
    COMMENT "Running benchmarks -> benchmarks/results/latest.json"
    VERBATIM)
  add_dependencies(bench qsim_bench)

  if(QSIM_USE_CUDA)
    add_custom_target(bench-gpu
      COMMAND $<TARGET_FILE:qsim_bench>
              "--benchmark_filter=(Gpu)/"
              --benchmark_min_warmup_time=2
              --benchmark_repetitions=20
              --benchmark_out_format=json
              --benchmark_out=${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/results/latest.json
              --benchmark_context=precision=${QSIM_PRECISION}
      COMMENT "Running GPU benchmarks -> benchmarks/results/latest.json"
      VERBATIM)
    add_dependencies(bench-gpu qsim_bench)
    add_custom_target(nsys-gpu
      COMMAND nsys profile --force-overwrite=true --output=nsys-ghz28
              $<TARGET_FILE:qsim_bench>
              "--benchmark_filter=ghzStateGpu/qubits:28/"
              --benchmark_min_time=10x
      COMMAND nsys stats --force-export=true nsys-ghz28.nsys-rep
              > ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/results/nsys-ghz28-stats.txt
      COMMAND nsys profile --force-overwrite=true --output=nsys-rnd28
              $<TARGET_FILE:qsim_bench>
              "--benchmark_filter=rndCircuitGpu/.*qubits:28/"
              --benchmark_min_time=10x
      COMMAND nsys stats --force-export=true nsys-rnd28.nsys-rep
              > ${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/results/nsys-rnd28-stats.txt
      WORKING_DIRECTORY ${CMAKE_BINARY_DIR}
      COMMENT "Profiling GPU benchmarks at 28 qubits -> benchmarks/results/nsys-*.txt"
      VERBATIM)
    add_dependencies(nsys-gpu qsim_bench)
  endif()
endif()


FetchContent_MakeAvailable(googletest json)

add_library(qsim_core src/state.cpp src/gates.cpp src/circuit.cpp src/operation.cpp)
target_include_directories(qsim_core PUBLIC include)
target_compile_options(qsim_core PRIVATE -Wall -Wextra)
target_compile_definitions(qsim_core PUBLIC QSIM_PRECISION=${QSIM_PRECISION})

find_package(OpenMP)
if(OpenMP_CXX_FOUND)
    target_link_libraries(qsim_core PUBLIC OpenMP::OpenMP_CXX)
endif()

if(QSIM_USE_CUDA)
   enable_language(CUDA)
   target_compile_definitions(qsim_core PUBLIC QSIM_USE_CUDA)
   target_sources(qsim_core PRIVATE src/gpu/gates.cu src/gpu/device_buffer.cu src/gpu/host_pin.cu)
   target_compile_definitions(qsim_core PRIVATE QSIM_GPU_BLOCK_SIZE=${QSIM_GPU_BLOCK_SIZE})


    add_executable(qsim_gpu_tests  
      tests/gpu/gpu_test.cpp
      tests/gpu/circuit_by_reference_test.cpp
      tests/test_util.cpp
      tests/circuit_util.cpp
      tests/gpu/device_buffer_test.cpp
    )
    target_compile_definitions(qsim_gpu_tests PRIVATE TEST_RESOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/scripts/")

  target_include_directories(qsim_gpu_tests PRIVATE tests)
  target_compile_options(qsim_gpu_tests PRIVATE -Wall -Wextra)
  target_link_libraries(qsim_gpu_tests PRIVATE qsim_core GTest::gtest_main nlohmann_json::nlohmann_json)

endif()

if(QSIM_COVERAGE)
    target_compile_options(qsim_core PUBLIC --coverage -O0 -g)
    target_link_options(qsim_core PUBLIC --coverage)
endif()

add_executable(qsim_cli src/main.cpp)
target_link_libraries(qsim_cli PRIVATE qsim_core)
target_compile_options(qsim_cli PRIVATE -Wall -Wextra)


add_executable(qsim_tests  
tests/circuit_test.cpp
tests/gates_test.cpp 
tests/state_test.cpp
tests/test_util.cpp
tests/circuit_by_reference_test.cpp
tests/circuit_util.cpp
)

target_compile_definitions(qsim_tests PRIVATE TEST_RESOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/scripts/")
target_compile_options(qsim_tests PRIVATE -Wall -Wextra)

target_link_libraries(qsim_tests PRIVATE qsim_core GTest::gtest_main nlohmann_json::nlohmann_json)



add_custom_target(bench-error
    COMMAND $<TARGET_FILE:qsim_error_bench>
    COMMENT "Running  error benchmark -> benchmarks/results/"
    VERBATIM)
add_dependencies(bench-error qsim_error_bench)
add_executable(qsim_error_bench  
      benchmarks/error_bench.cpp    
    )

target_link_libraries(qsim_error_bench PRIVATE qsim_core)
target_compile_definitions(qsim_error_bench PRIVATE ERROR_BENCH_DIR="${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/results/")

target_compile_options(qsim_error_bench PRIVATE -Wall -Wextra)




if(QSIM_BENCHMARK)
  add_executable(qsim_bench benchmarks/gate_bench.cpp benchmarks/circuit_bench.cpp benchmarks/roofline_bench.cpp)
  if(QSIM_USE_CUDA)
    target_sources(qsim_bench PRIVATE benchmarks/gpu/circuit_bench.cpp benchmarks/gpu/roofline_bench.cu benchmarks/gpu/transfer_bench.cpp)

    target_include_directories(qsim_bench PRIVATE src/gpu/)

    target_compile_definitions(qsim_bench PRIVATE QSIM_GPU_BLOCK_SIZE=${QSIM_GPU_BLOCK_SIZE})

  endif()
  target_compile_options(qsim_bench PRIVATE -Wall -Wextra)
  target_link_libraries(qsim_bench PRIVATE qsim_core benchmark::benchmark_main)
endif()


enable_testing()

include(GoogleTest)
gtest_discover_tests(qsim_tests)

if(QSIM_USE_CUDA)
  gtest_discover_tests(qsim_gpu_tests)
endif()



