#!/usr/bin/env python3
"""Rebuild the supplied US single-screen IPS against the verified MH4G JP 1.2 image.

Game bytes and the original mod stay outside source control. This module writes only
its explicit output directory; it never changes a launcher profile or input dump.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'mh4n' / 'tools'))
import code_mods
import exheader
import game_version
import version_map as vm
from recomp.arm import ArmTranslator
from recomp.insn import AL, B, BL, ICALL, IJUMP, JTAB, RET, TRAP, ror32, sext

BASE = 0x100000
USA_SHA256 = 'a6d5278c851b6a6695d28626ecb1b031cbaf59e7f92d0656ba0b5b509ecdfe3f'
JPN_SHA256 = 'eb2b6b9c4bc10d2c9ea5b00d05e87a6a5bbad4768298b17c6d24e8f50f6283d5'
IPS_SHA256 = 'c4c4cb4210219f485925025e6b56bc252d63502c71cb53cad53540e0d2d4edeb'
IPS_MEMBER = 'mods/chinese-4g-single-screen/exefs/code.ips'
CAVES = [(0xDECBF0, 0xDED000), (0xE10940, 0xE109B4),
         (0xE10D30, 0xE10DF4), (0xE45A7C, 0xE45C10),
         (0xEBFD90, 0xEC0000), (0xE4EF24, 0xE4F190),
         (0xE4F1D0, 0xE4F1E8)]
HOOKS = {0xC0F494: 0xBF5348, 0xB047CC: 0xAED5E8,
         0xB047E4: 0xAED600, 0xB033F4: 0xAEC210,
         0x6951B0: 0x67E780, 0x5B84C8: 0x59E814}
HOOK_WORDS = {0xC0F494: 0xE0800009, 0xB047CC: 0xE1A01701,
              0xB047E4: 0xE5944048, 0xB033F4: 0xE2840030,
              0x6951B0: 0xE1D4CEB0, 0x5B84C8: 0xE3100008}
GLOBALS = {0x10572E0: 0x1037C4C, 0x1057534: 0x1037EA0, 0x108487C: 0x1065144}
POINTERS = {0xDECBF0: 0x111DF00, 0xDECCBC: 0x1057534,
            0xDECF1C: 0x10572E0, 0xDECF20: 0x111DF00,
            0xDECF24: 0x1057534, 0xE10DE8: 0x1057534,
            0xE45B60: 0x1057534, 0xE45B64: 0xE10940,
            0xE45B68: 0x10572E0, 0xE45B6C: 0x111DFFC,
            0xE45B70: 0x111DF00, 0xEBFFC0: 0x111D200,
            0xEBFFC4: 0x108487C, 0xEBFFD8: 0xE45BBC,
            0xE4F078: 0x111DFC0, 0xE4F0D4: 0x1057534,
            0xE4F1E4: 0x108487C}
FIELDS = {0xDECD68: 0xE5D00245, 0xDECE30: 0xE5D00245, 0xE4F0C4: 0xE5D33245}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def get(data, address, length):
    offset = address - BASE
    require(0 <= offset <= len(data) - length, f'address outside image: {address:08X}+{length:X}')
    return data[offset:offset + length]


def word(data, address):
    return struct.unpack('<I', get(data, address, 4))[0]


def put_word(data, address, value):
    struct.pack_into('<I', data, address - BASE, value)


def in_cave(address):
    return any(lo <= address < hi for lo, hi in CAVES)


def branch_target(value, address):
    require(value & 0x0E000000 == 0x0A000000, f'not an ARM branch: {value:08X}')
    return address + 8 + sext(value & 0xFFFFFF, 24) * 4


def branch_word(value, address, target):
    delta = target - address - 8
    require(delta % 4 == 0 and -(1 << 25) <= delta < (1 << 25), 'ARM branch out of range')
    return (value & 0xFF000000) | ((delta // 4) & 0xFFFFFF)


def pc_reference(value, address):
    # The supplied stubs use ARM LDR, VFP VLDR, and ADD/SUB (ADR) literals.
    if value & 0x0F3F0F00 == 0x0D1F0A00:
        amount = (value & 0xFF) * 4
        return 'vldr', address + 8 + (amount if value & 0x800000 else -amount)
    if value & 0x0F1F0000 == 0x051F0000:
        amount = value & 0xFFF
        return 'ldr', address + 8 + (amount if value & 0x800000 else -amount)
    if value & 0x0E0F0000 == 0x020F0000 and (value >> 21) & 15 in (2, 4):
        amount = ror32(value & 0xFF, ((value >> 8) & 15) * 2)
        return 'adr', address + 8 + (amount if (value >> 21) & 15 == 4 else -amount)
    return None


def relocate_pc(value, address, target, kind):
    delta = target - address - 8
    if kind in ('ldr', 'vldr'):
        scale, mask = (4, 0xFF) if kind == 'vldr' else (1, 0xFFF)
        require(abs(delta) % scale == 0 and abs(delta) // scale <= mask, f'{kind} literal out of range')
        return (value & ~(0x800000 | mask)) | (0x800000 if delta >= 0 else 0) | (abs(delta) // scale)
    amount = abs(delta)
    for rotation in range(16):
        for immediate in range(256):
            if ror32(immediate, rotation * 2) == amount:
                return (value & ~0x01E00FFF) | ((4 if delta >= 0 else 2) << 21) | (rotation << 8) | immediate
    raise ValueError('ADR offset cannot be represented')


def reachable(code):
    decoder = ArmTranslator(lambda address: word(code, address))
    todo = [branch_target(word(code, address), address) for address in HOOKS]
    instructions, references = {}, []
    while todo:
        address = todo.pop()
        if address in instructions:
            continue
        require(in_cave(address), f'stub control flow leaves custom code: {address:08X}')
        value = word(code, address)
        instruction = decoder.decode(address, value)
        require(instruction.kind not in (ICALL, IJUMP, JTAB, TRAP),
                f'unsupported custom control flow at {address:08X}: {instruction.trap_reason}')
        instructions[address] = value
        if instruction.kind in (B, BL):
            references.append((address, instruction.target, 'branch'))
            todo.append(instruction.target)
        reference = pc_reference(value, address)
        if reference:
            kind, target = reference
            require(in_cave(target), f'literal outside custom code: {target:08X}')
            references.append((address, target, kind))
        if not (instruction.kind in (B, RET) and instruction.cond == AL):
            todo.append(address + 4)
    require(len(instructions) == 501 and len(references) == 131,
            f'original stub graph changed: {len(instructions)} instructions, {len(references)} references')
    return instructions, references


def check_functions(usa_image, jpn_image):
    # Normalize only these explicitly inspected regional field instructions.
    exceptions = {0xC0F498: (0xE5D00245, 0xE5D00249),
                  0x694D8C: (0xE2800FDF, 0xE2800FB6),
                  0x695164: (0xE2800DBF, 0xE2800B0B),
                  0x9E2B0C: (0xE2806903, 0xE2806B33),
                  0x9E2B10: (0xE2866EE2, 0xE2866F87),
                  0xA1CB2C: (0xE2827903, 0xE2827B33),
                  0xA1CB30: (0xE282105C, 0xE2821058),
                  0xA1CB38: (0xE2877EE2, 0xE2877F87),
                  0xA1CD48: (0xE2805903, 0xE2805B33),
                  0xA1CD4C: (0xE2855EE2, 0xE2855F87),
                  0xA1DD68: (0xE28000FC, 0xE28000F8)}
    functions = [(0xC0F424, 0xBF52D8, 0xF0), (0xB04774, 0xAED590, 0x94),
                 (0xB03168, 0xAEBF84, 0x668), (0x694C98, 0x67E264, 0x55C),
                 (0x5B8438, 0x59E784, 0x364), (0x9E2AE8, 0x9CBF5C, 0x750),
                 (0xA1CAFC, 0xA05D60, 0x1940)]
    normalized = bytearray(usa_image.code)
    for address, (before, after) in exceptions.items():
        require(word(normalized, address) == before, f'US field context changed at {address:08X}')
        put_word(normalized, address, after)
    source = replace(usa_image, code=bytes(normalized))
    vm.MAX_POINTER_DELTA = vm.MAX_DATA_DELTA = 0x40000
    report = []
    for us, jp, size in functions:
        pieces = [(us, jp, size)]
        if us == 0x694C98:
            split = 0x695168
            pieces = [(us, jp, split - us), (split, jp + split - us + 4, us + size - split)]
            require(word(jpn_image.code, 0x67E734) == 0xE2800FC7, 'JP inserted ADD #0x31C changed')
        pairs = []
        for a, b, length in pieces:
            matched = vm.compare(source, jpn_image, a, b, length, False)
            require(matched is not None, f'regional function differs at {a:08X}/{b:08X}')
            pairs.extend(matched)
        for address, (_, expected) in exceptions.items():
            if us <= address < us + size:
                dest = jp + address - us + (4 if us == 0x694C98 and address >= 0x695168 else 0)
                require(word(jpn_image.code, dest) == expected, f'JP field context changed at {dest:08X}')
        report.append({'usa': f'{us:08X}', 'jpn': f'{jp:08X}', 'size': size,
                       'normalized_cross_references': len(pairs),
                       'inserted_jpn_instruction': '0067E734 E2800FC7 (ADD r0,r0,#0x31C)' if us == 0x694C98 else None})
    return report


def strings(code, array, count):
    result = []
    for index in range(count):
        address = word(code, array + index * 4)
        end = code.find(b'\0', address - BASE)
        require(BASE <= address < BASE + len(code) and end >= 0, 'bad layout name pointer')
        result.append(get(code, address, end - address + BASE).decode('ascii'))
    require(word(code, array + count * 4) == 0, 'layout name array is not terminated')
    return result


def flag_mappings(usa, jpn):
    mappings = []
    # Demo layouts ui820/ui821 exist only in JP: match the resource name and its flag index.
    for ua, uc, ja, jc, old_flag in [(0xEFE040, 4, 0xEDE3F4, 4, 0xEFE055),
                                    (0xEFE0D8, 5, 0xEDE48C, 5, 0xEFE0F0),
                                    (0xEFE120, 11, 0xEDE4D4, 13, 0xEFE153)]:
        us_names, jp_names = strings(usa, ua, uc), strings(jpn, ja, jc)
        us_flags, jp_flags = ua + (uc + 1) * 4, ja + (jc + 1) * 4
        index = old_flag - us_flags
        require(0 <= index < uc and us_names[index] in jp_names, 'layout flag has no JP counterpart')
        target = jp_flags + jp_names.index(us_names[index])
        require(get(usa, old_flag, 1) == get(jpn, target, 1) == b'\1', 'layout flag is not enabled')
        mappings.append((old_flag, target, us_names[index]))
    require([address for _, address, _ in mappings] == [0xEDE409, 0xEDE4A4, 0xEDE50F], 'layout flag mapping changed')
    return mappings


def ips_diff(before, after):
    require(len(before) == len(after) < 0x1000000, 'IPS image size exceeds 24-bit offsets')
    result, index = bytearray(b'PATCH'), 0
    while index < len(after):
        if before[index] == after[index]:
            index += 1
            continue
        start = index
        while index < len(after) and before[index] != after[index] and index - start < 0xFFFF:
            index += 1
        require(start != 0x454F46, 'IPS EOF sentinel would be used as a record offset')
        result += start.to_bytes(3, 'big') + (index - start).to_bytes(2, 'big') + after[start:index]
    return bytes(result + b'EOF')


def build(usa_header_path, usa_code_path, jpn_header_path, jpn_code_path, source_patch):
    us_image, us_header, usa = vm.load_image(str(usa_header_path), str(usa_code_path))
    jp_image, jp_header, jpn = vm.load_image(str(jpn_header_path), str(jpn_code_path))
    require(digest(usa) == USA_SHA256, 'US input is not the pristine supported USA 1.3 code')
    require(digest(jpn) == JPN_SHA256, 'JP input is not the pristine supported JP 1.2 Chinese update code')
    require(digest(source_patch) == IPS_SHA256, 'source IPS differs from the inspected mod')
    require(us_header.program_id == 0x0004000000126300 and jp_header.program_id == 0x000400000011D700,
            'input exheader has a different title ID')
    require(jp_header.text.address == BASE and jp_header.ro.address == 0xDCE000
            and jp_header.ro.size == 0xD1250 and jp_header.data.address == 0xEA0000
            and jp_header.bss_address + jp_header.bss_size == 0x10FC4B8, 'JP segment layout changed')
    function_report = check_functions(us_image, jp_image)
    flags = flag_mappings(usa, jpn)
    original = code_mods.apply_ips(usa, source_patch)
    instructions, references = reachable(original)
    scratch = (jp_header.bss_address + jp_header.bss_size + 0xFFF) & ~0xFFF
    scratch_end, flags_start = scratch + 0xE00, scratch + 0xD00
    allocations, cursor = [], jp_header.ro.address + jp_header.ro.size
    for lo, hi in CAVES:
        cursor = (cursor + 3) & ~3
        allocations.append((lo, hi, cursor))
        cursor += hi - lo
    guard = cursor
    cursor += 24
    require(cursor <= jp_header.data.address and not any(get(jpn, allocations[0][2], cursor - allocations[0][2])),
            'JP custom code destination is not unused zero padding')

    def relocate(address):
        for lo, hi, dest in allocations:
            if lo <= address < hi:
                return dest + address - lo
        if address in GLOBALS:
            return GLOBALS[address]
        if 0x111D200 <= address < 0x111E000:
            return scratch + address - 0x111D200
        raise ValueError(f'no verified relocation for {address:08X}')

    size = ((scratch_end - jp_header.data.address + 0xFFF) & ~0xFFF)
    replacement = jpn + bytes(jp_header.data.address + size - BASE - len(jpn))
    patched = bytearray(replacement)
    for lo, hi, dest in allocations:
        patched[dest - BASE:dest - BASE + hi - lo] = get(original, lo, hi - lo)
    for address, target, kind in references:
        dest, target_dest, value = relocate(address), relocate(target), word(original, address)
        value = branch_word(value, dest, target_dest) if kind == 'branch' else relocate_pc(value, dest, target_dest, kind)
        put_word(patched, dest, value)
        actual = branch_target(value, dest) if kind == 'branch' else pc_reference(value, dest)[1]
        require(actual == target_dest, f'relocation verification failed at {dest:08X}')
    for address, expected in POINTERS.items():
        require(word(original, address) == expected and address not in instructions, 'source pointer context changed')
        put_word(patched, relocate(address), relocate(expected))
    for address, expected in FIELDS.items():
        require(word(original, address) == expected and address in instructions, 'source JP field instruction changed')
        put_word(patched, relocate(address), expected + 4)
    writes = []
    for address, dest in HOOKS.items():
        require(word(usa, address) == word(jpn, dest) == HOOK_WORDS[address], 'original hook instruction changed')
        value = branch_word(word(original, address), dest, relocate(branch_target(word(original, address), address)))
        put_word(patched, dest, value)
        writes.append((address, dest, 4))
    for address, dest in [(0x9E3078, 0x9CC4EC), (0x9E308C, 0x9CC500),
                           (0xA1D3B0, 0xA06614), (0xA1D3C4, 0xA06628)]:
        require(get(usa, address, 16) == get(jpn, dest, 16), 'layout constant pool differs')
        patched[dest - BASE:dest - BASE + 16] = get(original, address, 16)
        writes.append((address, dest, 16))
    for us, jp, count in [(0xDFA9A4, 0xDDC1BC, 4), (0xE004CC, 0xDE1C94, 13)]:
        require(get(usa, us - 16, count * 12 + 32) == get(jpn, jp - 16, count * 12 + 32),
                'render descriptor table context differs')
        for index in range(count):
            address, dest = us + index * 12, jp + index * 12
            patched[dest - BASE:dest - BASE + 4] = get(original, address, 4)
            writes.append((address, dest, 4))
    for address, dest, name in flags:
        require(get(original, address, 1) == b'\0', 'source layout flag patch changed')
        patched[dest - BASE] = 0
        writes.append((address, dest, 1))
    # The source reserved 136 sprite records before its flags; keep that capacity and bound it.
    require(word(original, 0xEBFEBC) == 0xE5943008, 'sprite backup entry changed')
    guard_words = [0xE59FC00C, 0xE15B000C, 0x812FFF1E, 0xE5943008,
                   branch_word(0xEA000000, guard + 16, relocate(0xEBFEC0)), flags_start - 24]
    for index, value in enumerate(guard_words):
        put_word(patched, guard + index * 4, value)
    put_word(patched, relocate(0xEBFEBC), branch_word(0xEA000000, relocate(0xEBFEBC), guard))
    require(scratch + 0x40 + 136 * 24 == flags_start, 'sprite backup capacity changed')
    allowed_source = [(lo, hi) for lo, hi in CAVES] + [(a, a + n) for a, _, n in writes]
    for start, end in code_mods.ips_ranges(source_patch):
        require(all(any(lo <= a < hi for lo, hi in allowed_source) for a in range(BASE + start, BASE + end)),
                f'original IPS has an unhandled write at {BASE + start:08X}')
    allowed_dest = [(a, a + n) for _, a, n in writes] + [(allocations[0][2], cursor)]
    for index, (before, after) in enumerate(zip(replacement, patched)):
        if before != after:
            require(any(lo <= BASE + index < hi for lo, hi in allowed_dest), 'patch writes outside verified sites')
    header = bytearray(Path(jpn_header_path).read_bytes())
    header[0xD] &= ~1
    struct.pack_into('<III', header, 0x30, jp_header.data.address, size // 0x1000, scratch_end - jp_header.data.address)
    struct.pack_into('<I', header, 0x3C, 0)
    mod_header = exheader.parse(header)
    checked = game_version.check_mod_exheader(jp_header, mod_header, len(patched), game_version.load_versions())
    require(checked.version['key'] == 'jpn_mh4g_v120_cn' and checked.extension == (scratch, scratch_end),
            'existing mod exheader support rejected the independent data extension')
    ips = ips_diff(replacement, patched)
    require(code_mods.apply_ips(replacement, ips) == bytes(patched), 'generated IPS round trip differs')
    report = {'module': 'mh4g-single-screen-code', 'format': 1, 'runtime_tested': False,
              'inputs': {'usa_code_sha256': digest(usa), 'jpn_code_sha256': digest(jpn), 'source_ips_sha256': digest(source_patch)},
              'outputs': {'replacement_sha256': digest(replacement), 'patched_code_sha256': digest(patched),
                          'ips_sha256': digest(ips), 'exheader_sha256': digest(header)},
              'jpn_text_crc32_before': f'{zlib.crc32(jpn[:jp_header.text.size]):08X}',
              'jpn_text_crc32_after': f'{zlib.crc32(patched[:jp_header.text.size]):08X}',
              'functions': function_report, 'reachable_instructions': len(instructions),
              'relocated_references': len(references), 'relocated_pointers': len(POINTERS),
              'hooks': [{'usa': f'{a:08X}', 'jpn': f'{b:08X}', 'original_word': f'{HOOK_WORDS[a]:08X}'} for a, b in HOOKS.items()],
              'caves': [{'usa_start': f'{a:08X}', 'usa_end': f'{b:08X}', 'jpn_start': f'{c:08X}'} for a, b, c in allocations],
              'field_changes': [{'usa_stub': f'{a:08X}', 'jpn_stub': f'{relocate(a):08X}', 'before': '245', 'after': '249'} for a in FIELDS],
              'layout_flags': [{'usa': f'{a:08X}', 'jpn': f'{b:08X}', 'layout': n} for a, b, n in flags],
              'scratch': {'start': f'{scratch:08X}', 'end': f'{scratch_end:08X}', 'flags': f'{flags_start:08X}',
                          'sprite_records': 136, 'guard': f'{guard:08X}', 'bounds_checked': True},
              'resource_scope': 'code only; JP LYT/font/text conversion is a separate resource module',
              'validation': ['exact pristine input SHA256', 'seven full normalized regional functions',
                             'all six original hook words', 'JP inserted instruction and #0x249 fields',
                             'layout flags mapped by resource names', 'render descriptor contexts',
                             'all source IPS writes accounted for', 'zero-filled custom code allocation',
                             'all 131 reachable ARM references relocated and checked',
                             '136-sprite guard and scratch inside extended data', 'existing mod exheader version validation',
                             'generated IPS round trip and destination write boundaries']}
    return replacement, ips, bytes(header), report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ('usa-exheader', 'usa-code', 'jpn-exheader', 'jpn-code', 'source-mods', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args(argv)
    source = args.source_mods
    if zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            patch = archive.read(IPS_MEMBER)
    else:
        patch = source.read_bytes()
    replacement, ips, header, report = build(args.usa_exheader, args.usa_code, args.jpn_exheader, args.jpn_code, patch)
    output = args.out.resolve()
    require(not output.is_relative_to(args.usa_code.resolve().parent)
            and not output.is_relative_to(args.jpn_code.resolve().parent), 'output must be separate from original dumps')
    (output / 'exefs').mkdir(parents=True, exist_ok=True)
    (output / 'exefs' / 'code.bin').write_bytes(replacement)
    (output / 'exefs' / 'code.ips').write_bytes(ips)
    (output / 'exheader.bin').write_bytes(header)
    (output / 'verification.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    applied, used = code_mods.apply_folders(b'', [str(output)])
    require(digest(applied) == report['outputs']['patched_code_sha256'], 'actual MOD loader output differs')
    print(f'JP independent single-screen code module: {output}')
    print(f'Text CRC32: {report["jpn_text_crc32_before"]} -> {report["jpn_text_crc32_after"]}')
    print(f'501 custom instructions; 131 relocated references; 136 bounded sprite records; {len(used)} MOD files applied')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, code_mods.ModError) as error:
        raise SystemExit(str(error)) from error
