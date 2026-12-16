#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

struct Bytes { uint8_t a, b; };
struct Pair { int64_t a, b; };

struct Nested { int64_t head; struct Bytes inner; int64_t tail; };

struct LoxRecovery {
    struct Tokenizer *tokens;
    _Bool panic;
    _Bool previous_semi;
    int64_t errors;
};

struct GoExpr {
    uint8_t *value;
    uint8_t *slot;
    uint8_t *target;
    int64_t typ;
    int64_t cast_type;
    uint8_t *pkg;
    _Bool constant;
    _Bool builtin_len;
};

struct ZigBinding {
    struct ZigType *ty;
    uint8_t *name;
    _Bool mutable;
    struct ZigValue *constant;
    struct PNode *source;
    _Bool used;
    _Bool changed;
};

struct MdHtml {
    uint8_t *terminator;
    _Bool interrupts;
    _Bool fold;
};

struct MdLine {
    uint8_t *text;
    int64_t column;
    _Bool newline;
    _Bool lazy;
    struct MdShape *shape;
    int64_t source_start;
    int64_t source_end;
};

struct MdInline {
    struct MdInline *prev;
    struct MdInline *next;
    uint8_t *html;
    uint8_t *plain;
    int64_t marker;
    int64_t length;
    int64_t original;
    _Bool opens;
    _Bool closes;
};

struct MdBracket {
    struct MdBracket *previous;
    struct MdInline *node;
    int64_t start;
    _Bool image;
    _Bool active;
};

int main(void) {
    printf("Bytes %zu/%zu/%zu,%zu\n", sizeof(struct Bytes), _Alignof(struct Bytes),
           offsetof(struct Bytes, a), offsetof(struct Bytes, b));
    printf("Pair %zu/%zu/%zu,%zu\n", sizeof(struct Pair), _Alignof(struct Pair),
           offsetof(struct Pair, a), offsetof(struct Pair, b));
    printf("Nested %zu/%zu/%zu,%zu,%zu\n", sizeof(struct Nested), _Alignof(struct Nested),
           offsetof(struct Nested, head), offsetof(struct Nested, inner), offsetof(struct Nested, tail));
    printf("LoxRecovery %zu/%zu/%zu,%zu,%zu,%zu\n",
           sizeof(struct LoxRecovery), _Alignof(struct LoxRecovery),
           offsetof(struct LoxRecovery, tokens),
           offsetof(struct LoxRecovery, panic),
           offsetof(struct LoxRecovery, previous_semi),
           offsetof(struct LoxRecovery, errors));
    printf("GoExpr %zu/%zu/%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu\n",
           sizeof(struct GoExpr), _Alignof(struct GoExpr),
           offsetof(struct GoExpr, value),
           offsetof(struct GoExpr, slot),
           offsetof(struct GoExpr, target),
           offsetof(struct GoExpr, typ),
           offsetof(struct GoExpr, cast_type),
           offsetof(struct GoExpr, pkg),
           offsetof(struct GoExpr, constant),
           offsetof(struct GoExpr, builtin_len));
    printf("ZigBinding %zu/%zu/%zu,%zu,%zu,%zu,%zu,%zu,%zu\n",
           sizeof(struct ZigBinding), _Alignof(struct ZigBinding),
           offsetof(struct ZigBinding, ty),
           offsetof(struct ZigBinding, name),
           offsetof(struct ZigBinding, mutable),
           offsetof(struct ZigBinding, constant),
           offsetof(struct ZigBinding, source),
           offsetof(struct ZigBinding, used),
           offsetof(struct ZigBinding, changed));
    printf("MdHtml %zu/%zu/%zu,%zu,%zu\n",
           sizeof(struct MdHtml), _Alignof(struct MdHtml),
           offsetof(struct MdHtml, terminator),
           offsetof(struct MdHtml, interrupts),
           offsetof(struct MdHtml, fold));
    printf("MdLine %zu/%zu/%zu,%zu,%zu,%zu,%zu,%zu,%zu\n",
           sizeof(struct MdLine), _Alignof(struct MdLine),
           offsetof(struct MdLine, text),
           offsetof(struct MdLine, column),
           offsetof(struct MdLine, newline),
           offsetof(struct MdLine, lazy),
           offsetof(struct MdLine, shape),
           offsetof(struct MdLine, source_start),
           offsetof(struct MdLine, source_end));
    printf("MdInline %zu/%zu/%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%zu\n",
           sizeof(struct MdInline), _Alignof(struct MdInline),
           offsetof(struct MdInline, prev),
           offsetof(struct MdInline, next),
           offsetof(struct MdInline, html),
           offsetof(struct MdInline, plain),
           offsetof(struct MdInline, marker),
           offsetof(struct MdInline, length),
           offsetof(struct MdInline, original),
           offsetof(struct MdInline, opens),
           offsetof(struct MdInline, closes));
    printf("MdBracket %zu/%zu/%zu,%zu,%zu,%zu,%zu\n",
           sizeof(struct MdBracket), _Alignof(struct MdBracket),
           offsetof(struct MdBracket, previous),
           offsetof(struct MdBracket, node),
           offsetof(struct MdBracket, start),
           offsetof(struct MdBracket, image),
           offsetof(struct MdBracket, active));
    return 0;
}
