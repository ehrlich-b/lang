#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double x = 0.5;
    printf("%.12g %.6g\n", sin(x), sinf(x));
    printf("%.12g %.6g\n", cos(x), cosf(x));
    printf("%.12g %.6g\n", tan(x), tanf(x));
    printf("%.12g %.6g\n", asin(x), asinf(x));
    printf("%.12g %.6g\n", acos(x), acosf(x));
    printf("%.12g %.6g\n", atan(x), atanf(x));
    printf("%.12g %.6g\n", sinh(x), sinhf(x));
    printf("%.12g %.6g\n", cosh(x), coshf(x));
    printf("%.12g %.6g\n", tanh(x), tanhf(x));
    printf("%.12g %.6g\n", atan2(x, -x), atan2f(-x, x));
    return 0;
}
