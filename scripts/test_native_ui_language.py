"""Exercise actual native notice and overlay language paths with small platform stubs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_jpn_files import block

ROOT = Path(__file__).resolve().parents[1]


def main():
    panel = (ROOT / 'app_native/settings_panel.cpp').read_text(encoding='utf-8')
    touch = (ROOT / 'app_native/touch.cpp').read_text(encoding='utf-8')
    inputs = (ROOT / 'app_native/pc/pc_input.cpp').read_text(encoding='utf-8')
    stats = (ROOT / 'app_native/perfstats.cpp').read_text(encoding='utf-8')
    source = r'''
#include "settings_language.h"
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
int g_language = 2;
int language() { return g_language; }
int settings_language() { return g_language; }
const char* en_es(const char* en, const char* es) { return settings_message(language(), en, es); }
std::string g_notice_en, g_notice_es, g_notice_zh, rendered;
double g_notice_since = -1, g_notice_seconds = 8;
uint64_t g_present_count = 30;
uint64_t SDL_GetTicks() { return 1000; }
struct Theme { int warn = 1; };
Theme theme() { return {}; }
float notice_plate(float y, float, const char*, const std::string& text, int, int) { rendered = text; return y; }
NOTICE
APP_NOTICE
struct State { bool pad_hidden = true, pad_said = false, menu = false; uint64_t pad_tap_ns = 0; int pad_taps = 0; };
constexpr uint64_t MS = 1;
std::string device = "Test Pad";
std::string controls_real_pad_name() { return device; }
PAD_NOTICE
PC_SAY
PC_LABEL
std::atomic<bool> g_show_stats{false};
std::atomic<float> g_stats_fps_cap{30};
std::atomic<int> g_stats_language{0};
STATS_SET
int main() {
    State state;
    pad_hidden_tap(state, 100);
    pad_hidden_tap(state, 200);
    assert(g_notice_since == -1);
    pad_hidden_tap(state, 300);
    assert(state.pad_said && g_notice_since == -2);
    app_notice(0);
    assert(rendered.find("Test Pad") != std::string::npos);
    assert(rendered.find(u8"被识别为手柄") != std::string::npos);
    assert(rendered.find("counts as") == std::string::npos);
    g_language = 1; app_notice(0);
    assert(rendered.find("Test Pad") != std::string::npos && rendered.find("cuenta") != std::string::npos);
    g_language = 0; app_notice(0);
    assert(rendered.find("Test Pad counts as a controller") != std::string::npos);
    g_language = 2; device.clear(); state = {};
    pad_hidden_tap(state, 100); pad_hidden_tap(state, 200); pad_hidden_tap(state, 300); app_notice(0);
    assert(rendered.find(u8"某个设备") != std::string::npos);
    settings_panel_notice("SETTINGS", "OPCIONES", 8, {}); app_notice(0);
    assert(rendered == u8"设置");  // A literal notice clears the preceding formatted Chinese notice.
    assert(std::string(pc_say("Window mode", "Modo de ventana")) == u8"窗口模式");
    assert(std::string(L("Left click", "Clic izquierdo")) == u8"鼠标左键");
    char message[400];
    std::snprintf(message, sizeof message, settings_text(2, "The layout is in use, but profile %d couldn't be saved in its folder. Is the save folder there?"), 7);
    assert(std::string(message).find(u8"配置 7") != std::string::npos);
    std::snprintf(message, sizeof message, settings_text(2, "No code library at %s"), u8"D:/游戏/日版/");
    assert(std::string(message) == u8"此位置没有游戏代码库：D:/游戏/日版/");
    std::snprintf(message, sizeof message, settings_text(2, "No game folder at %s"), u8"D:/游戏/日版/");
    assert(std::string(message) == u8"此位置没有游戏文件夹：D:/游戏/日版/");
    perfstats_set(true, 60, 2);
    assert(g_show_stats && g_stats_fps_cap == 60 && g_stats_language == 2);
    perfstats_set(true, 30, 1); assert(g_stats_language == 1);
    perfstats_set(false, 30, 99); assert(!g_show_stats && g_stats_language == 0);
}
'''
    replacements = {
        'NOTICE': block(panel, 'void settings_panel_notice('),
        'APP_NOTICE': block(panel, 'float app_notice('),
        'PAD_NOTICE': block(touch, 'void pad_hidden_tap('),
        'PC_SAY': block(touch, 'const char *pc_say('),
        'PC_LABEL': block(inputs, 'const char* L('),
        'STATS_SET': block(stats, 'extern "C" void perfstats_set('),
    }
    for key, value in replacements.items():
        source = source.replace('\n' + key + '\n', '\n' + value + '\n')
    compiler = shutil.which('g++') or 'D:/Tools/msys64/ucrt64/bin/g++.exe'
    env = dict(os.environ)
    env['PATH'] = str(Path(compiler).resolve().parent) + os.pathsep + env.get('PATH', '')
    scratch = Path('D:/Temp/Codex/native-ui-language-tests')
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temporary:
        folder = Path(temporary)
        cpp, exe = folder / 'test.cpp', folder / 'test.exe'
        cpp.write_text(source, encoding='utf-8')
        subprocess.run([compiler, '-std=c++17', '-finput-charset=UTF-8', '-fexec-charset=UTF-8',
                        '-I', str(ROOT / 'app_native'), str(cpp), '-o', str(exe)], check=True, env=env)
        subprocess.run([str(exe)], check=True, env=env)
    print('Native UI: actual dynamic notices, EN/ES/ZH switching, device fallback, PC hints and FPS language PASS')


if __name__ == '__main__':
    main()
