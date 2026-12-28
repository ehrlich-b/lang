#include <stdio.h>
#include <stddef.h>
struct Inner { char tag; double values[4]; };
struct Outer { char a; int b; struct Inner inner[3]; union { float f; long l; } u; };
static int buffer[offsetof(struct Outer, inner)];
int main(void) {
    printf("%zu %zu %zu\n", offsetof(struct Outer, a), offsetof(struct Outer, b), offsetof(struct Outer, inner));
    printf("%zu %zu\n", offsetof(struct Outer, inner[2].values[3]), offsetof(struct Outer, u.l));
    printf("%zu\n", sizeof buffer / sizeof buffer[0]);
    switch ((int)offsetof(struct Outer, b)) { case offsetof(struct Outer, b): puts("case"); }
    return 0;
}
