import json,socket,sys,tempfile,time,unittest
from pathlib import Path
from host_supervisor import make_config
from managed_server import ManagedServer
class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.script=self.root/'test.py';self.cfg=self.root/'config.json';self.script.write_text('import time\ntime.sleep(30)\n')
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.write()
    def write(self):self.cfg.write_text(json.dumps(make_config(self.script,sys.executable,self.port,max_restarts=0)))
    def wait(self,c,state):
        end=time.monotonic()+5
        while time.monotonic()<end:
            if c.status()==state:return
            time.sleep(.03)
        self.fail(c.status())
    def test_start_stop(self):
        c=ManagedServer(self.cfg);c.start()
        try:
            self.wait(c,'running')
            with self.assertRaises(RuntimeError):c.start()
        finally:c.stop();self.assertTrue(c.join(12))
        self.assertEqual(c.status(),'stopped')
    def test_port(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',self.port));s.listen();c=ManagedServer(self.cfg);c.start();self.assertTrue(c.join(5));self.assertEqual(c.status(),'port_in_use');self.assertEqual(s.getsockname()[1],self.port)
    def test_mutation(self):
        c=ManagedServer(self.cfg);self.script.write_text('print(1)')
        with self.assertRaises(ValueError):c.start()
    def test_clean_exit(self):
        self.script.write_text('pass\n');self.write();c=ManagedServer(self.cfg);c.start();self.assertTrue(c.join(5));self.assertEqual(c.status(),'clean_exit')
    def test_crash_budget(self):
        self.script.write_text('raise SystemExit(1)\n');self.write();c=ManagedServer(self.cfg);c.start();self.assertTrue(c.join(5));self.assertEqual(c.status(),'restart_budget_exhausted')
