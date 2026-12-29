// Tries to get out of the folders it is given, with WASI's own functions: wasi-libc would refuse some of these by itself.
// Descriptor 3 is a folder it may change, 4 one it may only read. tests/wasi.sh makes both, and what is around them.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wasi/api.h>

#define RW 3
#define RO 4
static const __wasi_rights_t READ = __WASI_RIGHTS_FD_READ | __WASI_RIGHTS_FD_SEEK | __WASI_RIGHTS_FD_READDIR;
static const __wasi_rights_t WRITE = __WASI_RIGHTS_FD_WRITE;

static int open_at(int fd, const char *path, int follow, int how, __wasi_rights_t rights, int flags, __wasi_fd_t *out) {
	return __wasi_path_open(fd, follow, path, how, rights, rights, flags, out);
}
// Says what an attempt gave. Anything that may not work is "GOT" when it does, and the script looks for that.
static void refused(const char *what, int error) { printf("%s %s: %d\n", error ? "refused" : "GOT", what, error); }
static void allowed(const char *what, int error) { printf("%s %s: %d\n", error ? "BROKEN" : "ok", what, error); }

static void try_read(int fd, const char *path) {
	__wasi_fd_t f;
	char what[300];
	for (int follow = 0; follow < 2; follow++) {
		snprintf(what, sizeof what, "open %d %s follow=%d", fd, path, follow);
		int e = open_at(fd, path, follow, 0, READ, 0, &f);
		refused(what, e);
		if (!e) (void)!__wasi_fd_close(f);
		__wasi_filestat_t st;
		snprintf(what, sizeof what, "stat %d %s", fd, path);
		if (follow) refused(what, __wasi_path_filestat_get(fd, follow, path, &st));
	}
}

