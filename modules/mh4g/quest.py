"""Convert only the seven localized quest strings; retain the Japanese quest data."""
import struct

from .resources import Change, digest, mapped_name, mapped_path

QUEST = 0x1BBFD18E


def parse(data, languages):
    if len(data) < 0x100 or data[:8] != b"\xA0\0\0\0v005":
        raise ValueError("Unsupported quest format")
    table = struct.unpack_from("<I", data, 0xBC)[0]
    if not 0xF4 <= table <= len(data) - languages * 4:
        raise ValueError("Quest language table is outside the member")
    pointers = struct.unpack_from(f"<{languages}I", data, table)
    # The first language is the source MOD's English slot and the Japanese game's own slot.
    # Other language entries remain untouched, including quests with different fallback tables.
    strings_at = pointers[0]
    if not 0xF4 <= strings_at <= table - 28:
        raise ValueError("Quest string table is outside the text block")
    texts = []
    offsets = struct.unpack_from("<7I", data, strings_at)
    for offset in offsets:
        if offset < 0xF4 or offset > len(data) - 2 or offset % 2:
            raise ValueError("Quest string pointer is outside the text block")
        end = offset
        while end + 1 < len(data) and data[end:end + 2] != b"\0\0":
            end += 2
        if data[end:end + 2] != b"\0\0":
            raise ValueError("Quest string is not terminated")
        text = data[offset:end].decode("utf-16-le")
        texts.append(text)
    return strings_at, texts


def changes(ctx):
    output = []
    total = 0
    changed = 0
    for path, source in ctx.source_arcs("chinese-4g"):
        if path not in ("loc/data/quest00.arc", "loc/data/quest01.arc"):
            continue
        original = ctx.usa(path)
        target = ctx.japanese(mapped_path(path))
        for key, member in source.members.items():
            if member.kind != QUEST:
                raise ValueError(f"Unexpected member in quest translation source: {member.name}")
            if key not in original.members:
                raise ValueError(f"Source quest has no US baseline: {member.name}")
            dest_name = mapped_name(member.name)
            japanese = target.members.get((dest_name, QUEST))
            if japanese is None:
                raise ValueError(f"Japanese quest is absent: {dest_name}")
            if member.raw[0xC0:0xC4] != japanese.raw[0xC0:0xC4]:
                raise ValueError(f"Quest identity mismatch: {member.name}")
            try:
                _source_at, translated = parse(member.raw, 5)
                parse(original.members[key].raw, 5)
                at, previous = parse(japanese.raw, 7)
            except ValueError as error:
                raise ValueError(f"{member.name}: {error}") from error
            total += len(previous)
            data = bytearray(japanese.raw)
            for index, (before, after) in enumerate(zip(previous, translated)):
                if before == after:
                    continue
                data.extend(b"\0" * (-len(data) % 4))
                struct.pack_into("<I", data, at + index * 4, len(data))
                data.extend(after.encode("utf-16-le") + b"\0\0")
                changed += 1
            if bytes(data) != japanese.raw:
                # The appended strings are out of the original text block by design; validate them explicitly.
                for index, expected in enumerate(translated):
                    offset = struct.unpack_from("<I", data, at + index * 4)[0]
                    size = len(expected.encode("utf-16-le"))
                    if data[offset:offset + size + 2] != expected.encode("utf-16-le") + b"\0\0":
                        raise ValueError(f"Quest text conversion did not round-trip: {dest_name}")
                output.append(Change("text", mapped_path(path), dest_name, QUEST, bytes(data), digest(japanese.raw)))
    ctx.notes.append(f"quest text: verified {total} Japanese quest strings; changed {changed} strings "
                     f"in {len(output)} quests, retaining all Japanese quest parameters")
    return output
