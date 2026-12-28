#include <stdio.h>
int main(void) {
    float a = 16777216.0f, one = 1.0f;
    printf("%a %a\n", a + one + one, (float)(a + 1.0));
    return 0;
}
