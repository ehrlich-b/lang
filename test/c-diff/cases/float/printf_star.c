#include <stdio.h>
int main(void) {
    int w = 12, p = 3;
    printf("[%*.*f][%-*g][%.*e][%*a]\n", w, p, 3.14159265, w, 0.5, p, 1234.5678, w, 1.0);
    printf("[%*.*f]\n", -10, -1, 2.5);
    return 0;
}
