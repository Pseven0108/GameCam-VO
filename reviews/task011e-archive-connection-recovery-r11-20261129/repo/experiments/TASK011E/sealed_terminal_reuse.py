"""Accept only explicitly registered, immutable algorithm-failure terminals."""

def verify_registered_terminal(item,value):
    expected=item.get('approved_terminal_status','COMPLETE')
    if expected not in ('COMPLETE','INITIALIZATION_FAILED'):
        raise ValueError('Engineering or unknown terminals cannot be reused')
    if value!=item['terminal'] or value.get('status')!=expected:
        raise ValueError('Sealed terminal contents/status changed')
    if expected=='INITIALIZATION_FAILED':
        if item.get('reuse_kind')!='SEALED_ALGORITHM_FAILURE' or value.get('initialized') is not False:
            raise ValueError('Algorithm-failure reuse lacks explicit frozen admission')
    return expected
