// Calls machine code. Blood doesn't allow a call of an address in a package that another repository fetches, so this is C.
#include <stdint.h>
#ifdef __APPLE__
#include <libkern/OSCacheControl.h>
#include <pthread.h>
#endif
#ifdef __x86_64__
#include <cpuid.h>
#endif

typedef void code(uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs);

void blood_wasm_call(uint64_t at, uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs) {
    ((code *)(uintptr_t)at)(context, stack, memory, globals, table, funcs);
}

// What a call needs, for machine code that has none of the store at hand: `Way` in native.blood. The words that differ from
// those of a new call are set each time, see CTX_PC and those after it in wasm/arm64.blood.
struct way {
    uint64_t context[21];
    uint64_t code, stack, memory, globals, table, funcs;
    uint64_t pc, entry, fuel;
    uint64_t call, self;
};
// The link of the outermost function, LINK_OUTER in wasm/store.blood.
#ifdef __aarch64__
#define OUTER UINT64_MAX
#else
#define OUTER 0
#endif
// Calls the function with the arguments in the stack's first slots. Whether it ran to its end; its result is in slot 0 then.
int32_t blood_wasm_go(struct way *w) {
    w->context[0] = w->pc;
    w->context[1] = 0;
    w->context[2] = OUTER;
    w->context[3] = w->fuel;
    w->context[4] = 0;
    w->context[14] = w->entry;
    ((code *)(uintptr_t)w->code)(w->context, (uint64_t *)(uintptr_t)w->stack, (uint8_t *)(uintptr_t)w->memory,
                                 (uint64_t *)(uintptr_t)w->globals, (uint64_t *)(uintptr_t)w->table, (const uint64_t *)(uintptr_t)w->funcs);
    return w->context[4] == 0;
}
// Notes the addresses.
void blood_wasm_way(struct way *w, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs) {
    w->stack = (uint64_t)(uintptr_t)stack;
    w->memory = (uint64_t)(uintptr_t)memory;
    w->globals = (uint64_t)(uintptr_t)globals;
    w->table = (uint64_t)(uintptr_t)table;
    w->funcs = (uint64_t)(uintptr_t)funcs;
    w->call = (uint64_t)(uintptr_t)&blood_wasm_go;
    w->self = (uint64_t)(uintptr_t)w;
}

// Has the context tell where the objects are: from word 17 on, see CTX_HEAP in wasm/arm64.blood.
void blood_wasm_objects(uint64_t *context, uint8_t *heap, uint64_t *starts, const uint32_t *lines, const uint32_t *ids) {
    context[17] = (uint64_t)(uintptr_t)heap;
    context[18] = (uint64_t)(uintptr_t)starts;
    context[19] = (uint64_t)(uintptr_t)lines;
    context[20] = (uint64_t)(uintptr_t)ids;
}

// Whether this x86-64 processor has what the machine code uses: AVX, AVX2, BMI1, BMI2, LZCNT and POPCNT, and whether the system
// keeps the registers of AVX. `__builtin_cpu_supports` says no to all in programs that zig links.
int32_t blood_wasm_enough(void) {
#ifdef __x86_64__
    unsigned a, b, c, d, state, high;
    if (!__get_cpuid(1, &a, &b, &c, &d)) return 0;
    const unsigned first = 1u << 23 | 1u << 27 | 1u << 28;
    if ((c & first) != first) return 0;
    __asm__("xgetbv" : "=a"(state), "=d"(high) : "c"(0));
    if ((state & 6) != 6) return 0;
    if (!__get_cpuid_count(7, 0, &a, &b, &c, &d)) return 0;
    const unsigned second = 1u << 3 | 1u << 5 | 1u << 8;
    if ((b & second) != second) return 0;
    return __get_cpuid(0x80000001, &a, &b, &c, &d) && (c & 1u << 5);
#else
    return 0;
#endif
}

// Whether this thread can execute memory with MAP_JIT (1) or write to it (0). Only macOS has this. It is here so that
// programs link on other systems.
void blood_wasm_protect(int32_t on) {
#ifdef __APPLE__
    pthread_jit_write_protect_np(on);
#else
    (void)on;
#endif
}
// The processor sees the new code.
void blood_wasm_flush(uint64_t at, uint64_t len) {
#ifdef __APPLE__
    sys_icache_invalidate((void *)(uintptr_t)at, len);
#elif defined(__aarch64__)
    __builtin___clear_cache((char *)(uintptr_t)at, (char *)(uintptr_t)(at + len));
#else
    (void)at;
    (void)len;
#endif
}
