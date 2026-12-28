#include <stdio.h>
int main(void) {
    double d = 1.5; float f = 0.25f; double a[2] = {1.25, 5}; double *p = a;
    printf("%g\n", d++);
    printf("%g\n", d);
    printf("%g\n", ++d);
    printf("%g\n", --d);
    printf("%g\n", f--);
    printf("%g\n", f);
    (*p)++; p[1]--; ++*p;
    printf("%g %g\n", a[0], a[1]);
    return 0;
}
