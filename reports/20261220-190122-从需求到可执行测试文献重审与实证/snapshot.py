"""Typed, order-sensitive snapshots of plain observations only. Exclude exceptions separately."""
import hashlib
def rep(y):
 if type(y) in (str,int,bool,bytes,type(None),float):return (type(y).__name__,repr(y))
 if type(y) in (list,tuple):return (type(y).__name__,[rep(v) for v in y])
 if type(y)==dict:return ('dict',[(rep(k),rep(v)) for k,v in y.items()])
 raise ValueError
def fingerprint(y):
 try:return hashlib.sha256(repr(rep(y)).encode()).hexdigest()
 except Exception:return None
