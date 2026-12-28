#include <stdio.h>
struct P { float x; double y; };
int main(void) {
    double *p = (double[]){1.5, 2, 3.5f}; struct P s = (struct P){.y = 2.5};
    printf("%g %g %g %g %g\n", p[0], p[1], p[2], s.x, s.y);
    printf("%a\n", ((float){0.1}));
    return 0;
}
