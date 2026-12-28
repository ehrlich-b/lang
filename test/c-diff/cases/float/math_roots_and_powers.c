#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double x = 2.0, y = 10.0;
    printf("%a %a\n", sqrt(x), sqrtf(x));
    printf("%a %a\n", sqrt(y), sqrtf(y));
    printf("%a %a\n", cbrt(x), cbrtf(x));
    printf("%a %a\n", cbrt(y), cbrtf(y));
    printf("%.10g %.10g %.10g %.10g\n", pow(x, y), pow(y, 0.5), hypot(3, x + 2), powf(x, 0.5f));
    return 0;
}
