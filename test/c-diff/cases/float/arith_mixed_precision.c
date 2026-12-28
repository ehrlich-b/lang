#include <stdio.h>
int main(void) {
    float f = 0.1f; double d = 0.1;
    printf("%a %a %a\n", f + d, f * f, (double)f - d);
    return 0;
}
