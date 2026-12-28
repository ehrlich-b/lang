#include <stdio.h>
int main(void) {
    double v[] = {-0.9, 0.0, 9223372036854775807.0, 9223372036854777856.0, 18446744073709549568.0};
    for (int k = 0; k < 5; k++) {
        unsigned long x = v[k]; unsigned long y = (unsigned long)v[k]; unsigned long z; z = v[k];
        printf("%lu %lu %lu\n", x, y, z);
    }
    float w = 0.0f; unsigned long q = w;
    printf("%lu %lu\n", q, (unsigned long)w);
    return 0;
}
