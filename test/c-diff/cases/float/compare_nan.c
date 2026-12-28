#include <stdio.h>
int main(void) {
    double z = 0.0, n = z / z; float m = 0.0f / 0.0f;
    printf("%d %d %d %d %d %d\n", n == n, n != n, n < 1, n > 1, n <= n, n >= n);
    printf("%d %d %d\n", m == m, m != m, !n);
    return 0;
}
