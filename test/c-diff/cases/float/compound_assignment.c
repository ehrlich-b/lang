#include <stdio.h>
int main(void) {
    double d = 10; float f = 2.5f; int i = 7; char c = 100; unsigned long u = 5; short s = 3;
    d += 1.5; d -= 2; d *= 3.25; d /= 7;
    f += d; f -= 1; f *= f; f /= 3;
    i += 1.5; i *= 0.75; i -= 2.9f; i /= 0.5;
    c -= 0.5; u += 1.0f; s *= 2.6;
    printf("%a %a %d %d %lu %d\n", d, f, i, c, u, s);
    return 0;
}
