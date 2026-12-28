#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
static int by_value(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }
int main(void) {
    int v[] = {9, 2, 7, 4};
    qsort(v, 4, sizeof v[0], by_value);
    int key = 7, *found = bsearch(&key, v, 4, sizeof v[0], by_value);
    char text[16] = "hello";
    memmove(text + 2, text, 6);
    char *end;
    long n = strtol("  123rest", &end, 10);
    printf("%d %d %ld %s %s %ld %d %c\n", v[0], (int)(found - v), labs(-12L), text, end, n,
           isdigit('5') != 0, toupper('q'));
    srand(7);
    int a = rand(); srand(7);
    printf("%d %d\n", a == rand(), strtoul("ff", NULL, 16) == 255);
    return 0;
}
