#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <dlfcn.h>
#include <unistd.h>


#ifdef PUBLIC_DEFAULT
typedef int (*verify_fn)(const unsigned char*,size_t,const unsigned char*,size_t,const unsigned char*,size_t,const unsigned char*,size_t);
#define ENTRY "shrincs_verify"
#else
typedef int (*verify_fn)(const unsigned char*,size_t,const unsigned char*,size_t,const unsigned char*,size_t,const unsigned char*,size_t,int);
#define ENTRY "shrincs_verify_ex"
#endif
struct args { verify_fn verify; unsigned char pk[48],sig[5777],msg[65536],ctx[255]; uint32_t m,c; };
static int run(struct args* a) {
    const unsigned char *ctx=a->c?a->ctx:NULL;
#ifdef PUBLIC_DEFAULT
    return a->verify(a->msg,a->m,a->sig,5777,ctx,a->c,a->pk,48);
#else
    return a->verify(a->msg,a->m,a->sig,5777,ctx,a->c,a->pk,48,1);
#endif
}
extern int run_on_stack(void*,int (*)(struct args*),struct args*);
__asm__(".text\n"
        ".type run_on_stack,@function\n"
        "run_on_stack:\n"
        "push %r12\n"
        "mov %rsp,%r12\n"
        "mov %rdi,%rsp\n"
        "and $-16,%rsp\n"
        "mov %rdx,%rdi\n"
        "call *%rsi\n"
        "mov %r12,%rsp\n"
        "pop %r12\n"
        "ret\n");
int main(int argc,char**argv) {
    if(argc<3)return 2;
    size_t page=(size_t)sysconf(_SC_PAGESIZE), depth=page*128;
    unsigned char *alloc=mmap(NULL,depth+2*page,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(alloc==MAP_FAILED)return 2;
    unsigned char *low=alloc+page,*top=low+depth;
    if(mprotect(low,depth,PROT_READ|PROT_WRITE))return 2;
    for(int a=2;a<argc;++a){
        void* lib=dlopen(argv[a],RTLD_NOW|RTLD_LOCAL);
        if(!lib){fprintf(stderr,"%s\n",dlerror());return 2;}

        struct args args={.verify=(verify_fn)dlsym(lib,ENTRY)};
        if(!args.verify)return 2;
        FILE* f=fopen(argv[1],"rb");if(!f)return 2;
        for(unsigned j=0;j<22;++j){
            if(fread(&args.m,4,1,f)!=1||fread(&args.c,4,1,f)!=1||args.m>65536||args.c>255)return 2;
            if(fread(args.pk,1,48,f)!=48||fread(args.sig,1,5777,f)!=5777||
               fread(args.msg,1,args.m,f)!=args.m||fread(args.ctx,1,args.c,f)!=args.c)return 2;
            if(!run(&args))return 2;
            size_t maximum=0;
            for(unsigned k=0;k<8;++k){
                unsigned char fill=(unsigned char)(17+29*k);
                memset(low,fill,depth);
                if(!run_on_stack(top,run,&args))return 2;
                size_t i=0;while(i<depth&&low[i]==fill)++i;
                if(depth-i>maximum)maximum=depth-i;
            }

            printf("%s,%s,%u,%zu\n",argv[a],ENTRY,j,maximum);
        }
        if(fgetc(f)!=EOF)return 2;
        fclose(f);
        dlclose(lib);
    }
    munmap(alloc,depth+2*page);
}
