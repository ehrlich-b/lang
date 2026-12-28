struct pair { int a, b; };
int total(int n, ...) {
    return n;
}
int main(void) {
    struct pair p = {1, 2};
    return total(1, p);
}
