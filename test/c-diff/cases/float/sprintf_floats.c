#include <stdio.h>
int main(void) {
    char buf[200]; int n = sprintf(buf, "%f|%e|%g|%a|%08.3f", 1.5, 2.5, 3.5, 4.5, -5.5);
    printf("%s %d\n", buf, n);
    return 0;
}
