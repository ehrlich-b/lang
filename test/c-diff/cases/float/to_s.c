#include <stdio.h>
int main(void) {
    double v[] = {-32768.9, -1.5, 32767.9};
    for (int k = 0; k < 3; k++) {
        short x = v[k]; short y = (short)v[k]; short z; z = v[k];
        printf("%d %d %d\n", x, y, z);
    }
    float w = -1.5f; short q = w;
    printf("%d %d\n", q, (short)w);
    return 0;
}
