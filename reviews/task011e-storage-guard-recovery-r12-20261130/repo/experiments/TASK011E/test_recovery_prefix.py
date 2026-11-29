"""CPU-only tests for exact-prefix reuse and source-bound archive references."""
import csv,hashlib,json,pathlib,tempfile,unittest
from resume_support import verify_reused_successes,verify_reused_job

def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Reuse(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();r=pathlib.Path(self.tmp.name);self.task=r/'new';self.old=r/'old'
        write(self.old/'configs/ATTEMPT_IDENTITY.json',dict(attempt_id='old'))
        self.plan=[];records=[]
        for n in range(51):
            key=f'key_{n:03d}';j=dict(job_key=key,arm='A0',seed='43',order=str(n+1));self.plan.append(j)
            if n==50:
                write(self.old/'execution_ledger'/key/'TERMINAL.json',dict(status='ENGINEERING_FAILURE',job_key=key));continue
            run='runs/43/window'+str(n)+'/A0';ledger='execution_ledger/'+key
            artifact=self.old/run/'value.txt';artifact.parent.mkdir(parents=True);artifact.write_text(str(n))
            v=dict(status='COMPLETE',job_key=key,arm='A0',seed=43,artifacts=[dict(path=artifact.relative_to(self.old).as_posix(),bytes=artifact.stat().st_size,sha256=digest(artifact))])
            term=self.old/ledger/'TERMINAL.json';write(term,v)
            for name in [run,ledger]:
                target=self.task/name;target.parent.mkdir(parents=True,exist_ok=True)
                try:target.symlink_to(self.old/name,target_is_directory=True)
                except OSError as error:
                    if getattr(error,'winerror',None)==1314:self.skipTest('Historical directory references require symlink privilege')
                    raise
            records.append(dict(job_key=key,source_stage=str(self.old),ledger_relative=ledger,run_relative=run,terminal=v,terminal_sha256=digest(term)))
        self.registry=dict(approved_reuse_prefix=50,reused_jobs=records,failed_job='key_050',source_task=str(self.old),failed_terminal_sha256=digest(self.old/'execution_ledger/key_050/TERMINAL.json'))
        write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        with (self.task/'configs/EXECUTION_ORDER.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(self.plan[0]));w.writeheader();w.writerows(self.plan)
    def tearDown(self):self.tmp.cleanup()
    def test_exact50_prefix_passes(self):self.assertEqual(len(verify_reused_successes(self.task)),50)
    def test_changed_terminal_stops(self):
        (self.old/'execution_ledger/key_000/TERMINAL.json').write_text('{}')
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_changed_artifact_stops(self):
        (self.old/'runs/43/window0/A0/value.txt').write_text('corrupt')
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_reordered_prefix_stops(self):
        self.registry['reused_jobs'].reverse();write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_wrong_prefix_count_stops(self):
        self.registry['approved_reuse_prefix']=51;write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_failed_job_change_stops(self):
        self.registry['failed_job']='other';write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_changed_old_failure_stops(self):
        (self.old/'execution_ledger/key_050/TERMINAL.json').write_text('{}')
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_unregistered_job_stops(self):
        with self.assertRaises(ValueError):verify_reused_job(self.task,self.plan[50])
    def test_replaced_reference_stops(self):
        link=self.task/'execution_ledger/key_000';link.unlink();link.mkdir()
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_science_and_approval_frozen(self):
        real=pathlib.Path(__file__).resolve().parent
        if not (real/'RUNTIME_AUTHORIZATION.json').exists():self.skipTest('R7 authorization is generated after remote evidence is sealed')
        grant=json.loads((real/'RUNTIME_AUTHORIZATION.json').read_text());reg=json.loads((real/'configs/RESUME_REGISTRY.json').read_text())
        self.assertEqual(len(grant['approved_job_keys']),146)
        self.assertEqual(reg['approved_reuse_prefix'],139)
        self.assertEqual(reg['next_failed_job'],grant['approved_job_keys'][0])
        self.assertIn(reg['r6_failed_job'],[r['job_key'] for r in reg['reused_jobs']])
        self.assertFalse({r['job_key'] for r in reg['reused_jobs']} & set(grant['approved_job_keys']))
    def test_same_job_multiple_failures_bind_exact_source(self):
        oldterm=self.old/'execution_ledger/key_050/TERMINAL.json'
        other=self.old.parent/'second'
        newterm=other/'execution_ledger/key_050/TERMINAL.json'
        write(newterm,dict(status='ENGINEERING_FAILURE',job_key='key_050',attempt='second'))
        self.registry.update(next_failed_job='key_050',next_failed_source_task=str(other),
            next_failed_terminal_sha256=digest(newterm),preserved_failures=[
                dict(source_task=str(source),terminal_relative='execution_ledger/key_050/TERMINAL.json',
                     job_key='key_050',terminal_sha256=digest(term))
                for source,term in ((self.old,oldterm),(other,newterm))])
        write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        self.assertEqual(len(verify_reused_successes(self.task)),50)
    def test_retry_source_mismatch_stops(self):
        self.registry.update(next_failed_job='key_050',next_failed_source_task='wrong-source',
            next_failed_terminal_sha256=self.registry['failed_terminal_sha256'])
        write(self.task/'configs/RESUME_REGISTRY.json',self.registry)
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
if __name__=='__main__':unittest.main(verbosity=2)
