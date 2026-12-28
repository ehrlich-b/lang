#include <stdio.h>
enum { A=(int)2.7, B=(unsigned char)255.9, C=(int)0x1.8p3, D=(int)2.5f, E=(long)1e18==1000000000000000000, F=(int)(3.9)*2 };
static int a[(int)1e2+A]; struct { char c[(int)3.5]; } s;
int main(void){ static int q=(int)1e3; switch(2){case (int)2.5:puts("x");} printf("%d %d %d %d %d %d %zu %zu %d %u %d %d\n",A,B,C,D,E,F,sizeof a,sizeof s,q,(unsigned)4e9,(int)1.9*3,(short)-(int)2.9);
 printf("%lld %d %d\n",(long long)9.2e18,(int)0.0?1:2,!(int)0.5); return 0; }
