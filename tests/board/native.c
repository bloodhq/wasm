#include <time.h>
#include <stdio.h>
#include <stdint.h>
extern volatile uint32_t sum; void start_(void); void run(void); static uint64_t a, b;
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000000000ull+t.tv_nsec;}
void bench_start(void){a=now();} void bench_end(void){b=now()-a;}
int main(void){start_();fprintf(stderr,"RESULT {\"load_ns\":0,\"all\":[");for(int i=0;i<30;i++){run();fprintf(stderr,"%s%llu",i?",":"",(unsigned long long)b);}fprintf(stderr,"]}\n");printf("%u\n",sum);}
