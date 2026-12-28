#include <stdio.h>
int main(void) {
    double v[] = {-2147483648.9, -1.5, -0.9, 1.999999, 2147483647.0};
    for (int k = 0; k < 5; k++) {
        int x = v[k]; int y = (int)v[k]; int z; z = v[k];
        printf("%d %d %d\n", x, y, z);
    }
    float w = -1.5f; int q = w;
    printf("%d %d\n", q, (int)w);
    return 0;
}
