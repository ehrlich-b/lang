#include <stdio.h>
static double sqrt(double x) { return x / 2; }
static double round(double x) { return x + 1; }
int main(void) {
    volatile double a = 16, b = 2.5;
    printf("%g %g\n", sqrt(a), round(b));
    return 0;
}
