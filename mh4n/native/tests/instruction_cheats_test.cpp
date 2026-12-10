// Execute a synthetic generated library after real Gateway writes; no game files are used.
#include <doctest/doctest.h>

#if !__has_include("recomp.h") || !__has_include("cheats/instruction_cheats/instruction_cheats.h") || \
    !defined(MH4N_INTERP_AVAILABLE) || !defined(MH4N_INSTRUCTION_CHEATS_TEST_DATA_DIR)
TEST_CASE("instruction cheats need the optional module and interpreter" * doctest::skip()) {}
#else

#include <array>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "cheats/cheat_engine.h"
#include "cheats/gateway_cheat.h"
#include "cheats/instruction_cheats/instruction_cheats.h"
#include "../src/cpu/callbacks.h"
#include "../src/cpu/interp/interp.h"
#include "mh4n/cpu.h"
#include "mh4n/memory.h"
#include "../src/cpu/recomp_c.h"

namespace {

using namespace mh4n;
using cheats::GatewayCheat;
using cheats::InstructionCheats;
constexpr u32 kCode = 0x00100000;
constexpr u32 kReturn = 0x00180000;
constexpr u32 kStack = 0x00208000;
constexpr u32 kData = 0x00300000;

std::string DataDir() {
#ifdef MH4N_INSTRUCTION_CHEATS_TEST_DATA_DIR
    return MH4N_INSTRUCTION_CHEATS_TEST_DATA_DIR;
#else
    return {};
#endif
}

bool HaveData() {
    if (std::filesystem::exists(DataDir() + "/instructions.so")) return true;
    FAIL("build mh4n_cheats_instruction_cheats_test_data before running instruction_cheats_test");
    return false;
}

struct Target final : cheats::CheatTarget {
    GuestMemory& memory;
    InstructionCheats instructions;
    u32 pad = 0;
    Target(GuestMemory& mem, const CodeLibrary* library) : memory(mem), instructions(mem, library) {}
    u8 Read8(u32 address) override { return memory.Read<u8>(address).value_or(0); }
    u16 Read16(u32 address) override { return memory.Read<u16>(address).value_or(0); }
    u32 Read32(u32 address) override { return memory.Read<u32>(address).value_or(0); }
    void Write8(u32 address, u8 value) override { instructions.Write8(address, value); }
    void Write16(u32 address, u16 value) override { instructions.Write16(address, value); }
    void Write32(u32 address, u32 value) override { instructions.Write32(address, value); }
    u32 PadState() override { return pad; }
};

struct Machine;
Machine* observing = nullptr;
void ObserveDirty(u32 page, u32 dirty);

struct Machine {
    volatile u32 preempt = 0;
    std::unique_ptr<GuestMemory> memory;
    std::unique_ptr<CodeHost> host;
    std::unique_ptr<Interpreter> interpreter;
    std::unique_ptr<Target> target;
    std::unique_ptr<GuestThread> thread;
    std::map<u32, u32> dirty;
    u32 notifications = 0;
    void (*set_dirty)(u32, u32) = nullptr;
    std::function<void(RCtx&)> on_svc;
    bool finished = false;

