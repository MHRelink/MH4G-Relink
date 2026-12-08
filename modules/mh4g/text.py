"""Transfer translated LMD strings into Japanese message tables and bytecode."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import struct

from .resources import Change, digest, mapped_name, mapped_path

KIND = 0x62440501
_INDEX = 0x3FFFFF


@dataclass(frozen=True)
class Lmd:
    original: bytes
    header: tuple[int, ...]
    messages: tuple[tuple[int, int], ...]
    opcodes: tuple[tuple[int, int, int, int], ...]
    strings: tuple[bytes, ...]

    def blocks(self):
        starts = sorted({value & _INDEX for key, value in self.messages if key != 0xFFFFFFFF})
        ends = dict(zip(starts, starts[1:] + [len(self.opcodes)]))
        occurrences = Counter()
        result = {}
        for key, value in self.messages:
            if key == 0xFFFFFFFF:
                continue
            start = value & _INDEX
            identity = key, occurrences[key]
            occurrences[key] += 1
            block = self.opcodes[start:ends[start]]
            # String indices change when a region adds or removes earlier messages.
            shape = tuple((op, 0 if op == 1 else a, b, c) for op, a, b, c in block)
            refs = tuple(a for op, a, _, _ in block if op == 1)
            result[identity] = shape, refs
        return result

    def replace(self, strings):
        strings = tuple(strings)
        if len(strings) != len(self.strings):
            raise ValueError("LMD conversion must preserve the Japanese string count")
        if strings == self.strings:
            return self.original
        table = self.header[7]
        result = bytearray(self.original[:table + len(strings) * 12])
        for index, value in enumerate(strings):
            value.decode("utf-16-le", errors="strict")
            if len(value) % 2:
                raise ValueError("Unaligned UTF-16 LMD string")
            length = len(value) // 2
            struct.pack_into("<3I", result, table + index * 12, len(result), length, length)
            result.extend(value + bytes(2))
            result.extend(bytes(-len(result) % 4))
        struct.pack_into("<I", result, 32, len(result))
        result.extend(self.original[self.header[8]:])
        output = bytes(result)
        check = parse(output)
        if check.messages != self.messages or check.opcodes != self.opcodes or check.strings != strings:
            raise ValueError("LMD conversion did not preserve Japanese message structure")
        return output


def parse(data: bytes) -> Lmd:
    if len(data) < 36:
        raise ValueError("Truncated LMD header")
    header = struct.unpack_from("<9I", data)
    magic, version, messages, opcodes, strings, message_table, opcode_table, string_table, name = header
    if magic != 0x00646D6C or version != 0x0001010B:
        raise ValueError("Unsupported LMD format")
    if (message_table != 36 or opcode_table != 36 + messages * 8
            or string_table != opcode_table + opcodes * 16
            or string_table + strings * 12 > name or name >= len(data)):
        raise ValueError("Invalid LMD table bounds")
    if not data.endswith(bytes(1)) or bytes(1) in data[name:-1]:
        raise ValueError("Invalid LMD name")
    try:
        data[name:-1].decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Invalid LMD name encoding") from exc
    message_rows = tuple(struct.unpack_from("<2I", data, message_table + i * 8) for i in range(messages))
    opcode_rows = tuple(struct.unpack_from("<4I", data, opcode_table + i * 16) for i in range(opcodes))
    for key, value in message_rows:
        if key == 0xFFFFFFFF:
            if value != _INDEX:
                raise ValueError("Invalid unused LMD message slot")
        elif (value & _INDEX) >= opcodes:
            raise ValueError("Invalid LMD message instruction index")
    for op, index, b, c in opcode_rows:
        if op == 1 and (index >= strings or b != 0 or c != 0):
            raise ValueError("Invalid LMD string instruction")
    values = []
    position = string_table + strings * 12
    for i in range(strings):
        offset, length, capacity = struct.unpack_from("<3I", data, string_table + i * 12)
        end = offset + length * 2
        if offset != position or length != capacity or end + 2 > name or data[end:end + 2] != bytes(2):
            raise ValueError("Invalid LMD string bounds or length")
        value = data[offset:end]
        try:
            if chr(0) in value.decode("utf-16-le", errors="strict"):
                raise ValueError("Embedded terminator in LMD string")
        except UnicodeError as exc:
            raise ValueError("Invalid LMD UTF-16 string") from exc
        values.append(value)
        position = (end + 5) & ~3
    if position != name:
        raise ValueError("Unexpected LMD string payload layout")
    return Lmd(data, header, message_rows, opcode_rows, tuple(values))


def convert(source: bytes, usa: bytes, japanese: bytes):
    mod, original, target = parse(source), parse(usa), parse(japanese)
    if tuple(key for key, _ in mod.messages) != tuple(key for key, _ in original.messages):
        raise ValueError("Translated MOD changes the original US message identities")
    source_blocks, original_blocks, target_blocks = mod.blocks(), original.blocks(), target.blocks()
    strings = list(target.strings)
    assigned = {}
    matched = 0
    for key, (shape, refs) in target_blocks.items():
        if key not in source_blocks:
            continue
        source_shape, source_refs = source_blocks[key]
        if shape != source_shape:
            raise ValueError(f"Incompatible Japanese LMD message: {key[0]:08X}/{key[1]}")
        matched += 1
        original_shape, original_refs = original_blocks[key]
        translated = tuple(mod.strings[i] for i in source_refs)
        # An unchanged US message is region content, not a requested translation.
        if source_shape == original_shape and translated == tuple(original.strings[i] for i in original_refs):
            continue
        for destination, value in zip(refs, translated):
            if destination in assigned and assigned[destination] != value:
                raise ValueError("Conflicting translations for a shared Japanese LMD string")
            assigned[destination] = value
            strings[destination] = value
    return target.replace(strings), {
        "matched_messages": matched,
        "source_only_messages": len(source_blocks.keys() - target_blocks.keys()),
        "japanese_only_messages": len(target_blocks.keys() - source_blocks.keys()),
        "japanese_strings": len(strings),
        "mapped_strings": len(assigned),
        "changed_strings": sum(a != b for a, b in zip(strings, target.strings)),
    }


def changes(ctx) -> list[Change]:
    output = []
    totals = Counter()
    for source_path, source_archive in ctx.source_arcs("chinese-4g"):
        members = [member for member in source_archive.members.values() if member.kind == KIND]
        if not members:
            continue
        original_archive = ctx.usa(source_path)
        target_path = mapped_path(source_path)
        target_archive = ctx.japanese(target_path)
        for member in members:
            original = original_archive.members.get((member.name, KIND))
            if original is None:
                raise ValueError(f"Missing US text baseline: {source_path}: {member.name}")
            if member.raw == original.raw:
                continue
            name = mapped_name(member.name)
            target = target_archive.members.get((name, KIND))
            totals["source_files"] += 1
            if target is None:
                count = len(parse(member.raw).blocks())
                totals["missing_members"] += 1
                totals["source_only_messages"] += count
                ctx.notes.append(f"text: {target_path}: {name}: Japanese archive has no such member; retained its own members ({count} US-only messages omitted).")
                continue
            data, stats = convert(member.raw, original.raw, target.raw)
            totals.update(stats)
            if stats["source_only_messages"]:
                ctx.notes.append(f"text: {target_path}: {name}: retained Japanese message identities; omitted {stats['source_only_messages']} US-only messages.")
            if data != target.raw:
                output.append(Change("text", target_path, name, KIND, data, digest(target.raw)))
    ctx.notes.append(
        f"text: checked {totals['source_files']} translated US members; matched {totals['matched_messages']} Japanese messages / "
        f"{totals['japanese_strings']} Japanese strings; changed {totals['changed_strings']} strings in {len(output)} members; "
        f"omitted {totals['source_only_messages']} US-only messages and {totals['missing_members']} absent Japanese members."
    )
    return output
