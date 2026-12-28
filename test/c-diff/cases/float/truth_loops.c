#include <stdio.h>
int main(void) {
    double d = 2.0; int n = 0;
    while (d) { d -= 0.5; n++; }
    for (float f = 1.0f; f; f -= 0.25f) n += 10;
    do { d += 0.5; n += 100; } while (!(d >= 1.0));
    printf("%d %g\n", n, d);
    return 0;
}
