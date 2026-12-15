"""Run in the KiCad 9 Python environment. Inspect copper islands using immutable CE02 visitor."""
from basis import *
import pcbnew as k
import ast
source=(D/'ce2/kgraph.py').read_text()
assert info(source.encode())==obj('ce5/T0.json')['inputs']['ce2/kgraph.py']
visitor=next(s for s in ast.parse(source).body if isinstance(s,ast.FunctionDef) and s.name=='inspect')
exec(compile(ast.Module(body=[visitor],type_ignores=[]),'inspect-from-fixed-CE02','exec'))
e={}
for i in (1,2,3):
 r=inspect(k.LoadBoard(str(board(i))))
 old=obj('ce4/copper.json')[str(i)]
 assert sha(enc(r['groups']))==old['island_sha'] and r['tracks']==old['segments']
 e[str(i)]={p:r[p]for p in ('groups','layers','thickness','tracks')}
record('copper.json',e)
