#include <stdio.h>
int main(void) {
    float a = 0.1f, b = 0.2f, c = 3.0f;
    printf("%a %a %a %a\n", a + b, a - b, a * b, b / c);
    float d = a + b + c * 1.1f;
    printf("%a\n", d);
    return 0;
}
