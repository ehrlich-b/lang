#include <stdio.h>
int main(void) {
    int i = 3; float f = 1.5f; double d = 2.25; int c = 1;
    printf("%a %a %a\n", c ? i : f, !c ? f : d, c ? d : 7);
    printf("%d %d\n", (int)sizeof(c ? i : f), (int)sizeof(c ? f : d));
    return 0;
}
