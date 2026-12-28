#include <stdio.h>
int main(void) {
    printf("%d %d %d %d %d\n", (int)sizeof(float), (int)sizeof(double), (int)sizeof 1.0f, (int)sizeof(1.0f + 1.0), (int)sizeof(1.0f * 2));
    return 0;
}