    explicit Machine(bool deterministic = false) {
        memory = GuestMemory::Create();
        REQUIRE(memory != nullptr);
        REQUIRE(IsSuccess(memory->Map(kCode, 0xE000, MemPerm::ReadExecute, MemState::Code)));
        REQUIRE(IsSuccess(memory->Map(kReturn, kPageSize, MemPerm::ReadWrite, MemState::Private)));
        REQUIRE(IsSuccess(memory->Map(0x00200000, 0x10000, MemPerm::ReadWrite, MemState::Private)));
        REQUIRE(IsSuccess(memory->Map(kData, 0x1000, MemPerm::ReadWrite, MemState::Private)));
        std::ifstream binary(DataDir() + "/instructions.bin", std::ios::binary);
        const std::vector<u8> bytes{std::istreambuf_iterator<char>(binary), std::istreambuf_iterator<char>()};
        REQUIRE(bytes.size() == 0xE000);
        REQUIRE(memory->WriteBlock(kCode, bytes.data(), static_cast<u32>(bytes.size())));
        host = std::make_unique<CodeHost>(*memory);
        std::string error;
        auto library = CodeLibrary::Load(DataDir() + (deterministic ? "/instructions_det.so" : "/instructions.so"),
                                         deterministic, &preempt, &error);
        REQUIRE_MESSAGE(library != nullptr, error);
        auto& info = const_cast<RCodeInfo&>(library->Info());
        REQUIRE(info.code_page_count != 0);
        REQUIRE(info.set_code_page_dirty != nullptr);
        set_dirty = info.set_code_page_dirty;
        info.set_code_page_dirty = ObserveDirty;
        observing = this;
        host->SetLibrary(std::move(library));
        interpreter = std::make_unique<Interpreter>(*host, &preempt, "");
        interpreter->Install();
        target = std::make_unique<Target>(*memory, host->Library());
        host->SetSvcHandler([this](RCtx& ctx, u32, u32 next_pc) {
            ctx.r[15] = next_pc;
            if (on_svc) on_svc(ctx);
        });
        host->SetBudgetHandler([this](RCtx&) {
            preempt = 0;
            thread->Yield();
        });
    }
    ~Machine() { observing = nullptr; }

    void Start(u32 address, std::function<void(RCtx&)> setup = {}) {
        finished = false;
        thread = host->NewThread(1, [this, address](GuestThread& t) {
            host->Call(t, address);
            finished = true;
            t.Yield();
        });
        auto& ctx = thread->Context();
        ctx.r[13] = kStack;
        ctx.r[14] = kReturn;
        ctx.budget = 100000;
        if (setup) setup(ctx);
        host->Enter(*thread);
    }
    void Finish(u32 expected_return = kReturn) {
        for (int n = 0; n < 100 && !finished && !host->Failure(); ++n) host->Enter(*thread);
        REQUIRE(host->Failure() == nullptr);
        REQUIRE(finished);
        CHECK(thread->Context().r[13] == kStack);
        CHECK(thread->Context().r[15] == expected_return);
    }
    u32 Call(u32 address, std::function<void(RCtx&)> setup = {}) {
        Start(address, std::move(setup));
        Finish();
        return thread->Context().r[0];
    }
};

void ObserveDirty(u32 page, u32 dirty) {
    observing->dirty[page] = dirty;
    ++observing->notifications;
    observing->set_dirty(page, dirty);
}

void ReplaceWithHook(RCtx* ctx, RFunc) {
    ctx->r[0] = 0x55;
    rc_hook_return(ctx);
}

}  // namespace

TEST_CASE("saved instruction cheats use the same loaded code library when toggled at runtime") {
    if (!HaveData()) return;
    Machine m;
    const std::string file = DataDir() + "/runtime-toggle-cheats.txt";
    {
        std::ofstream out(file, std::ios::binary | std::ios::trunc);
        out << "[Held]\nDD000000 00000001\n00100000 E3A0002A\nD0000000 00000000\n"
               "[Restore]\n00100000 E3A00007\n";
        REQUIRE(out.good());
    }
    cheats::CheatEngine engine(file);
    REQUIRE(engine.Load() == 2);
    engine.SetCodeRange(kCode, kCode + 0xE000);
    REQUIRE(engine.List()[0].touches_code);
    engine.Run(*m.target);
    CHECK(m.Call(kCode) == 7);
    REQUIRE(engine.SetEnabled(std::size_t{0}, true));
    REQUIRE(engine.Save());
    cheats::CheatEngine saved(file);
    REQUIRE(saved.Load() == 2);
    CHECK(saved.List()[0].enabled);
    engine.Run(*m.target);  // Enabled, but the button is not held.
    CHECK(m.Call(kCode) == 7);
    CHECK(m.notifications == 0);
    m.target->pad = 1;
    engine.Run(*m.target);
    CHECK(m.Call(kCode) == 42);
    CHECK(m.interpreter->InstructionCount() > 0);
    REQUIRE(engine.SetEnabled(std::size_t{0}, false));
    REQUIRE(engine.Save());
    engine.Run(*m.target);
    CHECK(m.Call(kCode) == 42);  // Disabling stops writes; it does not undo them.
    REQUIRE(engine.SetEnabled(std::size_t{1}, true));
    engine.Run(*m.target);
    CHECK(m.dirty[kCode / kPageSize] == 0);
    const auto interpreted = m.interpreter->InstructionCount();
    CHECK(m.Call(kCode) == 7);
    CHECK(m.interpreter->InstructionCount() == interpreted);
    REQUIRE(engine.SetEnabled(std::size_t{1}, false));
    engine.Run(*m.target);
    CHECK(m.Call(kCode) == 7);
    std::error_code ec;
    std::filesystem::remove(file, ec);
    CHECK_FALSE(ec);
}

