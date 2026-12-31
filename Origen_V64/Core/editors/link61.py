"""Single-use editor link. Never follow redirects or send editor data to another host."""
import http.client
import json
import os
from pathlib import Path
import re
import stat

class Link:
    def __init__(self):
        base = Path(os.environ['LOCALAPPDATA']) if os.name == 'nt' else Path.home()
        record = base / 'OrigenMCP-V64/Queue/studio61.json'
        st = record.lstat()
        if (not stat.S_ISREG(st.st_mode) or st.st_size > 1024 or st.st_nlink != 1 or
            record.resolve() != record or not record.is_absolute() or
            (os.name != 'nt' and (st.st_uid != os.getuid() or st.st_mode & 0o077))):
            raise ValueError('Expected private Studio session')
        info = json.loads(record.read_bytes())
        self.port, self.token = info['port'], info['token']
        if not (type(self.port) is int and 1024 <= self.port <= 65535 and re.fullmatch('[0-9a-f]{64}', self.token)):
            raise ValueError('Invalid local session')

    def post(self, operation, data):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        try:
            conn.request('POST', '/native/'+operation, json.dumps(data).encode(), {
                'Content-Type':'application/json','Authorization':'Bearer '+self.token})
            res = conn.getresponse()
            if res.status != 200:
                raise ValueError('Open STUDIO.cmd and approve a matching request first.')
            raw = res.read(65537)
            if len(raw) > 65536:
                raise ValueError('Plan too large')
            return json.loads(raw)
        finally:
            conn.close()

    def claim(self, engine):
        data = self.post('claim', {'engine':engine})
        self.job = {k:data[k] for k in ('claim','id')}
        if data['plan']['engine'] != engine:
            raise ValueError('Wrong adapter')
        return data['plan'], data['pin']

    def check(self):
        if self.post('check', self.job).get('active') is not True:
            raise ValueError('Job withdrawn')

    def finish(self, **metrics):
        return self.post('result', dict(self.job,result=metrics))

