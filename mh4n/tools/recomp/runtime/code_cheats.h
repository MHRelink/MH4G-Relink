/* Optional generated-code bridge for instruction-writing cheats. Page numbers, rather
 * than game addresses, keep this independent of the selected game/version. */
#ifndef RC_CODE_CHEATS_H
#define RC_CODE_CHEATS_H

#if defined(RC_NATIVE) && !defined(RC_DISABLE_CODE_CHEATS)
#define RC_HAS_CODE_CHEATS 1
typedef struct {
    u64 epoch;
    u32 dirty;
    const u32 *pages;
    u32 count;
} RCodeWatch;
typedef struct { u32 addr, size; const u8 *original; } RCodeSpan;
extern u64 rc_code_epoch;
extern u32 rc_code_any_dirty;
u32 rc_code_watch_refresh(RCodeWatch *watch);
void rc_code_resume(RCtx *ctx, u32 pc, u32 return_pc, u32 return_sp, u32 flags,
                    const u32 *local_targets, u32 local_count,
                    const RCodeLink *link_calls, u32 link_count);
RC_INLINE u32 rc_code_watch_dirty(RCodeWatch *watch) {
    if (!rc_code_any_dirty) return 0;
    return watch->epoch == rc_code_epoch ? watch->dirty : rc_code_watch_refresh(watch);
}
RC_INLINE u32 rc_code_hook_changed(RCtx *ctx, const RCodeSpan *spans, u32 count) {
    for (u32 i = 0; i < count; ++i)
        if (memcmp(ctx->mem + spans[i].addr, spans[i].original, spans[i].size)) return 1;
    return 0;
}
#define RC_CODE_WATCH(id, ...) \
    static const u32 rc_watch_pages_##id[] = { __VA_ARGS__ }; \
    static RCodeWatch rc_watch_##id = {0, 0, rc_watch_pages_##id, \
        sizeof(rc_watch_pages_##id) / sizeof(u32)}
#define RC_CODE_TARGETS(id, ...) static const u32 rc_targets_##id[] = { __VA_ARGS__ }
#define RC_CODE_LINKS(id, ...) static const RCodeLink rc_links_##id[] = { __VA_ARGS__ }
#define RC_CODE_ORIGINAL(id, ...) static const u8 rc_original_##id[] = { __VA_ARGS__ }
#define RC_CODE_SPANS(id, ...) static const RCodeSpan rc_spans_##id[] = { __VA_ARGS__ }
#ifdef RC_NATIVE_DETERMINISTIC
#define RC_CODE_REFUND(n) (ctx->budget += (n))
#else
#define RC_CODE_REFUND(n) ((void)0)
#endif
#define RC_CODE_GUARD(id, pc, ret, sp, flags, targets, count, links, link_count, credit) do { \
    if (__builtin_expect(rc_code_watch_dirty(&rc_watch_##id), 0)) { \
        RC_FLUSH(); RC_CODE_REFUND(credit); \
        rc_code_resume(ctx, (pc), (ret), (sp), (flags), (targets), (count), (links), (link_count)); return; \
    } \
} while (0)
#define RC_CODE_HOOK_GUARD(id, pc, ret, sp, flags, targets, count, links, link_count, spans) do { \
    if (__builtin_expect(rc_code_watch_dirty(&rc_watch_##id), 0) && \
            rc_code_hook_changed(ctx, rc_spans_##id, (spans))) { \
        rc_code_resume(ctx, (pc), (ret), (sp), (flags), (targets), (count), (links), (link_count)); return; \
    } \
} while (0)
#endif
#endif
