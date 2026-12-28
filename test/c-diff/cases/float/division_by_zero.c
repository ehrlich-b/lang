#include <stdio.h>
int main(void) {
    double z = 0.0; float g = 0.0f;
    printf("%g %g %g %g\n", 1.0 / z, -1.0 / z, 1.0f / g, 5.0 / -0.0);
    return 0;
}
