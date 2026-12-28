#include <stdio.h>
#include <math.h>
int main(void) {
    for (int i = 1; i <= 8; i++) { double x = i, prev = 0; int n = 0; while (fabs(x - prev) > 1e-12 && n < 100) { prev = x; x = 0.5 * (x + i / x); n++; }
    printf("%d %.15g %d\n", i, x, n);
    }
    return 0;
}
