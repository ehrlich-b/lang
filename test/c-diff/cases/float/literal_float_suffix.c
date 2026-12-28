#include <stdio.h>
int main(void) {
    printf("%a %a %a %a\n", 0.1f, 16777217.0f, 1e-45F, 0x1.000001p0f);
    printf("%a %a\n", 1.00000005960464477539062501f, 3.4028235e38f);
    return 0;
}
