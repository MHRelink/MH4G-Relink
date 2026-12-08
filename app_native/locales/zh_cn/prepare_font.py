"""Regenerate the bundled OFL CJK subset from an existing Noto Sans SC OTF."""
import argparse
import hashlib
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path, help='existing NotoSansSC-Regular.otf; no download is performed')
    parser.add_argument('--license', type=Path, help='source OFL.txt (defaults to the source font directory)')
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    target = directory / 'MH4N-UI-SC-Regular.otf'
    license_path = args.license or args.source.parent / 'OFL.txt'
    license_text = license_path.read_text(encoding='utf-8-sig')
    assert 'SIL OPEN FONT LICENSE Version 1.1' in license_text
    font = TTFont(args.source)
    assert font['name'].getDebugName(1) == 'Noto Sans SC'
    copyright_text = font['name'].getDebugName(0)
    codepoints = {cp for cp in font.getBestCmap() if 0x2000 <= cp <= 0xFFFF}
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    options.recalc_timestamp = False
    options.canonical_order = True
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=codepoints)
    subsetter.subset(font)
    names = {1: 'MH4N UI SC', 2: 'Regular', 3: 'MH4N UI SC Regular subset 1.0',
             4: 'MH4N UI SC Regular', 6: 'MH4N-UI-SC-Regular',
             16: 'MH4N UI SC', 17: 'Regular'}
    for name in font['name'].names:
        if name.nameID in names:
            name.string = names[name.nameID].encode(name.getEncoding())
    cff = font['CFF '].cff
    cff.fontNames = ['MH4N-UI-SC-Regular']
    cff.topDictIndex[0].FamilyName = 'MH4N UI SC'
    cff.topDictIndex[0].FullName = 'MH4N UI SC Regular'
    font.save(target)
    assert set(TTFont(target).getBestCmap()) == codepoints
    (directory / 'OFL.txt').write_text(copyright_text + '\n' + license_text, encoding='utf-8')
    print(f'{target}: {target.stat().st_size} bytes, {len(codepoints)} codepoints')
    print('source_sha256:', hashlib.sha256(args.source.read_bytes()).hexdigest())
    print('subset_sha256:', hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
