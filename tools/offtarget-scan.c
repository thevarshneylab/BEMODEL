/* Off-target scan: 2-bit packed genome, PAM-first filter, popcount mismatches.
   One pass over the genome compares ALL guides in the batch at each PAM site. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>

static inline uint64_t xs(uint64_t *s){uint64_t x=*s;x^=x<<13;x^=x>>7;x^=x<<17;return *s=x;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+1e-9*t.tv_nsec;}

#define M40 0xFFFFFFFFFFULL          /* 20 bases */
#define ODD 0x5555555555555555ULL

/* mismatches between two 2-bit packed 20-mers */
static inline int mm(uint64_t a,uint64_t b){
  uint64_t x=a^b;
  return __builtin_popcountll((x|(x>>1))&ODD);
}

int main(int argc,char**argv){
  uint64_t N=strtoull(argv[1],0,10);   /* genome length in bases */
  int M=atoi(argv[2]);                 /* guides in the batch     */
  int MAXMM=atoi(argv[3]);             /* mismatch ceiling        */

  size_t words=(N+31)/32;
  uint64_t *g=malloc(words*8);
  if(!g){fprintf(stderr,"alloc failed\n");return 1;}
  uint64_t s=88172645463325252ULL;
  double t0=now();
  for(size_t i=0;i<words;i++) g[i]=xs(&s);
  double tgen=now()-t0;

  uint64_t *gd=malloc((size_t)M*8);
  for(int j=0;j<M;j++) gd[j]=xs(&s)&M40;

  /* rolling windows: w = last 23 bases; f20 = last 20; r20 = revcomp of last 20 */
  uint64_t w=0,f20=0,r20=0;
  uint64_t pamF=0,pamR=0,hits=0,cmp=0;

  t0=now();
  for(uint64_t i=0;i<N;i++){
    uint64_t b=(g[i>>5]>>((i&31)*2))&3ULL;
    w=((w<<2)|b);
    f20=w&M40;
    r20=(r20>>2)|((3ULL^b)<<38);
    if(i<22) continue;

    /* forward strand: protospacer at i-22..i-3, PAM NGG at i-2..i */
    if(((w>>2)&3ULL)==2ULL && (w&3ULL)==2ULL){
      pamF++;
      uint64_t sp=(w>>6)&M40;
      for(int j=0;j<M;j++){cmp++; if(mm(sp,gd[j])<=MAXMM) hits++;}
    }
    /* reverse strand: forward CCN at i-22..i-20 => revcomp protospacer at i-19..i */
    if(((w>>44)&3ULL)==1ULL && ((w>>42)&3ULL)==1ULL){
      pamR++;
      for(int j=0;j<M;j++){cmp++; if(mm(r20,gd[j])<=MAXMM) hits++;}
    }
  }
  double tscan=now()-t0;

  printf("genome_bases %llu\n",(unsigned long long)N);
  printf("packed_MB %.1f\n",words*8/1048576.0);
  printf("guides %d\n",M);
  printf("max_mismatches %d\n",MAXMM);
  printf("gen_s %.2f\n",tgen);
  printf("scan_s %.2f\n",tscan);
  printf("Mbase_per_s %.1f\n",N/tscan/1e6);
  printf("pam_sites_fwd %llu\n",(unsigned long long)pamF);
  printf("pam_sites_rev %llu\n",(unsigned long long)pamR);
  printf("pam_total %llu\n",(unsigned long long)(pamF+pamR));
  printf("comparisons %llu\n",(unsigned long long)cmp);
  printf("hits_le_%d %llu\n",MAXMM,(unsigned long long)hits);
  free(g);free(gd);
  return 0;
}
