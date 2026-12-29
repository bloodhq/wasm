// Small programs to measure with: speed.wasm NAME COUNT. Each prints a number that shows it did the work.
// With a third argument it does the work once more for each line that it reads, so that warm.py can leave out loading.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Calls.
static __attribute__((noinline)) int fib(int n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }

// Bytes in memory, in nested loops.
static uint32_t sieve(int rounds) {
	static uint8_t composite[1 << 20];
	uint32_t found = 0;
	while (rounds--) {
		memset(composite, 0, sizeof composite);
		for (uint32_t i = 2; i < sizeof composite; i++) {
			if (composite[i]) continue;
			found++;
			for (uint32_t j = i * 2; j < sizeof composite; j += i) composite[j] = 1;
		}
	}
	return found;
}

// Doubles.
static uint32_t matrix(int rounds) {
	enum { N = 100 };
	static double a[N][N], b[N][N], c[N][N];
	for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) { a[i][j] = i + j; b[i][j] = i - j; }
	while (rounds--)
		for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) {
			double s = 0;
			for (int k = 0; k < N; k++) s += a[i][k] * b[k][j];
			c[i][j] = s + rounds;
		}
	return (uint32_t)(int64_t)c[7][9];
}

// Rotations and additions of 32-bit numbers: SHA-256.
static uint32_t sha(int blocks) {
	static const uint32_t K[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
	uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19}, w[64];
#define R(x, n) ((x) >> (n) | (x) << (32 - (n)))
	for (int b = 0; b < blocks; b++) {
		for (int i = 0; i < 16; i++) w[i] = b * 16 + i;
		for (int i = 16; i < 64; i++) w[i] = w[i - 16] + (R(w[i - 15], 7) ^ R(w[i - 15], 18) ^ w[i - 15] >> 3) + w[i - 7] + (R(w[i - 2], 17) ^ R(w[i - 2], 19) ^ w[i - 2] >> 10);
		uint32_t s[8];
		memcpy(s, h, sizeof s);
		for (int i = 0; i < 64; i++) {
			uint32_t t = s[7] + (R(s[4], 6) ^ R(s[4], 11) ^ R(s[4], 25)) + ((s[4] & s[5]) ^ (~s[4] & s[6])) + K[i] + w[i];
			uint32_t u = (R(s[0], 2) ^ R(s[0], 13) ^ R(s[0], 22)) + ((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]));
			memmove(s + 1, s, 28);
			s[4] += t;
			s[0] = t + u;
		}
		for (int i = 0; i < 8; i++) h[i] += s[i];
	}
	return h[0];
}

#ifdef WITH_SQLITE
#include "sqlite3.h"
static uint32_t sqlite(int rows) {
	sqlite3 *db;
	sqlite3_stmt *q;
	char sql[200];
	if (sqlite3_open(":memory:", &db)) return 0;
	sqlite3_exec(db, "create table t (id integer primary key, a int, b text); create index i on t (b); begin", 0, 0, 0);
	for (int i = 0; i < rows; i++) {
		snprintf(sql, sizeof sql, "insert into t (a, b) values (%d, 'row %d')", i * 7 % 1000, i * 31 % rows);
		if (sqlite3_exec(db, sql, 0, 0, 0)) return 0;
	}
	sqlite3_exec(db, "commit", 0, 0, 0);
	sqlite3_prepare_v2(db, "select sum(x.a * length(y.b)) from t x join t y on y.b = 'row ' || x.id group by x.a % 10 order by 1 desc", -1, &q, 0);
	uint32_t sum = 0;
	while (sqlite3_step(q) == SQLITE_ROW) sum = sum * 31 + (uint32_t)sqlite3_column_int64(q, 0);
	sqlite3_finalize(q);
	sqlite3_close(db);
	return sum;
}
#endif

static uint32_t work(const char *what, int n) {
	if (!strcmp(what, "calls")) return fib(n);
	if (!strcmp(what, "sieve")) return sieve(n);
	if (!strcmp(what, "matrix")) return matrix(n);
	if (!strcmp(what, "sha256")) return sha(n);
#ifdef WITH_SQLITE
	if (!strcmp(what, "sqlite")) return sqlite(n);
#endif
	return 0;
}

int main(int argc, char **argv) {
	const char *what = argc > 2 ? argv[1] : "";
	int n = argc > 2 ? atoi(argv[2]) : 0;
	char line[8];
	do {
		printf("%u\n", work(what, n));
		fflush(stdout);
	} while (argc > 3 && fgets(line, sizeof line, stdin));
	return 0;
}
