#include <stdio.h>
int main(void) {
    fprintf(stdout, "%g %d\n", 1.25, 2);
    fputs("x\n", stdout); fflush(stdout);
    printf("%d\n", printf("%.3f\n", 2.0));
    return 0;
}
