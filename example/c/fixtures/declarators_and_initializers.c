#include <stdio.h>
#include <wchar.h>

struct Packet {
    union {
        int value;
        int alias;
    };
    int data[2];
};

typedef int (*Action)(int);
static int twice(int i) { return 2 * i; }
static Action action = &twice;
static struct Packet *packet = &(struct Packet){3, 5, 7};

int main(void) {
    struct Packet copy = *packet;
    int (*row)[2] = &copy.data;
    wchar_t word[] = L"世";
    copy.alias = 6;
    printf("%d %d %d %X\n", action(copy.value), (*row)[1], packet->value, (unsigned)word[0]);
    return 0;
}
