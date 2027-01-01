"""A real Streamable HTTP handshake using the terminal paste shortcut and a temporary installation."""
from pathlib import Path
import os, pexpect, shutil, socket, tempfile, threading, time
from zipfile import ZipFile
import uvicorn
from mcp.server.fastmcp import FastMCP

root=Path(__file__).resolve().parents[1]
with socket.socket() as sock, tempfile.TemporaryDirectory() as home:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
    endpoint=f'http://127.0.0.1:{port}/mcp'
    app=FastMCP('calculator',host='127.0.0.1',port=port,json_response=True,log_level='ERROR')

    @app.tool()
    def double(n:int)->int:
        """Double a number."""
        return n*2

    seen=[]
    original=app.streamable_http_app()
    async def monitor(scope,receive,send):
        if scope['type']=='http':seen.append(scope['method'])
        await original(scope,receive,send)
    server=uvicorn.Server(uvicorn.Config(monitor,log_level='error',lifespan='on'))
    thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with ZipFile(root/'docs/download/Origen_MCP_V64.zip') as z:z.extractall(home)
        def start():
            return pexpect.spawn(shutil.which('node'),['origen.mjs','connect'],cwd=str(Path(home)/'Origen_V64'),
                env=dict(HOME=home,PATH=os.environ['PATH'],LANG='C.UTF-8'),encoding='utf8',timeout=25)
        for approval in ['', 'CONNECT']:
            proc=start()
            proc.expect_exact('A add')
            proc.sendline(endpoint)
            proc.expect_exact('Type CONNECT')
            assert not seen
            proc.sendline(approval)
            if approval:
                proc.expect_exact('Saved.')
                proc.expect('1 compatible tool')
                assert 'POST' in seen
            proc.expect(pexpect.EOF)
            proc.close()
            assert proc.exitstatus==0
        print('PASS Streamable HTTP URL paste, cancel, no network before approval and real MCP SDK discovery.')
    finally:
        server.should_exit=True
        thread.join(6)
