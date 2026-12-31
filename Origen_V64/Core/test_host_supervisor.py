import json, socket, sys, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch, MagicMock
import host_supervisor as s
import host_monitor as m

class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name); self.entry=self.root/'fixture.py'; self.entry.write_text('raise SystemExit(0)')
        self.config=self.root/'test.json'
    def setup_config(self,**kw):
        data=s.make_config(self.entry,sys.executable,**kw); self.config.write_text(json.dumps(data)); return data
    def status(self): return json.loads(self.config.with_suffix('.status.json').read_text())
    def test_config_roundtrip(self): self.assertEqual(self.setup_config(),s.load_config(self.config))
    def test_preserves_interpreter_path(self):
        self.assertEqual(self.setup_config()['python'],os.path.abspath(sys.executable))
    def test_modified_entry_rejected(self):
        self.setup_config(); self.entry.write_text('raise SystemExit(1)')
        with self.assertRaises(ValueError): s.load_config(self.config)
    def test_duplicate_key_rejected(self):
        self.config.write_text('{"version":1,"version":1}')
        with self.assertRaises(ValueError): s.load_config(self.config)
    def test_boolean_limit_rejected(self):
        with self.assertRaises(ValueError): s.make_config(self.entry,sys.executable,max_restarts=True)
    def test_relative_entry_rejected(self):
        with self.assertRaises(ValueError): s.make_config('fixture.py',sys.executable)
    def test_occupied_port_no_spawn(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); sock.listen(); self.setup_config(port=sock.getsockname()[1]); spawn=MagicMock()
            self.assertEqual(s.supervise(self.config,spawn=spawn),2); spawn.assert_not_called(); self.assertEqual(self.status()['state'],'port_in_use')
    def test_actual_clean_exit(self):
        self.setup_config(); self.assertEqual(s.supervise(self.config,check_port=lambda _:True),0); self.assertEqual(self.status()['restarts'],0)
    def test_actual_crash_recovery(self):
        self.entry.write_text("from pathlib import Path\np=Path('marker')\nif not p.exists():\n p.touch(); raise SystemExit(3)\nraise SystemExit(0)\n")
        self.setup_config(); delays=[]; self.assertEqual(s.supervise(self.config,sleep=delays.append,check_port=lambda _:True),0)
        self.assertEqual(delays,[5]); self.assertEqual(self.status()['restarts'],1)
    def test_actual_restart_budget(self):
        self.entry.write_text('raise SystemExit(3)'); self.setup_config(max_restarts=2); delays=[]
        self.assertEqual(s.supervise(self.config,sleep=delays.append,check_port=lambda _:True),2); self.assertEqual(delays,[5,10]); self.assertEqual(self.status()['state'],'restart_budget_exhausted')
    def test_entry_changed_between_restarts(self):
        self.entry.write_text('raise SystemExit(3)'); self.setup_config()
        with self.assertRaises(ValueError): s.supervise(self.config,sleep=lambda _: self.entry.write_text('raise SystemExit(0)'),check_port=lambda _:True)
    def test_no_overwrite_config(self):
        self.setup_config(); before=self.config.read_bytes()
        self.assertEqual(s.main(['init','--config',str(self.config),'--entry',str(self.entry)]),2); self.assertEqual(self.config.read_bytes(),before)
    def test_duplicate_lock(self):
        p=self.root/'lock'
        with s.local_lock(p):
            with self.assertRaises(OSError):
                with s.local_lock(p): pass
    def test_monitor_native_metrics(self):
        data=m.snapshot(); self.assertIn(data['metrics_status'],('available','psutil_not_installed','unavailable')); self.assertEqual(data['gpu']['status'],'not_configured')
        if data['metrics_status']=='available': self.assertGreater(data['ram_total_bytes'],0)
    def test_monitor_filters_secrets(self):
        p=self.root/'status.json'; p.write_text(json.dumps({'state':'running','timestamp':1,'restarts':0,'token':'dummy-secret'}))
        self.assertNotIn('dummy-secret',json.dumps(m.snapshot(status=p)))
    def test_monitor_invalid_gpu_path(self):
        with self.assertRaises(ValueError): m.gpu_metrics('nvidia-smi')
    def test_gpu_valid_response(self):
        p=self.root/'nvidia-smi'; p.touch()
        with patch('host_monitor.subprocess.run',return_value=MagicMock(stdout='10, 512, 4096, 50\n')) as run:
            result=m.gpu_metrics(str(p)); self.assertEqual(result['gpus'][0]['vram_total_mib'],4096); self.assertFalse(run.call_args.kwargs['shell'])

if __name__=='__main__': unittest.main()
