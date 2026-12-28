#include <stdio.h>
int main(void) {
    char buf[8]; int n = snprintf(buf, sizeof buf, "%.6f", 3.14159265);
    printf("%s %d %d\n", buf, n, snprintf(NULL, 0, "%g %s", 2.5, "abc"));
    return 0;
}
