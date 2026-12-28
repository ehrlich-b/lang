#include <stdio.h>
int main(void) {
    long s = 0;
    for (int i = 0; i < 1000000; i++) s = s > i ? s : i;
    printf("%ld\n", s);
    return 0;
}
