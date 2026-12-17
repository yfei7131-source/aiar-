/* Independent I2S serial observer, no MCU libraries, no physical access.
   Sample rows are at rising edges arriving at GPIO21. Enable is a model input. */
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>
int main(void){
 int permit,ws,din,prev=-1,n=0; double t,last=-1;
 uint32_t word=0; unsigned frames=0; int locked=0;
 puts("word,slot,raw24,signed18");
 while(scanf("%lf %d %d %d",&t,&permit,&ws,&din)==4){
  if(!permit){prev=-1;locked=0;n=0;last=-1;continue;}
  if(last>=0 && (t-last<320 || t-last>332)){fprintf(stderr,"lost SCK edge\n");return 2;}
  last=t;
  if(ws!=prev){
   if(locked && n!=31){fprintf(stderr,"wrong WS length %d\n",n+1);return 3;}
   locked=1;prev=ws;word=0;n=0;continue;
  }
  n++;
  if(n<=24){
   if(din<0 || din>1){fprintf(stderr,"invalid or contended sample\n");return 4;}
   word=(word<<1)|(unsigned)din;
  }
  if(n==24){
   int32_t x=(int32_t)(word>>6);
   if(x&0x20000)x-=0x40000;
   printf("%u,%d,%06" PRIx32 ",%" PRId32 "\n",frames++,ws,word,x);
  }
 }
 return 0;
}
