#include <stdio.h>
int main(void) {
    double d = 2.2250738585072014e-308; float f = 1.17549435e-38f;
    printf("%a %a %a %a\n", d / 4, f / 8, d / 4 * 4, (f / 8) * 8);
    return 0;
}
