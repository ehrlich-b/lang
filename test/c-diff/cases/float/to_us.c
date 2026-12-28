#include <stdio.h>
int main(void) {
    double v[] = {-0.5, 65535.9};
    for (int k = 0; k < 2; k++) {
        unsigned short x = v[k]; unsigned short y = (unsigned short)v[k]; unsigned short z; z = v[k];
        printf("%d %d %d\n", x, y, z);
    }
    float w = 65535.9f; unsigned short q = w;
    printf("%d %d\n", q, (unsigned short)w);
    return 0;
}
