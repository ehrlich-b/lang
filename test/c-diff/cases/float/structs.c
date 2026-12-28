#include <stdio.h>
struct V { float x; float y; double z; char c; };
int main(void) {
    struct V a = {1.5f, -2, 3.25, 'x'}; struct V b; b = a; b.x *= 3; b.z += a.y; struct V *p = &b; p->y -= 0.5f;
    printf("%g %g %g %c %d\n", a.x, a.y, a.z, a.c, (int)sizeof a);
    printf("%g %g %g\n", b.x, p->y, p->z);
    return 0;
}
