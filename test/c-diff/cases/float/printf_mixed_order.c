#include <stdio.h>
int main(void) {
    printf("%d %f %s %g %ld %e %g %g %g %g %g %g %g %g %g %d %a %c %+*.2f\n", 1, 1.5, "str", -0.0, -7L, 1e300, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 99, 0.1, 'c', 12, 3.14159);
    return 0;
}
