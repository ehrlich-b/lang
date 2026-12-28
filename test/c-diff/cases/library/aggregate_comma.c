#include <stdio.h>
union U { long a; int b; };
struct S { int x, y; };
static union U g = {7}, *gp = &g;
static struct S s = {1, 2}, t;
static int calls;
static void note(void) { calls++; }
int main(void) {
    union U u;
    u = (note(), *gp);
    (note(), *gp);
    t = (calls++, s);
    int y = (calls++, s).y;
    struct S v = (note(), t);
    t = v;
    printf("%ld %d %d %d %d\n", u.a, t.x, t.y, y, calls);
    return 0;
}
