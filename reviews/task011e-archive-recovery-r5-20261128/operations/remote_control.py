"""Read-only visualization/monitor transport for the new attempt."""
import json,pathlib
from transport import remote,command,PYTHON,BASE
_deployment=json.loads((BASE/'DEPLOYMENT.json').read_text(encoding='utf-8'))
REMOTE=_deployment['root'];REMOTE_TASK=_deployment['task']
