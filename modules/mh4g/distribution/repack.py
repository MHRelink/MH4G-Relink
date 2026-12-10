"""Repack the supplied Japanese distribution backup without changing game bytes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile


ZEROS = "0" * 32
SDMC = f"sdmc/Nintendo 3DS/{ZEROS}/{ZEROS}"
EXT = "extdata/00000000/000011D7"
SAVE = "title/00040000/0011d700/data"
QUESTS = "01_配信任务_启动器导入"
EXTRAS = "02_配信与随从猫_合并存档根"
SYSTEM = "03_系统数据_按需合并存档根"
EXPECTED = {
    f"{EXT}/icon": 14016,
    f"{EXT}/metadata": 16,
    f"{EXT}/user/otomo1": 8704,
    **{f"{EXT}/user/quest{i}": 328704 for i in range(1, 6)},
    f"{SAVE}/00000001.metadata": 16,
    f"{SAVE}/00000001/system": 512,
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_source(source):
    raw = source.read_bytes()
    files = {}
    seen = set()
    roots = set()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for info in archive.infolist():
            name = info.filename.rstrip("/")
            if (info.filename.startswith("/") or "\\" in name or ":" in name
                    or any(p in ("", ".", "..") for p in name.split("/"))):
                raise ValueError(f"Unsafe ZIP path: {info.filename}")
            if name.casefold() in seen:
                raise ValueError(f"Duplicate ZIP path: {info.filename}")
            seen.add(name.casefold())
            if info.is_dir():
                continue
            prefix, marker, relative = name.partition(SDMC + "/")
            if not marker or (prefix and not prefix.endswith("/")) or relative not in EXPECTED:
                raise ValueError(f"Unexpected file or non-Japanese region: {info.filename}")
            if info.file_size != EXPECTED[relative]:
                raise ValueError(f"Wrong file size: {info.filename}: {info.file_size}")
            if relative in files:
                raise ValueError(f"Multiple copies of {relative}")
            roots.add(prefix)
            files[relative] = (name, archive.read(info))
    if set(files) != set(EXPECTED) or len(roots) != 1:
        raise ValueError("Expected one complete Japanese backup with all 10 files")
    return digest(raw), files


def destinations(relative):
    folder = EXTRAS if relative.startswith(EXT + "/") else SYSTEM
    out = [f"{folder}/{SDMC}/{relative}"]
    if relative.startswith(EXT + "/user/quest"):
        out.append(f"{QUESTS}/000011D7/user/{relative.rsplit('/', 1)[1]}")
    return out


def repack(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    packed = output.with_name(output.name + ".zip")
    if output.exists() or packed.exists():
        raise FileExistsError("Choose a new output name; existing files are never replaced")
    source_hash, files = read_source(source)
    instructions = Path(__file__).with_name("README_导入说明.txt").read_bytes()
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "source": str(source), "source_sha256": source_hash,
        "region": "JPN", "title_id": "000400000011D700", "extdata_id": "000011D7",
        "operation": "directory repack only; original game bytes preserved",
        "source_file_count": len(files), "files": [],
    }
    for relative, (original, data) in sorted(files.items()):
        paths = destinations(relative)
        for name in paths:
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if target.read_bytes() != data:
                raise OSError(f"Output verification failed: {target}")
        report["files"].append({
            "source": original, "outputs": paths, "size": len(data), "sha256": digest(data),
        })
    (output / "README_导入说明.txt").write_bytes(instructions)
    (output / "conversion.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checksums = {p.relative_to(output).as_posix(): digest(p.read_bytes())
                 for p in sorted(output.rglob("*")) if p.is_file()}
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{value}  {name}\n" for name, value in checksums.items()), encoding="utf-8")
    checksums["SHA256SUMS.txt"] = digest((output / "SHA256SUMS.txt").read_bytes())
    with zipfile.ZipFile(packed, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(checksums):
            archive.write(output / name, name)
    with zipfile.ZipFile(packed) as archive:
        if set(archive.namelist()) != set(checksums):
            raise OSError("ZIP contents do not match the output directory")
        for name, expected in checksums.items():
            if digest(archive.read(name)) != expected:
                raise OSError(f"ZIP verification failed: {name}")
    if digest(source.read_bytes()) != source_hash:
        raise OSError("Source changed during conversion; discard this output and retry")
    return packed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Original 4G 特典和配信.zip")
    parser.add_argument("output", type=Path, help="New directory; a sibling ZIP is also created")
    args = parser.parse_args()
    try:
        packed = repack(args.source, args.output)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        parser.exit(1, f"Conversion failed: {error}\n")
    print(f"Verified 10 original files; output: {packed}")


if __name__ == "__main__":
    main()
