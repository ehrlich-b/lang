#include <stdio.h>
int main(void) {
    float f = 0.1f; double d = 0.1;
    printf("%d %d %d %d\n", f == d, f > d, f == 0.1f, d == 0.1);
    return 0;
}
