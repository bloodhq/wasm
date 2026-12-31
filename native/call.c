// Calls machine code. Blood doesn't allow a call of an address in a package that another repository fetches, so this is C.
#include <stdint.h>
#ifdef __APPLE__
#include <libkern/OSCacheControl.h>
#include <pthread.h>
#endif

typedef void code(uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs);

void blood_wasm_call(uint64_t at, uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs) {
    ((code *)(uintptr_t)at)(context, stack, memory, globals, table, funcs);
}

// Has the context tell where the objects are: from word 17 on, see CTX_HEAP in wasm/arm64.blood.
void blood_wasm_objects(uint64_t *context, uint8_t *heap, uint64_t *starts, const uint32_t *lines, const uint32_t *ids) {
    context[17] = (uint64_t)(uintptr_t)heap;
    context[18] = (uint64_t)(uintptr_t)starts;
    context[19] = (uint64_t)(uintptr_t)lines;
    context[20] = (uint64_t)(uintptr_t)ids;
}

// Only macOS has these two, and `supported` is false elsewhere. They are here so that programs link on other systems.
// Whether this thread can execute memory with MAP_JIT (1) or write to it (0).
void blood_wasm_protect(int32_t on) {
#ifdef __APPLE__
    pthread_jit_write_protect_np(on);
#else
    (void)on;
#endif
}
void blood_wasm_flush(uint64_t at, uint64_t len) {
#ifdef __APPLE__
    sys_icache_invalidate((void *)(uintptr_t)at, len);
#else
    (void)at;
    (void)len;
#endif
}
