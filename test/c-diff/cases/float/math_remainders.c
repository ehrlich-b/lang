#include <stdio.h>
#include <math.h>
int main(void) {
    volatile double a = 7.5, b = -2.0;
    printf("%a %a %a %a %a\n", fmod(a, b), remainder(a, b), copysign(a, b), fmin(a, b), fmax(a, b));
    printf("%a %a %a %a %a\n", fmodf(a, b), remainderf(a, b), copysignf(a, b), fminf(a, b), fmaxf(a, b));
    printf("%a %a %a %a\n", fdim(a, b), fma(a, b, 0.1), nextafter(a, b), nextafterf(a, b));
    return 0;
}
