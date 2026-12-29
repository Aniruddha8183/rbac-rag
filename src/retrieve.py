import argparse

from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

from src import config
from src.ingest import ACCESS

VALID_ROLES = {role for roles in ACCESS.values() for role in roles}


def retrieve(question, role, client, model, top_k=config.TOP_K):
    """Return the nearest chunks that the role is allowed to read."""
    if role not in VALID_ROLES:
        raise PermissionError(f"Unknown role: {role!r}")

    role_filter = models.Filter(must=[
        models.FieldCondition(key="allowed_roles",
                              match=models.MatchValue(value=role))
    ])
    vector = model.encode(question, normalize_embeddings=True).tolist()
    return client.query_points(
        config.COLLECTION,
        query=vector,
        query_filter=role_filter,
        limit=top_k,
        with_payload=True,
    ).points


def main():
    parser = argparse.ArgumentParser(description="Role-filtered retrieval")
    parser.add_argument("question")
    parser.add_argument("--role", required=True, choices=sorted(VALID_ROLES))
    args = parser.parse_args()

    client = QdrantClient(url=config.QDRANT_URL)
    model = SentenceTransformer(config.EMBEDDING_MODEL)

    for hit in retrieve(args.question, args.role, client, model):
        p = hit.payload
        print(f"\n[{hit.score:.3f}] {p['source']} > {p['heading']}")
        print(p["text"])


if __name__ == "__main__":
    main()
