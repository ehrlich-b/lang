#include <stdio.h>
int main(void) {
    unsigned char v[] = {0, 1, 200, 255};
    for (int k = 0; k < 4; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
