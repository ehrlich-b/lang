#include <stdio.h>
int main(void) {
    unsigned long v[] = {0ul, 9223372036854775807ul, 9223372036854775808ul, 18446744073709551615ul, 9223372586610589697ul, 18446742974197923841ul};
    for (int k = 0; k < 6; k++) {
        double d = v[k]; float g = v[k];
        printf("%a %a %a %a\n", d, g, (double)v[k], (float)v[k]);
    }
    return 0;
}
