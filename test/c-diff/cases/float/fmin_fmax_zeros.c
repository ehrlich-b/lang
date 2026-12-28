#include <math.h>
#include <stdio.h>
int main(void) {
    volatile double c = 0.0, d = -0.0;
    volatile float a = 0.0f, b = -0.0f;
    /* Both orders must give zero. C leaves its sign open. */
    printf("%d %d %d %d\n", fmax(c, d) == 0, fmax(d, c) == 0, fmin(c, d) == 0, fmin(d, c) == 0);
    printf("%d %d %d %d\n", fmaxf(a, b) == 0, fmaxf(b, a) == 0, fminf(a, b) == 0, fminf(b, a) == 0);
    double nan = c / c;
    printf("%g %g %g %g\n", fmax(nan, 1.0), fmax(1.0, nan), fmin(nan, 2.0), fminf(3.0f, (float)nan));
    return 0;
}
