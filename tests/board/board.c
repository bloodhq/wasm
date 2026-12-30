// What a whiteboard plugin does for each pointer event: find the shape under it, move the selection, snap it to the
// others, and write a list of what is in view. 5,000 shapes; one `run` is 20 events.
#include <stdint.h>

#ifdef __wasm__
__attribute__((import_module("bench"), import_name("start"))) void bench_start(void);
__attribute__((import_module("bench"), import_name("end"))) void bench_end(void);
#else
void bench_start(void); void bench_end(void);
#endif
#define N 5000
typedef struct { float x, y, w, h, c, s; uint32_t kind, ink, sel; } Shape;
static Shape shapes[N]; static float out[N * 8]; volatile uint32_t sum;
static uint32_t seed;
static float rnd(float m) { seed = seed * 1664525u + 1013904223u; return (float)(seed >> 8) / 16777216.0f * m; }
static void init(void) {
  seed = 7;
  for (int i = 0; i < N; i++) { float t = rnd(1.0f) - 0.5f; float k = 1.0f / __builtin_sqrtf(1 + t * t);
    float x = rnd(8000); float y = rnd(6000); float w = 20 + rnd(200); float h = 20 + rnd(120);
    shapes[i] = (Shape){ x, y, w, h, k, t * k, i % 5, i * 2654435761u, i % 100 == 0 }; } }
static int hit(float px, float py) {
  for (int i = N - 1; i >= 0; i--) { Shape *a = &shapes[i]; float dx = px - (a->x + a->w * .5f), dy = py - (a->y + a->h * .5f);
    float lx = dx * a->c + dy * a->s, ly = dy * a->c - dx * a->s, hw = a->w * .5f, hh = a->h * .5f;
    if (a->kind == 1) { if (lx * lx / (hw * hw) + ly * ly / (hh * hh) <= 1) return i; }
    else if (__builtin_fabsf(lx) <= hw && __builtin_fabsf(ly) <= hh) return i; }
  return -1; }
static uint32_t event(float px, float py, float dx, float dy) {
  int h = hit(px, py); float bx = 1e9f, best = 6, snap = 0;
  for (int i = 0; i < N; i++) if (shapes[i].sel) { shapes[i].x += dx; shapes[i].y += dy; if (shapes[i].x < bx) bx = shapes[i].x; }
  for (int i = 0; i < N; i++) { if (shapes[i].sel) continue; float d = shapes[i].x - bx, a = __builtin_fabsf(d); if (a < best) { best = a; snap = d; } }
  uint32_t n = 0; float vx = px - 800, vy = py - 500;
  for (int i = 0; i < N; i++) { Shape *a = &shapes[i]; float x = a->x + (a->sel ? snap : 0) - vx, y = a->y - vy;
    if (x > 1600 || y > 1000 || x + a->w < 0 || y + a->h < 0) continue;
    float *o = &out[n++ * 8]; o[0] = x; o[1] = y; o[2] = a->w; o[3] = a->h; o[4] = a->c; o[5] = a->s; o[6] = (float)a->kind; o[7] = i == h; }
  return n * 31 + (uint32_t)(h + 1) + (uint32_t)(int32_t)(snap * 64); }
#ifdef __wasm__
__attribute__((export_name("_start")))
#endif
void start_(void) { init(); }
#ifdef __wasm__
__attribute__((export_name("run")))
#endif
void run(void) {
  init(); uint32_t k = 0; bench_start();
  for (int e = 0; e < 20; e++) k = k * 33 + event(1000 + e * 300, 800 + e * 220, 3, 2);
  bench_end(); sum = k;
#ifdef WANT
  if (k != WANT) __builtin_trap();
#endif
}
