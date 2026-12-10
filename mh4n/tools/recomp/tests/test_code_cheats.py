"""Generated-code checks; native/tests/instruction_cheats_test.cpp runs the full interpreter."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
from recomp.analysis import Analyzer, Image
from recomp.emit import FunctionEmitter
from recomp import interp_gen
import recompile

RUNTIME = TOOLS / 'recomp/runtime'


class CodeCheatsTest(unittest.TestCase):
    def test_startup_mod_baseline_includes_instruction_and_folded_literal_pages(self):
        code = bytearray(0x1004)
        struct.pack_into('<II', code, 0, 0xE59F0FF8, 0xE12FFF1E)
        struct.pack_into('<I', code, 0x1000, 37)
        temporary_root = Path('D:/Temp/Codex') if os.name == 'nt' else Path(tempfile.gettempdir())
        temporary_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='rc-code-baseline-', dir=temporary_root) as temporary:
            recompile.recompile(Image(bytes(code), 0x1000, 8), {0x1000: 'arm'}, temporary, log=lambda _: None)
            table = (Path(temporary) / 'src/table.c').read_text()
        self.assertIn('rc_code_pages[] = {0x00000001u, 0x00000002u}', table)
        self.assertIn('rc_code_page_crc32[] = {' + ', '.join(
            f'0x{zlib.crc32(page):08x}u' for page in (code[:0x1000], code[0x1000:].ljust(0x1000, b'\0')))
            + '}', table)

    def test_cached_decode_keeps_folded_literal_dependency(self):
        code = bytearray(0x1004)
        struct.pack_into('<II', code, 0, 0xE59F0FF8, 0xE12FFF1E)
        struct.pack_into('<I', code, 0x1000, 37)
        analyzer = Analyzer(Image(code, 0x1000, 8))
        analyzer.decode(0x1000, 'arm')
        for _ in range(2):
            function = analyzer.analyze(0x1000, 'arm', {0x1000: 'arm'})
            self.assertEqual(function.code_pages, {1, 2})
        analyzer.exact_entries.add(0x1000)
        hook = analyzer.analyze(0x1000, 'arm', {0x1000: 'arm'})
        self.assertEqual(hook.code_bytes[0x2000], 37)
        self.assertEqual(len(hook.code_bytes), 12)

    def test_jump_table_dependency_is_kept_outside_instruction_pages(self):
        code = bytearray(0x3000)
        for address, word in {0x1FF4: 0xE3500001, 0x1FF8: 0x979FF100,
                              0x1FFC: 0xE12FFF1E, 0x2000: 0x3000, 0x2004: 0x3004,
                              0x3000: 0xE12FFF1E, 0x3004: 0xE12FFF1E}.items():
            struct.pack_into('<I', code, address - 0x1000, word)
        function = Analyzer(Image(code, 0x1000, len(code))).analyze(0x1FF4, 'arm', {0x1FF4: 'arm'})
        self.assertEqual(function.jtabs[0x1FF8], [0x3000, 0x3004])
        self.assertTrue({1, 2, 3}.issubset(function.code_pages))
        self.assertFalse(any(a >> 12 == 2 for a in function.insns))

    def test_yielding_calls_split_guards_and_hook_has_its_own_guard(self):
        code = struct.pack('<IIIII', 0xE1A0400E, 0xEF000001, 0xE3A00003, 0xE1A0E004, 0xE12FFF1E)
        function = Analyzer(Image(code, 0x1000, len(code)), {0x1000}).analyze(0x1000, 'arm', {0x1000: 'arm'})
        emitted = '\n'.join(FunctionEmitter({0x1000: 'arm'}, {0x1000: 0}).function(function))
        self.assertIn('RC_CODE_GUARD(00001000, 0x00001008u', emitted)
        self.assertGreaterEqual(emitted.count('RC_CODE_GUARD('), 2)
        self.assertLess(emitted.index('RC_CODE_HOOK_GUARD('), emitted.index('RC_HOOK_POINT('))
        self.assertIn('RC_CODE_SPANS(', emitted)
        self.assertIn('rc_entry_sp', emitted)

    def test_mret_guard_has_local_instruction_targets(self):
        code = struct.pack('<II', 0xE49E0004, 0xE12FFF12)
        function = Analyzer(Image(code, 0x1000, len(code))).analyze(0x1000, 'arm', {0x1000: 'arm'})
        emitted = '\n'.join(FunctionEmitter({0x1000: 'arm'}).function(function))
        self.assertTrue(function.mret)
        self.assertIn('RC_CODE_TARGETS(00001000, 0x00001000u, 0x00001004u', emitted)
        self.assertIn('RC_RESUME_MRET, rc_targets_00001000, 2', emitted)

    def test_mret_records_handwritten_link_calls(self):
        code = bytearray(0x24)
        struct.pack_into('<IIIIII', code, 0, 0xE49E0004, 0xE1A0400E, 0xE1A0E00F,
                         0xEA000003, 0xE1A0E004, 0xE12FFF12)
        struct.pack_into('<I', code, 0x20, 0xE12FFF1E)
        function = Analyzer(Image(code, 0x1000, len(code))).analyze(
            0x1000, 'arm', {0x1000: 'arm', 0x1020: 'arm'})
        self.assertEqual(function.link_calls, {0x100C: 0x1010})
        emitted = '\n'.join(FunctionEmitter({0x1000: 'arm', 0x1020: 'arm'}).function(function))
        self.assertIn('RC_CODE_LINKS(00001000, {0x0000100cu, 0x00001010u}', emitted)
        self.assertIn('rc_links_00001000, 1', emitted)

    def test_generated_return_events_only_report_executed_indirect_control(self):
        form = next(f for f in interp_gen.ALL_FORMS if f.name == 'arm_bx_blx')
        generated = '\n'.join(interp_gen.generate_form(form, verify=64).c)
        self.assertIn('return 2u;', generated)
        self.assertIn('return 10u;', generated)
        self.assertIn('return 4u;', generated)
        self.assertIn('ih_pc + 4; return 0;', generated)
        self.assertIn('void ih_arm_bx_blx(', generated)
        branch_form = next(f for f in interp_gen.ALL_FORMS if f.name == 'arm_b_bl')
        branches = '\n'.join(interp_gen.generate_form(branch_form, verify=64).c)
        self.assertIn('return 16u;', branches)
        self.assertIn('return 4u;', branches)

    def test_compiled_dirty_page_handoff_restore_and_optional_removal(self):
        compiler = os.environ.get('MH4N_TEST_CC') or shutil.which('clang')
        if not compiler:
            self.skipTest('set MH4N_TEST_CC to an installed C compiler')
        temporary_root = Path('D:/Temp/Codex') if os.name == 'nt' else Path(tempfile.gettempdir())
        temporary_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='rc-code-cheats-', dir=temporary_root) as temporary:
            root = Path(temporary)
            recompile.recompile(Image(struct.pack('<III', 0xE3A00001, 0xE3A00002, 0xE12FFF1E),
                                      0x1000, 12), {0x1000: 'arm'}, str(root), log=lambda _: None,
                                hooks={0x1000: 'synthetic'})
            source = root / 'check.c'
            source.write_text(r'''
#include "recomp.h"
#include <assert.h>
extern int rc_code_init(const RHost*, RCodeInfo*);
extern void f_00001000(RCtx*);
static int resumes;
static int hook_calls;
static void hook(RCtx *ctx, RFunc original) {
    (void)original; ++hook_calls; ctx->r[0] = 77; rc_hook_return(ctx);
}
static void resume(RCtx *ctx, u32 pc, u32 ret, u32 sp, u32 flags, const u32 *targets, u32 count,
                   const RCodeLink *links, u32 link_count) {
    (void)sp; (void)flags; (void)targets; (void)count; (void)links; (void)link_count; ++resumes;
    /* This tiny ARM loop checks the live-memory handoff and the captured return boundary. */
    for (;;) { u32 word; memcpy(&word, ctx->mem + pc, 4);
        if ((word & 0xFFFFF000u) == 0xE3A00000u) ctx->r[0] = word & 0xFFu;
        else { assert(word == 0xE12FFF1Eu); ctx->r[15] = ret; return; } pc += 4; }
}
int main(void) {
    RHost host = {0}; RCodeInfo info = {0}; RCtx ctx = {0}; u8 memory[0x2000] = {0};
    const u32 original[] = {0xE3A00001, 0xE3A00002, 0xE12FFF1E};
    memcpy(memory + 0x1000, original, sizeof(original)); ctx.mem = memory; ctx.r[14] = 0x1800;
    host.version = RC_HOST_VERSION; host.ctx_size = sizeof(RCtx); host.resume = resume;
    assert(rc_code_init(&host, &info)); f_00001000(&ctx); assert(ctx.r[0] == 2 && resumes == 0);
#ifdef RC_HAS_CODE_CHEATS
    assert(info.code_page_count == 1 && info.code_pages[0] == 1);
    memory[0x1004] = 9; info.set_code_page_dirty(1, 1); f_00001000(&ctx);
    assert(ctx.r[0] == 9 && resumes == 1);
    memcpy(memory + 0x1000, original, sizeof(original)); info.set_code_page_dirty(1, 0);
    f_00001000(&ctx); assert(ctx.r[0] == 2 && resumes == 1);
    info.set_hook(0x1000, hook); memory[0x1100] = 1; info.set_code_page_dirty(1, 1);
    f_00001000(&ctx); assert(ctx.r[0] == 77 && hook_calls == 1 && resumes == 1);
    memory[0x1004] = 9; f_00001000(&ctx);
    assert(ctx.r[0] == 9 && hook_calls == 1 && resumes == 2);
    memcpy(memory + 0x1000, original, sizeof(original)); info.set_hook(0x1000, 0);
    info.set_code_page_dirty(1, 1); assert(rc_code_init(&host, &info)); f_00001000(&ctx);
    assert(ctx.r[0] == 2 && resumes == 2);
    host.resume = 0; assert(rc_code_init(&host, &info)); info.set_code_page_dirty(1, 1);
    f_00001000(&ctx); assert(resumes == 2);
#else
    assert(!info.set_code_page_dirty && !info.code_page_count);
#endif
    return 0;
}
''', encoding='utf-8')
            for enabled in (True, False):
                include = root / ('enabled' if enabled else 'removed')
                include.mkdir()
                shutil.copyfile(RUNTIME / 'recomp.h', include / 'recomp.h')
                if enabled:
                    shutil.copyfile(RUNTIME / 'code_cheats.h', include / 'code_cheats.h')
                glue = include / 'rc_dll.c'
                shutil.copyfile(RUNTIME / 'rc_dll.c', glue)
                executable = root / ('check-on.exe' if enabled else 'check-off.exe')
                command = [compiler, '-std=c11', '-O1', '-DRC_NATIVE', '-I' + str(include),
                           '-I' + str(root / 'src'), str(source), str(glue),
                           *map(str, (root / 'src').glob('*.c')), '-lm', '-o', str(executable)]
                compiled = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(compiled.returncode, 0, compiled.stderr)
                executed = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual(executed.returncode, 0, executed.stderr)


if __name__ == '__main__':
    unittest.main()
