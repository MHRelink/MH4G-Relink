#pragma once

#include <string>
#include <windows.h>

namespace pc_environment {

// Keep the value a launcher-injected setting had before the first write, so child launchers can recompute it.
void set(const wchar_t* name, const std::wstring& value, bool force = true);

// Start a PC launcher child with app-injected settings restored to their original values.
BOOL create_process(LPCWSTR application, LPWSTR command_line, LPSTARTUPINFOW startup, LPPROCESS_INFORMATION process);

}  // namespace pc_environment
