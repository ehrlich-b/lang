#include <stdio.h>
int main(void) {
    double a[] = {-1.5, -0.0, 0.0, 1.0, 2.5};
    for (int i = 0; i < 5; i++) for (int j = 0; j < 5; j++)
    printf("%d%d%d%d%d%d\n", a[i] < a[j], a[i] <= a[j], a[i] > a[j], a[i] >= a[j], a[i] == a[j], a[i] != a[j]);
    return 0;
}
