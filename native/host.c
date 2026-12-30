// Executable memory. It is never writable and executable at once: on Macs a thread has it as one or the other, elsewhere
// all have it to write to until it is sealed.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

#ifdef __APPLE__
#include <libkern/OSCacheControl.h>
#include <pthread.h>
#elif defined(__linux__) && defined(__aarch64__)
#include <linux/membarrier.h>
#include <sys/syscall.h>
#include <unistd.h>
#ifdef __ANDROID__
#include <android/api-level.h>
#endif

// Another thread may run the code. Its processor may have started on instructions that were at the same address before, and
// drops them here. Where the kernel can't do this, the change of the pages' rights has to be enough.
static void refresh_threads(void) {
#ifdef __ANDROID__
    // Before Android 10 an app that asks for this is killed.
    if (android_get_device_api_level() < 29) return;
#endif
    if (syscall(__NR_membarrier, MEMBARRIER_CMD_REGISTER_PRIVATE_EXPEDITED_SYNC_CORE, 0, 0) == 0)
        syscall(__NR_membarrier, MEMBARRIER_CMD_PRIVATE_EXPEDITED_SYNC_CORE, 0, 0);
}
#endif

// What `native.ARM64` and the like say.
int32_t wasm_native_processor(void) {
#if defined(__aarch64__)
    return 1;
#elif defined(__x86_64__)
    return 2;
#else
    return 0;
#endif
}

// What an x86-64 processor has, as `wasm.HAS_SSE41` and the like say.
uint32_t wasm_native_has(void) {
#if defined(__x86_64__)
    __builtin_cpu_init();
    return (__builtin_cpu_supports("sse4.1") ? 1 : 0) | (__builtin_cpu_supports("popcnt") ? 2 : 0) |
           (__builtin_cpu_supports("lzcnt") ? 4 : 0) | (__builtin_cpu_supports("bmi") ? 8 : 0) |
           (__builtin_cpu_supports("bmi2") ? 16 : 0);
#else
    return 0;
#endif
}

#if defined(__linux__) && !defined(__ANDROID__) && (defined(__x86_64__) || defined(__aarch64__))
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <ucontext.h>
#include <unistd.h>

// As wasm.ROOM.
#define ROOM 0x200010000ull

// Not on Android: its allocators may keep a memory that was given back, and with it the protection.
static _Atomic int64_t lead = -2;
// How many bytes `calloc` leaves from one after which a page starts, for something as large as a memory's address space. -1 if
// that isn't always the same, or if there isn't that much.
int64_t wasm_native_lead(void) {
    int64_t known = atomic_load(&lead);
    if (known != -2) return known;
    uint64_t mask = (uint64_t)sysconf(_SC_PAGESIZE) - 1;
    char *p = calloc(1, ROOM);
    known = p ? (int64_t)(-(uint64_t)p & mask) : -1;
    free(p);
    // Twice, as the allocator of musl, which moves what it gives by a few bytes each time, may have the same by chance.
    for (int i = 0; i < 2 && known >= 0; i++) {
        p = calloc(1, ROOM + known);
        if (!p || (((uint64_t)p + known) & mask) != 0) known = -1;
        free(p);
    }
    atomic_store(&lead, known);
    return known;
}
int32_t wasm_native_guards(void) { return wasm_native_lead() >= 0; }

// The machine code without checks that this thread is in, and its list: where each load and store is that may fail, and where
// to go then.
static _Thread_local struct {
    uint64_t at, size, memory, listed;
    const uint32_t (*list)[2];
} running;
static struct sigaction before;

