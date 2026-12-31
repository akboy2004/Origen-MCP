"""Synthetic STDIO peer for real SDK callback acceptance. No external I/O."""
import json,sys

def send(obj):
    sys.stdout.write(json.dumps(obj,ensure_ascii=False)+'\n');sys.stdout.flush()

def receive():
    return json.loads(sys.stdin.readline())

SAMPLE={'messages':[{'role':'user','content':{'type':'text','text':'Fixture sampling only'}}],'maxTokens':16,'includeContext':'none'}
FORM={'mode':'form','message':'Choose synthetic quality','requestedSchema':{'type':'object','properties':{'quality':{'type':'string','enum':['high','low']}},'required':['quality']}}
def main():
    while True:
        line=sys.stdin.readline()
        if not line:return
        msg=json.loads(line)
        if 'id' not in msg:continue
        method=msg.get('method');rid=msg['id'];result={}
        if method=='initialize':
            result={'protocolVersion':'2025-11-25','capabilities':{'tools':{}},'serverInfo':{'name':'origen-callback-fixture','version':'1'}}
        elif method=='tools/list':
            result={'tools':[{'name':'render','inputSchema':{'type':'object','properties':{}}}]}
        elif method=='tools/call':
            outputs=[]
            for i,(m,p) in enumerate([('sampling/createMessage',SAMPLE),('elicitation/create',FORM)]):
                callback_id='fixture-callback-'+str(i)
                send({'jsonrpc':'2.0','id':callback_id,'method':m,'params':p})
                reply=receive()
                if reply.get('id')!=callback_id or 'error' in reply:
                    result={'content':[{'type':'text','text':'Fixture callback declined'}],'isError':True};break
                outputs.append(reply['result'])
            else:
                result={'content':[{'type':'text','text':'Fixture callback round trip'}],'structuredContent':{'callbacks':outputs},'isError':False}
        elif method!='ping':
            send({'jsonrpc':'2.0','id':rid,'error':{'code':-32601,'message':'Unavailable'}});continue
        send({'jsonrpc':'2.0','id':rid,'result':result})

if __name__=='__main__':main()
