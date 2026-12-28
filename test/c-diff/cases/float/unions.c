#include <stdio.h>
union U { float f; unsigned i; };
union W { double d; unsigned long l; };
int main(void) {
    union U u; u.f = 1.5f;
    printf("%x %g\n", u.i, u.f);
    u.i = 0x40490fdb;
    printf("%a\n", u.f);
    union W w; w.d = -0.0;
    printf("%lx\n", w.l);
    w.l = 0x3ff0000000000001L;
    printf("%a\n", w.d);
    return 0;
}
