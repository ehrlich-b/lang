#include <stdio.h>
void set(float *f, double *d) { *f = *d * 2; *d = *f / 3; }
int main(void) {
    float f = 1.0f; float *p = &f; *p = 2.5f;
    double d = 1.0; double *q = &d; *q += *p;
    printf("%a %a\n", f, d);
    set(&f, &d);
    printf("%a %a\n", f, d);
    return 0;
}
