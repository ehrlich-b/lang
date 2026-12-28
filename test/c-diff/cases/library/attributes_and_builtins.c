void abort(void);
extern void exit(int);
__attribute__((noinline, noclone)) static int twice(int x) { return 2 * x; }
static int __attribute__((__unused__)) unused_one(void) { return 1; }
__attribute__ ((format (printf, 1, 2))) int printf(const char *, ...);
int main(void) {
    char to[8];
    if (__builtin_expect(twice(21) != 42, 0)) __builtin_abort();
    __builtin_memset(to, 0, sizeof to);
    __builtin_memcpy(to, "abc", 4);
    if (__builtin_strlen(to) != 3 || __builtin_strcmp(to, "abc")) abort();
    __builtin_printf("%s %d %d\n", to, __builtin_abs(-5), (int)__builtin_labs(-6L));
    exit(0);
}
