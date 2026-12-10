#!/usr/bin/env python3
"""Verify the combined APK against this source and the supplied game-code libraries."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mh4n/tools"))
import build_game
import game_version


def elf(data):
    assert data[:6] == b"\x7fELF\x02\x01", "expected ELF64 little-endian"
    assert struct.unpack_from("<H", data, 18)[0] == 183, "expected AArch64"
    phoff = struct.unpack_from("<Q", data, 32)[0]
    size, count = struct.unpack_from("<HH", data, 54)
    loads = []
    for i in range(count):
        kind, flags, offset, address, _, filesz, memsz, align = struct.unpack_from("<IIQQQQQQ", data, phoff + i * size)
        if kind == 1:
            assert align >= 16384 and (address - offset) % 16384 == 0, "ELF segment needs 16 KiB alignment"
            loads.append({"offset": offset, "address": address, "alignment": align})
    assert loads, "no load segments"
    return {"load_segments": loads}


def game_metadata(data):
    """Read exported constants from the library itself, independently of its sidecar."""
    phoff, shoff = struct.unpack_from("<QQ", data, 32)
    phsize, phcount, shsize, shcount = struct.unpack_from("<4H", data, 54)
    loads = [struct.unpack_from("<IIQQQQQQ", data, phoff + i * phsize) for i in range(phcount)]
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shsize) for i in range(shcount)]
    fields = {"rc_library_id", "rc_game_version", "rc_title_id", "rc_text_base", "rc_text_size",
              "rc_text_crc32", "rc_ext_base", "rc_ext_size", "rc_ext_crc32", "rc_func_count", "rc_build_mode",
              "rc_code_page_count"}
    result = {}
    for section in sections:
        if section[1] not in (2, 11):
            continue
        strings = sections[section[6]]
        names = data[strings[4]:strings[4] + strings[5]]
        for pos in range(section[4], section[4] + section[5], section[9]):
            name, _, _, index, address, size = struct.unpack_from("<IBBHQQ", data, pos)
            name = names[name:names.find(b"\0", name)].decode("ascii", errors="replace")
            if not index or name not in fields:
                continue
            for kind, _, offset, base, _, length, _, _ in loads:
                if kind == 1 and base <= address and address + size <= base + length:
                    value = data[offset + address - base:offset + address - base + size]
                    result[name] = (value.split(b"\0", 1)[0].decode("ascii")
                                    if name in ("rc_library_id", "rc_game_version") else int.from_bytes(value, "little"))
                    break
    assert fields <= result.keys(), "library is missing game metadata"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--game-code", action="append", default=[], type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    result = {"apk": str(args.apk), "size_bytes": args.apk.stat().st_size,
              "sha256": hashlib.sha256(args.apk.read_bytes()).hexdigest(), "profiles": {}, "native_libraries": []}
    with zipfile.ZipFile(args.apk) as package:
        assert package.testzip() is None, "APK CRC failure"
        names = set(package.namelist())
        assert "assets/code_library_id.txt" not in names, "stale common library ID"
        assert "assets/builder/tools.zip" not in names, "stale common builder tools"
        expected = {"libmain.so", "libSDL3.so", "libhook_impl.so", "libmain_hook.so",
                    "libfile_redirect_hook.so", "libgsl_alloc_hook.so", "libpyrun.so", "libzigcc.so"}
        native = {n for n in names if n.startswith("lib/") and n.endswith(".so")}
        assert native == {"lib/arm64-v8a/" + n for n in expected}, native
        assert not any("_code_native" in n and n.endswith(".so") for n in names), "game code must remain external"
        for name in sorted(native):
            data = package.read(name)
            result["native_libraries"].append({"name": name, "size": len(data),
                                                "sha256": hashlib.sha256(data).hexdigest(), **elf(data)})
        for profile in ("mh4u", "mh4g"):
            apk_id = package.read(f"assets/code_library_id_{profile}.txt").decode().strip()
            source_id = build_game.code_library_id(profile=profile)
            with zipfile.ZipFile(io.BytesIO(package.read(f"assets/builder/{profile}/tools.zip"))) as tools:
                assert tools.testzip() is None
                h = hashlib.sha256()
                for name in build_game.id_files(profile):
                    data = tools.read(name).replace(b"\r", b"")
                    assert data == (ROOT / "mh4n" / name).read_bytes().replace(b"\r", b""), name
                    h.update(name.encode() + b"\0"); h.update(data)
                h.update(" ".join(build_game.rbuild.native_defines(True, False)).encode())
                h.update(b"\0profile=" + profile.encode())
                assert h.hexdigest()[:16] == source_id == apk_id, profile
                if profile == "mh4u":
                    assert "config/profiles/mh4g.json" not in tools.namelist()
                    assert "config/shifts/jpn_mh4g_v120_cn.txt" not in tools.namelist()
                else:
                    jp = json.loads(tools.read("config/profiles/mh4g.json"))
                    version = next(v for v in jp["versions"] if v["key"] == "jpn_mh4g_v120_cn")
                    assert version["port_profile"] == "mh4g_basic"
                    assert tools.read(version["shifts"]) == (ROOT / "mh4n" / version["shifts"]).read_bytes()
                result["profiles"][profile] = {"library_id": apk_id, "builder_entries": len(tools.namelist())}
    result["external_game_code"] = []
    for path in args.game_code:
        profile = "mh4g" if path.name.startswith("libmh4g_") else "mh4u"
        assert path.name == f"lib{profile}_code_native.so"
        assert path.with_suffix(".id").read_text().strip() == result["profiles"][profile]["library_id"]
        problems = build_game.rbuild.android_library_problems(str(path), path.name)
        assert not problems, problems
        blob = path.read_bytes()
        metadata = game_metadata(blob)
        assert metadata["rc_library_id"] == result["profiles"][profile]["library_id"], "ELF library ID differs"
        version = game_version.find(metadata["rc_game_version"], game_version.load_versions())
        assert version is not None, "unknown game version inside ELF"
        assert version["key"] == ("jpn_mh4g_v120_cn" if profile == "mh4g" else "usa_v130"), "wrong game region/version"
        assert metadata["rc_title_id"] == int(version["program_id"], 16), "wrong game title inside ELF"
        assert [metadata["rc_text_base"], metadata["rc_text_size"]] == [int(v, 0) for v in version["segments"]["text"]]
        assert metadata["rc_build_mode"] == 1 and metadata["rc_func_count"] > 39000
        assert metadata["rc_code_page_count"] > 0, "library has no instruction dependency pages"
        result["external_game_code"].append({"path": str(path), "profile": profile,
            "sha256": hashlib.sha256(blob).hexdigest(), "metadata": metadata, **elf(blob)})
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("PASS: combined APK CRC, two builder profiles and IDs, exact native files, AArch64/16 KiB alignment")
    print("PASS: supplied external game-code names, IDs and Android linker requirements")
    print(args.report)


if __name__ == "__main__":
    main()
