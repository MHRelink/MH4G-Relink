// Windows subprocess regression for pc_environment's profile-scoped overrides.
#include "pc_environment.h"

#include <windows.h>

#include <cwchar>
#include <cstdio>
#include <string>

namespace {
constexpr wchar_t kTexture[] = L"MH4U_TEXTURE_PACKS";
constexpr wchar_t kProfile[] = L"MH4G_RELINK_PROFILE";
constexpr wchar_t kExternal[] = L"MH4U_ENV_TEST_EXTERNAL";
constexpr wchar_t kExternalValue[] = L"kept from the parent";
constexpr wchar_t kUsTextures[] = L"D:\\profiles\\mh4u\\mods\\textures";
constexpr wchar_t kJpTextures[] = L"D:\\profiles\\mh4g\\mods\\textures";

std::wstring env(const wchar_t* name) {
    DWORD size = GetEnvironmentVariableW(name, nullptr, 0);
    if (size == 0) return {};
    std::wstring value(size, L'\0');
    const DWORD length = GetEnvironmentVariableW(name, value.data(), size);
    if (length == 0) return {};
    value.resize(length);
    return value;
}

int require(bool condition, const wchar_t* message) {
    if (condition) return 0;
    std::fwprintf(stderr, L"FAIL: %ls\n", message);
    OutputDebugStringW(message);
    return 1;
}

bool launch(const wchar_t* argument) {
    wchar_t exe[MAX_PATH]{};
    if (!GetModuleFileNameW(nullptr, exe, MAX_PATH)) return false;
    std::wstring command = L"\"" + std::wstring(exe) + L"\" " + argument;
    STARTUPINFOW startup{};
    startup.cb = sizeof startup;
    PROCESS_INFORMATION process{};
    if (!pc_environment::create_process(exe, command.data(), &startup, &process)) return false;
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD result = 1;
    GetExitCodeProcess(process.hProcess, &result);
    CloseHandle(process.hProcess);
    return result == 0;
}

int check_external() {
    if (require(env(kTexture) == L"D:\\user\\textures", L"external texture path was not restored")) return 1;
    if (require(env(kExternal) == kExternalValue, L"unrelated external variable was lost")) return 1;
    if (require(env(kProfile) == L"mh4u", L"selected profile was lost")) return 1;
    return 0;
}

int check_clean(const wchar_t* expected_profile) {
    if (require(env(kTexture).empty(), L"launcher-injected texture path leaked into child")) return 1;
    if (require(env(kExternal) == kExternalValue, L"unrelated external variable was lost")) return 1;
    if (require(env(kProfile) == expected_profile, L"selected profile was lost")) return 1;
    return 0;
}

int run_external_case() {
    pc_environment::set(kTexture, L"D:\\injected\\textures");
    return launch(L"--check-external") ? 0 : 1;
}

int run_auto_case() {
    pc_environment::set(kTexture, kUsTextures);
    if (!launch(L"--check-clean-us")) return 1;
    return 0;
}

int run_clean_us() {
    if (check_clean(L"mh4u")) return 1;
    SetEnvironmentVariableW(kProfile, L"mh4g");
    pc_environment::set(kTexture, kJpTextures);
    if (require(env(kTexture) == kJpTextures, L"new profile did not calculate its own texture path")) return 1;
    return launch(L"--check-clean-jp") ? 0 : 1;
}

int run_clean_jp() {
    if (check_clean(L"mh4g")) return 1;
    pc_environment::set(kTexture, kJpTextures);
    return require(env(kTexture) == kJpTextures, L"new profile did not calculate its own texture path");
}

bool launch_raw(const wchar_t* exe, const wchar_t* argument) {
    std::wstring command = L"\"" + std::wstring(exe) + L"\" " + argument;
    STARTUPINFOW startup{};
    startup.cb = sizeof startup;
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(exe, command.data(), nullptr, nullptr, FALSE, 0, nullptr, nullptr, &startup, &process))
        return false;
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD result = 1;
    GetExitCodeProcess(process.hProcess, &result);
    CloseHandle(process.hProcess);
    return result == 0;
}
}  // namespace

int wmain(int argc, wchar_t** argv) {
    if (argc > 1) {
        if (std::wcscmp(argv[1], L"--external-case") == 0) return run_external_case();
        if (std::wcscmp(argv[1], L"--check-external") == 0) return check_external();
        if (std::wcscmp(argv[1], L"--auto-case") == 0) return run_auto_case();
        if (std::wcscmp(argv[1], L"--check-clean-us") == 0) return run_clean_us();
        if (std::wcscmp(argv[1], L"--check-clean-jp") == 0) return run_clean_jp();
        return 2;
    }

    wchar_t exe[MAX_PATH]{};
    if (!GetModuleFileNameW(nullptr, exe, MAX_PATH)) return 1;
    SetEnvironmentVariableW(kExternal, kExternalValue);
    SetEnvironmentVariableW(kTexture, L"D:\\user\\textures");
    SetEnvironmentVariableW(kProfile, L"mh4u");
    if (!launch_raw(exe, L"--external-case")) return 1;
    SetEnvironmentVariableW(kTexture, nullptr);
    return launch_raw(exe, L"--auto-case") ? 0 : 1;
}
