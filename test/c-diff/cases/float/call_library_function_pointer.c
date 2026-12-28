#include <stdio.h>
#include <math.h>
int main(void) {
    double (*f)(double) = sqrt; double (*p)(double, double) = pow;
    int (*out)(const char *, ...) = printf;
    printf("%a %a\n", f(2), p(2, 0.5));
    out("%g %d\n", 2.5, 3);
    return 0;
}
