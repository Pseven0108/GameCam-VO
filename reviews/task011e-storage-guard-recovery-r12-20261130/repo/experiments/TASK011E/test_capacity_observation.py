"""CPU regressions for the observed R11 compressed-write admission failure."""
import io
from pathlib import Path
import tempfile
import unittest
from stream_snapshot_io import BLOCK_SIZE,MINIMUM_FREE,StreamWriter,StreamReader,SpaceFloorError

MiB=1024**2
RESERVE=512*MiB

class CapacityObservation(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def writer(self,**kwargs):
  return StreamWriter(self.root/'snapshot.partial',output_reserve=RESERVE,**kwargs)
 def test_r11_two_read_guard_can_fail_without_wait(self):
  required=MINIMUM_FREE+RESERVE+4+MiB
  values=iter((required+8192,required-8192));waits=[]
  # Preserve the historical predicate to demonstrate the missing-wait failure.
  def legacy():
   if next(values)<required:waits.append(required)
   if next(values)<required:raise SpaceFloorError('R11 admission')
  with self.assertRaises(SpaceFloorError):legacy()
  self.assertEqual(waits,[])
 def test_threshold_crossing_after_observation_waits_on_next_write(self):
  free=[MINIMUM_FREE+RESERVE+20*MiB];waits=[]
  def wait(required):waits.append(required);free[0]=required+MiB;return 2.5
  w=self.writer(space_provider=lambda:free[0],wait_for_space=wait)
  required=MINIMUM_FREE+RESERVE+4+MiB
  values=iter((required+8192,required-8192))
  w.space_provider=lambda:next(values)
  try:
   w._emit(b'abcd')
   self.assertEqual(waits,[])
   free[0]=required-8192;w.space_provider=lambda:free[0]
   w._emit(b'efgh')
   self.assertEqual(waits,[required+BLOCK_SIZE])
   self.assertEqual(w.backpressure_seconds,2.5)
  finally:w.abort()
 def test_observed_shortfall_invokes_wait_before_header(self):
  free=[MINIMUM_FREE+RESERVE];waits=[]
  def wait(required):waits.append(required);free[0]=required+MiB;return 1.
  w=self.writer(space_provider=lambda:free[0],wait_for_space=wait)
  try:
   self.assertEqual(len(waits),1)
   self.assertGreaterEqual(waits[0],MINIMUM_FREE+RESERVE+MiB+BLOCK_SIZE)
  finally:w.abort()
 def test_wait_return_with_insufficient_capacity_still_stops(self):
  path=self.root/'snapshot.partial'
  with self.assertRaisesRegex(SpaceFloorError,'observed_free='):
   self.writer(space_provider=lambda:MINIMUM_FREE+RESERVE,wait_for_space=lambda _:0.)
  self.assertTrue(path.exists());self.assertEqual(path.stat().st_size,0)
 def test_stale_receiver_error_is_not_swallowed(self):
  def wait(_):raise RuntimeError('Archive receiver stale/foreign; no unsafe write')
  with self.assertRaisesRegex(RuntimeError,'stale/foreign'):
   self.writer(space_provider=lambda:MINIMUM_FREE,wait_for_space=wait)
  self.assertEqual((self.root/'snapshot.partial').stat().st_size,0)
 def test_concurrent_consumption_below_floor_still_stops(self):
  w=self.writer(space_provider=lambda:MINIMUM_FREE+RESERVE+20*MiB)
  values=iter((MINIMUM_FREE+RESERVE+20*MiB,MINIMUM_FREE-1));w.space_provider=lambda:next(values)
  try:
   with self.assertRaisesRegex(SpaceFloorError,'Concurrent filesystem'):w._emit(b'1234')
  finally:w.abort()
 def test_no_wait_callback_does_not_allow_low_capacity(self):
  with self.assertRaises(SpaceFloorError):self.writer(space_provider=lambda:MINIMUM_FREE+RESERVE)
 def test_unpressured_stream_is_byte_identical_to_legacy(self):
  class LegacyWriter(StreamWriter):
   def _emit(self,data):self.file.write(data);self.file.flush()
  payload=bytes(range(251))*100
  a=self.root/'new.gcz';b=self.root/'legacy.gcz'
  for cls,path in ((StreamWriter,a),(LegacyWriter,b)):
   w=cls(path,space_provider=lambda:MINIMUM_FREE+RESERVE+20*MiB,output_reserve=RESERVE)
   w.write(payload);w.finish()
  self.assertEqual(a.read_bytes(),b.read_bytes())
  with StreamReader(a) as r:self.assertEqual(r.read(),payload)

if __name__=='__main__':unittest.main(verbosity=2)
