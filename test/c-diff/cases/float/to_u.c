#include <stdio.h>
int main(void) {
    double v[] = {-0.9, 0.0, 2147483648.5, 4294967295.0};
    for (int k = 0; k < 4; k++) {
        unsigned x = v[k]; unsigned y = (unsigned)v[k]; unsigned z; z = v[k];
        printf("%u %u %u\n", x, y, z);
    }
    float w = 0.0f; unsigned q = w;
    printf("%u %u\n", q, (unsigned)w);
    return 0;
}
