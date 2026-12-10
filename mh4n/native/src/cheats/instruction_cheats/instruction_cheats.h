// Optional bridge between actual cheat writes and the code library's compiled dependencies.
// Only this module remembers original pages; removing its directory leaves ordinary cheats working.
#pragma once

#include <array>
#include <map>
#include <vector>

#include "mh4n/memory.h"

namespace mh4n {
class CodeLibrary;

namespace cheats {

class InstructionCheats {
public:
    InstructionCheats(GuestMemory& memory, const CodeLibrary* library);
    bool Write8(u32 address, u8 value) { return Write(address, &value, sizeof(value)); }
    bool Write16(u32 address, u16 value) { return Write(address, &value, sizeof(value)); }
    bool Write32(u32 address, u32 value) { return Write(address, &value, sizeof(value)); }

private:
    struct OriginalPage {
        std::array<u8, kPageSize> bytes;
        bool dirty = false;
    };
    bool Write(u32 address, const void* value, u32 size);

    GuestMemory& memory_;
    const CodeLibrary* library_ = nullptr;
    std::vector<u32> pages_;
    void (*set_dirty_)(u32, u32) = nullptr;
    std::map<u32, OriginalPage> originals_;
};

}  // namespace cheats
}  // namespace mh4n
