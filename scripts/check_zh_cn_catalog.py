"""Extract native settings keys and validate the optional Simplified Chinese catalog."""
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[1]
LITERAL = r'"(?:\\.|[^"\\])*"'
LITERALS = rf'(?:{LITERAL}\s*)+'
LEX = re.compile(rf'{LITERAL}|//[^\n]*|/\*.*?\*/', re.S)
PAIR = re.compile(rf'\{{\s*({LITERALS}),\s*({LITERALS})\}}', re.S)
TRIPLE = re.compile(rf'\{{\s*({LITERALS}),\s*({LITERALS}),\s*({LITERALS})\}}', re.S)
CALL = re.compile(rf'\b(?:en_es|say|cs|pc_say|L|settings_panel_notice)\(\s*({LITERALS}),\s*({LITERALS})(?=,|\))', re.S)
ARG_TOKEN = re.compile(rf'{LITERAL}|[(){{}}\[\],]', re.S)
PRINTF = re.compile(r'%(?:\d+\$)?[-+ #0\x27]*(?:\d+|\*(?:\d+\$)?)?(?:\.(?:\d+|\*(?:\d+\$)?))?(?:hh|ll|[hljztL])?[diuoxXfFeEgGaAcspn%]')


def uncomment(text):
    return LEX.sub(lambda m: m.group() if m.group().startswith('"') else ' ', text)


def literal_text(tokens):
    output = bytearray()
    simple = {'a': 7, 'b': 8, 'f': 12, 'n': 10, 'r': 13, 't': 9, 'v': 11,
              '\\': 92, "'": 39, '"': 34, '?': 63}
    for token in re.findall(LITERAL, tokens):
        value = token[1:-1]
        i = 0
        while i < len(value):
            if value[i] != '\\':
                output.extend(value[i].encode('utf-8'))
                i += 1
                continue
            i += 1
            escape = value[i]
            i += 1
            if escape in simple:
                output.append(simple[escape])
            elif escape == 'x':
                found = re.match(r'[0-9a-fA-F]+', value[i:])
                if not found:
                    raise ValueError('Invalid C++ hex escape')
                output.append(int(found.group(), 16))
                i += len(found.group())
            elif escape in '01234567':
                found = re.match(r'[0-7]{0,2}', value[i:]).group()
                output.append(int(escape + found, 8))
                i += len(found)
            elif escape in 'uU':
                count = 4 if escape == 'u' else 8
                output.extend(chr(int(value[i:i + count], 16)).encode('utf-8'))
                i += count
            elif escape == '\n':
                pass
            else:
                raise ValueError(f'Unsupported C++ escape: {escape}')
    return output.decode('utf-8')


def read(path):
    return uncomment((ROOT / path).read_text(encoding='utf-8-sig'))


def printf_specs(text):
    # Help text uses literal percentages; they are not printf's space flag.
    text = re.sub(r'(?<=\d)[ \t]*%(?![A-Za-z0-9%])', '', text)
    return PRINTF.findall(text)


def call_keys(text, arguments):
    """Read literal alternatives before formatting, including nested/conditional arguments."""
    keys = []
    calls = re.compile(r'\b(' + '|'.join(arguments) + r')\s*\(')
    for call in calls.finditer(text):
        depth, index, start = 0, 0, call.end()
        for token in ARG_TOKEN.finditer(text, start):
            value = token.group()
            if value.startswith('"'):
                continue
            if value in '([{':
                depth += 1
            elif value in ')]}' and depth:
                depth -= 1
            elif depth == 0 and value in ',)':
                if index == arguments[call.group(1)]:
                    keys.extend(literal_text(part) for part in re.findall(LITERALS, text[start:token.start()]))
                    break
                if value == ')':
                    break
                index += 1
                start = token.end()
    return keys


def touch_keys(text):
    keys = call_keys(text, {'T': 0, 'prof_say': 1, 'io_say': 0, 'settings_text': 1})
    for body in re.findall(r'\b(?:HUD_NAME|LABEL)\s*\[[^]]+\]\s*=\s*\{(.*?)\};', text, re.S):
        keys.extend(literal_text(part) for part in re.findall(LITERALS, body))
    body = text.split('const Def DEFS[C_COUNT] = {', 1)[1].split('};', 1)[0]
    keys.extend(literal_text(name) for _, name in re.findall(rf'\{{\s*({LITERALS}),\s*({LITERALS}),', body))
    # Runtime notices use these templates for each language before inserting a device/profile.
    keys.extend(literal_text(value) for value in re.findall(rf'const char \*msg\s*=\s*({LITERALS});', text))
    return keys


