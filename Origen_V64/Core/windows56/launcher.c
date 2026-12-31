/* Windows x64 launcher. Local, fixed Node program and arguments only. No shell or elevation. */
typedef unsigned short W;
typedef unsigned int D;
typedef void *H;
typedef struct {D cb;W *reserved,*desktop,*title;D x,y,sx,sy,cx,cy,fill,flags; W show,extra; void *data;H in,out,err;} Startup;
typedef struct {H process,thread;D pid,tid;} Child;
_Static_assert(sizeof(Startup)==104 && sizeof(Child)==24,"Windows x64 ABI");
extern D GetModuleFileNameW(H,W*,D);
extern D GetEnvironmentVariableW(const W*,W*,D);
extern int SetEnvironmentVariableW(const W*,const W*);
extern D GetFileAttributesW(const W*);
extern int MessageBoxW(H,const W*,const W*,D);
extern int CreateProcessW(const W*,W*,H,H,int,D,H,const W*,Startup*,Child*);
extern D WaitForSingleObject(H,D);
extern int GetExitCodeProcess(H,D*);
extern int CloseHandle(H);
extern void ExitProcess(D);
#define LIMIT 4096
static W module[LIMIT],node[LIMIT],line[LIMIT],script[LIMIT];
static Startup start;
static Child child;
static const W title[]=L"Origen MCP  /  V64";
static int append(W *dst,const W *src){
 D n=0;
 while(n<LIMIT&&dst[n])n++;
 while(*src){if(n+1>=LIMIT)return 0;dst[n++]=*src++;}
 if(n>=LIMIT)return 0;
 dst[n]=0;return 1;
}
static int safe(W *s,D n){
 if(n<4||n>=LIMIT||s[1]!=':'||s[2]!='\\')return 0;
 for(D i=0;i<n;i++)if(s[i]<32||s[i]=='"')return 0;
 return 1;
}
static int regular(const W *s){
 D a=GetFileAttributesW(s);
 return a!=0xffffffffu&&!(a&0x410u);
}
static D fail(const W *text){MessageBoxW(0,text,title,16);return 2;}
static D launch(void){
 D n=GetModuleFileNameW(0,module,LIMIT);
 if(!safe(module,n))return fail(L"Extract the complete package to a local folder.");
 while(n&&module[n-1]!='\\')n--;
 module[n]=0;
 if(!append(script,module)||!append(script,L"Core\\launch61.mjs")||!regular(script))
  return fail(L"Extract the complete ZIP before opening this launcher.");
 n=GetEnvironmentVariableW(L"ProgramFiles",node,LIMIT);
 if(!safe(node,n)||!append(node,L"\\nodejs\\node.exe")||!regular(node))
  return fail(L"Node.js 22.13 or newer is required. If installed elsewhere use CONNECT.cmd.");
 int answer=MessageBoxW(0,L"Connect Origen MCP for this Windows user?\n\nYes   Install a private copy, register local Codex settings and enable requests for reviewed previews and Studio jobs. Close the client first.\nNo    Open the tools menu.\nCancel    Leave settings unchanged.\n\nEditor actions require local review. No public service will start.",title,0x123);
 if(answer!=6&&answer!=7)return 0;
 if(!append(line,L"\"")||!append(line,node)||!append(line,L"\" \"")||!append(line,script)||
    !append(line,answer==6?L"\" install":L"\" menu"))return fail(L"Choose a shorter installation path.");
 if((GetEnvironmentVariableW(L"NODE_OPTIONS",0,0)&&!SetEnvironmentVariableW(L"NODE_OPTIONS",0))||
    (GetEnvironmentVariableW(L"NODE_PATH",0,0)&&!SetEnvironmentVariableW(L"NODE_PATH",0)))
  return fail(L"Could not prepare a clean Node environment.");
 start.cb=sizeof(start);
 if(!CreateProcessW(node,line,0,0,0,0x10,0,module,&start,&child))
  return fail(L"Node could not start. Use CONNECT.cmd to check the installation.");
 CloseHandle(child.thread);
 D status=2;
 if(WaitForSingleObject(child.process,0xffffffffu)!=0||!GetExitCodeProcess(child.process,&status))status=2;
 CloseHandle(child.process);
 if(status)return fail(L"Setup could not finish. Use CONNECT.cmd for details. Keep any existing configuration backup.");
 if(answer==6)MessageBoxW(0,L"Local registration verified. Restart the client and ask it to call origen_ping.\n\nOpen REVIEW.cmd for preview approvals.",title,64);
 return 0;
}
#ifndef LOCAL_TEST
void entry(void){ExitProcess(launch());}
#endif
