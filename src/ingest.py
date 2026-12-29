import re
import uuid

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from src import config

DATA_DIR = config.ROOT / "data"

# Folder -> roles allowed to read it
ACCESS = {
    "public": ["engineering", "hr", "intern"],
    "engineering": ["engineering"],
    "hr": ["hr"],
}


def split_sections(text):
    """Yield (heading, body) pairs from Markdown."""
    heading, lines = "Intro", []
    for line in text.splitlines():
        match = re.match(r"#{1,6}\s+(.*)", line)
        if match:
            if body := "\n".join(lines).strip():
                yield heading, body
            heading, lines = match.group(1).strip(), []
        else:
            lines.append(line)
    if body := "\n".join(lines).strip():
        yield heading, body


def split_tokens(text, tokenizer):
    """Split into overlapping token windows, keeping the original text."""
    offsets = tokenizer(text, add_special_tokens=False,
                        return_offsets_mapping=True,
                        verbose=False)["offset_mapping"]
    step = config.CHUNK_SIZE - config.CHUNK_OVERLAP
    for start in range(0, len(offsets), step):
        window = offsets[start:start + config.CHUNK_SIZE]
        yield text[window[0][0]:window[-1][1]]
        if start + config.CHUNK_SIZE >= len(offsets):
            break


def load_chunks(tokenizer):
    chunks = []
    for path in sorted(DATA_DIR.rglob("*.md")):
        source = path.relative_to(DATA_DIR).as_posix()
        folder = source.split("/")[0]
        if folder not in ACCESS:
            raise ValueError(f"No access rule for {source}")
        doc_id = path.stem
        sections = split_sections(path.read_text(encoding="utf-8"))
        index = 0
        for heading, body in sections:
            for text in split_tokens(body, tokenizer):
                chunks.append({
                    "doc_id": doc_id,
                    "source": source,
                    "heading": heading,
                    "chunk_index": index,
                    "text": text,
                    "allowed_roles": ACCESS[folder],
                })
                index += 1
    return chunks


def main():
    model = SentenceTransformer(config.EMBEDDING_MODEL)
    chunks = load_chunks(model.tokenizer)
    if not chunks:
        raise SystemExit("No documents found in data/")

    inputs = [f"{c['doc_id'].replace('_', ' ')} - {c['heading']}\n{c['text']}"
              for c in chunks]
    vectors = model.encode(inputs, normalize_embeddings=True)

    client = QdrantClient(url=config.QDRANT_URL)
    if client.collection_exists(config.COLLECTION):
        client.delete_collection(config.COLLECTION)
    client.create_collection(
        config.COLLECTION,
        vectors_config=models.VectorParams(
            size=config.EMBEDDING_DIM, distance=models.Distance.COSINE),
    )
    client.create_payload_index(
        config.COLLECTION, "allowed_roles",
        field_schema=models.PayloadSchemaType.KEYWORD,
    )
    client.upsert(
        config.COLLECTION,
        points=[
            models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL,
                                  f"{c['source']}#{c['chunk_index']}")),
                vector=v.tolist(),
                payload=c,
            )
            for c, v in zip(chunks, vectors)
        ],
        wait=True,
    )

    docs = len({c["source"] for c in chunks})
    print(f"Indexed {len(chunks)} chunks from {docs} documents")
    for role in ["engineering", "hr", "intern"]:
        visible = sum(role in c["allowed_roles"] for c in chunks)
        print(f"  {role}: {visible} chunks visible")


if __name__ == "__main__":
    main()
