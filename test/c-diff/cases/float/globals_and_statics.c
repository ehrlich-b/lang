#include <stdio.h>
double gd = 1.0 / 3; float gf = 0.1; double ga[3] = {1, 2.5f, -0.0}; struct S { double d; float f; } gs = {3, 4.5};
static double zero_d; float zf[2];
double next(void) { static double total = 0.5; static float step = 0.25f; total += step; gf *= 2; return total + zero_d + zf[1]; }
int main(void) {
    for (int i = 0; i < 3; i++)
    { double r = next();
    printf("%a %a\n", r, gf);
    }

    printf("%a %a %a %a %g\n", gd, ga[0], ga[2], gs.d, gs.f);
    return 0;
}
