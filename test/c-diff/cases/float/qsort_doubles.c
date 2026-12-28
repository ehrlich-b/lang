#include <stdio.h>
#include <stdlib.h>
static int cmp(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y) - (x < y); }
int main(void) {
    double v[] = {3.5, -1, 2.25, 0, -7.5, 9};
    qsort(v, 6, sizeof v[0], cmp);
    for (int i = 0; i < 6; i++) printf("%g ", v[i]);
    puts("");
    return 0;
}
