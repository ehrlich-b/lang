#include <float.h>
#include <math.h>
#include <stdio.h>
static double half = 0.5, two = 2.0, five = 5.0, zero = 0.0;
static float fhalf = 0.5f, ftwo = 2.0f;
int main(void) {
    printf("%.10g %.10g %.10g\n", asinh(half), acosh(two), atanh(half));
    printf("%.10g %.10g %.10g %.10g\n", erf(half), erfc(half), tgamma(five), lgamma(five));
    printf("%.5g %.5g %.5g\n", asinhf(fhalf), acoshf(ftwo), atanhf(fhalf));
    printf("%.5g %.5g %.5g %.5g\n", erff(fhalf), erfcf(fhalf), tgammaf(ftwo), lgammaf(fhalf));
    double d[] = {1.5, zero, DBL_TRUE_MIN, 1.0 / zero, zero / zero, DBL_MIN};
    float f[] = {1.5f, 0.0f, FLT_TRUE_MIN, FLT_MIN / 2, FLT_MIN, INFINITY};
    for (int i = 0; i < 6; i++)
        printf("%d %d %d %d\n", fpclassify(d[i]), !!isnormal(d[i]), fpclassify(f[i]), !!isnormal(f[i]));
    printf("%d %d %d %d %d\n", FP_NAN, FP_INFINITE, FP_ZERO, FP_SUBNORMAL, FP_NORMAL);
    printf("%g %g %d %d\n", DBL_TRUE_MIN, FLT_TRUE_MIN, DBL_DECIMAL_DIG, FLT_DECIMAL_DIG);
    return 0;
}
