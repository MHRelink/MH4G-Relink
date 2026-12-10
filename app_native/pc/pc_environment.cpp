#include "pc_environment.h"

#include <algorithm>
#include <cwchar>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

namespace pc_environment {
namespace {

struct Original {
    std::wstring name;
    std::wstring value;
    bool exists;
};

std::mutex g_mutex;
std::vector<Original> g_originals;

size_t find(const std::wstring& name) {
    for (size_t i = 0; i < g_originals.size(); ++i)
        if (_wcsicmp(g_originals[i].name.c_str(), name.c_str()) == 0) return i;
    return g_originals.size();
}

std::vector<wchar_t> child_environment() {
    std::lock_guard lock(g_mutex);
    std::vector<std::wstring> entries;
    std::unique_ptr<wchar_t, decltype(&FreeEnvironmentStringsW)> block(GetEnvironmentStringsW(), FreeEnvironmentStringsW);
    if (!block) return {};
    std::vector<bool> seen(g_originals.size(), false);
    for (const wchar_t* p = block.get(); *p; p += std::wcslen(p) + 1) {
        std::wstring entry(p);
        if (entry[0] == L'=') {
            entries.push_back(std::move(entry));  // drive-current-directory entries such as =C:=C:\path
            continue;
        }
        const auto equal = entry.find(L'=');
        if (equal == std::wstring::npos) {
            entries.push_back(std::move(entry));
            continue;
        }
        if (const size_t index = find(entry.substr(0, equal)); index != g_originals.size()) {
            const auto& original = g_originals[index];
            seen[index] = true;
            if (!original.exists) continue;
            entry = original.name + L"=" + original.value;
        }
        entries.push_back(std::move(entry));
    }
    for (size_t i = 0; i < g_originals.size(); ++i) {
        const auto& original = g_originals[i];
        if (original.exists && !seen[i]) entries.push_back(original.name + L"=" + original.value);
    }
    std::sort(entries.begin(), entries.end(), [](const std::wstring& a, const std::wstring& b) {
        const bool a_drive = !a.empty() && a[0] == L'=';
        const bool b_drive = !b.empty() && b[0] == L'=';
        if (a_drive != b_drive) return a_drive;
        return _wcsicmp(a.c_str(), b.c_str()) < 0;
    });
    size_t size = 1;
    for (const auto& entry : entries) size += entry.size() + 1;
    if (size > 32767) return {};
    std::vector<wchar_t> result;
    result.reserve(size);
    for (const auto& entry : entries) {
        result.insert(result.end(), entry.begin(), entry.end());
        result.push_back(L'\0');
    }
    result.push_back(L'\0');
    if (entries.empty()) result.push_back(L'\0');
    return result;
}

}  // namespace

void set(const wchar_t* name, const std::wstring& value, bool force) {
    if (name == nullptr || *name == L'\0') return;
    if (!force) {
        wchar_t current[2]{};
        if (GetEnvironmentVariableW(name, current, 2) > 0) return;
    }
    std::lock_guard lock(g_mutex);
    if (find(name) == g_originals.size()) {
        SetLastError(ERROR_SUCCESS);
        const DWORD needed = GetEnvironmentVariableW(name, nullptr, 0);
        Original original{name, L"", false};
        if (needed != 0) {
            std::vector<wchar_t> value(needed);
            const DWORD length = GetEnvironmentVariableW(name, value.data(), needed);
            original.value.assign(value.data(), length);
            original.exists = true;
        } else if (GetLastError() != ERROR_ENVVAR_NOT_FOUND) {
            original.exists = true;  // an existing empty value
        }
        g_originals.push_back(std::move(original));
    }
    _wputenv_s(name, value.c_str());
}

BOOL create_process(LPCWSTR application, LPWSTR command_line, LPSTARTUPINFOW startup, LPPROCESS_INFORMATION process) {
    std::vector<wchar_t> environment;
    try {
        environment = child_environment();
    } catch (...) {
        SetLastError(ERROR_NOT_ENOUGH_MEMORY);
        return FALSE;
    }
    if (environment.empty()) {
        SetLastError(ERROR_ENVVAR_NOT_FOUND);
        return FALSE;
    }
    return CreateProcessW(application, command_line, nullptr, nullptr, FALSE, CREATE_UNICODE_ENVIRONMENT,
                          environment.data(), nullptr, startup, process);
}

}  // namespace pc_environment
