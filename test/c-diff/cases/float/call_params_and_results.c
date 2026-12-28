#include <stdio.h>
double add(double a, double b) { return a + b; }
float scale(int n, float f) { return n * f; }
float half(int n) { return n / 2.0; }
int trunc_to(int v) { return v; }
double pass(double v) { return v; }
int main(void) {
    printf("%a %a %a\n", add(1.5, 2), scale(3, 0.1f), half(7));
    int i = trunc_to(9.75); float f = 2.5; double d = pass(f);
    printf("%d %a\n", i, d);
    return 0;
}
