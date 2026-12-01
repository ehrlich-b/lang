#include <stdio.h>

int main(void) {
    int i;
    int count = 0;
    goto enter;
    for (i = 0; i < 3; i++) {
        if (i == 1) continue;
        switch (i) {
            if (0) {
            case 0:
                count += 1;
                break;
            }
            default:
                count += 16;
                break;
        }
        continue;
    enter:
        i = -1;
        count += 2;
    }
    printf("%d %d\n", i, count);
    return 0;
}
