#include <stdio.h>
#include <stdlib.h>
int main(void) {
    char *end;
    printf("%a %a\n", atof("  -3.25xyz"), strtod("0x1.8p1 rest", &end));
    printf("[%s] %a\n", end, strtof("1e3", NULL));
    printf("%ld %lu %d\n", strtol("-ff", NULL, 16), strtoul("123456789012", NULL, 10), atoi("42"));
    return 0;
}
