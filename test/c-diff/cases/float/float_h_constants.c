#include <stdio.h>
#include <float.h>
int main(void) {
    printf("%a %a %a %a %a %a %d %d\n", DBL_MAX, DBL_MIN, DBL_EPSILON, FLT_MAX, FLT_MIN, FLT_EPSILON, DBL_DIG, FLT_MANT_DIG);
    return 0;
}
