#include <stdio.h>
int main(void) {
    double d[] = {0.1, 1.0 / 3, 1e300, 1e-300, 3.4028235677973366e38, 16777217.0};
    for (int i = 0; i < 6; i++) { float f = d[i]; double back = f;
    printf("%a %a %a\n", f, back, (float)d[i]);
    }
    return 0;
}
