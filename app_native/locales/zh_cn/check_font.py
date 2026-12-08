"""Developer check; FontTools is only needed to run this, never to build/run the app."""
import argparse
import hashlib
import json
from pathlib import Path

from fontTools.ttLib import TTFont


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('texts', nargs='*', type=Path, help='UTF-8 translation files to check')
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    path = directory / 'MH4N-UI-SC-Regular.otf'
    font = TTFont(path)
    cmap = font.getBestCmap()
    assert not any(cp < 0x2000 for cp in cmap), 'Latin glyphs must remain in the original body/title fonts'
    assert font['name'].getDebugName(1) == 'MH4N UI SC'
    assert 'Open Font License' in font['name'].getDebugName(13)
    samples = {ord(c) for c in '简体中文设置龙龘：，。！？（）【】……'}
    assert samples <= cmap.keys()
    texts = args.texts or sorted(directory.glob('*.inc'))
    checked = []
    missing = set()
    for text in texts:
        # The existing Latin fonts continue to supply ASCII, accented letters and Latin symbols.
        required = {ord(c) for c in text.read_text(encoding='utf-8-sig') if ord(c) >= 0x2000}
        absent = required - cmap.keys()
        missing.update(absent)
        checked.append({'path': str(text), 'required_non_latin_codepoints': len(required),
                        'missing': [f'U+{cp:04X} {chr(cp)}' for cp in sorted(absent)]})
    result = {'font': str(path), 'bytes': path.stat().st_size,
              'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
              'unicode_codepoints': len(cmap), 'covers_sample_chinese': True,
              'contains_latin_glyphs': False, 'texts': checked, 'passed': not missing}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if missing else 0


if __name__ == '__main__':
    raise SystemExit(main())
