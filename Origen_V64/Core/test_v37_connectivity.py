import json
import ssl
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from secure_connectivity import ReviewedEndpoint, ConnectivityMonitor, probe
from local_security_alerts import LocalSecurityAlerts
from persistent_audit import AuditJournal, AuditedManagedSecurity
from managed_enrollment import EnrollmentRegistry
from gateway_security import Grant
from test_gateway_security import ISS,AUD,OWNER,Verifier,access
from universal_router import RouteDenied


def endpoint(host='mcp.example.com',provider='cloudflare-named'):
    url='https://'+host+'/mcp'
    return ReviewedEndpoint(url,provider,'https://issuer.example.com',url)

class ConnectivityTests(unittest.TestCase):
    def setUp(self):
        self.a=endpoint(); self.b=endpoint('device.example.net','tailscale-funnel'); self.t=0
        self.approved=True; self.states={e.url:'negative_probe_passed' for e in (self.a,self.b)}
        self.calls=[]
        def check(e): self.calls.append(e.url); return self.states[e.url]
        self.m=ConnectivityMonitor((self.a,self.b),gate=lambda e:self.approved,check=check,clock=lambda:self.t)
    def step(self): self.t+=30; return self.m.poll()
    def test_exact_urls(self):
        for url in ('http://mcp.example.com/mcp','https://mcp.example.com/mcp?x=1','https://mcp.example.com:443/mcp','https://user@mcp.example.com/mcp','https://MCP.example.com/mcp','https://127.0.0.1/mcp','https://mcp.example.com/other'):
            with self.subTest(url=url), self.assertRaises(ValueError): ReviewedEndpoint(url,'cloudflare-named','https://issuer.example.com',url)
    def test_reject_temporary_private_and_wrong_audience(self):
        for provider in ('cloudflare-quick','tailscale-serve'):
            with self.assertRaises(ValueError): endpoint(provider=provider)
        with self.assertRaises(ValueError): ReviewedEndpoint(self.a.url,'cloudflare-named',self.a.issuer,self.b.url)
    def test_failover_hysteresis_and_fresh_auth(self):
        self.assertEqual(self.m.poll()['recommended_endpoint'],self.a.url)
        self.states[self.a.url]='unavailable'; r=self.step(); self.assertEqual(r['state'],'degraded'); self.assertIsNone(r['recommended_endpoint'])
        r=self.step(); self.assertEqual(r['state'],'alternate_recommended'); self.assertEqual(r['recommended_endpoint'],self.b.url)
        self.assertTrue(r['fresh_client_authentication_required']); self.assertFalse(r['automatic_command_replay']); self.assertFalse(r['network_configuration_changed'])
        self.states[self.a.url]='negative_probe_passed'; self.assertEqual(self.step()['recommended_endpoint'],self.b.url)
    def test_all_down(self):
        self.m.poll(); self.states=dict.fromkeys(self.states,'unavailable'); self.step(); r=self.step()
        self.assertEqual(r['state'],'unavailable'); self.assertIsNone(r['recommended_endpoint'])
        self.states[self.a.url]='negative_probe_passed'; self.assertEqual(self.step()['recommended_endpoint'],self.a.url)
    def test_security_fault_no_fallback(self):
        self.m.poll(); self.states[self.a.url]='security_fault'; self.assertEqual(self.step()['state'],'security_review_required'); self.assertIsNone(self.m.report()['recommended_endpoint'])
        self.states[self.a.url]='negative_probe_passed'; self.assertEqual(self.step()['state'],'security_review_required')
        with self.assertRaises(ValueError): self.m.reset(confirm='yes')
        self.m.reset(confirm='RESET CONNECTIVITY REVIEW'); self.assertEqual(self.step()['recommended_endpoint'],self.a.url)
    def test_revoked_gate_even_throttled(self):
        self.m.poll(); self.approved=False; self.assertEqual(self.m.poll()['state'],'security_review_required'); self.assertEqual(len(self.calls),2)
    def test_throttle(self):
        self.m.poll(); self.m.poll(); self.assertEqual(len(self.calls),2)
    def test_gate_rechecked_after_probe(self):
        def check(e): self.approved=False; return 'negative_probe_passed'
        self.m.check=check; self.assertEqual(self.m.poll()['state'],'security_review_required')
    def test_invalid_probe_result(self):
        self.states[self.a.url]=True; self.assertEqual(self.m.poll()['state'],'security_review_required')
    def test_gate_exception(self):
        self.m.gate=MagicMock(side_effect=RuntimeError('secret')); r=self.m.poll(); self.assertEqual(r['state'],'security_review_required'); self.assertNotIn('secret',json.dumps(r))
    def test_duplicate_endpoint(self):
        with self.assertRaises(ValueError): ConnectivityMonitor([self.a,self.a],gate=lambda _:True)
    def test_probe_sends_no_real_credentials(self):
        with patch('secure_connectivity.http.client.HTTPSConnection') as h:
            c=h.return_value; c.getresponse.return_value.status=401; c.getresponse.return_value.getheader.return_value='Bearer realm="mcp"'
            self.assertEqual(probe(self.a),'negative_probe_passed'); self.assertEqual(c.close.call_count,2)
            requests=c.request.call_args_list; self.assertNotIn('Authorization',requests[0].kwargs['headers']); self.assertEqual(requests[1].kwargs['headers']['Authorization'],'Bearer origen-negative-probe-not-a-token')
            self.assertTrue(h.call_args.kwargs['context'].check_hostname); self.assertEqual(h.call_args.kwargs['context'].verify_mode,ssl.CERT_REQUIRED)
    def test_probe_redirect_and_anonymous_success_rejected(self):
        for status in (200,302,401,403):
            with patch('secure_connectivity.http.client.HTTPSConnection') as h:
                c=h.return_value; c.getresponse.return_value.status=status; c.getresponse.return_value.getheader.return_value='Basic realm="mcp"'
                self.assertEqual(probe(self.a),'security_fault'); self.assertEqual(c.request.call_count,1)
    def test_probe_tls_failure_vs_outage(self):
        for error,expected in [(ssl.SSLCertVerificationError('bad certificate'),'security_fault'),(TimeoutError('timed out'),'unavailable')]:
            with patch('secure_connectivity.http.client.HTTPSConnection') as h:
                h.return_value.request.side_effect=error; self.assertEqual(probe(self.a),expected)

class AlertTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); p=Path(t.name)
        j=AuditJournal(p/'audit.db',b'a'*32,create=True); self.addCleanup(j.close)
        r=EnrollmentRegistry(p/'registry.db',create=True); self.addCleanup(r.close)
        self.s=AuditedManagedSecurity(ISS,AUD,{OWNER:(Grant('a','discover'),)},registry=r,journal=j,alert_threshold=2)
        self.s.register_local(OWNER,consent_ref='test-consent',expires_at=time.time()+600); self.s.approve_local(OWNER); self.s.resume(); self.t=0
        self.alerts=LocalSecurityAlerts(self.s,reminder=10,clock=lambda:self.t)
    async def test_denial_alert_without_account_lockout(self):
        for i in range(2):
            with self.assertRaises(RouteDenied):
                async with self.s.request(Verifier(None)): pass
        self.assertEqual(self.alerts.poll()['new'],[{'code':'request_denial_burst','severity':'warning'}]); self.assertFalse(self.s.local_report()['paused'])
        self.assertEqual(self.alerts.poll()['new'],[]); self.t=11; self.assertEqual(len(self.alerts.poll()['new']),1)
        async with self.s.request(Verifier(access())): pass
    async def test_critical_connectivity_pauses_active_handle(self):
        m=ConnectivityMonitor([endpoint()],gate=lambda _:True,check=lambda _:'security_fault'); m.poll(); self.alerts.connectivity=m
        async with self.s.request(Verifier(access())) as h:
            self.assertIn({'code':'connectivity_security_fault','severity':'critical'},self.alerts.poll()['new']); self.assertTrue(self.s.local_report()['paused']); self.assertFalse(await self.s.authorize(h,'a','discover'))
    def test_outage_does_not_pause(self):
        m=ConnectivityMonitor([endpoint()],gate=lambda _:True,check=lambda _:'unavailable'); m.poll(); self.alerts.connectivity=m
        self.assertIn({'code':'connectivity_unavailable','severity':'warning'},self.alerts.poll()['new']); self.assertFalse(self.s.local_report()['paused'])
    def test_audit_failure_alert(self):
        self.s.journal.broken=True; self.assertIn({'code':'audit_unavailable','severity':'critical'},self.alerts.poll()['new']); self.assertTrue(self.s.local_report()['paused'])
    def test_no_raw_identity_in_alert(self):
        self.s.pause(); result=json.dumps(self.alerts.poll()); self.assertNotIn('issuer.example',result); self.assertNotIn('owner',result)