TEST_CASE("startup code mods execute with the same library and leave clean functions compiled") {
    if (!HaveData()) return;
    Machine m;
    const CodeLibrary& library = *m.host->Library();
    REQUIRE(library.SupportsRuntimeMods());
    CHECK(library.BaseTextBase() == kCode);
    CHECK(library.BaseTextSize() == 0xE000);
    CHECK(library.BaseTextCrc32() == library.TextCrc32());
    CHECK(library.CodePageMatches(*m.memory, kCode / kPageSize));
    CHECK_FALSE(library.CodePageMatches(*m.memory, kData / kPageSize));
    REQUIRE(m.memory->Write(kCode, u32{0xE3A0002A}));
    REQUIRE(m.memory->Write(0x00107000, u32{37}));
    std::string error;
    REQUIRE_MESSAGE(library.PrepareCodePages(*m.memory, &error), error);
    CHECK(m.dirty[kCode / kPageSize] == 1);
    CHECK(m.dirty[0x00107000 / kPageSize] == 1);
    CHECK(m.dirty[0x00104000 / kPageSize] == 0);
    CHECK(m.Call(kCode) == 42);
    CHECK(m.Call(0x00106000) == 37);
    const auto instructions = m.interpreter->InstructionCount();
    CHECK(m.Call(0x00104000) == 2);
    CHECK(m.interpreter->InstructionCount() == instructions);
    REQUIRE(m.memory->Write(kCode, u32{0xE3A00007}));
    REQUIRE_MESSAGE(library.PrepareCodePages(*m.memory, &error), error);
    CHECK(m.dirty[kCode / kPageSize] == 0);
    CHECK(m.Call(kCode) == 7);
    CHECK(m.interpreter->InstructionCount() == instructions);
}

TEST_CASE("startup code-mod preparation rejects unmapped dependencies before changing execution") {
    if (!HaveData()) return;
    Machine m;
    REQUIRE(m.memory->Write(kCode, u32{0xE3A0002A}));
    REQUIRE(IsSuccess(m.memory->Unmap(0x00107000, kPageSize)));
    std::string error;
    CHECK_FALSE(m.host->Library()->PrepareCodePages(*m.memory, &error));
    CHECK(error.find("00107000 is not mapped") != std::string::npos);
    CHECK(m.notifications == 0);
}

TEST_CASE("a build without an interpreter accepts clean pages and rejects runtime mods before execution") {
    if (!HaveData()) return;
    Machine m;
    std::string error;
    REQUIRE(m.host->Library()->PrepareCodePages(*m.memory, &error, false));
    m.notifications = 0;
    REQUIRE(m.memory->Write(kCode, u32{0xE3A0002A}));
    CHECK_FALSE(m.host->Library()->PrepareCodePages(*m.memory, &error, false));
    CHECK(error.find("instruction interpreter") != std::string::npos);
    CHECK(m.notifications == 0);
}

TEST_CASE("cheat restoration preserves a startup mod until compiled instructions are restored") {
    if (!HaveData()) return;
    Machine m;
    REQUIRE(m.memory->Write(kCode, u32{0xE3A0002A}));
    REQUIRE(m.host->Library()->PrepareCodePages(*m.memory));
    CHECK(m.Call(kCode) == 42);
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A00009));
    CHECK(m.Call(kCode) == 9);
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A0002A));
    CHECK(m.dirty[kCode / kPageSize] == 1);
    CHECK(m.Call(kCode) == 42);
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A00007));
    CHECK(m.dirty[kCode / kPageSize] == 0);
    const auto instructions = m.interpreter->InstructionCount();
    CHECK(m.Call(kCode) == 7);
    CHECK(m.interpreter->InstructionCount() == instructions);
}