def extract():
    table = [literal_text(a) for a, _ in PAIR.findall(read('app_native/settings_locale.h'))]
    panel = read('app_native/settings_panel.cpp')
    help_body = panel.split('const Help HELP[] = {', 1)[1].split('};', 1)[0]
    help_keys = [literal_text(en) for _, en, _ in TRIPLE.findall(help_body)]
    inline_files = ['app_native/settings_panel.cpp', 'app_native/settings_hunt_aids.inc',
                    'app_native/settings_ps1.inc', 'app_native/settings_chat.inc',
                    'app_native/game_keyboard.cpp', 'app_native/chat_app.cpp',
                    'app_native/touch.cpp', 'app_native/controls.cpp', 'app_native/perfstats.cpp']
    inline = [literal_text(en) for name in inline_files for en, _ in CALL.findall(read(name))]
    for name in inline_files:
        inline += call_keys(read(name), {'en_es': 0, 'say': 0, 'cs': 0})
    inline += call_keys(panel, {'tr': 0})
    inline += touch_keys(read('app_native/touch.cpp'))
    inline += call_keys(read('app_native/controls.cpp'), {'settings_text': 1})
    inline += call_keys(read('app_native/hunt_bars.cpp'), {'settings_message': 1})
    inline += call_keys(read('app_native/town.cpp'), {'T': 0})
    perf = read('app_native/perfstats.cpp')
    for body in re.findall(r'\bSTATUS_EN\s*\[[^]]+\]\s*=\s*\{(.*?)\};', perf, re.S):
        inline.extend(literal_text(part) for part in re.findall(LITERALS, body))
    inline += ['Shows this button on the screen, or hides it. Customize controls and HUD places it.',
               'Building shaders: %u of %u (%u%%). Effects may show late until they are done.',
               'Shaders built.', 'No game folder at %s', 'No code library at %s']
    button_names = {'A', 'B', 'X', 'Y', 'L', 'R', 'ZL', 'ZR', 'START', 'SELECT', 'Esc'}
    inline = [key for key in inline if re.search('[A-Za-z]', key) and key not in button_names]
    pc = [literal_text(en) for path in sorted((ROOT / 'app_native/pc').glob('settings_*.inc'))
          for en, _ in CALL.findall(read(path.relative_to(ROOT)))]
    pc += [literal_text(en) for en, _ in CALL.findall(read('app_native/pc/pc_input.cpp'))]
    pc += [key for path in sorted((ROOT / 'app_native/pc').glob('settings_*.inc'))
           for key in call_keys(read(path.relative_to(ROOT)), {'en_es': 0, 'say': 0, 'cs': 0})]
    return {'table': table, 'help': help_keys, 'inline_android': inline, 'inline_pc': pc}


def main():
    assert literal_text('"Line\\n" "中"') == 'Line\n中'
    assert literal_text('"\\xE4\\xB8\\xAD"') == '中'
    assert uncomment('"http://example" // comment\n').strip() == '"http://example"'
    assert printf_specs('100 % is; 55 % or; 50 % to 200 %. %s %u%%') == ['%s', '%u', '%%']
    assert printf_specs('%s %d') != printf_specs('%d %s')
    assert call_keys('T(test(x, 2) ? "First " "choice" : "Second"); prof_say(s, "Profile %d", n);',
                     {'T': 0, 'prof_say': 1}) == ['First choice', 'Second', 'Profile %d']
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dump', type=Path)
    parser.add_argument('--require', nargs='*', choices=['table', 'help', 'inline_android', 'inline_pc'], default=['table', 'inline_android'])
    args = parser.parse_args()
    groups = extract()
    unique = list(dict.fromkeys(groups['table'] + groups['inline_android'] + groups['inline_pc'] + groups['help']))
    if args.dump:
        path = args.dump.resolve()
        if path.drive.upper() != 'D:':
            parser.error('Generated files must be written on D:')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'groups': groups, 'keys': unique}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    translated = {}
    errors = []
    for name in ('messages.inc', 'inline.inc', 'help.inc', 'native_ui.inc'):
        path = ROOT / 'app_native/locales/zh_cn' / name
        if not path.exists():
            continue
        for en, zh in PAIR.findall(uncomment(path.read_text(encoding='utf-8-sig'))):
            en, zh = literal_text(en), literal_text(zh)
            if en in translated:
                errors.append(f'Duplicate English key: {en}')
            translated[en] = zh
            if not zh.strip():
                errors.append(f'Empty translation: {en}')
            if printf_specs(en) != printf_specs(zh):
                errors.append(f'Printf mismatch: {en}')
            if en.count('\n') != zh.count('\n'):
                errors.append(f'Newline mismatch: {en}')
    missing = {name: list(dict.fromkeys(en for en in keys if en not in translated))
               for name, keys in groups.items()}
    summary = {'source_counts': {name: len(keys) for name, keys in groups.items()},
               'source_unique_counts': {name: len(set(keys)) for name, keys in groups.items()},
               'translated': len(translated),
               'missing_counts': {name: len(keys) for name, keys in missing.items()},
               'errors': errors}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors or any(missing[name] for name in args.require):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
