#include <stdio.h>
float f(void) { return 0.1; }
int g(void) { return -2.7; }
double h(void) { return 18446744073709551615UL; }
unsigned long k(void) { return 1.8e19; }
int main(void) {
    printf("%a %d %a %lu\n", f(), g(), h(), k());
    return 0;
}