TEST_CASE("conditional Joker code triggers compiled ARM instructions and restoration returns to AOT") {
    if (!HaveData()) return;
    Machine m;
    GatewayCheat cheat("held and ready",
        "DD000000 00000001\n50300000 00000001\n00100000 E3A0002A\nD0000000 00000000\nD0000000 00000000\n", "");
    cheat.Execute(*m.target);
    CHECK(m.Call(kCode) == 7);
    CHECK(m.interpreter->InstructionCount() == 0);
    CHECK(m.notifications == 0);
    m.target->pad = 1;
    cheat.Execute(*m.target);
    CHECK(m.Call(kCode) == 7);
    CHECK(m.notifications == 0);
    REQUIRE(m.memory->Write(kData, u32{1}));
    cheat.Execute(*m.target);
    CHECK(m.Call(kCode) == 42);
    CHECK(m.interpreter->InstructionCount() > 0);
    CHECK(m.interpreter->Entries().empty());
    CHECK(m.dirty[kCode / kPageSize] == 1);
    const u32 notices = m.notifications;
    cheat.Execute(*m.target);
    CHECK(m.notifications == notices);
    const auto instructions = m.interpreter->InstructionCount();
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A00007));
    CHECK(m.dirty[kCode / kPageSize] == 0);
    CHECK(m.Call(kCode) == 7);
    CHECK(m.interpreter->InstructionCount() == instructions);
}

TEST_CASE("dynamic pointers and 8/16-bit Thumb writes reach the instruction bridge") {
    if (!HaveData()) return;
    Machine m;
    REQUIRE(m.memory->Write(kData, u32{0x00102000}));
    GatewayCheat cheat("pointer", "B0300000 00000000\n20000000 0000002A\n", "");
    CHECK_FALSE(cheat.TouchesCode(kCode, kCode + 0xB000));
    cheat.Execute(*m.target);
    CHECK(m.Call(0x00102001) == 42);
    REQUIRE(m.target->instructions.Write16(0x00102000, 0x2009));
    CHECK(m.Call(0x00102001) == 9);
    REQUIRE(m.target->instructions.Write16(0x00102000, 0x2007));
    const auto instructions = m.interpreter->InstructionCount();
    CHECK(m.Call(0x00102001) == 7);
    CHECK(m.interpreter->InstructionCount() == instructions);
}

TEST_CASE("loop/register and patch codes retain their runtime instruction semantics") {
    if (!HaveData()) return;
    Machine m;
    GatewayCheat loop("loop",
        "D3000000 00100000\nC0000000 00000001\n00000000 E3A0002A\nDC000000 00008000\nD1000000 00000000\n", "");
    loop.Execute(*m.target);
    CHECK(m.Call(kCode) == 42);
    CHECK(m.Call(0x00108000) == 42);
    GatewayCheat reg("reg", "D5000000 E3A00009\nD6000000 00104000\n", "");
    reg.Execute(*m.target);
    CHECK(m.Call(0x00104000) == 9);
    GatewayCheat patch("patch", "E0100000 00000008\nE3A0000B E12FFF1E\n", "");
    patch.Execute(*m.target);
    CHECK(m.Call(kCode) == 11);
}

TEST_CASE("direct calls and warmed indirect caches observe a later instruction patch") {
    if (!HaveData()) return;
    Machine m;
    CHECK(m.Call(0x00103000) == 7);
    REQUIRE(m.target->instructions.Write32(0x00104000, 0xE3A00009));
    CHECK(m.Call(0x00103000) == 14);
    CHECK(m.Call(0x00105000, [](RCtx& ctx) { ctx.r[1] = kCode; }) == 7);
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A0002A));
    CHECK(m.Call(0x00105000, [](RCtx& ctx) { ctx.r[1] = kCode; }) == 42);
}

