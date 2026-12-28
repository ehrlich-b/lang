#include <stdio.h>
int main(void) {
    double d = -3.75;
    printf("%d %d %a %a %d\n", (int)d, (int)-d, (double)(int)d, (float)(unsigned char)-d, (int)(float)(d * 1000));
    return 0;
}
