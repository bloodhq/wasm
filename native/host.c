// Executable memory. It is never writable and executable at once: on Macs a thread has it as one or the other, elsewhere
// all have it to write to until it is sealed.
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <stdint.h>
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

// Whether the handler of `native.FAULT` works here.
int32_t wasm_native_guards(void) {
#if defined(__APPLE__) && defined(__aarch64__)
    return 1;
#else
    return 0;
#endif
}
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
