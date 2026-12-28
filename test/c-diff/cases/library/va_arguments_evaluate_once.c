#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
static void doit(const char *s, ...) {
    va_list *lists[3], **next = lists;
    lists[0] = malloc(sizeof(va_list));
    lists[1] = NULL;
    lists[2] = malloc(sizeof(va_list));
    va_start(*lists[0], s);
    vprintf(s, **next);
    va_end(**next++);
    next++;
    va_start(**next, s);
    vprintf(s, **next);
    va_end(**next);
    printf("%d\n", (int)(next - lists));
    va_list *pointer = lists[0], *after = pointer;
    va_start(*after++, s);
    printf("%d\n", (int)(after - pointer));
    va_end(*pointer);
}
int main(void) {
    doit("%s\n", "hello");
    return 0;
}
