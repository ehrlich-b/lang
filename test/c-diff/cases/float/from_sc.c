#include <stdio.h>
int main(void) {
    signed char v[] = {0, 1, -1, 127, -128};
    for (int k = 0; k < 5; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
