#include <stdio.h>
int main(void) {
    unsigned v[] = {0u, 1u, 2147483648u, 4294967295u, 16777219u};
    for (int k = 0; k < 5; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
