import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from isolated_python import (runtime_manifest, stage_windows, verify_stage, podman_plan, digest_file, sandbox_xml, DISABLED)

class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.runtime = self.root / 'runtime'
        self.runtime.mkdir()
        (self.runtime / 'python.exe').write_bytes(b'fake executable, never executed')
        (self.runtime / 'python.zip').write_bytes(b'fixture')
        self.job = self.root / 'example.py'
        self.job.write_text('print("native text")')
        self.dest = self.root / 'staged'
        self.rh = runtime_manifest(self.runtime)['sha256']
        self.jh = digest_file(self.job)

    def stage(self, **kw):
        options = dict(runtime=self.runtime, script=self.job, destination=self.dest, runtime_sha256=self.rh, script_sha256=self.jh)
        options.update(kw)
        return stage_windows(**options)

    def test_read_only_maps(self):
        self.stage()
        root = ET.parse(self.dest / 'isolated_job.wsb').getroot()
        maps = root.findall('MappedFolders/MappedFolder')
        self.assertEqual(len(maps), 2)
        self.assertTrue(all(m.findtext('ReadOnly') == 'true' for m in maps))
        self.assertEqual({m.findtext('HostFolder') for m in maps}, {str(self.dest/'runtime'),str(self.dest/'input')})

    def test_guest_network_and_devices_disabled(self):
        self.stage()
        root = ET.parse(self.dest / 'isolated_job.wsb').getroot()
        self.assertTrue(all(root.findtext(x) == 'Disable' for x in DISABLED))
        self.assertEqual(root.findtext('ProtectedClient'),'Enable')
        self.assertEqual(root.findtext('MemoryInMB'),'3072')

    def test_source_unchanged_and_no_launch(self):
        receipt = self.stage()
        self.assertEqual(digest_file(self.job),self.jh)
        self.assertEqual(runtime_manifest(self.runtime)['sha256'], self.rh)
        self.assertFalse(receipt['launched'])
        self.assertFalse(receipt['public_approval'])
        self.assertTrue(verify_stage(self.dest)['integrity_verified'])
        self.assertFalse(verify_stage(self.dest)['runtime_isolation_verified'])

    def test_no_overwrite(self):
        self.stage()
        with self.assertRaises(ValueError): self.stage()

    def test_wrong_digest(self):
        with self.assertRaises(ValueError): self.stage(script_sha256='0'*64)
        self.assertFalse(self.dest.exists())

    def test_runtime_mutation(self):
        (self.runtime/'python.zip').write_bytes(b'changed')
        with self.assertRaises(ValueError): self.stage()

    def test_secret_filename_rejected(self):
        (self.runtime/'.env').write_text('synthetic')
        with self.assertRaises(ValueError): runtime_manifest(self.runtime)

    def test_symlink_rejected(self):
        (self.runtime/'link').symlink_to(self.job)
        with self.assertRaises(ValueError): runtime_manifest(self.runtime)

    def test_tampered_job(self):
        self.stage()
        (self.dest/'input'/'job.py').write_text('changed')
        with self.assertRaises(ValueError): verify_stage(self.dest)

    def test_tampered_config_and_receipt(self):
        self.stage()
        cfg=self.dest/'isolated_job.wsb'
        cfg.write_text(cfg.read_text().replace('<Networking>Disable','<Networking>Enable'))
        receipt=self.dest/'receipt.json'
        r=json.loads(receipt.read_text());r['config_sha256']=digest_file(cfg);receipt.write_text(json.dumps(r))
        with self.assertRaises(ValueError): verify_stage(self.dest)

    def test_extra_input_rejected(self):
        self.stage()
        (self.dest/'input'/'extra.txt').touch()
        with self.assertRaises(ValueError): verify_stage(self.dest)

    def test_memory_bounds(self):
        for m in (True, 0, 8193):
            with self.assertRaises(ValueError): self.stage(memory=m)

    def test_stage_inside_runtime_rejected(self):
        with self.assertRaises(ValueError): self.stage(destination=self.runtime/'nested')

    def test_xml_escape(self):
        xml=sandbox_xml('a&b','<input>')
        self.assertEqual(ET.fromstring(xml).findtext('MappedFolders/MappedFolder/HostFolder'),'a&b')

    def podman(self, **kw):
        bin=self.root/'podman'; bin.touch()
        inputs=self.root/'podman-input';inputs.mkdir(exist_ok=True);(inputs/'job.py').write_text('print(1)')
        opts=dict(binary=bin, image_id='sha256:'+'a'*64, input_dir=inputs);opts.update(kw)
        return podman_plan(**opts)

    def test_podman_preview_flags(self):
        r=self.podman(); argv=r['argv']
        for arg in ('--network=none','--read-only','--cap-drop=all','--security-opt=no-new-privileges','--pull=never','--http-proxy=false','--image-volume=ignore','--remote=false'):
            self.assertIn(arg,argv)
        self.assertFalse(r['launched']);self.assertTrue(r['requires_rootless_verified'])

    def test_podman_reject_mutable_tag(self):
        with self.assertRaises(ValueError): self.podman(image_id='python:latest')

    def test_podman_reject_extra_files(self):
        inputs=self.root/'extra';inputs.mkdir();(inputs/'job.py').touch();(inputs/'secret.txt').touch()
        with self.assertRaises(ValueError): self.podman(input_dir=inputs)

if __name__=='__main__': unittest.main()
