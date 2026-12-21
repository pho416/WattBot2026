"""Build the two retrieval stores the production pipeline reads. Both wrap existing historical code; neither has been re-run since the
server cleanup, and the sidecar builder was previously only invoked from the Stage 8D research script. Treat as UNVERIFIED.

  python scripts/build_indexes.py native    # KohakuRAG KVault (native.db + manifest.json); slow (embeds the whole corpus on CPU), needs the Jina model
  python scripts/build_indexes.py sidecar   # authenticated FTS5 sidecar over the native nodes (read by wattbot.retrieval.lexical_ranking.FTS)
"""
import asyncio, json, shutil, sqlite3, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REFERENCE = ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku'
NATIVE = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index'
SIDECAR = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite'


def native():
    from wattbot.native.kohaku_live import prepare
    asyncio.run(prepare(ROOT, REFERENCE, NATIVE))


def sidecar():
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import upstream
    upstream(REFERENCE)
    from kohakurag.datastore import KVaultNodeStore
    from wattbot.native.offline_replay import SourceAuthenticator, build_authenticated_bm25_sidecar
    if not (NATIVE / 'native.db').is_file():
        sys.exit('build the native index first')
    SIDECAR.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='wattbot-sidecar-')) / 'native.db'
    shutil.copy2(NATIVE / 'native.db', tmp)      # KVault writes metadata on open; never touch the original
    corpus = Corpus.load(ROOT)
    conn, meta = build_authenticated_bm25_sidecar(KVaultNodeStore(tmp), corpus, ROOT, SIDECAR, SourceAuthenticator(corpus, ROOT))
    conn.commit(); conn.close()
    (SIDECAR.parent / 'BM25_SIDECAR_MANIFEST.json').write_text(json.dumps(meta, indent=2))
    print('wrote', SIDECAR)


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ('native', 'sidecar'):
        sys.exit(__doc__)
    {'native': native, 'sidecar': sidecar}[sys.argv[1]]()
