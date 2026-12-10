/* Glue for building recompiled code as a shared library (.so/.dll/.dylib).
 *
 * Compile together with the generated sources, with RC_PAGED (the Azahar backend) or
 * RC_NATIVE [+ RC_NATIVE_DETERMINISTIC] (the native runtime), and hidden visibility. The
 * host loads the library, checks rc_build_mode, looks up rc_code_init and passes its
 * callbacks; the generated code's calls to rc_call(), rc_svc(), ... land here and go
 * through that table. */
#include "recomp.h"

#if !defined(RC_PAGED) && !defined(RC_NATIVE)
#error "a code library is built with RC_PAGED or RC_NATIVE"
#endif

#if defined(_WIN32)
#define RC_EXPORT __declspec(dllexport)
#else
#define RC_EXPORT __attribute__((visibility("default")))
#endif

extern const RFuncEntry rc_func_table[];
extern const u32 rc_func_count, rc_text_base, rc_text_size, rc_text_crc32;
extern const u64 rc_title_id;
extern const u32 rc_hook_addrs[], rc_hook_count;
extern const char *const rc_hook_names[];
extern const u32 rc_tunable_addrs[], rc_tunable_count;
extern const char *const rc_tunable_names[];
#ifdef RC_HAS_CODE_CHEATS
extern const u32 rc_code_pages[], rc_code_page_count;
#endif

/* Which runtime this library was built for, so a host can refuse another one with a clear
 * message before it calls rc_code_init: 0 = RC_PAGED, 1 = RC_NATIVE, 2 = RC_NATIVE with
 * RC_NATIVE_DETERMINISTIC. */
#if defined(RC_NATIVE_DETERMINISTIC)
#define RC_BUILD_MODE 2
#elif defined(RC_NATIVE)
#define RC_BUILD_MODE 1
#else
#define RC_BUILD_MODE 0
#endif
RC_EXPORT const u32 rc_build_mode = RC_BUILD_MODE;

static RHost host;

#ifdef RC_HAS_CODE_CHEATS
/* Changes happen on the guest scheduler thread, between generated basic blocks. */
static u32 code_dirty_bits[1u << 15];
static u32 code_dirty_count;
u64 rc_code_epoch = 1;
u32 rc_code_any_dirty;

u32 rc_code_watch_refresh(RCodeWatch *watch) {
    watch->dirty = 0;
    if (host.resume) {
        for (u32 i = 0; i < watch->count; ++i) {
            u32 p = watch->pages[i];
            if (code_dirty_bits[p >> 5] & (1u << (p & 31))) { watch->dirty = 1; break; }
        }
    }
    watch->epoch = rc_code_epoch;
    return watch->dirty;
}

static void set_code_page_dirty(u32 page, u32 dirty) {
    if (page >= (1u << 20) || !host.resume) return;
    u32 *word = &code_dirty_bits[page >> 5], mask = 1u << (page & 31);
    if (!!(*word & mask) == !!dirty) return;
    if (dirty) { *word |= mask; ++code_dirty_count; }
    else { *word &= ~mask; --code_dirty_count; }
    rc_code_any_dirty = code_dirty_count != 0;
    ++rc_code_epoch;
}

void rc_code_resume(RCtx *ctx, u32 pc, u32 return_pc, u32 return_sp, u32 flags,
                    const u32 *local_targets, u32 local_count,
                    const RCodeLink *link_calls, u32 link_count) {
    ctx->expect_next = 0;
    host.resume(ctx, pc, return_pc, return_sp, flags, local_targets, local_count, link_calls, link_count);
}
#endif

/* The preemption flag that RC_NATIVE builds read at every yield point (RC_TICK): the
 * host's (RHost.preempt_flag) once rc_code_init has run, a word that stays 0 for a host
 * that passes none. RC_PAGED builds never read it. */
static volatile u32 rc_no_preempt;
volatile u32 *rc_preempt_flag = &rc_no_preempt;

/* Function lookup inside the library (open addressing, keys are addr | thumb bit); only
 * targets that aren't recompiled go to the host (which interprets them). */
typedef struct { u32 key; RFunc fn; } Slot;
static Slot *slots;
static u32 slot_mask;
static Slot slot_storage[1u << 17];   /* 131072 slots: plenty for ~40,000 functions */

static u32 slot_of(u32 key) { return (key * 0x9E3779B1u) >> 15 & slot_mask; }