class ConnectorTests(unittest.TestCase):
    def setUp(self):
        from named_connector_recovery import NamedConnectorRecovery
        from connectivity import plan,write_named_config
        import os
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name).resolve();p.chmod(0o700)
        self.bin=p/('cloudflared.exe' if os.name=='nt' else 'cloudflared');self.bin.write_bytes(b'fixture');self.bin.chmod(0o700)
        self.cred=p/'cred.json';self.cred.write_text('fixture-secret');self.cred.chmod(0o600);self.config=p/'tunnel.yml'
        self.ident='aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee';self.host='mcp.example.com'
        write_named_config(plan('cloudflare-named',self.bin,host=self.host,tunnel_id=self.ident,credentials=self.cred,config=self.config))
        self.t=0;self.allow=True;self.child=MagicMock();self.child.poll.return_value=None;self.spawn=MagicMock(return_value=self.child)
        self.c=NamedConnectorRecovery(self.bin,self.config,host=self.host,tunnel_id=self.ident,port=8767,gate=lambda _:self.allow,clock=lambda:self.t,spawn=self.spawn,max_restarts=1)
    def start(self):return self.c.start(confirm='START REVIEWED EXISTING TUNNEL')
    def test_requires_confirmation_and_review(self):
        with self.assertRaises(ValueError):self.c.start(confirm='yes')
        self.allow=False;self.assertEqual(self.start()['state'],'security_review_required');self.spawn.assert_not_called()
    def test_owned_restart_and_budget(self):
        self.assertEqual(self.start()['state'],'process_running');self.child.poll.return_value=1
        self.assertEqual(self.c.tick()['state'],'backoff');self.t=4;self.c.tick();self.assertEqual(self.spawn.call_count,1)
        self.t=5;self.child.poll.return_value=None;self.assertEqual(self.c.tick()['state'],'process_running');self.assertEqual(self.spawn.call_count,2)
        self.child.poll.return_value=1;self.assertEqual(self.c.tick()['state'],'restart_budget_exhausted')
    def test_clean_exit_no_restart(self):
        self.start();self.child.poll.return_value=0;self.assertEqual(self.c.tick()['state'],'clean_exit');self.t=500;self.c.tick();self.assertEqual(self.spawn.call_count,1)
    def test_changed_credentials_stop_owned(self):
        self.start();self.cred.write_text('changed');self.assertEqual(self.c.tick()['state'],'security_review_required');self.child.terminate.assert_called_once();self.assertNotIn('changed',json.dumps(self.c.report()))
    def test_gate_revocation_stops_owned(self):
        self.start();self.allow=False;self.c.tick();self.child.terminate.assert_called_once();self.assertEqual(self.c.state,'security_review_required')
    def test_no_shell_or_credential_in_args(self):
        self.start();args=self.spawn.call_args;self.assertFalse(args.kwargs['shell']);self.assertNotIn('fixture-secret',str(args));self.assertEqual(args.args[0][-2:],['run',self.ident]);self.assertEqual(self.c.stop()['state'],'stopped');self.child.terminate.assert_called_once()

    @unittest.skipIf(__import__('os').name=='nt','POSIX fixture; Windows runtime separate')
    def test_real_local_subprocess_restarts_without_network(self):
        import subprocess,sys
        from named_connector_recovery import NamedConnectorRecovery
        self.bin.write_text('#!'+sys.executable+'\nimport sys\nsys.exit(7)\n');self.bin.chmod(0o700)
        c=NamedConnectorRecovery(self.bin,self.config,host=self.host,tunnel_id=self.ident,port=8767,gate=lambda _:True,clock=lambda:self.t,max_restarts=1)
        self.addCleanup(c.stop)
        c.start(confirm='START REVIEWED EXISTING TUNNEL'); self.assertEqual(c._child.wait(timeout=5),7)
        self.assertEqual(c.tick()['state'],'backoff');self.t=5;c.tick();self.assertEqual(c._child.wait(timeout=5),7)
        self.assertEqual(c.tick()['state'],'restart_budget_exhausted')
