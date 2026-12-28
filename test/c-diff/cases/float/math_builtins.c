#include <stdio.h>
int main(void) {
    printf("%g %g %g %g %g\n", __builtin_inf(), -__builtin_inff(), __builtin_huge_val(), __builtin_fabs(-2.5), __builtin_sqrt(2.25));
    printf("%d\n", __builtin_nan("") != __builtin_nan(""));
    return 0;
}
