#define LOCAL_TEST
#include "launcher.c"
#include <assert.h>
#include <stdio.h>
static int mode,spawned,closes;
static D copy(W *d,const W *s){D i=0;while((d[i]=s[i])!=0)i++;return i;}
static int same(const W*a,const W*b){while(*a&&*a==*b){a++;b++;}return *a==*b;}
D GetModuleFileNameW(H h,W*s,D n){return copy(s,mode==3?L"\\\\server\\x":L"D:\\My Work & Files\\OrigenConnect.exe");}
D GetEnvironmentVariableW(const W*k,W*s,D n){if(!s)return 8;return mode==4?n:copy(s,L"C:\\Program Files");}
int SetEnvironmentVariableW(const W*k,const W*v){return !v&&mode!=5;}
D GetFileAttributesW(const W*s){return mode==6?0x400:mode==7?0xffffffffu:0;}
int MessageBoxW(H h,const W*t,const W*x,D f){return mode==0?2:mode==2?7:6;}
int CreateProcessW(const W*p,W*args,H a,H b,int inherit,D flags,H env,const W*cwd,Startup*si,Child*pi){
 assert(!inherit&&flags==0x10&&si->cb==104);
 assert(same(p,L"C:\\Program Files\\nodejs\\node.exe"));
 assert(same(args,mode==2?L"\"C:\\Program Files\\nodejs\\node.exe\" \"D:\\My Work & Files\\Core\\launch61.mjs\" menu":L"\"C:\\Program Files\\nodejs\\node.exe\" \"D:\\My Work & Files\\Core\\launch61.mjs\" install"));
 spawned++;return mode!=8;
}
D WaitForSingleObject(H h,D n){return mode==9?1:0;}
int GetExitCodeProcess(H h,D*p){*p=mode==10?2:0;return mode!=11;}
int CloseHandle(H h){closes++;return 1;}
int main(void){
 for(mode=0;mode<12;mode++){
  spawned=closes=0;module[0]=script[0]=line[0]=node[0]=0;
  assert(launch()==(mode<3?0:2));
  assert(spawned==((mode==1||mode==2||mode>=8)?1:0));
  assert(closes==((mode==1||mode==2||mode>=9)?2:0));
 }
 puts("PASS 12 launcher branches with simulated Windows APIs");
}
