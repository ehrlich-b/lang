#include <stdio.h>
struct point { int x, y; double w[4]; };
int main(void) {
    double s = 0;
    for (int i = 0; i < 300000; i++) {
        struct point p = {i, 2, {0.5}};
        s += p.x + p.y + p.w[0] + p.w[3];
    }
    printf("%.1f\n", s);
    return 0;
}
