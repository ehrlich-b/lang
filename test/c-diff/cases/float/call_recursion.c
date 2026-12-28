#include <stdio.h>
double power(double b, int n) { return n == 0 ? 1 : b * power(b, n - 1); }
float series(int n) { if (n == 0) return 0; return series(n - 1) + 1.0f / n; }
int main(void) {
    printf("%a %a\n", power(1.1, 10), series(20));
    return 0;
}
