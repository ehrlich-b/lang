#include <stdio.h>
int main(void) {
    double v[] = {-128.9, -1.5, -0.9, 0.0, 0.9, 1.5, 127.9};
    for (int k = 0; k < 7; k++) {
        signed char x = v[k]; signed char y = (signed char)v[k]; signed char z; z = v[k];
        printf("%d %d %d\n", x, y, z);
    }
    float w = -1.5f; signed char q = w;
    printf("%d %d\n", q, (signed char)w);
    return 0;
}
