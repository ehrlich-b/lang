#include <stdio.h>
int main(void) {
    double z = -0.0, h = 0.5, p = 0.0; float g = -0.0f, t = 1e-45f;
    printf("%d %d %d %d %d\n", !z, !h, !g, !t, !p);
    printf("%d %d %d %d\n", z && 1, h && t, g || p, z || h);
    printf("%d %d %d\n", z ? 1 : 2, h ? 1 : 2, g ? 1 : 2);
    if (z) puts("z"); else puts("not z");
    if (h) puts("h");
    return 0;
}
