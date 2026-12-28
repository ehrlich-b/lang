#include <stdio.h>
int main(void) {
    printf("[%e][%.3E][%12.4e][%-12.2e][%+e][%#.0e]\n", 12345.6789, 0.000123456, -6.02e23, 1.0, 0.0, 5.0);
    printf("%e %E %.10e\n", -0.0, 1.0 / 0.0, 4.9e-324);
    return 0;
}
