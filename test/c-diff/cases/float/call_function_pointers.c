#include <stdio.h>
static double add(double a, double b) { return a + b; }
static double sub(double a, double b) { return a - b; }
static double mul(double a, double b) { return a * b; }
static float neg(float x) { return -x; }
int main(void) {
    double (*op[3])(double, double) = {add, sub, mul};
    float (*g)(float) = neg;
    for (int i = 0; i < 3; i++)
    printf("%a\n", op[i](1.5, 0.1));
    printf("%a\n", g(0.1));
    return 0;
}
