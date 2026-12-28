// C lets control reach the end of a function; only using the value then is wrong.
#include <stdio.h>
#include <stdlib.h>

static int while_one(int n) { while (1) { if (n > 5) return n; n++; } }
static int for_ever(int n) { for (;;) { if (n > 5) return n; n++; } }
static int for_one(int n) { for (;(1);) { if (n > 5) return n; n++; } }
static int do_one(int n) { do { if (n > 5) return n; n++; } while (0x1); }
static int broken(int n) { while (1) { if (n > 5) break; n++; } printf("broke at %d\n", n); }
static int silent(int n) { printf("silent %d\n", n); }
static int positive(int n) { if (n > 0) return n; }
static int or_exit(int n) { if (n > 0) return n; exit(1); }
static int chosen(int n) { switch (n) { case 1: return 10; case 2: n++; } }
static int jumped(int n) { if (n) goto done; return 7; done: ; }
static int inner(int n) { while (1) { for (;;) { break; } switch (n) { default: break; } return n; } }

int main(void) {
    int (*call)(int) = positive;
    int pick = 1;
    printf("%d %d %d %d\n", while_one(1), for_ever(1), for_one(1), do_one(1));
    printf("%d %d %d %d\n", positive(1), or_exit(2), call(3), inner(4));
    printf("%d %d\n", chosen(1), jumped(0));
    broken(0);
    silent(1);
    (void)silent(2);
    silent(3), pick++;
    (silent(4), 0);
    pick ? silent(5) : broken(0);
    !pick ? silent(6) : (pick++, silent(7));
    for (silent(8); pick < 4; silent(9)) pick++;
    positive(-1);
    call(-1);
    // An ignored call leaves no mark on a later call that does return.
    positive(-1);
    call = or_exit;
    printf("%d %d\n", call(8), pick);
    printf("%d\n", (int)sizeof silent(10));
    return 0;
}
