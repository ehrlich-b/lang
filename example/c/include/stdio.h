#ifndef CX_STDIO_H
#define CX_STDIO_H
#include <stddef.h>
#include <__va.h>
typedef struct CFile FILE;
int printf(const char *, ...);
int fprintf(FILE *, const char *, ...);
int sprintf(char *, const char *, ...);
int snprintf(char *, size_t, const char *, ...);
int dprintf(int, const char *, ...);
int scanf(const char *, ...);
int fscanf(FILE *, const char *, ...);
int sscanf(const char *, const char *, ...);
int vprintf(const char *, struct __lang_va *);
int vfprintf(FILE *, const char *, struct __lang_va *);
int vsprintf(char *, const char *, struct __lang_va *);
int vsnprintf(char *, size_t, const char *, struct __lang_va *);
int puts(const char *);
int putchar(int);
int getchar(void);
int fputs(const char *, FILE *);
int putc(int, FILE *);
void perror(const char *);
int fflush(FILE *);
FILE *fopen(const char *, const char *);
int fclose(FILE *);
int fseek(FILE *, long, int);
long ftell(FILE *);
void rewind(FILE *);
int remove(const char *);
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
#define BUFSIZ 8192
#define EOF (-1)
int fgetc(FILE *);
int getc(FILE *);
int ungetc(int, FILE *);
char *fgets(char *, int, FILE *);
int fputc(int, FILE *);
size_t fread(void *, size_t, size_t, FILE *);
size_t fwrite(const void *, size_t, size_t, FILE *);
int feof(FILE *);
int ferror(FILE *);
void *__lang_stdin(void);
void *__lang_stdout(void);
void *__lang_stderr(void);
#define stdin ((FILE *)__lang_stdin())
#define stdout ((FILE *)__lang_stdout())
#define stderr ((FILE *)__lang_stderr())
#endif
