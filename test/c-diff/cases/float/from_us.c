#include <stdio.h>
int main(void) {
    unsigned short v[] = {0, 40000, 65535};
    for (int k = 0; k < 3; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