static void build_slots(void) {
    slots = slot_storage;
    memset(slot_storage, 0, sizeof(slot_storage));
    slot_mask = (1u << 17) - 1;
    for (u32 i = 0; i < rc_func_count; i++) {
        u32 key = rc_func_table[i].addr | rc_func_table[i].mode, h = slot_of(key);
        while (slots[h].fn) h = (h + 1) & slot_mask;
        slots[h].key = key;
        slots[h].fn = rc_func_table[i].fn;
    }
}

static RFunc lookup(u32 key) {
    for (u32 h = slot_of(key);; h = (h + 1) & slot_mask) {
        if (!slots[h].fn) return 0;
        if (slots[h].key == key) return slots[h].fn;
    }
}

void rc_call(RCtx *ctx, u32 target) {
    RFunc fn = lookup(target);
    if (fn) fn(ctx);
    else host.call(ctx, target);
}

void rc_call_ic(RCtx *ctx, u32 target, u32 *ic_target, RFunc *ic_fn) {
    RFunc fn = lookup(target);
    if (!fn) {
        host.call(ctx, target);
        return;
    }
    *ic_target = target;
    *ic_fn = fn;
    fn(ctx);
}
void rc_svc(RCtx *ctx, u32 imm, u32 next_pc) { host.svc(ctx, imm, next_pc); }
void rc_trap(RCtx *ctx, u32 pc, u32 kind) { host.trap(ctx, pc, kind); }
void rc_bad_return(RCtx *ctx, u32 got, u32 expected) { host.bad_return(ctx, got, expected); }
void rc_budget(RCtx *ctx) { host.budget(ctx); }
#ifdef RC_PAGED
u32 rc_slow_read(RCtx *ctx, u32 a, u32 size) { return host.slow_read(ctx, a, size); }
void rc_slow_write(RCtx *ctx, u32 a, u32 v, u32 size) { host.slow_write(ctx, a, v, size); }
#endif

static int set_hook(u32 addr, RHookFn hook) {
    for (u32 i = 0; i < rc_hook_count; i++) {
        if (rc_hook_addrs[i] == addr) {
            rc_hooks[i] = hook;
            return 1;
        }
    }
    return 0;
}

#ifdef RC_CALL_COUNTS
static RCallCount *count_list;
void rc_count_first(RCallCount *c) { c->next = count_list; count_list = c; }

/* Diagnostic builds only: the functions that have run so far, as (address, calls) pairs in
 * out[0..2*max); returns how many there are (call with max 0 to size the buffer). */
RC_EXPORT u32 rc_call_counts(u32 *out, u32 max) {
    u32 n = 0;
    for (const RCallCount *c = count_list; c; c = c->next, n++) {
        if (n < max) {
            out[2 * n] = c->addr;
            out[2 * n + 1] = c->count;
        }
    }
    return n;
}
#endif

RC_EXPORT int rc_code_init(const RHost *h, RCodeInfo *info) {
    if (!h || h->version != RC_HOST_VERSION || h->ctx_size != sizeof(RCtx)) {
        return 0;
    }
    host = *h;
    if (!info) return 0;
    if (rc_func_count > (1u << 16)) return 0;   /* hash table too small */
    rc_preempt_flag = h->preempt_flag ? h->preempt_flag : &rc_no_preempt;
    build_slots();
    info->table = rc_func_table;
    info->count = rc_func_count;
    info->text_base = rc_text_base;
    info->text_size = rc_text_size;
    info->text_crc32 = rc_text_crc32;
    info->title_id = rc_title_id;
    info->hook_addrs = rc_hook_addrs;
    info->hook_names = rc_hook_names;
    info->hook_count = rc_hook_count;
    info->set_hook = set_hook;
    info->tunables = rc_tunables;
    info->tunable_addrs = rc_tunable_addrs;
    info->tunable_names = rc_tunable_names;
    info->tunable_count = rc_tunable_count;
#ifdef RC_HAS_CODE_CHEATS
    memset(code_dirty_bits, 0, sizeof(code_dirty_bits));
    code_dirty_count = rc_code_any_dirty = 0;
    ++rc_code_epoch; /* invalidate static function watches even on a second init */
    info->code_pages = rc_code_pages;
    info->code_page_count = rc_code_page_count;
    info->set_code_page_dirty = set_code_page_dirty;
#else
    info->code_pages = 0;
    info->code_page_count = 0;
    info->set_code_page_dirty = 0;
#endif
    return 1;
}
