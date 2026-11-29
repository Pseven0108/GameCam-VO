import copy
import unittest
from sealed_terminal_reuse import verify_registered_terminal

class SealedTerminalTests(unittest.TestCase):
    def test_legacy_complete_unchanged(self):
        value=dict(status='COMPLETE',initialized=True)
        self.assertEqual(verify_registered_terminal(dict(terminal=value),value),'COMPLETE')
    def test_explicit_algorithm_failure_retained(self):
        value=dict(status='INITIALIZATION_FAILED',initialized=False)
        item=dict(terminal=value,approved_terminal_status='INITIALIZATION_FAILED',reuse_kind='SEALED_ALGORITHM_FAILURE')
        self.assertEqual(verify_registered_terminal(item,value),'INITIALIZATION_FAILED')
    def test_unregistered_algorithm_failure_rejected(self):
        value=dict(status='INITIALIZATION_FAILED',initialized=False)
        with self.assertRaises(ValueError):verify_registered_terminal(dict(terminal=value),value)
    def test_engineering_failure_never_skipped(self):
        value=dict(status='ENGINEERING_FAILURE',initialized=None)
        with self.assertRaises(ValueError):verify_registered_terminal(dict(terminal=value,approved_terminal_status='ENGINEERING_FAILURE'),value)
    def test_missing_classification_rejected(self):
        value=dict(status='INITIALIZATION_FAILED',initialized=False)
        with self.assertRaises(ValueError):verify_registered_terminal(dict(terminal=value,approved_terminal_status='INITIALIZATION_FAILED'),value)
    def test_changed_terminal_rejected(self):
        value=dict(status='INITIALIZATION_FAILED',initialized=False,job_key='a')
        item=dict(terminal=copy.deepcopy(value),approved_terminal_status='INITIALIZATION_FAILED',reuse_kind='SEALED_ALGORITHM_FAILURE')
        value['job_key']='b'
        with self.assertRaises(ValueError):verify_registered_terminal(item,value)
    def test_success_cannot_be_reclassified(self):
        value=dict(status='COMPLETE',initialized=True)
        with self.assertRaises(ValueError):verify_registered_terminal(dict(terminal=value,approved_terminal_status='INITIALIZATION_FAILED',reuse_kind='SEALED_ALGORITHM_FAILURE'),value)
    def test_no_claim_of_initialization_success(self):
        value=dict(status='INITIALIZATION_FAILED',initialized=True)
        with self.assertRaises(ValueError):verify_registered_terminal(dict(terminal=value,approved_terminal_status='INITIALIZATION_FAILED',reuse_kind='SEALED_ALGORITHM_FAILURE'),value)

if __name__=='__main__':unittest.main()
