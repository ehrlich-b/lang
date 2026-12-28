#include <stdio.h>
int main(void) {
    double d = 0.75; int k = 0;
again:
    if (d) { d = d - 0.25; k++; goto again; }
    switch ((int)(k * 1.5)) { case 4: puts("four"); break; default: puts("other"); }
    printf("%d %g\n", k, d);
    return 0;
}
