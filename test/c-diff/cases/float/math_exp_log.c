#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double x = 3.5;
    printf("%.12g %.6g\n", exp(x), expf(x));
    printf("%.12g %.6g\n", exp2(x), exp2f(x));
    printf("%.12g %.6g\n", expm1(x), expm1f(x));
    printf("%.12g %.6g\n", log(x), logf(x));
    printf("%.12g %.6g\n", log2(x), log2f(x));
    printf("%.12g %.6g\n", log10(x), log10f(x));
    printf("%.12g %.6g\n", log1p(x), log1pf(x));
    return 0;
}
