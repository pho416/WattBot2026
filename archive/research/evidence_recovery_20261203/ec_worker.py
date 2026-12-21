import os, sys, importlib.util
W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'; M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); os.environ['WATTBOT_ASSET_ROOT'] = M
import wattbot
wattbot.__path__.append(W + '/wattbot')
spec = importlib.util.spec_from_file_location('evidence_completion_regen', W + '/repro/cp_runtime/evidence_completion_regen.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
raise SystemExit(mod.main(sys.argv[1:]))