static void on_fault(int signal, siginfo_t *info, void *context) {
#ifdef __x86_64__
    greg_t *pc = &((ucontext_t *)context)->uc_mcontext.gregs[REG_RIP];
    const uint64_t unit = 1;
#else
    __typeof__(((ucontext_t *)0)->uc_mcontext.pc) *pc = &((ucontext_t *)context)->uc_mcontext.pc;
    const uint64_t unit = 4;
#endif
    uint64_t from = (uint64_t)*pc - running.at;
    if (info->si_code > 0 && from < running.size && (uint64_t)info->si_addr - running.memory < ROOM) {
        uint64_t low = 0, high = running.listed;
        while (low < high) {
            uint64_t middle = (low + high) / 2;
            if (running.list[middle][0] * unit < from) low = middle + 1; else high = middle;
        }
        if (low < running.listed && running.list[low][0] * unit == from) {
            *pc = running.at + running.list[low][1] * unit;
            return;
        }
    }
    if (!(before.sa_flags & SA_RESETHAND)) {
        if (before.sa_flags & SA_SIGINFO) { before.sa_sigaction(signal, info, context); return; }
        if (before.sa_handler != SIG_DFL && before.sa_handler != SIG_IGN) { before.sa_handler(signal); return; }
    }
    // The handler there was gets it when the instruction fails again. One that was sent doesn't come again by itself.
    sigaction(signal, &before, 0);
    if (info->si_code <= 0) raise(signal);
}
static int32_t caught;
static void catch_once(void) {
    struct sigaction new = {0};
    new.sa_sigaction = on_fault;
    new.sa_flags = SA_SIGINFO | SA_ONSTACK;
    if (sigaction(SIGSEGV, 0, &before) != 0) return;
    new.sa_mask = before.sa_mask;
    caught = sigaction(SIGSEGV, &new, 0) == 0;
}
// Has the handler installed, once for the process. 1 if it is there.
int32_t wasm_native_catch_faults(void) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, catch_once);
    return caught;
}
// Calls machine code without checks.
void wasm_native_run(uint64_t at, uint64_t size, uint64_t list, uint64_t listed, uint64_t entry, void *context, void *stack, void *memory, void *globals, void *table, const void *funcs) {
    running.at = at;
    running.memory = (uint64_t)memory;
    running.listed = listed;
    running.list = (const uint32_t (*)[2])list;
    running.size = size;
    atomic_signal_fence(memory_order_seq_cst);
    ((void (*)(void *, void *, void *, void *, void *, const void *))entry)(context, stack, memory, globals, table, funcs);
    atomic_signal_fence(memory_order_seq_cst);
    running.size = 0;
}
#else
// Whether the handler of `native.FAULT` works here.
int32_t wasm_native_guards(void) {
#if defined(__APPLE__) && defined(__aarch64__)
    return 1;
#else
    return 0;
#endif
}
int64_t wasm_native_lead(void) { return 0; }
int32_t wasm_native_catch_faults(void) { return -1; }
void wasm_native_run(uint64_t at, uint64_t size, uint64_t list, uint64_t listed, uint64_t entry, void *context, void *stack, void *memory, void *globals, void *table, const void *funcs) {}
#endif
uint64_t wasm_native_address(void *of) { return (uint64_t)of; }
void wasm_native_read(void *to, uint64_t from, uint64_t len) { memcpy(to, (const void *)from, len); }

// 0 if there is none.
uint64_t wasm_native_map(uint64_t len) {
#ifdef __APPLE__
    void *p = mmap(0, len, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    if (p != MAP_FAILED) pthread_jit_write_protect_np(0);
#else
    void *p = mmap(0, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
#endif
    return p == MAP_FAILED ? 0 : (uint64_t)p;
}

void wasm_native_copy(uint64_t to, const void *from, uint64_t len) { memcpy((void *)to, from, len); }

// From now on it can be called and not written to. 1 if that isn't allowed.
int32_t wasm_native_seal(uint64_t at, uint64_t len) {
#ifdef __APPLE__
    pthread_jit_write_protect_np(1);
    sys_icache_invalidate((void *)at, len);
    return 0;
#else
    __builtin___clear_cache((char *)at, (char *)at + len);
    if (mprotect((void *)at, len, PROT_READ | PROT_EXEC) != 0) return 1;
#ifdef __aarch64__
    refresh_threads();
#endif
    return 0;
#endif
}

void wasm_native_unmap(uint64_t at, uint64_t len) { munmap((void *)at, len); }
