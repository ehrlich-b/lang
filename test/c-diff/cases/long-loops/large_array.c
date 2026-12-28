#include <stdio.h>
int main(void) {
    double s = 0;
    for (int i = 0; i < 20; i++) {
        double big[60000];
        for (int j = 0; j < 60000; j += 1000) big[j] = i + j;
        s += big[59000];
    }
    printf("%g\n", s);
    return 0;
}
