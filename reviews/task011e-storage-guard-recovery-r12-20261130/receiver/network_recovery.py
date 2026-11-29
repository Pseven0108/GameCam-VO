"""Bounded reconnects for read-only inspection; never retries research jobs."""
import errno
import subprocess
import time

def is_transient(error):
    if isinstance(error,(subprocess.TimeoutExpired,ConnectionError)):return True
    if isinstance(error,OSError):
        return error.errno in {errno.ECONNRESET,errno.ECONNABORTED,errno.ETIMEDOUT,errno.ENETUNREACH,errno.EHOSTUNREACH}
    message=str(error).lower()
    if not isinstance(error,RuntimeError) or not message.startswith('ssh operation exit 255:'):return False
    if any(x in message for x in ('host key','host identification','permission denied','authentication failed','no matching host')):return False
    return any(x in message for x in ('connection closed','connection reset','connection timed out','connection refused','connection aborted','operation timed out','broken pipe','network is unreachable','no route to host'))

def inspect_with_reconnect(operation,on_event,maximum_seconds=50,max_attempts=6,clock=time.monotonic,sleep=time.sleep):
    if maximum_seconds<=0 or max_attempts<1:raise ValueError('Reconnect limits must be positive')
    start=clock()
    for attempt in range(1,max_attempts+1):
        try:
            value=operation()
        except Exception as error:
            transient=is_transient(error)
            elapsed=clock()-start
            delay=min(2**(attempt-1),8)
            retry=transient and attempt<max_attempts and elapsed+delay<maximum_seconds
            on_event(dict(event='RECONNECT' if retry else 'STOP',attempt=attempt,
                          elapsed_seconds=elapsed,error_type=type(error).__name__,error=str(error),
                          transient=transient,research_job_restarted=False))
            if not retry:raise
            sleep(delay)
        else:
            if attempt>1:on_event(dict(event='RECOVERED',attempt=attempt,elapsed_seconds=clock()-start,research_job_restarted=False))
            return value
    raise AssertionError('Unreachable reconnect loop')
