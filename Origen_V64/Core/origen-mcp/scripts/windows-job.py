"""Optional Windows 10+ job launcher. No shell, no security-token/filesystem sandbox.
Uses creation-time job assignment, not launch-then-attach. Fails closed on API failure.
Only the reviewed child executable receives the three explicitly listed std handles.
"""
import sys
import os
import subprocess
import ctypes as C
from ctypes import wintypes as W


def run():
    if os.name != 'nt':
        raise RuntimeError('Windows required')
    import json
    profile = json.loads(sys.argv[1])
    command = sys.argv[2:]
    if not command or not os.path.isabs(command[0]) or not command[0].lower().endswith('.exe'):
        raise ValueError('native absolute executable required')
    if set(profile) - {'jobMemoryMiB', 'jobCpuSeconds', 'maxProcesses'}:
        raise ValueError('invalid job settings')
    for key, low, high in [('jobMemoryMiB', 64, 65536), ('jobCpuSeconds', 1, 3600), ('maxProcesses', 1, 128)]:
        if key in profile and (type(profile[key]) is not int or not low <= profile[key] <= high):
            raise ValueError('invalid job limit')
    k = C.WinDLL('kernel32', use_last_error=True)
    P = C.c_void_p
    S = C.c_size_t
    H = W.HANDLE
    D = W.DWORD
    B = W.BOOL
    L = C.c_longlong
    class Basic(C.Structure):
        _fields_ = [('perProcess', L), ('perJob', L), ('flags', D), ('minWs', S), ('maxWs', S), ('active', D), ('affinity', S), ('priority', D), ('scheduling', D)]
    class Io(C.Structure):
        _fields_ = [(x, C.c_ulonglong) for x in ('readOp', 'writeOp', 'otherOp', 'readBytes', 'writeBytes', 'otherBytes')]
    class Extended(C.Structure):
        _fields_ = [('basic', Basic), ('io', Io), ('processMem', S), ('jobMem', S), ('peakProcess', S), ('peakJob', S)]
    class Startup(C.Structure):
        _fields_ = [('cb', D), ('reserved', W.LPWSTR), ('desktop', W.LPWSTR), ('title', W.LPWSTR), ('x', D), ('y', D), ('xSize', D), ('ySize', D), ('xCount', D), ('yCount', D), ('fill', D), ('flags', D), ('show', W.WORD), ('reserved2len', W.WORD), ('reserved2', P), ('stdin', H), ('stdout', H), ('stderr', H)]
    class StartupEx(C.Structure):
        _fields_ = [('si', Startup), ('attrs', P)]
    class ProcessInfo(C.Structure):
        _fields_ = [('process', H), ('thread', H), ('pid', D), ('tid', D)]
    def api(name, result, *args):
        f = getattr(k, name); f.restype = result; f.argtypes = args; return f
    create_job = api('CreateJobObjectW', H, P, W.LPCWSTR)
    set_job = api('SetInformationJobObject', B, H, C.c_int, P, D)
    close = api('CloseHandle', B, H)
    current = api('GetCurrentProcess', H)
    std = api('GetStdHandle', H, D)
    duplicate = api('DuplicateHandle', B, H, H, H, C.POINTER(H), D, B, D)
    init = api('InitializeProcThreadAttributeList', B, P, D, D, C.POINTER(S))
    update = api('UpdateProcThreadAttribute', B, P, D, S, P, S, P, P)
    delete = api('DeleteProcThreadAttributeList', None, P)
    create = api('CreateProcessW', B, W.LPCWSTR, W.LPWSTR, P, P, B, D, P, W.LPCWSTR, C.POINTER(StartupEx), C.POINTER(ProcessInfo))
    wait = api('WaitForSingleObject', D, H, D)
    exitcode = api('GetExitCodeProcess', B, H, C.POINTER(D))
    resume = api('ResumeThread', D, H)
    def require(ok):
        if not ok:
            raise C.WinError(C.get_last_error())
    job = create_job(None, None)
    require(job)
    duplicated = []
    attrs = None
    initialized = False
    pi = ProcessInfo()
    try:
        lim = Extended(); lim.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE
        if 'jobMemoryMiB' in profile:
            lim.basic.flags |= 0x200; lim.jobMem = profile['jobMemoryMiB'] * 1024 * 1024
        if 'jobCpuSeconds' in profile:
            lim.basic.flags |= 0x4; lim.basic.perJob = profile['jobCpuSeconds'] * 10000000
        if 'maxProcesses' in profile:
            lim.basic.flags |= 0x8; lim.basic.active = profile['maxProcesses']
        require(set_job(job, 9, C.byref(lim), C.sizeof(lim)))
        # Duplicate exactly stdin/stdout/stderr; no broad handle inheritance.
        for index in (-10, -11, -12):
            h = std(index & 0xffffffff)
            require(h and h != P(-1).value)
            copy = H()
            require(duplicate(current(), h, current(), C.byref(copy), 0, True, 2))
            duplicated.append(copy.value)
        n = S(0)
        init(None, 2, 0, C.byref(n))
        require(n.value > 0)
        storage = C.create_string_buffer(n.value)
        attrs = C.cast(storage, P)
        require(init(attrs, 2, 0, C.byref(n))); initialized = True
        handle_list = (H * 3)(*duplicated)
        job_list = (H * 1)(job)
        require(update(attrs, 0, 0x00020002, C.cast(handle_list, P), C.sizeof(handle_list), None, None))
        # PROC_THREAD_ATTRIBUTE_JOB_LIST, supported on Windows 10+.
        require(update(attrs, 0, 0x0002000D, C.cast(job_list, P), C.sizeof(job_list), None, None))
        si = StartupEx(); si.si.cb = C.sizeof(si); si.si.flags = 0x100; si.attrs = attrs
        si.si.stdin, si.si.stdout, si.si.stderr = duplicated
        cmdline = C.create_unicode_buffer(subprocess.list2cmdline(command))
        # Extended startup info + no console + suspended. Job attached at creation.
        require(create(command[0], cmdline, None, None, True, 0x00080000 | 0x08000000 | 4, None, None, C.byref(si), C.byref(pi)))
        for h in duplicated:
            close(h)
        duplicated.clear()
        require(resume(pi.thread) != 0xffffffff)
        require(wait(pi.process, 0xffffffff) == 0)
        code = D(); require(exitcode(pi.process, C.byref(code)))
        return code.value
    finally:
        # Closing the last non-inherited job handle terminates remaining members.
        close(job)
        if pi.thread: close(pi.thread)
        if pi.process: close(pi.process)
        if initialized: delete(attrs)
        for h in duplicated: close(h)


if __name__ == '__main__':
    try:
        status = run()
    except Exception:
        print('Origen Windows Job launch failed; no unrestricted fallback.', file=sys.stderr)
        sys.exit(125)
    C.WinDLL('kernel32').ExitProcess(C.c_uint32(status))
