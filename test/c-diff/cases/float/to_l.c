#include <stdio.h>
int main(void) {
    double v[] = {-9223372036854775808.0, -1.5, 4294967296.5, 9223372036854774784.0};
    for (int k = 0; k < 4; k++) {
        long x = v[k]; long y = (long)v[k]; long z; z = v[k];
        printf("%ld %ld %ld\n", x, y, z);
    }
    float w = -1.5f; long q = w;
    printf("%ld %ld\n", q, (long)w);
    return 0;
}
