"""Local synthetic payload parity/measurement. No real screenshots, network or gateway calls."""
import argparse, base64, json, time, zlib, struct, random
from host_acceptance import compare

def png(size, seed):
    # Deterministic non-sensitive RGB fixture. Real PNG, not a fake image payload.
    rng=random.Random(seed)
    raw=b''.join(b'\x00'+rng.randbytes(size*3) for _ in range(size))
    def chunk(kind,data): return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,1))+chunk(b'IEND',b'')

def fixture(size):
    if type(size) is not int or not 16<=size<=1536: raise ValueError('Size must be 16–1536')
    imgs=[{'type':'image','mimeType':'image/png','data':base64.b64encode(png(size,seed)).decode('ascii')} for seed in (1,2)]
    return {'content':[{'type':'text','text':'Synthetic local fixture • दृश्य'},imgs[0],{'type':'text','text':'Second view'},imgs[1]],'structuredContent':{'fixture':True,'size':size,'objects':[{'id':i,'position':[i,0,-i]} for i in range(128)]},'isError':False,'_meta':{'fixture':'offline-only'}}

def run(size=1024):
    a=fixture(size); t=time.perf_counter(); wire=json.dumps(a,ensure_ascii=False,separators=(',',':')).encode('utf-8'); b=json.loads(wire); elapsed=time.perf_counter()-t
    t=time.perf_counter(); c=compare(a,b); compare_elapsed=time.perf_counter()-t
    return {'scope':'Offline synthetic JSON serialization and parity only; not MCP wire, real SDK or live throughput','dimensions':[size,size],'encoded_bytes':len(wire),'native_result_identical':c['identical_native_result'],'content_order_match':c['content_order_and_values_match'],'structured_content_match':c['structured_content_match'],'binary_block_count':len(c['binary_blocks'])//2,'serialize_parse_seconds':round(elapsed,6),'compare_seconds':round(compare_elapsed,6),'public_release_approved':False}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--size',type=int,default=1024); a=p.parse_args(); print(json.dumps(run(a.size),indent=2))
if __name__=='__main__':main()
