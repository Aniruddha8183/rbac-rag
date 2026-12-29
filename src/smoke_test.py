from groq import Groq
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

from src import config


def check_groq():
    assert config.GROQ_API_KEY, "GROQ_API_KEY missing in .env"
    reply = Groq(api_key=config.GROQ_API_KEY).chat.completions.create(
        model=config.LLM_MODEL,
        messages=[{"role": "user", "content": "Reply with: OK"}],
        reasoning_effort="low",
    )
    content = reply.choices[0].message.content
    assert content, "Empty reply"
    return content.strip()


def check_embeddings():
    model = SentenceTransformer(config.EMBEDDING_MODEL)
    size = len(model.encode("hello"))
    assert size == config.EMBEDDING_DIM, f"Unexpected size {size}"
    return f"{size} dimensions"


def check_qdrant():
    client = QdrantClient(url=config.QDRANT_URL)
    return f"{len(client.get_collections().collections)} collections"


if __name__ == "__main__":
    failed = False
    for name, check in [("Groq", check_groq),
                        ("Embeddings", check_embeddings),
                        ("Qdrant", check_qdrant)]:
        try:
            print(f"[PASS] {name}: {check()}")
        except Exception as e:
            failed = True
            print(f"[FAIL] {name}: {e}")
    raise SystemExit(1 if failed else 0)
