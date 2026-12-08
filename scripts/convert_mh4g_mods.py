#!/usr/bin/env python3
"""Compose independent font/text/HUD member changes into one Japanese resource MOD.

The original MOD ZIP and game files remain read-only. Game code/IPS is not copied.
Delete or change a selected source module, then rebuild into a new output directory.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import importlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from modules.mh4g.resources import ResourceContext, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mods", default="D:/新建文件夹/MH4U/MH4U/mods.zip")
    parser.add_argument("--game", default="D:/BaiduNetdiskDownload/4G/MH4GV2.cci")
    parser.add_argument("--update", default="D:/BaiduNetdiskDownload/4G/4g1.2汉化升级补丁（已解密）.cia")
    parser.add_argument("--us-game", default="D:/新建文件夹/MH4U/MH4U/MH4U.cci")
    parser.add_argument("--us-update", default="D:/新建文件夹/MH4U/MH4U/MH4U_update.cia")
    parser.add_argument("--modules", nargs="+", choices=("font", "text", "hud"), default=["hud"],
                        help="Defaults to HUD only, preserving the Japanese game's original font and text")
    parser.add_argument("--out", required=True, help="New or empty D: directory; original files are never overwritten")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out.drive.lower() != "d:":
        parser.error("Keep generated files on D:")
    if out.exists() and any(out.iterdir()):
        parser.error("Output directory must be new or empty; choose a new path for each composition")
    if len(set(args.modules)) != len(args.modules):
        parser.error("Each source module may be selected once")
    changes = []
    with ResourceContext(args.mods, args.game, args.update, args.us_game, args.us_update) as ctx:
        for name in args.modules:
            try:
                module = importlib.import_module("modules.mh4g." + name)
            except ModuleNotFoundError as error:
                if error.name == "modules.mh4g." + name:
                    parser.error(f"The {name} conversion module is not available")
                raise
            changes.extend(module.changes(ctx))
            if name == "text":
                changes.extend(importlib.import_module("modules.mh4g.quest").changes(ctx))
        grouped = defaultdict(list)
        for change in changes:
            path = Path(change.archive)
            if path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".arc":
                raise ValueError(f"Unsafe destination archive: {change.archive}")
            grouped[change.archive].append(change)
        outputs = {}
        for path, items in sorted(grouped.items()):
            baseline = ctx.japanese(path)
            outputs[path] = baseline.compose(items)
        manifest = {
            "format": 1,
            "game": "mh4g",
            "title_id": "000400000011D700",
            "modules": args.modules,
            "notes": ctx.notes,
            "archives": [{"path": path, "baseline_sha256": digest(ctx.japanese(path).original),
                          "output_sha256": digest(data)} for path, data in outputs.items()],
            "changes": [{"module": c.module, "archive": c.archive, "name": c.name,
                         "kind": f"{c.kind:08X}", "expected": c.expected, "sha256": digest(c.data), "size": len(c.data)}
                        for c in changes],
        }
    out.mkdir(parents=True, exist_ok=True)
    for path, data in outputs.items():
        destination = out / "mods/mh4g-resources/romfs" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    (out / "resource_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for note in manifest["notes"]:
        print(note)
    print(f"Composed {len(changes)} member changes in {len(outputs)} Japanese archives: {out}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"MH4G resource conversion failed: {error}") from error
