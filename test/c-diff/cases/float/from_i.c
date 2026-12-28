#include <stdio.h>
int main(void) {
    int v[] = {0, -1, 2147483647, -2147483647 - 1, 16777217};
    for (int k = 0; k < 5; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
