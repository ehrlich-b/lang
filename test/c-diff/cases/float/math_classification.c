#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double z = 0.0; double v[] = {1.0, -0.0, 1.0 / z, -1.0 / z, z / z, 5e-324};
    for (int i = 0; i < 6; i++)
    printf("%d %d %d %d\n", isnan(v[i]) != 0, isinf(v[i]) != 0, isfinite(v[i]) != 0, signbit(v[i]) != 0);
    float f = INFINITY;
    printf("%d %d %g %g %g\n", isinf(f) != 0, isnan(NAN) != 0, f, -HUGE_VAL, M_PI);
    return 0;
}
