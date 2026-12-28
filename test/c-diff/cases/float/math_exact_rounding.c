#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double v[] = {-2.5, -1.5, -0.5, -0.0, 0.4, 0.5, 2.5, 1e15 + 0.5};
    for (int i = 0; i < 8; i++)
    printf("%a %a %a %a %a %a\n", floor(v[i]), ceil(v[i]), trunc(v[i]), round(v[i]), rint(v[i]), nearbyint(v[i]));
    for (int i = 0; i < 8; i++)
    printf("%a %a %a %a\n", floorf(v[i]), ceilf(v[i]), roundf(v[i]), fabs(v[i]));
    return 0;
}
