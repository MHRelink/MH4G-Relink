#!/usr/bin/env python3
"""Generate a tiny synthetic ARM/Thumb code library for instruction_cheats_test; no game data."""
from __future__ import annotations

import argparse
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))


def build(out: Path, cc: str) -> None:
    import recompile
    from recomp.analysis import Image
    from recomp import build as rbuild

    out.mkdir(parents=True, exist_ok=True)
    base = 0x00100000
    code = bytearray(0xE000)

    def arm(address: int, *words: int) -> None:
        struct.pack_into(f"<{len(words)}I", code, address - base, *words)

    arm(0x00100000, 0xE3A00007, 0xE12FFF1E)  # mov r0,#7; bx lr
    arm(0x00101000, 0xE92D4010, 0xE3A04005, 0xEF00003D, 0xE2840002, 0xE8BD8010)
    struct.pack_into("<HH", code, 0x2000, 0x2007, 0x4770)  # Thumb movs r0,#7; bx lr
    arm(0x00103000, 0xE92D4010, 0xE3A04005, 0xEB0003FC, 0xE0840000, 0xE8BD8010)
    arm(0x00104000, 0xE3A00002, 0xE12FFF1E)
    arm(0x00105000, 0xE92D4010, 0xE12FFF31, 0xE8BD8010)  # indirect call through r1
    arm(0x00106000, 0xE59F0FF8, 0xE12FFF1E)  # a literal in another page
    arm(0x00107000, 9)
    arm(0x00108000, 0xE3A00007, 0xE12FFF1E)  # native hook point
    arm(0x00108020, 0xE3A00003, 0xE12FFF1E)  # a neighbour of the hook in the same page
    arm(0x00109000, 0xE92D4010, 0xEBFFFBFD, 0xE2800001, 0xE8BD8010)  # calls the hook
    arm(0x00109FFC, 0xE3A00007, 0xE12FFF1E)  # one function straddling two pages
    # RVCT-style mret plus two hand-written calls, neither of which pushes the stack.
    arm(0x0010B000, 0xE49E0004, 0xE1A0400E, 0xE1A0E00F, 0xEA0003FB,
        0xE1A0E004, 0xE28EE004, 0xE12FFF1E)
    arm(0x0010C000, 0xE1A0500E, 0xE1A0E00F, 0xEA0003FC,
        0xE2800001, 0xE1A0E005, 0xE12FFF1E)
    arm(0x0010D000, 0xE3A00007, 0xE12FFF1E)
    entries = {address: "arm" for address in (
        0x00100000, 0x00101000, 0x00103000, 0x00104000,
        0x00105000, 0x00106000, 0x00108000, 0x00108020, 0x00109000, 0x00109FFC,
        0x0010B000, 0x0010C000, 0x0010D000)}
    entries[0x00102000] = "thumb"
    result = recompile.recompile(Image(bytes(code), base, len(code)), entries, str(out),
                                 hooks={0x00108000: "instruction_test"}, log=lambda *_: None)
    if result["problems"] or result["report"]["trap_instructions"]:
        raise RuntimeError(f"synthetic recompilation failed: {result['problems']}")
    (out / "src/game_version.c").write_text(f'''#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif
EXPORT const unsigned rc_game_text_base = 0x{base:08x}u;
EXPORT const unsigned rc_game_text_size = 0x{len(code):08x}u;
EXPORT const unsigned rc_game_text_crc32 = 0x{zlib.crc32(code):08x}u;
''', encoding="ascii")
    (out / "instructions.bin").write_bytes(code)
    rbuild.build(str(out), 2, "O1", rbuild.native_defines(True, False),
                 "instructions.so", [rbuild.DLL_GLUE], cc=cc)
    rbuild.build(str(out), 2, "O1", rbuild.native_defines(True, True),
                 "instructions_det.so", [rbuild.DLL_GLUE], cc=cc)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cc", default="clang")
    args = parser.parse_args()
    build(args.out, args.cc)
