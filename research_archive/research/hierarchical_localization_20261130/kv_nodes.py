"""Read-only loader for the pinned Kohaku native index (existing artifact; no rebuild)."""
import re, sqlite3, kohakuvault as kv
DB='outputs/research/backbone_duel_20261114/kohaku_index/native.db'
def load(docs):
    c=sqlite3.connect('file:%s?mode=ro'%DB,uri=True); p=kv.DataPacker('msgpack'); out={}
    for d in docs:
        for k,v in c.execute("select key,value from rag_nodes_kv where key=? or key like ?",(d.encode(),d.replace('_','\\_')+":%" ) ) if False else c.execute("select key,value from rag_nodes_kv where key>=? and key<?",(d.encode(),d.encode()+b';')):
            k=k.decode()
            if k!=d and not k.startswith(d+':'): continue
            try: out[k]=p.unpack(v[10:],0)
            except Exception: pass
    return out
