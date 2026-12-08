#!/usr/bin/env python3
"""Verify emitted JP stub instructions and the linked library's own ELF metadata."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys
import zlib

import build_patch as patch
import build_game


def elf_values(data):
    patch.require(data[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H', data, 18)[0] == 183,
                  'library is not AArch64 ELF64 little endian')
    phoff, shoff = struct.unpack_from('<QQ', data, 32)
    phsize, phcount, shsize, shcount = struct.unpack_from('<4H', data, 54)
    loads = []
    for index in range(phcount):
        kind, flags, offset, address, _, size, memory_size, align = struct.unpack_from('<IIQQQQQQ', data, phoff + index * phsize)
        if kind == 1:
            patch.require(align >= 0x4000 and (address - offset) % 0x4000 == 0, 'ELF load segment is not 16 KiB aligned')
            loads.append((offset, address, size))

    def at(address, size):
        for offset, base, length in loads:
            if base <= address and address + size <= base + length:
                return data[offset + address - base:offset + address - base + size]
        raise ValueError(f'ELF symbol has no file backed load segment: {address:X}')

    sections = [struct.unpack_from('<IIQQQQIIQQ', data, shoff + index * shsize) for index in range(shcount)]
    symbols = {}
    for section in sections:
        _, kind, _, _, offset, size, strings_index, _, _, stride = section
        if kind not in (2, 11):
            continue
        strings = sections[strings_index]
        names = data[strings[4]:strings[4] + strings[5]]
        for pos in range(offset, offset + size, stride):
            name, info, other, index, address, length = struct.unpack_from('<IBBHQQ', data, pos)
            if index == 0:
                continue
            name = names[name:names.find(b'\0', name)].decode('ascii', errors='replace')
            if name.startswith('rc_'):
                symbols[name] = (address, length)
    result = {}
    for name in ('rc_game_version', 'rc_library_id', 'rc_text_base', 'rc_text_size', 'rc_text_crc32',
                 'rc_title_id', 'rc_ext_base', 'rc_ext_size', 'rc_ext_crc32', 'rc_func_count'):
        address, size = symbols[name]
        value = at(address, size)
        result[name] = value.split(b'\0', 1)[0].decode('ascii') if name in ('rc_game_version', 'rc_library_id') else int.from_bytes(value, 'little')
    address, size = symbols['rc_func_table']
    table = at(address, size)
    result['custom_entries'] = [struct.unpack_from('<I', table, offset)[0] for offset in range(0, size, 16)
                                if 0xE9F250 <= struct.unpack_from('<I', table, offset)[0] < 0xEA0000]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', type=Path, required=True)
    parser.add_argument('--recomp', type=Path, required=True)
    parser.add_argument('--library', type=Path)
    args = parser.parse_args(argv)
    report = json.loads((args.module / 'verification.json').read_text(encoding='utf-8'))
    code, _ = patch.code_mods.apply_folders(b'', [str(args.module)])
    patch.require(patch.digest(code) == report['outputs']['patched_code_sha256'], 'MOD contents differ from generated report')
    emitted_text = (args.recomp / 'src/f00e90000.c').read_text(encoding='utf-8')
    emitted = {int(address, 16): int(value, 16) for address, value in re.findall(r'/\* ([0-9a-f]{8}) ([0-9a-f]{8}) \*/', emitted_text)}
    # Follow the new JP hooks using the actual ARM decoder and executable cave boundaries.
    decoder = patch.ArmTranslator(lambda address: patch.word(code, address))
    todo = [patch.branch_target(patch.word(code, address), address) for address in patch.HOOKS.values()]
    seen = set()
    while todo:
        address = todo.pop()
        if address in seen:
            continue
        patch.require(0xE9F250 <= address < 0xE9FE38, f'custom control flow left allocated code: {address:08X}')
        value = patch.word(code, address)
        patch.require(emitted.get(address) == value, f'custom instruction missing from generated C: {address:08X}')
        instruction = decoder.decode(address, value)
        patch.require(instruction.kind != patch.TRAP, f'custom instruction translated into a trap: {address:08X}')
        seen.add(address)
        if instruction.kind in (patch.B, patch.BL):
            todo.append(instruction.target)
        if not (instruction.kind in (patch.B, patch.RET) and instruction.cond == patch.AL):
            todo.append(address + 4)
    patch.require(len(seen) == 506 and 'rc_trap' not in emitted_text and 'RC_TRAP' not in emitted_text,
                  'custom code coverage differs from 501 original instructions and 5 guard instructions')
    result = {'generated_module': str(args.module), 'all_reachable_custom_instructions_emitted': len(seen),
              'custom_traps': 0, 'linked_elf': None}
    if args.library:
        data = args.library.read_bytes()
        actual = elf_values(data)
        expected = {'rc_game_version': 'jpn_mh4g_v120_cn', 'rc_library_id': build_game.code_library_id(profile='mh4g'),
                    'rc_text_base': patch.BASE, 'rc_text_size': 0xCCDCD4,
                    'rc_text_crc32': int(report['jpn_text_crc32_after'], 16), 'rc_title_id': 0x000400000011D700,
                    'rc_ext_base': int(report['scratch']['start'], 16), 'rc_ext_size': 0xE00,
                    'rc_ext_crc32': zlib.crc32(code[0x10FD000 - patch.BASE:0x10FDE00 - patch.BASE])}
        for name, value in expected.items():
            patch.require(actual[name] == value, f'linked ELF {name}: {actual[name]!r} differs from {value!r}')
        for address in patch.HOOKS.values():
            target = patch.branch_target(patch.word(code, address), address)
            patch.require(target in actual['custom_entries'], f'ELF lookup table lacks hook target {target:08X}')
        patch.require(args.library.with_suffix('.id').read_text().strip() == actual['rc_library_id'], 'sidecar ID differs')
        problems = build_game.rbuild.android_library_problems(str(args.library), args.library.name)
        patch.require(not problems, f'Android linker requirements failed: {problems}')
        result['linked_elf'] = {'path': str(args.library), 'sha256': patch.digest(data), 'size_bytes': len(data), **actual}
    destination = args.module / 'build_verification.json'
    destination.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(f'PASS: {len(seen)} reachable custom instructions emitted; no custom traps')
    if args.library:
        print('PASS: linked JP ELF title/version/ID/text CRC/extended scratch CRC/custom function table/Android linker checks')
    print(destination)


if __name__ == '__main__':
    main()
