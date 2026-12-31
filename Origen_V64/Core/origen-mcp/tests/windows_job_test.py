"""Native Windows acceptance tests. Skip on other operating systems."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = str(Path(__file__).resolve().parents[1] / 'scripts' / 'windows-job.py')
PYTHON = os.path.realpath(sys.executable)


def command(profile, code):
    return [PYTHON, '-I', SCRIPT, json.dumps(profile), PYTHON, '-I', '-c', code]


@unittest.skipUnless(os.name == 'nt', 'Requires Windows 10+ native Job APIs')
class WindowsJobTest(unittest.TestCase):
    def test_stdin_stdout_and_job_membership(self):
        code = '''import ctypes as c,sys
k=c.WinDLL('kernel32',use_last_error=True)
k.GetCurrentProcess.restype=c.c_void_p
k.IsProcessInJob.argtypes=[c.c_void_p,c.c_void_p,c.POINTER(c.c_int)]
b=c.c_int();assert k.IsProcessInJob(k.GetCurrentProcess(),None,c.byref(b)) and b.value
sys.stdout.buffer.write(sys.stdin.buffer.read())'''
        r = subprocess.run(command({'jobMemoryMiB': 256}, code), input=b'original\r\n\xff', capture_output=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, b'original\r\n\xff')

    def test_job_process_count_limit(self):
        code = '''import subprocess,sys
try:
 r=subprocess.run([sys.executable,'-I','-c','pass'],capture_output=True,timeout=5)
 print('blocked' if r.returncode else 'unexpected')
except OSError: print('blocked')'''
        r = subprocess.run(command({'maxProcesses': 1}, code), capture_output=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), b'blocked')

    def test_job_memory_cap(self):
        code = '''try:
 a=bytearray(256*1024*1024)
 print('unexpected')
except MemoryError: print('blocked')'''
        r = subprocess.run(command({'jobMemoryMiB': 128}, code), capture_output=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), b'blocked')

    def test_wrapper_exit_kills_job_descendants(self):
        code = '''import subprocess,sys,time
c=subprocess.Popen([sys.executable,'-I','-c','import time;time.sleep(60)'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print(c.pid,flush=True)
time.sleep(60)'''
        p = subprocess.Popen(command({}, code), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        h = None
        try:
            import queue, threading
            q = queue.Queue()
            threading.Thread(target=lambda: q.put(p.stdout.readline()), daemon=True).start()
            pid = int(q.get(timeout=10))
            k = ctypes.WinDLL('kernel32', use_last_error=True)
            k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k.OpenProcess.restype = wintypes.HANDLE
            k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            k.WaitForSingleObject.restype = wintypes.DWORD
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            h = k.OpenProcess(0x100000, False, pid)
            self.assertTrue(h)
            p.kill(); p.wait(timeout=10)
            self.assertEqual(k.WaitForSingleObject(h, 5000), 0)
        finally:
            if p.poll() is None:
                p.kill(); p.wait(timeout=10)
            if h: k.CloseHandle(h)
            p.stdout.close(); p.stderr.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
