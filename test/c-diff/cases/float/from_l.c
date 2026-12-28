#include <stdio.h>
int main(void) {
    long v[] = {0, -1, 9223372036854775807L, -9223372036854775807L - 1, 9007199254740993L, 1152921573326323713L};
    for (int k = 0; k < 6; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
