#include <stdio.h>
int main(void) {
    float f = 0.1f; char c = 'z'; short s = -2;
    printf("%.17g %c %d %a %d\n", f, c, s, f * 2, 'a');
    return 0;
}
