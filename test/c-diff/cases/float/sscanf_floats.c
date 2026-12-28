#include <stdio.h>
int main(void) {
    double d; float f; int i;
    int n = sscanf("2.5 -1.25e2 42", "%lf %f %d", &d, &f, &i);
    printf("%d %a %a %d\n", n, d, f, i);
    return 0;
}
