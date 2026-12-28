#include <stdio.h>
#include <math.h>
int main(void) {
    int e; double whole; float fwhole; volatile double v = -40.75;
    double m = frexp(v, &e);
    printf("%a %d\n", m, e);
    m = modf(v, &whole);
    printf("%a %a\n", m, whole);
    float n = modff(v, &fwhole);
    printf("%a %a\n", n, fwhole);
    printf("%a %a %a %a\n", ldexp(v, 3), scalbn(v, -2), ldexpf(v, 1), logb(v));
    printf("%d %ld %ld %ld\n", ilogb(v), lrint(v), lround(v), llround(-v));
    return 0;
}