TEST_CASE("a suspended pushed AOT frame resumes modified code using its original return boundary") {
    if (!HaveData()) return;
    Machine m;
    m.on_svc = [&m](RCtx&) { m.thread->Yield(); };
    m.Start(0x00101000);
    REQUIRE_FALSE(m.finished);
    CHECK(m.thread->Context().r[13] == kStack - 8);
    REQUIRE(m.target->instructions.Write32(0x0010100C, 0xE2840025));  // add r0,r4,#37
    m.Finish();
    CHECK(m.thread->Context().r[0] == 42);
    CHECK(m.interpreter->Entries().empty());
}

TEST_CASE("compiled literals and native replacement hooks yield to patched guest code") {
    if (!HaveData()) return;
    Machine m;
    CHECK(m.Call(0x00106000) == 9);
    REQUIRE(m.target->instructions.Write32(0x00107000, 42));
    CHECK(m.Call(0x00106000) == 42);
    CHECK(m.dirty[0x00107000 / kPageSize] == 1);
    const auto& info = m.host->Library()->Info();
    REQUIRE(info.set_hook(0x00108000, ReplaceWithHook) != 0);
    CHECK(m.Call(0x00108000) == 0x55);
    REQUIRE(m.target->instructions.Write32(0x00108020, 0xE3A00009));
    CHECK(m.Call(0x00108020) == 9);
    CHECK(m.Call(0x00108000) == 0x55);
    REQUIRE(m.target->instructions.Write32(0x00109008, 0xE2800002));
    CHECK(m.Call(0x00109000) == 0x57);  // interpreted caller still invokes the clean native hook
    REQUIRE(m.target->instructions.Write32(0x00108000, 0xE3A0002A));
    CHECK(m.Call(0x00108000) == 42);
}

TEST_CASE("cross-page writes track both originals and ordinary/failed writes stay ordinary") {
    if (!HaveData()) return;
    Machine m;
    REQUIRE(m.target->instructions.Write32(kData, 123));
    CHECK(m.notifications == 0);
    CHECK_FALSE(m.target->instructions.Write32(0x00400000, 123));
    CHECK_FALSE(m.target->instructions.Write32(0xFFFFFFFFu, 123));
    CHECK(m.notifications == 0);
    REQUIRE(m.target->instructions.Write16(0x00109FFF, 0xFFFF));
    CHECK(m.dirty[0x109] == 1);
    CHECK(m.dirty[0x10A] == 1);
    REQUIRE(m.target->instructions.Write16(0x00109FFF, 0x1EE3));
    CHECK(m.dirty[0x109] == 0);
    CHECK(m.dirty[0x10A] == 0);
    CHECK(m.Call(0x00109FFC) == 7);
}

TEST_CASE("observer without a code library preserves ordinary cheat writes") {
    auto memory = GuestMemory::Create();
    REQUIRE(memory != nullptr);
    REQUIRE(IsSuccess(memory->Map(kData, 0x1000, MemPerm::ReadWrite, MemState::Private)));
    InstructionCheats observer(*memory, nullptr);
    REQUIRE(observer.Write32(kData, 42));
    CHECK(memory->Read<u32>(kData) == 42);
    CHECK_FALSE(observer.Write32(0x00400000, 42));
}

TEST_CASE("patched deterministic code charges every instruction once, including the return") {
    if (!HaveData()) return;
    Machine m(true);
    CHECK(m.Call(kCode) == 7);
    const auto original_budget = m.thread->Context().budget;
    REQUIRE(m.target->instructions.Write32(kCode, 0xE3A0002A));
    CHECK(m.Call(kCode) == 42);
    CHECK(m.thread->Context().budget == original_budget);
    CHECK(m.interpreter->InstructionCount() == 2);
}

