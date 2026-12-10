# Optional observation of cheat writes to generated code, literal pools and jump tables.
mh4n_module(
    SOURCES instruction_cheats.cpp
    DEPENDS mh4n_memory mh4n_cpu
)
target_include_directories(mh4n_cheats_instruction_cheats PUBLIC "${MH4N_SRC_DIR}")

find_package(Python3 QUIET COMPONENTS Interpreter)
set(mh4n_instruction_tools "${MH4N_ROOT}/../tools")
if (CMAKE_C_COMPILER_ID MATCHES "Clang")
    set(mh4n_instruction_cc "${CMAKE_C_COMPILER}")
else()
    find_program(mh4n_instruction_cc NAMES clang)
endif()
if (MH4N_TESTS AND Python3_FOUND AND EXISTS "${mh4n_instruction_tools}/recompile.py"
    AND mh4n_instruction_cc)
    set(mh4n_instruction_data "${CMAKE_BINARY_DIR}/test-data/instruction-cheats")
    file(GLOB_RECURSE mh4n_instruction_tool_sources CONFIGURE_DEPENDS
        "${mh4n_instruction_tools}/recomp/*.py" "${mh4n_instruction_tools}/recomp/runtime/*.c"
        "${mh4n_instruction_tools}/recomp/runtime/*.h" "${mh4n_instruction_tools}/*.py")
    add_custom_command(
        OUTPUT "${mh4n_instruction_data}/instructions.so" "${mh4n_instruction_data}/instructions_det.so"
               "${mh4n_instruction_data}/instructions.bin"
        COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/make_test_data.py"
                "${mh4n_instruction_data}" --cc "${mh4n_instruction_cc}"
        DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/make_test_data.py" ${mh4n_instruction_tool_sources}
        COMMENT "Building the instruction cheats' synthetic code library"
        VERBATIM)
    add_custom_target(mh4n_cheats_instruction_cheats_test_data ALL
        DEPENDS "${mh4n_instruction_data}/instructions.so" "${mh4n_instruction_data}/instructions_det.so"
                "${mh4n_instruction_data}/instructions.bin")
    add_dependencies(mh4n_cheats_instruction_cheats mh4n_cheats_instruction_cheats_test_data)
    target_compile_definitions(mh4n_cheats_instruction_cheats PUBLIC
        "MH4N_INSTRUCTION_CHEATS_TEST_DATA_DIR=\"${mh4n_instruction_data}\"")
endif()
