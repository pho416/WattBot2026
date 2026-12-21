import sys;sys.dont_write_bytecode=True
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'offline_dual_diagnostic_20261130';sys.path.insert(0,str(D))
import ctxlib,base59
from ctxlib import A,C,INV,P,blocks,tag,kind,tok,SC
import re,json
def norm(b):return re.sub(r'\s+',' ',b)
