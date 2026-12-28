#include <stdio.h>
int main(void) {
    double z = 0.0; float g = 0.0f;
    printf("%g %g %g %g\n", -z, -(-z), -g, +z);
    printf("%g %g %g\n", 0.0 - z, -0.0, 1.0 / -z);
    return 0;
}
