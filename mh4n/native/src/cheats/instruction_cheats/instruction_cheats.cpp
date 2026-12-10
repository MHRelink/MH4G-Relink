#include "instruction_cheats.h"

#include <algorithm>
#include <cstring>
#include <utility>

#include "mh4n/cpu.h"
#if __has_include("recomp.h")
#include "../../cpu/recomp_c.h"  // last: it defines macros
#endif

namespace mh4n::cheats {

InstructionCheats::InstructionCheats(GuestMemory& memory, const CodeLibrary* library)
    : memory_(memory), library_(library) {
#if __has_include("recomp.h")
    if (library != nullptr) {
        const RCodeInfo& info = library->Info();
        if (info.code_pages != nullptr && info.set_code_page_dirty != nullptr &&
            info.code_page_count <= kManagedEnd / kPageSize) {
            pages_.assign(info.code_pages, info.code_pages + info.code_page_count);
            std::sort(pages_.begin(), pages_.end());
            pages_.erase(std::unique(pages_.begin(), pages_.end()), pages_.end());
            pages_.erase(std::lower_bound(pages_.begin(), pages_.end(), kManagedEnd / kPageSize), pages_.end());
            set_dirty_ = info.set_code_page_dirty;
        }
    }
#else
    (void)library;
#endif
}

bool InstructionCheats::Write(u32 address, const void* value, u32 size) {
    if (set_dirty_ == nullptr || pages_.empty()) {
        return memory_.WriteBlock(address, value, size);
    }
    // No metadata lookup or baseline is needed for ordinary data writes.
    const u64 last = static_cast<u64>(address) + size - 1;
    const u32 first_page = address / kPageSize;
    auto first = std::lower_bound(pages_.begin(), pages_.end(), first_page);
    if (last >= kAddressSpaceSize || first == pages_.end() || *first > last / kPageSize) {
        return memory_.WriteBlock(address, value, size);
    }
    std::array<u8, sizeof(u32)> before;
    if (!memory_.ReadBlock(before.data(), address, size)) {
        return false;
    }
    if (std::memcmp(before.data(), value, size) == 0) {
        return true;
    }
    auto end = std::upper_bound(first, pages_.end(), static_cast<u32>(last / kPageSize));
    for (auto page = first; page != end; ++page) {
        if (originals_.contains(*page)) {
            continue;
        }
        OriginalPage original;
        if (memory_.ReadBlock(original.bytes.data(), *page * kPageSize, kPageSize)) {
            original.dirty = library_->SupportsRuntimeMods() && !library_->CodePageMatches(memory_, *page);
            originals_.emplace(*page, std::move(original));
        }
    }
    if (!memory_.WriteBlock(address, value, size)) {
        return false;
    }
    for (auto page = first; page != end; ++page) {
        auto original = originals_.find(*page);
        if (original == originals_.end()) {
            continue;
        }
        const bool dirty = library_->SupportsRuntimeMods()
                               ? !library_->CodePageMatches(memory_, *page)
                               : std::memcmp(original->second.bytes.data(),
                                             memory_.Base() + *page * kPageSize, kPageSize) != 0;
        if (dirty != original->second.dirty) {
            set_dirty_(*page, dirty ? 1 : 0);
            original->second.dirty = dirty;
        }
    }
    return true;
}

}  // namespace mh4n::cheats
