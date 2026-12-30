import re
import uuid

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from src import config

DATA_DIR = config.ROOT / "data"
MODEL_MAX_TOKENS = 256

# Folder -> roles allowed to read it
ACCESS = {
    "public": ["engineering", "hr", "intern"],
    "engineering": ["engineering"],
    "hr": ["hr"],
}


def split_sections(text):
    """Yield (heading path, body) pairs, e.g. 'Incident > Root Cause'."""
    stack, lines, in_code = {}, [], False

    def section():
        body = "\n".join(lines).strip()
        # The H1 title is left out of the path when there are subheadings
        path = [stack[k] for k in sorted(stack) if k > 1] or [stack.get(1, "Intro")]
        return (" > ".join(path), body) if body else None

    for line in text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        match = None if in_code else re.match(r"(#{1,6})\s+(.*)", line)
        if match:
            if found := section():
                yield found
            level = len(match.group(1))
            stack = {k: v for k, v in stack.items() if k < level}
            stack[level] = match.group(2).strip()
            lines = []
        elif line.strip() != "---":
            lines.append(line)
    if found := section():
        yield found


def token_offsets(text, tokenizer):
    return tokenizer(text, add_special_tokens=False,
                     return_offsets_mapping=True,
                     verbose=False)["offset_mapping"]


def count(text, tokenizer):
    return len(token_offsets(text, tokenizer))


def to_units(body, tokenizer):
    """Split into lines. Table rows remember their table header."""
    lines = [line for line in body.splitlines() if line.strip()]
    units, header, i = [], None, 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("|"):
            if header is None and i + 1 < len(lines) and re.match(r"\s*\|[\s:|-]+$", lines[i + 1]):
                header = f"{line}\n{lines[i + 1]}"
                i += 2
                continue
        else:
            header = None
        limit = config.CHUNK_SIZE - (count(header, tokenizer) if header else 0)
        offsets = token_offsets(line, tokenizer)
        if len(offsets) <= limit:
            units.append((line, header))
        else:  # a single very long line: fall back to token windows
            step = max(limit - config.CHUNK_OVERLAP, 1)
            for start in range(0, len(offsets), step):
                window = offsets[start:start + limit]
                units.append((line[window[0][0]:window[-1][1]], header))
                if start + limit >= len(offsets):
                    break
        i += 1
    return units


def render(units):
    """Join units, adding each table header once per chunk."""
    out, last = [], None
    for text, header in units:
        if header and header != last:
            out.append(header)
        last = header
        out.append(text)
    return "\n".join(out)


def split_body(body, tokenizer):
    """Pack whole lines into chunks, overlapping by trailing lines."""
    current = []
    for unit in to_units(body, tokenizer):
        if current and count(render(current + [unit]), tokenizer) > config.CHUNK_SIZE:
            yield render(current)
            overlap = []
            for previous in reversed(current):
                if count(render([previous] + overlap), tokenizer) > config.CHUNK_OVERLAP:
                    break
                overlap.insert(0, previous)
            current = overlap
            if count(render(current + [unit]), tokenizer) > config.CHUNK_SIZE:
                current = []
        current.append(unit)
    if current:
        yield render(current)


def load_chunks(tokenizer):
    chunks = []
    for path in sorted(DATA_DIR.rglob("*.md")):
        source = path.relative_to(DATA_DIR).as_posix()
        folder = source.split("/")[0]
        if folder not in ACCESS:
            raise ValueError(f"No access rule for {source}")
        index = 0
        for heading, body in split_sections(path.read_text(encoding="utf-8")):
            for text in split_body(body, tokenizer):
                chunks.append({
                    "doc_id": path.stem,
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
    too_long = sum(count(t, model.tokenizer) + 2 > MODEL_MAX_TOKENS for t in inputs)
    if too_long:
        print(f"Warning: {too_long} chunks will be truncated by the embedding model")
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
