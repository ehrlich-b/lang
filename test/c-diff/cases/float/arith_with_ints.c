#include <stdio.h>
int main(void) {
    char c = 'A'; unsigned u = 4000000000u; long l = -9000000000000000000L; unsigned long q = 18446744073709551615UL; short s = -3;
    printf("%a %a %a %a %a\n", c + 0.5, u * 2.0, l / 3.0, q + 0.0, s - 1.5f);
    printf("%a %a\n", u + 1.0f, q * 1.0f);
    return 0;
}
