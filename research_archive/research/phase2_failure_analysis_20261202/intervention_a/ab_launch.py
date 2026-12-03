"""Sets OPENROUTER_API_KEY from the existing loader (value never printed/logged) then execs the run script."""
import os, sys
sys.path.insert(0, '.')
from repro.stage15.stage15_runner import _load_openrouter_key
os.environ['OPENROUTER_API_KEY'] = _load_openrouter_key()
os.execvp('bash', ['bash', sys.argv[1], sys.argv[2]])
