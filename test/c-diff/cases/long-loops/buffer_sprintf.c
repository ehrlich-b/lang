#include <stdio.h>
int main(void) {
    double s = 0;
    for (int i = 0; i < 10000; i++) {
        char buf[1024];
        sprintf(buf, "%.2f", i * .5);
        s += buf[0];
    }
    printf("%g\n", s);
    return 0;
}
