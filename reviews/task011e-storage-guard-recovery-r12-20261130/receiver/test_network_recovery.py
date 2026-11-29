import errno
import subprocess
import unittest
from network_recovery import is_transient,inspect_with_reconnect

class Clock:
    def __init__(self):self.now=0.;self.waits=[]
    def time(self):return self.now
    def sleep(self,n):self.waits.append(n);self.now+=n

class ReconnectTests(unittest.TestCase):
    def run_ops(self,values,**kw):
        clock=Clock();events=[];source=iter(values);calls=[]
        def work():
            calls.append(1);v=next(source)
            if isinstance(v,BaseException):raise v
            return v
        result=inspect_with_reconnect(work,events.append,clock=clock.time,sleep=clock.sleep,**kw)
        return result,events,clock,calls
    def test_unchanged_success(self):
        value,events,clock,calls=self.run_ops([{'candidates':[]}])
        self.assertEqual(value,{'candidates':[]});self.assertEqual(events,[]);self.assertEqual(len(calls),1)
    def test_exact_observed_connection_close_recovers(self):
        error=RuntimeError('SSH operation exit 255: Connection closed by 198.18.0.18 port 31454')
        value,events,clock,calls=self.run_ops([error,{'ok':1}])
        self.assertEqual(value,{'ok':1});self.assertEqual([x['event'] for x in events],['RECONNECT','RECOVERED']);self.assertEqual(len(calls),2)
        self.assertTrue(all(x['research_job_restarted'] is False for x in events))
    def test_multiple_transients_then_success(self):
        _,events,clock,calls=self.run_ops([ConnectionResetError(),subprocess.TimeoutExpired('ssh',20),5])
        self.assertEqual(clock.waits,[1,2]);self.assertEqual(len(calls),3)
    def test_authentication_not_retried(self):
        self.assertFalse(is_transient(RuntimeError('SSH operation exit 255: Permission denied (publickey).')))
    def test_host_key_not_retried(self):
        self.assertFalse(is_transient(RuntimeError('SSH operation exit 255: Host key verification failed. Connection closed')))
    def test_data_integrity_failure_stops(self):
        events=[];calls=[]
        def fail():calls.append(1);raise ValueError('Transferred bytes differ')
        with self.assertRaisesRegex(ValueError,'Transferred bytes differ'):inspect_with_reconnect(fail,events.append)
        self.assertEqual(len(calls),1);self.assertEqual(events[0]['event'],'STOP')
    def test_remote_python_error_not_retried(self):
        self.assertFalse(is_transient(RuntimeError('SSH operation exit 1: checksum mismatch')))
    def test_exhaustion_is_bounded(self):
        clock=Clock();events=[];calls=[]
        def fail():calls.append(1);raise ConnectionError('disconnected')
        with self.assertRaises(ConnectionError):inspect_with_reconnect(fail,events.append,max_attempts=3,clock=clock.time,sleep=clock.sleep)
        self.assertEqual(len(calls),3);self.assertEqual(clock.waits,[1,2]);self.assertEqual(events[-1]['event'],'STOP')
    def test_deadline_is_bounded(self):
        clock=Clock();calls=[]
        def fail():calls.append(1);clock.now+=20;raise ConnectionError('disconnected')
        with self.assertRaises(ConnectionError):inspect_with_reconnect(fail,lambda x:None,maximum_seconds=25,clock=clock.time,sleep=clock.sleep)
        self.assertEqual(len(calls),2)
    def test_bad_limits(self):
        with self.assertRaises(ValueError):inspect_with_reconnect(lambda:1,lambda x:None,max_attempts=0)
    def test_network_errno(self):self.assertTrue(is_transient(OSError(errno.ENETUNREACH,'unreachable')))
    def test_file_permission_stops(self):self.assertFalse(is_transient(PermissionError(errno.EACCES,'denied')))

if __name__=='__main__':unittest.main()
