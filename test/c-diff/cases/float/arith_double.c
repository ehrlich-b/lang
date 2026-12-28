#include <stdio.h>
int main(void) {
    double a = 0.1, b = 0.2, c = 3.0;
    printf("%a %a %a %a\n", a + b, a - b, a * b, b / c);
    printf("%.17g %.17g\n", a + b + c, a * b * c / 7.0);
    return 0;
}
