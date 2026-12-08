"""Read verified local archives and describe changes to individual MT Framework members."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mh4n/tools"))
import extract_ncch
import romfs_image

SOURCE_ZIP_SHA256 = "23c97abca3223ea9238076c125eacfd88fe562fe30dca9bcb5c078ab04729e4a"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def mapped_path(path: str) -> str:
    return path[4:] if path.startswith(("eng/", "loc/")) else path


def mapped_name(name: str) -> str:
    if name.startswith(("eng\\", "loc\\")):
        name = name[4:]
    return name.replace("_eng", "_jpn").replace("font_loc", "font_jpn")


@dataclass(frozen=True)
class Member:
    name: str
    kind: int
    raw: bytes
    flags: int
    packed: bytes


@dataclass(frozen=True)
class Change:
    module: str
    archive: str
    name: str
    kind: int
    data: bytes
    expected: str | None


class Archive:
    def __init__(self, data: bytes):
        if len(data) < 12 or data[:4] != b"ARC\0":
            raise ValueError("Not an MT Framework ARC archive")
        self.original = data
        self.header = data[:12]
        count = struct.unpack_from("<H", data, 6)[0]
        end = 12 + count * 80
        if end > len(data):
            raise ValueError("Truncated ARC directory")
        self.members = {}
        intervals = []
        for index in range(count):
            start = 12 + index * 80
            name_bytes = data[start:start + 64]
            if b"\0" not in name_bytes:
                raise ValueError("ARC member name is not terminated")
            name = name_bytes.split(b"\0", 1)[0].decode("ascii")
            kind, size, flags, offset = struct.unpack_from("<4I", data, start + 64)
            if offset < end or size > len(data) - offset:
                raise ValueError(f"Invalid ARC member bounds: {name}")
            packed = data[offset:offset + size]
            decoder = zlib.decompressobj()
            raw = decoder.decompress(packed, (flags & 0x1FFFFFFF) + 1)
            if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError(f"Invalid compressed ARC member: {name}")
            if len(raw) != flags & 0x1FFFFFFF:
                raise ValueError(f"ARC member size does not match its directory: {name}")
            key = name, kind
            if key in self.members:
                raise ValueError(f"Duplicate ARC member: {name}/{kind:08X}")
            self.members[key] = Member(name, kind, raw, flags, packed)
            intervals.append((offset, offset + size))
        for before, after in zip(sorted(intervals), sorted(intervals)[1:]):
            if before[1] > after[0]:
                raise ValueError("Overlapping ARC member payloads")

    def compose(self, changes: list[Change]) -> bytes:
        members = dict(self.members)
        changed = set()
        for change in changes:
            key = change.name, change.kind
            if key in changed:
                raise ValueError(f"Modules overlap on {change.archive}: {change.name}")
            changed.add(key)
            old = members.get(key)
            if change.expected is None:
                if old is not None:
                    raise ValueError(f"Module tries to add existing member {change.name}")
            elif old is None or digest(old.raw) != change.expected:
                raise ValueError(f"Japanese baseline mismatch: {change.archive}: {change.name}")
            if len(change.data) >= 0x20000000:
                raise ValueError("ARC replacement is too large")
            flags = ((old.flags if old else 0x20000000) & 0xE0000000) | len(change.data)
            members[key] = Member(change.name, change.kind, change.data, flags, zlib.compress(change.data, 9))
        if len(members) > 65535:
            raise ValueError("Too many ARC members")
        header = bytearray(self.header)
        struct.pack_into("<H", header, 6, len(members))
        out = header + bytearray(len(members) * 80)
        for index, member in enumerate(members.values()):
            encoded = member.name.encode("ascii")
            if len(encoded) >= 64:
                raise ValueError(f"ARC member name is too long: {member.name}")
            out.extend(b"\0" * (-len(out) % 4))
            position = len(out)
            out.extend(member.packed)
            start = 12 + index * 80
            out[start:start + len(encoded)] = encoded
            struct.pack_into("<4I", out, start + 64, member.kind, len(member.packed), member.flags, position)
        result = bytes(out)
        reread = Archive(result)
        if set(reread.members) != set(members) or any(reread.members[k].raw != v.raw for k, v in members.items()):
            raise ValueError("ARC composition did not round-trip")
        return result


class ResourceContext:
    def __init__(self, source_zip, jp_base, jp_update, us_base=None, us_update=None):
        source_zip = Path(source_zip)
        if digest(source_zip.read_bytes()) != SOURCE_ZIP_SHA256:
            raise ValueError("Unsupported MOD ZIP: expected the locally supplied mods.zip SHA-256")
        self.zip = zipfile.ZipFile(source_zip)
        self.notes: list[str] = []
        self._files = []
        self._cache = {}
        try:
            self.jp = self._images(jp_base, jp_update, 0x0011D700)
            self.us = self._images(us_base, us_update, 0x00126300) if us_base and us_update else None
        except BaseException:
            self.close()
            raise

    def _images(self, base, update, title):
        images = []
        for path, high in ((update, 0x0004000E), (base, 0x00040000)):
            f = open(path, "rb")
            self._files.append(f)
            kind = extract_ncch.detect(f)
            ncch_offset = extract_ncch.cia_content0(f).offset if kind == "cia" else extract_ncch.ncsd_partition0(f)[0] if kind == "ncsd" else 0
            header = extract_ncch.parse_ncch(f, ncch_offset)
            if header.program_id != high << 32 | title:
                raise ValueError(f"Wrong game or content type: {path}: {header.program_id:016X}")
            images.append(romfs_image.RomFs(f, romfs_image.romfs_offset(f)))
        return images

    def _archive(self, group, path):
        key = group, path
        if key not in self._cache:
            images = self.jp if group == "jp" else self.us
            if images is None:
                raise ValueError("US base and update are required to verify the original MOD's intended changes")
            data = next((data for image in images if (data := image.read(path)) is not None), None)
            if data is None:
                raise ValueError(f"Archive is absent in {group.upper()} game: {path}")
            self._cache[key] = Archive(data)
        return self._cache[key]

    def japanese(self, path):
        return self._archive("jp", path)

    def usa(self, path):
        return self._archive("us", path)

    def source(self, module, path):
        key = module, path
        if key not in self._cache:
            self._cache[key] = Archive(self.zip.read(f"mods/{module}/romfs/{path}"))
        return self._cache[key]

    def source_arcs(self, module):
        prefix = f"mods/{module}/romfs/"
        for name in sorted(self.zip.namelist()):
            if name.startswith(prefix) and name.endswith(".arc"):
                path = name[len(prefix):]
                yield path, self.source(module, path)

    def close(self):
        self.zip.close()
        for f in self._files:
            f.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
