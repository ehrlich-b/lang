#include <stdio.h>
double take();
double take(double x, int n) { return x * n; }
int main(void) {
    float f = 0.1f;
    printf("%a %a\n", take(f, 1), take(2.5, 2));
    return 0;
}
