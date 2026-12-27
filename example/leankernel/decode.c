// USE1 -> original NDJSON on stdout. Only libc is needed by this executable.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { TAG, FN, ARG, BODY, TYPE, BINDER, PREFIX, NUM, STRING, CONSTANT, LEVELS, RAW, COUNT };
typedef struct { unsigned char *p, *end; } Stream;
static Stream col[COUNT];
static unsigned *history;
static size_t pos;

static void require(int ok) {
    if (!ok) { fputs("decoder: missing or invalid data or I/O error\n",stderr); exit(1); }
}
static unsigned getnum(int which) {
    Stream *s = col + which;
    unsigned n = 0;
    for (int shift=0; ; shift+=7) {
        require(s->p < s->end);
        unsigned b = *s->p++;
        require(shift < 28 || b < 16);
        n |= (b & 127) << shift;
        if (b < 128) return n;
    }
}
static void copytext(int which) {
    Stream *s = col + which;
    unsigned char *q = memchr(s->p, 0, s->end-s->p);
    require(q != NULL);
    size_t n = q - s->p;
    require(fwrite(s->p,1,n,stdout) == n);
    s->p = q+1;
}
static unsigned edge(int which) {
    unsigned back = getnum(which);
    require(back < pos);
    unsigned id = history[pos-1-back];
    history[pos++] = id;
    return id;
}
static unsigned read32(FILE *f) {
    unsigned char a[4];
    require(fread(a,1,4,f)==4);
    return a[0] + (a[1]<<8) + (a[2]<<16) + ((unsigned)a[3]<<24);
}
int main(int argc, char **argv) {
    require(argc == 2);
    FILE *f = fopen(argv[1],"rb");
    require(f != NULL && read32(f) == 0x31455355);
    unsigned len[COUNT];
    for (int j=0; j<COUNT; ++j) len[j] = read32(f);
    for (int j=0; j<COUNT; ++j) {
        col[j].p = malloc((size_t)len[j]+1);
        require(col[j].p != NULL && fread(col[j].p,1,len[j],f)==len[j]);
        col[j].end = col[j].p + len[j];
    }
    require(fgetc(f)==EOF && !ferror(f) && fclose(f)==0);
    // An expression puts at most two reference events and one definition in history.
    history = calloc(1 + (size_t)len[TAG]*3,sizeof(*history));
    require(history != NULL);
    unsigned i = 0, name = 1;
    const char *info[] = {"default","implicit","strictImplicit","instImplicit"};
    while (col[TAG].p < col[TAG].end) {
        int t = *col[TAG].p++;
        if (t == 'R' || t == 'P') {
            copytext(RAW);
            if (t == 'P') ++name;
            continue;
        }
        if (t == 'S' || t == 'D') {
            unsigned p = getnum(PREFIX);
            require(p < name);
            if (t == 'S') {
                printf("{\"in\":%u,\"str\":{\"pre\":%u,\"str\":",name,p);
                copytext(STRING);
                puts("}}");
            } else printf("{\"in\":%u,\"num\":{\"i\":%u,\"pre\":%u}}\n",name,getnum(NUM),p);
            ++name;
            continue;
        }
        if (t == 'A') {
            unsigned fn = edge(FN);
            unsigned arg = edge(ARG);
            printf("{\"app\":{\"arg\":%u,\"fn\":%u},\"ie\":%u}\n",arg,fn,i);
        } else if ((t >= 'F' && t <= 'I') || (t >= 'L' && t <= 'O')) {
            unsigned body = edge(BODY);
            unsigned ty = edge(TYPE);
            unsigned n = getnum(BINDER);
            if (t < 'L')
                printf("{\"forallE\":{\"binderInfo\":\"%s\",\"body\":%u,\"name\":%u,\"type\":%u},\"ie\":%u}\n",
                    info[t-'F'],body,n,ty,i);
            else
                printf("{\"ie\":%u,\"lam\":{\"binderInfo\":\"%s\",\"body\":%u,\"name\":%u,\"type\":%u}}\n",
                    i,info[t-'L'],body,n,ty);
        } else if (t == 'C') {
            printf("{\"const\":{\"name\":%u,\"us\":[",getnum(CONSTANT));
            unsigned count = getnum(LEVELS);
            for (unsigned j=0; j<count; ++j) printf("%s%u",j?",":"",getnum(LEVELS));
            printf("]},\"ie\":%u}\n",i);
        } else {
            require(t == 'E');
            copytext(RAW);
        }
        history[pos++] = i++;
    }
    for (int j=0; j<COUNT; ++j) require(col[j].p==col[j].end);
    require(fflush(stdout)==0 && !ferror(stdout));
    return 0;
}
