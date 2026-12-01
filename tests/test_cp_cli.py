import subprocess, sys

def test_official_cli_exposes_cp_profiles_and_fails_closed():
    out = subprocess.run([sys.executable, '-m', 'wattbot', 'cp', 'run', '--profile', 'candidate_v2', '--input', 'x', '--out', 'y', '--cap-usd', '0.01'],
                         capture_output=True, text=True)
    assert out.returncode != 0 and 'refusing: paid dispatch needs both --live and --i-authorize-paid-calls' in out.stderr
    h = subprocess.run([sys.executable, '-m', 'wattbot', '--help'], capture_output=True, text=True)
    assert ' cp ' in h.stdout

def test_default_native_inference_profiles_unchanged():
    from wattbot import cli
    import argparse
    src = open(cli.__file__).read()
    assert "default='candidate'" in src and 'frozen_cp' not in src.split("sub.add_parser('inference'")[1].split("for name in ('run'")[0]
