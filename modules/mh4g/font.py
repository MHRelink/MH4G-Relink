"""Merge CJK glyphs without replacing the Japanese font's original six atlas pages."""
from pathlib import Path
import json
import struct

from .resources import Change, digest

FONT = 0x3516C3D2
TEXTURE = 0x241F5DEB


def parse_font(data):
    if len(data) < 40 or data[:8] != b"lfd\0\x03\0\0\0":
        raise ValueError("Unsupported LFD font version")
    count, pages = struct.unpack_from("<2I", data, 8)
    glyph_at, page_at, tail_at = struct.unpack_from("<3I", data, 28)
    if glyph_at != 40 or glyph_at + count * 20 != page_at or page_at + pages * 36 > tail_at or tail_at > len(data):
        raise ValueError("Invalid LFD font table bounds")
    glyphs = {}
    before = -1
    for index in range(count):
        raw = data[glyph_at + index * 20:glyph_at + (index + 1) * 20]
        codepoint, location = struct.unpack_from("<2I", raw)
        if codepoint <= before or codepoint > 0x10FFFF or location & 0xFF >= pages:
            raise ValueError("Invalid LFD glyph ordering or atlas page")
        glyphs[codepoint] = raw
        before = codepoint
    textures = []
    for index in range(pages):
        raw = data[page_at + index * 36:page_at + (index + 1) * 36]
        name_at = struct.unpack_from("<I", raw, 4)[0]
        if not page_at + pages * 36 <= name_at < tail_at:
            raise ValueError("Invalid LFD texture-name pointer")
        end = data.index(b"\0", name_at, tail_at)
        name = data[name_at:end].decode("ascii")
        textures.append((raw, name))
    return glyphs, textures, data[tail_at:]


def encode_font(header, glyphs, textures, tail):
    out = bytearray(header[:40])
    struct.pack_into("<2I", out, 8, len(glyphs), len(textures))
    struct.pack_into("<I", out, 28, 40)
    for codepoint in sorted(glyphs):
        out.extend(glyphs[codepoint])
    page_at = len(out)
    struct.pack_into("<I", out, 32, page_at)
    for raw, _name in textures:
        out.extend(raw)
    for index, (_raw, name) in enumerate(textures):
        struct.pack_into("<I", out, page_at + index * 36 + 4, len(out))
        out.extend(name.encode("ascii") + b"\0")
        out.extend(b"\0" * (-len(out) % 4))
    struct.pack_into("<I", out, 36, len(out))
    out.extend(tail)
    return bytes(out)


def changes(ctx):
    config = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    source = ctx.source("chinese-4g", config["source_archive"])
    target = ctx.japanese(config["target_archive"])
    cn_font = source.members[config["source_font"], FONT].raw
    jp_font = target.members[config["target_font"], FONT].raw
    texture = source.members[config["source_texture"], TEXTURE].raw
    for name, data in (("source_font", cn_font), ("target_font", jp_font), ("source_texture", texture)):
        if digest(data) != config[name + "_sha256"]:
            raise ValueError(f"Unsupported font input: {name}")
    cn_glyphs, cn_textures, _cn_tail = parse_font(cn_font)
    jp_glyphs, jp_textures, tail = parse_font(jp_font)
    if len(cn_textures) != 1 or cn_textures[0][1] != config["source_texture"] or len(jp_textures) != 6:
        raise ValueError("The verified 1-page Chinese / 6-page Japanese font layout changed")
    original = dict(jp_glyphs)
    for codepoint, raw in cn_glyphs.items():
        replacement = bytearray(raw)
        location = struct.unpack_from("<I", replacement, 4)[0]
        struct.pack_into("<I", replacement, 4, (location & ~0xFF) | len(jp_textures))
        jp_glyphs[codepoint] = bytes(replacement)
    merged = encode_font(jp_font, jp_glyphs,
                         jp_textures + [(cn_textures[0][0], config["target_texture"])], tail)
    reread, pages, _tail = parse_font(merged)
    if set(reread) != set(original) | set(cn_glyphs) or len(pages) != 7:
        raise ValueError("Merged font did not preserve the complete glyph set")
    if any(reread[key] != value for key, value in original.items() if key not in cn_glyphs):
        raise ValueError("Merged font changed a Japanese fallback glyph")
    if any(reread[key][8:] != raw[8:] or struct.unpack_from("<I", reread[key], 4)[0] & 0xFF != 6
           for key, raw in cn_glyphs.items()):
        raise ValueError("Merged Chinese glyph metrics or atlas indexes do not match")
    ctx.notes.append(f"font: retained {len(original)} Japanese glyph codepoints; merged {len(cn_glyphs)} Chinese glyphs "
                     f"({len(set(cn_glyphs) - set(original))} additional), {len(reread)} total, 7 atlas pages")
    return [Change("font", config["target_archive"], config["target_font"], FONT, merged, digest(jp_font)),
            Change("font", config["target_archive"], config["target_texture"], TEXTURE, texture, None)]
