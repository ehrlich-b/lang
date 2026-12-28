#include <stdio.h>
int main(void) {
    int i = 3; unsigned long u = 18446744073709551615UL; long l = 9007199254740993L;
    printf("%d %d %d %d\n", i == 3.0, i < 3.5, u > 1.8e19, l == 9007199254740992.0);
    printf("%d %d\n", 16777217 == 16777216.0f, -1 < 0.5);
    return 0;
}
