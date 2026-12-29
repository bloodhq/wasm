// Opens d/x.txt again and again, while tests/wasi.sh swaps d between a folder and a link to one outside. It may find the
// file inside or nothing, never the one outside.
#include <stdio.h>
#include <string.h>

int main(void) {
	int inside = 0, outside = 0, none = 0;
	for (int i = 0; i < 20000; i++) {
		char line[32] = "";
		FILE *f = fopen("/work/d/x.txt", "r");
		if (!f) { none++; continue; }
		if (fgets(line, sizeof line, f)) { if (strstr(line, "inside")) inside++; else outside++; }
		fclose(f);
	}
	fprintf(stderr, "%d inside, %d refused\n", inside, none);
	printf(outside ? "GOT %d outside\n" : "%d outside\n", outside);
	return inside == 0 || none == 0; // the swapping has to show, or this proved nothing
}
