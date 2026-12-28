#include <stdio.h>
int main(void) {
    double d = 1e308; float f = 3e38f;
    printf("%g %g %g %g\n", d * 10, -d * 10, f * 10, (float)1e39);
    return 0;
}
