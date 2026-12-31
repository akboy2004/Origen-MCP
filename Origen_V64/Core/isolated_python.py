"""Opt-in, local-owner isolation staging. Never executes code on the host.
Windows Sandbox configuration and a rootless Podman command preview.
These are configuration helpers, not runtime isolation attestation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import xml.etree.ElementTree as ET

MAX_SCRIPT = 4 * 1024 * 1024
MAX_RUNTIME = 1024 * 1024 * 1024
MAX_FILES = 12000
DISABLED = ('VGpu', 'Networking', 'AudioInput', 'VideoInput', 'PrinterRedirection', 'ClipboardRedirection')


def plain_path(value, *, directory=False):
    p = Path(value)
    if not p.is_absolute() or p.resolve(strict=True) != p:
        raise ValueError('Use an existing absolute canonical path, without links')
    for part in (p, *p.parents):
        s = part.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Links and reparse points are not supported')
    s = p.stat()
    if not (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)):
        raise ValueError('Unexpected file type')
    return p


def digest_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def runtime_manifest(root):
    root = plain_path(root, directory=True)
    if not (root / 'python.exe').is_file():
        raise ValueError('Select a dedicated portable Windows Python runtime')
    entries = []
    total = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs + files):
            path = Path(base) / name
            s = path.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Runtime contains link or reparse point')
            if stat.S_ISDIR(s.st_mode):
                continue
            if not stat.S_ISREG(s.st_mode):
                raise ValueError('Runtime contains special file')
            # A dedicated distribution, never a home folder or credential bundle.
            if name.lower() in ('.env', 'id_rsa', 'id_ed25519', 'credentials.json', 'secrets.json') or name.lower().endswith(('.pem', '.pfx', '.key')):
                raise ValueError('Runtime contains potential secret file')
            total += s.st_size
            if total > MAX_RUNTIME or len(entries) >= MAX_FILES:
                raise ValueError('Portable runtime exceeds staging limit')
            entries.append((path.relative_to(root).as_posix(), s.st_size, digest_file(path)))
    entries.sort()
    data = json.dumps(entries, ensure_ascii=True, separators=(',', ':')).encode()
    return {'sha256': hashlib.sha256(data).hexdigest(), 'files': len(entries), 'bytes': total}


def check_digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('Expected a locally reviewed lowercase SHA-256')
    return value


def check_memory(memory):
    if type(memory) is not int or not 2048 <= memory <= 8192:
        raise ValueError('Memory must be 2048–8192 MiB')
    return memory


def sandbox_xml(runtime, inputs, memory=3072):
    cfg = ET.Element('Configuration')
    for tag in DISABLED:
        ET.SubElement(cfg, tag).text = 'Disable'
    ET.SubElement(cfg, 'ProtectedClient').text = 'Enable'
    ET.SubElement(cfg, 'MemoryInMB').text = str(check_memory(memory))
    maps = ET.SubElement(cfg, 'MappedFolders')
    for host, guest in ((runtime, r'C:\OrigenRuntime'), (inputs, r'C:\OrigenInput')):
        m = ET.SubElement(maps, 'MappedFolder')
        ET.SubElement(m, 'HostFolder').text = str(host)
        ET.SubElement(m, 'SandboxFolder').text = guest
        ET.SubElement(m, 'ReadOnly').text = 'true'
    cmd = ET.SubElement(cfg, 'LogonCommand')
    # No user-controlled command interpolation. Output stays inside the guest.
    ET.SubElement(cmd, 'Command').text = r'cmd.exe /d /k C:\OrigenRuntime\python.exe -I -B -u C:\OrigenInput\job.py'
    return ET.tostring(cfg, encoding='unicode') + '\n'


def stage_windows(runtime, script, destination, *, runtime_sha256, script_sha256, memory=3072):
    """Stage copies, not live project directories. Does not start Windows Sandbox."""
    root = plain_path(runtime, directory=True)
    source = plain_path(script)
    dest = Path(destination)
    check_memory(memory)
    if source.suffix.lower() != '.py' or source.stat().st_size > MAX_SCRIPT:
        raise ValueError('A reviewed .py file within the size limit is required')
    if not dest.is_absolute() or dest.exists() or dest.is_symlink():
        raise ValueError('Use a new absolute staging directory')
    parent = plain_path(dest.parent, directory=True)
    if dest != parent / dest.name or root == parent or root in parent.parents or source == dest:
        raise ValueError('Stage outside the source runtime')
    if runtime_manifest(root)['sha256'] != check_digest(runtime_sha256) or digest_file(source) != check_digest(script_sha256):
        raise ValueError('Review digest mismatch')
    dest.mkdir(mode=0o700)
    try:
        # Source paths must remain under local owner control during staging.
        shutil.copytree(root, dest / 'runtime', symlinks=True)
        (dest / 'input').mkdir(mode=0o700)
        shutil.copyfile(source, dest / 'input' / 'job.py')
        if runtime_manifest(dest / 'runtime')['sha256'] != runtime_sha256 or digest_file(dest / 'input' / 'job.py') != script_sha256:
            raise ValueError('Staged files changed during copy')
        cfg = dest / 'isolated_job.wsb'
        cfg.write_text(sandbox_xml(dest / 'runtime', dest / 'input', memory), encoding='utf-8')
        receipt = {'mode': 'windows-sandbox', 'runtime_sha256': runtime_sha256, 'script_sha256': script_sha256,
                   'config_sha256': digest_file(cfg), 'launched': False, 'runtime_isolation_verified': False,
                   'host_write_mapping': False, 'network_requested': 'disabled', 'public_approval': False}
        (dest / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
        return receipt
    except BaseException:
        shutil.rmtree(dest)
        raise


def verify_stage(destination):
    dest = plain_path(destination, directory=True)
    r = json.loads(plain_path(dest / 'receipt.json').read_text(encoding='utf-8'))
    cfg = plain_path(dest / 'isolated_job.wsb')
    inp = plain_path(dest / 'input', directory=True)
    if sorted(p.name for p in inp.iterdir()) != ['job.py']:
        raise ValueError('Unexpected input files')
    if digest_file(cfg) != check_digest(r['config_sha256']) or runtime_manifest(dest / 'runtime')['sha256'] != check_digest(r['runtime_sha256']) or digest_file(plain_path(inp / 'job.py')) != check_digest(r['script_sha256']):
        raise ValueError('Staging integrity mismatch')
    # Independently regenerate security policy; a modified receipt cannot approve unsafe XML.
    xml = ET.fromstring(cfg.read_text(encoding='utf-8'))
    memory = int(xml.findtext('MemoryInMB'))
    if cfg.read_text(encoding='utf-8') != sandbox_xml(dest / 'runtime', inp, memory):
        raise ValueError('Unsafe sandbox configuration')
    return {'integrity_verified': True, 'runtime_isolation_verified': False, 'public_approval': False}


def podman_plan(binary, image_id, input_dir, *, memory=2048, cpus=2):
    """Preview only: rootless Linux, no pull or host writable mounts."""
    executable = plain_path(binary)
    if executable.name != 'podman' or not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValueError('Reviewed Podman executable and immutable local image ID required')
    inputs = plain_path(input_dir, directory=True)
    if sorted(p.name for p in inputs.iterdir()) != ['job.py']:
        raise ValueError('Only a dedicated input directory containing job.py may be mapped')
    script = plain_path(inputs / 'job.py')
    if script.stat().st_size > MAX_SCRIPT or any(c in str(inputs) for c in ',\r\n'):
        raise ValueError('Invalid script or mount path')
    if type(cpus) is not int or not 1 <= cpus <= 4:
        raise ValueError('CPU limit must be 1–4')
    check_memory(memory)
    argv = [str(executable), '--remote=false', 'run', '--rm', '--pull=never', '--network=none', '--read-only',
            '--image-volume=ignore', '--cap-drop=all', '--security-opt=no-new-privileges', '--userns=keep-id', '--pids-limit=64',
            f'--memory={memory}m', f'--cpus={cpus}', '--http-proxy=false', '--log-driver=none',
            '--mount', f'type=bind,src={inputs},target=/input,ro', '--entrypoint=python', image_id,
            '-I', '-B', '-u', '/input/job.py']
    return {'argv': argv, 'script_sha256': digest_file(script), 'executable_sha256': digest_file(executable),
            'requires_rootless_verified': True, 'launched': False, 'runtime_isolation_verified': False, 'public_approval': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest='mode', required=True)
    r = s.add_parser('inspect-runtime'); r.add_argument('runtime')
    a = s.add_parser('stage-windows'); a.add_argument('--runtime', required=True); a.add_argument('--script', required=True); a.add_argument('--destination', required=True); a.add_argument('--runtime-sha256', required=True); a.add_argument('--script-sha256', required=True); a.add_argument('--memory', type=int, default=3072)
    v = s.add_parser('verify-stage'); v.add_argument('destination')
    b = s.add_parser('podman-preview'); b.add_argument('--binary', required=True); b.add_argument('--image-id', required=True); b.add_argument('--input-dir', required=True); b.add_argument('--memory', type=int, default=2048); b.add_argument('--cpus', type=int, default=2)
    args = vars(p.parse_args()); mode = args.pop('mode')
    if mode == 'inspect-runtime': result = runtime_manifest(**{'root': args['runtime']})
    elif mode == 'stage-windows': result = stage_windows(**args)
    elif mode == 'verify-stage': result = verify_stage(**args)
    else: result = podman_plan(**args)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
