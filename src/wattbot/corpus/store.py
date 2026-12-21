"""Read-only structured corpus and targeted, source-hashed PDF recovery."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re

from wattbot.common import digest, file_hash, read_jsonl
from wattbot.contracts import ContractError, EvidenceError, EvidencePacket, SourceSpan


def clean(text: str) -> str:
    # Whitespace normalization only. Removing punctuation can turn 1*2 into 12
    # or change equations and manufacture an apparent original-source anchor.
    return re.sub(r"\s+", " ", text).strip()


def table_rows(text: str) -> dict | None:
    lines = text.splitlines(keepends=True)
    rows, offset = [], 0
    for line in lines:
        if line.lstrip().startswith("|") and line.count("|") >= 2:
            # Remove exactly one exterior delimiter, preserving empty corner
            # cells. strip('|') shifts every model column in ||H100|H20|.
            inner=line.strip()[1:]
            if inner.endswith('|'):
                inner=inner[:-1]
            cells = [c.strip() for c in inner.split("|")]
            if not all(re.fullmatch(r"[:\- ]*", c) for c in cells):
                rows.append({"cells":cells,"start":offset,"end":offset+len(line),"text":line.rstrip()})
        offset += len(line)
    if not rows:
        return None
    return {"header":rows[0],"rows":rows[1:],"faithful_cell_grid":False,
            "warning":"Markdown grid; merged cells and footnotes require original-page review"}


class Corpus:
    def __init__(self, chunks: list[dict], documents: dict[str,dict], papers: Path | None = None):
        self.chunks = chunks
        self.by_id = {c["chunk_id"]:c for c in chunks}
        if len(self.by_id) != len(chunks):
            raise ContractError("Duplicate source chunk IDs")
        self.documents, self.papers = documents, papers
        self.sections = defaultdict(list)
        self.pages = defaultdict(list)
        self.order = {c["chunk_id"]: i for i,c in enumerate(chunks)}
        self.nodes, self.parents = {}, {}
        self.children = defaultdict(list)
        self.media = defaultdict(list)

        def node(nid, kind, parent):
            if nid not in self.nodes:
                self.nodes[nid] = {"id":nid,"kind":kind,"parent_id":parent}
                self.parents[nid] = parent
                if parent is not None:
                    self.children[parent].append(nid)

        for c in chunks:
            if c["doc_id"] not in documents or not documents[c["doc_id"]].get("source_sha256"):
                raise ContractError("Chunk has no source document hash")
            self.sections[(c["doc_id"],c["section_id"])].append(c)
            self.pages[(c["doc_id"],c["page_number"])].append(c)
            doc = c["doc_id"]+":document"
            node(doc,"document",None)
            section=c["doc_id"]+":section:"+c["section_id"]
            node(section,"section",doc)
            # chunk_document copies the exact group bboxes to every split of
            # that group. Use this existing provenance, not ID prefixes or a
            # guessed +/- one neighbor, to reconstruct the complete parent.
            boxes = c.get("source_bboxes")
            identity = [c["section_id"],c["page_number"],c["content_type"],boxes]
            if not boxes or not any(b is not None for b in boxes):
                identity.append(c["chunk_id"])  # no invented shared parent
            group = c["doc_id"]+":group:"+digest(identity)[:20]
            node(group,"source_group",section)
            node(c["chunk_id"],"chunk",group)
            if c["content_type"] in {"table","caption","figure","math"}:
                for label in self.labels(c.get("caption","")+"\n"+c["text"]):
                    self.media[(c["doc_id"],*label)].append(c["chunk_id"])

    @staticmethod
    def labels(text):
        pattern=r"\b(table|fig(?:ure)?\.?|equation)\s+([A-Z]?\d+(?:\.\d+)*|[IVX]+)\b"
        return [("figure" if kind.lower().startswith("fig") else kind.lower(),number.upper())
                for kind,number in re.findall(pattern,text,re.I)]

    def get_context(self, cid, *, parent_depth=1, child_depth=0):
        """Matched node, then ancestors, then descendants of the match.

        This is the order in KVaultNodeStore, not top-down vector routing. The
        hierarchy is structural; its parents have no fabricated embeddings.
        """
        if cid not in self.nodes or min(parent_depth,child_depth)<0:
            raise ContractError("Invalid structural context request")
        result=[cid]
        parent=cid
        for _ in range(parent_depth):
            parent=self.parents[parent]
            if parent is None:break
            result.append(parent)
        def collect(nid,depth):
            if not depth:return
            for child in self.children[nid]:
                result.append(child)
                collect(child,depth-1)
        collect(cid,child_depth)
        return list(dict.fromkeys(result))

    def context_chunks(self, cid):
        """Reconstruct parent content and explicit media references as packets.

        Keep the original chunk/page/table anchors instead of pretending that
        a reconstructed parent spanning multiple chunks is one original span.
        """
        group=self.parents[cid]
        members=list(self.children[group])
        related=[]
        for member in members:
            c=self.by_id[member]
            for label in self.labels(c["text"]+"\n"+c.get("caption","")):
                related.extend(self.media.get((c["doc_id"],*label),[]))
        return sorted(set(members+related),key=self.order.__getitem__)

    @classmethod
    def load(cls, root: Path) -> Corpus:
        chunks = read_jsonl(root/"indexes/bm25/chunks.jsonl")
        manifest = json.loads((root/"data/processed/parse_manifest.json").read_text(encoding="utf-8"))
        docs = {d["doc_id"]:d for d in manifest["documents"] if d["status"] == "ok"}
        corpus = cls(chunks, docs, root/"data/papers")
        index_manifest = json.loads((root/"indexes/bm25/manifest.json").read_text(encoding="utf-8"))
        if file_hash(root/"indexes/bm25/chunks.jsonl") != index_manifest["fingerprint"]["chunks_sha256"]:
            raise ContractError("BM25 corpus hash mismatch")
        corpus.fingerprint = {"chunks":file_hash(root/"indexes/bm25/chunks.jsonl"),
                              "parse_manifest":file_hash(root/"data/processed/parse_manifest.json")}
        return corpus

    def packet(self, chunk_id: str, slots=()) -> EvidencePacket:
        c = self.by_id[chunk_id]
        text = c["text"]
        numbers = [{"token":m.group(),"start":m.start(),"end":m.end(),
                    "nearby_units":text[m.end():m.end()+65]} for m in
                   re.finditer(r"(?<!\w)[+-]?\d[\d,]*(?:\.\d+)?(?:[eE][+-]?\d+)?", text)]
        qualifiers = re.findall(r"\b(?:19|20)\d{2}\b|\b(?:per \w+|projected|measured|estimated)\b", text, re.I)
        return EvidencePacket(chunk_id,c["doc_id"],chunk_id,int(c["page_number"]),
            self.documents[c["doc_id"]]["source_sha256"],text,[SourceSpan(0,len(text),text)],
            list(c.get("section_path",[])),c.get("source_bboxes",[]),c.get("caption",""),
            c.get("content_type","text"),list(slots),table=table_rows(text),
            quantities=numbers,qualifiers=qualifiers,
            fidelity=["extracted_text_not_pdf_verified"])

    def recover_tables(self, doc_id: str, page: int, *, geometry_adapter=False) -> list[EvidencePacket]:
        """Add native cell geometry for one retrieved page, without index writes."""
        from wattbot.corpus.pdf_tables import extract_table_packets
        if self.papers is None or doc_id not in self.documents:
            raise ContractError("Table recovery requires a known original PDF")
        return extract_table_packets(self.papers / (doc_id + ".pdf"), doc_id, page,
                                     self.documents[doc_id]["source_sha256"], geometry_adapter=geometry_adapter)

    def recover_page(self, doc_id: str, page: int, output: Path, dpi: int = 120) -> EvidencePacket:
        import pymupdf
        if self.papers is None or doc_id not in self.documents or not 1 <= page or not 72 <= dpi <= 180:
            raise ContractError("Invalid page recovery request")
        pdf = self.papers/(doc_id+".pdf")
        source_hash = self.documents[doc_id]["source_sha256"]
        if file_hash(pdf) != source_hash:
            raise EvidenceError("insufficient_source_fidelity","PDF hash differs from parsed source")
        output.mkdir(parents=True,exist_ok=True)
        with pymupdf.open(pdf) as doc:
            if page > len(doc):
                raise ContractError("Page outside source PDF")
            p = doc[page-1]
            text = p.get_text(sort=True)
            image = p.get_pixmap(dpi=dpi,alpha=False)
            image_bytes = image.tobytes("png")
            image_hash = hashlib.sha256(image_bytes).hexdigest()
            path = output/f"{doc_id}-p{page}-{image_hash[:12]}.png"
            if not path.exists():
                path.write_bytes(image_bytes)
            elif file_hash(path) != image_hash:
                raise ContractError("Rendered-page cache changed")
            bbox = [0,0,p.rect.width,p.rect.height]
        eid = f"{doc_id}:pdf:p{page}:{digest([source_hash,text,image_hash])[:16]}"
        return EvidencePacket(eid,doc_id,eid,page,source_hash,text,[SourceSpan(0,len(text),text)],
            bboxes=[bbox],modality="page_image",source_kind="original_pdf_page",
            image_path=str(path.resolve()),fidelity=["source_hash_verified","native_text_may_miss_visual_content"])