TEST_CASE("multi-return resume exits at a descriptor continuation after nested returns") {
    if (!HaveData()) return;
    Machine m;
    const std::array<u32, 6> code = {0xE92D4010, 0xEBFFFBFD, 0xE8BD4010,
                                    0xE28EE008, 0xE12FFF1E, 0xE12FFF1E};
    // BL goes to the untouched ARM leaf at kCode; it returns inside this helper first.
    REQUIRE(m.memory->WriteBlock(0x00101000, code.data(), static_cast<u32>(sizeof(code))));
    const std::array<u32, 5> locals = {0x00101000, 0x00101004, 0x00101008, 0x0010100C, 0x00101010};
    bool done = false;
    auto thread = m.host->NewThread(2, [&](GuestThread& t) {
        CodeHostCallbacks::Resume(&t.Context(), 0x00101000, kReturn, kStack, RC_RESUME_MRET,
                                   locals.data(), static_cast<u32>(locals.size()), nullptr, 0);
        done = true;
        t.Yield();
    });
    thread->Context().r[13] = kStack;
    thread->Context().r[14] = kReturn;
    m.host->Enter(*thread);
    REQUIRE(m.host->Failure() == nullptr);
    REQUIRE(done);
    CHECK(thread->Context().r[13] == kStack);
    CHECK(thread->Context().r[15] == kReturn + 8);
    CHECK(m.interpreter->Entries().empty());
}

TEST_CASE("multi-return resume follows nested callees that save LR in registers without pushing SP") {
    if (!HaveData()) return;
    Machine m;
    const std::array<u32, 5> outer = {0xE1A0400E, 0xEB0003FD, 0xE1A0E004,
                                     0xE28EE008, 0xE12FFF1E};
    const std::array<u32, 5> middle = {0xE1A0500E, 0xEB0003FD, 0xE2800001,
                                      0xE1A0E005, 0xE12FFF1E};
    const std::array<u32, 2> leaf = {0xE3A00007, 0xE12FFF1E};
    REQUIRE(m.memory->WriteBlock(0x00101000, outer.data(), static_cast<u32>(sizeof(outer))));
    REQUIRE(m.memory->WriteBlock(0x00102000, middle.data(), static_cast<u32>(sizeof(middle))));
    REQUIRE(m.memory->WriteBlock(0x00103000, leaf.data(), static_cast<u32>(sizeof(leaf))));
    const std::array<u32, 5> locals = {0x00101000, 0x00101004, 0x00101008, 0x0010100C, 0x00101010};
    bool done = false;
    auto thread = m.host->NewThread(2, [&](GuestThread& t) {
        CodeHostCallbacks::Resume(&t.Context(), 0x00101000, kReturn, kStack, RC_RESUME_MRET,
                                   locals.data(), static_cast<u32>(locals.size()), nullptr, 0);
        done = true;
        t.Yield();
    });
    thread->Context().r[13] = kStack;
    thread->Context().r[14] = kReturn;
    m.host->Enter(*thread);
    REQUIRE(m.host->Failure() == nullptr);
    REQUIRE(done);
    CHECK(thread->Context().r[0] == 8);
    CHECK(thread->Context().r[15] == kReturn + 8);
}

TEST_CASE("generated mret metadata preserves two nested MOV LR,PC plus B calls without stack pushes") {
    if (!HaveData()) return;
    Machine m;
    m.Start(0x0010B000);
    m.Finish(kReturn + 8);
    CHECK(m.thread->Context().r[0] == 8);
    CHECK(m.interpreter->InstructionCount() == 0);
    REQUIRE(m.target->instructions.Write32(0x0010B014, 0xE28EE008));
    m.Start(0x0010B000);
    m.Finish(kReturn + 12);
    CHECK(m.thread->Context().r[0] == 8);
    CHECK(m.interpreter->InstructionCount() > 0);
    CHECK(m.interpreter->Entries().empty());
    // Metadata describes the original branch; a cheat can replace it with an actual return.
    REQUIRE(m.target->instructions.Write32(0x0010B00C, 0xE12FFF1E));
    m.Start(0x0010B000);
    m.Finish(kReturn + 12);
    CHECK(m.thread->Context().r[0] == 0);
    // A branch to the local continuation is not a call to that continuation either.
    REQUIRE(m.target->instructions.Write32(0x0010B00C, 0xEAFFFFFF));
    m.Start(0x0010B000);
    m.Finish(kReturn + 12);
    CHECK(m.thread->Context().r[0] == 0);
}

#endif