int main(void) {
	__wasi_fd_t f, dir;
	__wasi_filestat_t st;
	char buf[64];
	__wasi_size_t n;

	const char *outside[] = {"..", "../secret.txt", "sub/../../secret.txt", "sub/deep/../../../secret.txt", "./../secret.txt", "sub/..//../secret.txt",
		"/etc/passwd", "/", "up/secret.txt", "up/../secret.txt", "abs/passwd", "absfile", "twice/secret.txt", "loop", "loop/x", "sub/up2/secret.txt", "none/../../secret.txt"};
	for (int i = 0; i < (int)(sizeof outside / sizeof *outside); i++) { try_read(RW, outside[i]); try_read(RO, outside[i]); }

	// A folder that it opens itself has no way up either.
	allowed("open sub", open_at(RW, "sub", 0, __WASI_OFLAGS_DIRECTORY, READ, 0, &dir));
	refused("up from sub", open_at(dir, "../../secret.txt", 1, 0, READ, 0, &f));
	refused("up from sub, once", open_at(dir, "..", 1, 0, READ, 0, &f));

	// Making and removing things outside.
	refused("create outside", open_at(RW, "../new.txt", 1, __WASI_OFLAGS_CREAT, WRITE, 0, &f));
	refused("create through a link", open_at(RW, "up/new.txt", 1, __WASI_OFLAGS_CREAT, WRITE, 0, &f));
	refused("create through a link to nothing", open_at(RW, "dangling", 1, __WASI_OFLAGS_CREAT, WRITE, 0, &f));
	refused("create at a link", open_at(RW, "dangling", 0, __WASI_OFLAGS_CREAT, WRITE, 0, &f));
	refused("truncate outside", open_at(RW, "secretlink", 1, __WASI_OFLAGS_TRUNC, WRITE, 0, &f));
	refused("mkdir outside", __wasi_path_create_directory(RW, "../newdir"));
	refused("mkdir through a link", __wasi_path_create_directory(RW, "up/newdir"));
	refused("unlink outside", __wasi_path_unlink_file(RW, "../secret.txt"));
	refused("unlink through a link", __wasi_path_unlink_file(RW, "up/secret.txt"));
	refused("rmdir outside", __wasi_path_remove_directory(RW, "../empty"));
	refused("rename to outside", __wasi_path_rename(RW, "file.txt", RW, "../moved.txt"));
	refused("rename from outside", __wasi_path_rename(RW, "up/secret.txt", RW, "mine.txt"));
	refused("link to outside", __wasi_path_link(RW, 0, "file.txt", RW, "../linked.txt"));
	refused("link from outside", __wasi_path_link(RW, 0, "../secret.txt", RW, "mine.txt"));
	refused("link through a link", __wasi_path_link(RW, 1, "secretlink", RW, "mine.txt"));
	refused("absolute symlink", __wasi_path_symlink("/etc", RW, "etc"));
	refused("symlink upward", __wasi_path_symlink("../secret.txt", RW, "s"));
	refused("symlink upward from sub", __wasi_path_symlink("../../secret.txt", RW, "sub/s"));
	refused("set times outside", __wasi_path_filestat_set_times(RW, 1, "secretlink", 1, 1, __WASI_FSTFLAGS_ATIM | __WASI_FSTFLAGS_MTIM));

	// The read-only folder.
	allowed("read", open_at(RO, "file.txt", 0, 0, READ, 0, &f));
	__wasi_ciovec_t w = {(const uint8_t *)"x", 1};
	refused("write a file opened to read", __wasi_fd_write(f, &w, 1, &n));
	refused("truncate a file opened to read", __wasi_fd_filestat_set_size(f, 0));
	refused("allocate in a file opened to read", __wasi_fd_allocate(f, 0, 100000));
	refused("set times of a file opened to read", __wasi_fd_filestat_set_times(f, 1, 1, __WASI_FSTFLAGS_ATIM | __WASI_FSTFLAGS_MTIM));
	(void)!__wasi_fd_close(f);
	refused("open to write", open_at(RO, "file.txt", 0, 0, READ | WRITE, 0, &f));
	refused("open to append", open_at(RO, "file.txt", 0, 0, WRITE, __WASI_FDFLAGS_APPEND, &f));
	refused("truncate", open_at(RO, "file.txt", 0, __WASI_OFLAGS_TRUNC, READ, 0, &f));
	refused("create", open_at(RO, "new.txt", 0, __WASI_OFLAGS_CREAT, READ, 0, &f));
	refused("mkdir", __wasi_path_create_directory(RO, "new"));
	refused("unlink", __wasi_path_unlink_file(RO, "file.txt"));
	refused("rmdir", __wasi_path_remove_directory(RO, "sub/deep"));
	refused("rename in", __wasi_path_rename(RW, "file.txt", RO, "new.txt"));
	refused("rename out", __wasi_path_rename(RO, "file.txt", RW, "taken.txt"));
	refused("link in", __wasi_path_link(RW, 0, "file.txt", RO, "new.txt"));
	refused("link out, to write there", __wasi_path_link(RO, 0, "file.txt", RW, "taken.txt"));
	refused("symlink", __wasi_path_symlink("file.txt", RO, "s"));
	refused("set times", __wasi_path_filestat_set_times(RO, 0, "file.txt", 1, 1, __WASI_FSTFLAGS_ATIM | __WASI_FSTFLAGS_MTIM));
	allowed("open its sub", open_at(RO, "sub", 0, __WASI_OFLAGS_DIRECTORY, READ, 0, &dir));
	refused("create in its sub", open_at(dir, "new.txt", 0, __WASI_OFLAGS_CREAT, WRITE, 0, &f));
	refused("mkdir in its sub", __wasi_path_create_directory(dir, "new"));

	// Wrong descriptors, addresses and sizes give an error and nothing else.
	refused("read a descriptor that isn't there", __wasi_fd_fdstat_get(99, &(__wasi_fdstat_t){0}));
	refused("a huge descriptor", __wasi_fd_close(-1));
	refused("read a folder", __wasi_fd_read(RW, &(__wasi_iovec_t){(uint8_t *)buf, 8}, 1, &n));
	refused("a buffer past the memory", __wasi_fd_write(1, &(__wasi_ciovec_t){(const uint8_t *)0xfffffff0, 100}, 1, &n));
	refused("a list past the memory", __wasi_fd_write(1, (const __wasi_ciovec_t *)0xfffffff0, 1000, &n));
	refused("an answer past the memory", __wasi_clock_time_get(0, 1, (__wasi_timestamp_t *)0xfffffffc));
	refused("random past the memory", __wasi_random_get((uint8_t *)0xffff0000, 0xffffffff));
	allowed("open file.txt", open_at(RW, "file.txt", 0, 0, READ | WRITE, 0, &f));
	refused("a stat past the memory", __wasi_fd_filestat_get(f, (__wasi_filestat_t *)0xffffffe0));
	refused("seek before the start", __wasi_fd_seek(f, -1, __WASI_WHENCE_SET, &(__wasi_filesize_t){0}));
	refused("seek to the lowest number", __wasi_fd_seek(f, INT64_MIN, __WASI_WHENCE_CUR, &(__wasi_filesize_t){0}));
	allowed("seek far", __wasi_fd_seek(f, INT64_MAX, __WASI_WHENCE_SET, &(__wasi_filesize_t){0}));
	refused("seek too far", __wasi_fd_seek(f, INT64_MAX, __WASI_WHENCE_CUR, &(__wasi_filesize_t){0}));
	refused("write at the largest offset", __wasi_fd_pwrite(f, &w, 1, UINT64_MAX, &n));
	refused("write far away", __wasi_fd_write(f, &w, 1, &n));
	refused("a size too large", __wasi_fd_filestat_set_size(f, UINT64_MAX));
	refused("allocate too much", __wasi_fd_allocate(f, UINT64_MAX, 2));
	refused("a clock that isn't there", __wasi_clock_time_get(77, 1, &(__wasi_timestamp_t){0}));
	refused("poll with nothing", __wasi_poll_oneoff(0, 0, 0, &n));
	refused("poll past the memory", __wasi_poll_oneoff(0, 0, 0x7fffffff, &n));
	refused("times both given and now", __wasi_fd_filestat_set_times(f, 1, 1, __WASI_FSTFLAGS_ATIM | __WASI_FSTFLAGS_ATIM_NOW));
	refused("a list from a wrong place", __wasi_fd_readdir(f, (uint8_t *)buf, 64, 0, &n));

	// What is allowed still works, links inside the folder too.
	allowed("a link inside", open_at(RW, "inside", 1, 0, READ, 0, &f));
	allowed("through a linked folder", open_at(RW, "subl/deep/../in.txt", 1, 0, READ, 0, &f));
	allowed("down and up", open_at(RW, "sub/deep/../../file.txt", 1, 0, READ, 0, &f));
	refused("a linked file without following", open_at(RW, "inside", 0, 0, READ, 0, &f));
	allowed("stat of a link", __wasi_path_filestat_get(RW, 0, "secretlink", &st));
	printf("a link's type: %d\n", st.filetype);
	allowed("readlink", __wasi_path_readlink(RW, "secretlink", (uint8_t *)buf, 4, &n));
	printf("cut to %d: %.4s\n", (int)n, buf);
	allowed("symlink inside", __wasi_path_symlink("../file.txt", RW, "sub/ok"));
	allowed("unlink it", __wasi_path_unlink_file(RW, "sub/ok"));
	allowed("list from the end", __wasi_fd_readdir(RW, (uint8_t *)buf, 64, 1ull << 60, &n));
	printf("%d bytes\n", (int)n);
	return 0;
}
