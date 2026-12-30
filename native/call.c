// Calls machine code. Blood doesn't allow a call of an address in a package that another repository fetches, so this is C.
#include <stdint.h>

typedef void code(uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs);

void blood_wasm_call(uint64_t at, uint64_t *context, uint64_t *stack, uint8_t *memory, uint64_t *globals, uint64_t *table, const uint64_t *funcs) {
    ((code *)(uintptr_t)at)(context, stack, memory, globals, table, funcs);
}
