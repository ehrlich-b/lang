#include <stdio.h>
int main(void) {
    printf("%a %a %a %g\n", 4.9e-324, 1.7976931348623157e308, 2.2250738585072014e-308, 1e-400);
    return 0;
}
