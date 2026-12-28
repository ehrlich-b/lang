#include <stdio.h>
int main(void) {
    double v[] = {-0.9, 0.0, 1.5, 255.9};
    for (int k = 0; k < 4; k++) {
        unsigned char x = v[k]; unsigned char y = (unsigned char)v[k]; unsigned char z; z = v[k];
        printf("%d %d %d\n", x, y, z);
    }
    float w = 0.0f; unsigned char q = w;
    printf("%d %d\n", q, (unsigned char)w);
    return 0;
}
