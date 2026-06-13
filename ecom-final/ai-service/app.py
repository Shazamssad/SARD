from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import faiss
import numpy as np
import requests
from fastapi import FastAPI, HTTPException
from neo4j import GraphDatabase
from openai import OpenAI
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
INDEX_PATH = DATA_DIR / "catalog.faiss"
CATALOG_PATH = DATA_DIR / "catalog.json"
EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1536"))
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:8001")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
REQUEST_TIMEOUT = float(os.getenv("SERVICE_REQUEST_TIMEOUT", "10"))


app = FastAPI(title="AI Service", version="1.0.0")
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
neo4j_driver = None


@dataclass
class CatalogItem:
    id: str
    name: str
    description: str
    price: str
    stock: int
    category_name: str
    is_active: bool

    def searchable_text(self) -> str:
        return (
            f"{self.name}. {self.description}. "
            f"Category: {self.category_name}. Price: {self.price}. Stock: {self.stock}."
        )


class RecommendationRequest(BaseModel):
    query: str | None = None
    preferred_categories: list[str] = Field(default_factory=list)
    recent_product_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=5, ge=1, le=20)


class RecommendationItem(BaseModel):
    id: str
    name: str
    description: str
    price: str
    stock: int
    category_name: str
    score: float
    reason: str


class RecommendationResponse(BaseModel):
    query: str | None
    used_openai_embeddings: bool
    used_faiss: bool
    items: list[RecommendationItem]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    user_name: str | None = None
    preferred_categories: list[str] = Field(default_factory=list)
    recent_product_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=5, ge=1, le=10)


class ChatProductContext(BaseModel):
    id: str
    name: str
    category_name: str
    price: str
    stock: int


class ChatResponse(BaseModel):
    answer: str
    products: list[ChatProductContext]
    graph_context: dict[str, Any]
    used_openai: bool
    used_neo4j: bool


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def http_get_json(url: str) -> list[dict[str, Any]]:
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        raise RuntimeError(f"Failed to fetch product catalog: {error}") from error


def product_catalog_url() -> str:
    return f"{PRODUCT_SERVICE_URL}/products/"


def fetch_catalog() -> list[CatalogItem]:
    raw_items = http_get_json(product_catalog_url())
    catalog: list[CatalogItem] = []
    for item in raw_items:
        catalog.append(
            CatalogItem(
                id=str(item["id"]),
                name=str(item["name"]),
                description=str(item.get("description", "")),
                price=str(item["price"]),
                stock=int(item.get("stock", 0)),
                category_name=str(item.get("category_name") or item.get("category", "")),
                is_active=bool(item.get("is_active", True)),
            )
        )
    return catalog


def save_catalog(catalog: list[CatalogItem]) -> None:
    with CATALOG_PATH.open("w", encoding="utf-8") as file:
        json.dump([asdict(item) for item in catalog], file, ensure_ascii=False, indent=2)


def load_catalog() -> list[CatalogItem]:
    if not CATALOG_PATH.exists():
        return []
    with CATALOG_PATH.open("r", encoding="utf-8") as file:
        raw_items = json.load(file)
    return [CatalogItem(**item) for item in raw_items]


def deterministic_embedding(text: str) -> list[float]:
    vector = np.zeros(EMBEDDING_DIMENSION, dtype=np.float32)
    tokens = text.lower().replace("\n", " ").split()
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        for offset in range(0, 8, 2):
            index = int.from_bytes(digest[offset : offset + 2], "big") % EMBEDDING_DIMENSION
            vector[index] += 1.0
    norm = np.linalg.norm(vector)
    if norm > 0:
        vector /= norm
    return vector.tolist()


def embed_texts(texts: list[str]) -> tuple[list[list[float]], bool]:
    if openai_client is None:
        return [deterministic_embedding(text) for text in texts], False

    response = openai_client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=[text.replace("\n", " ") for text in texts],
        encoding_format="float",
    )
    vectors = [item.embedding for item in response.data]
    return vectors, True


def build_faiss_index(catalog: list[CatalogItem]) -> tuple[faiss.Index, bool]:
    texts = [item.searchable_text() for item in catalog]
    vectors, used_openai = embed_texts(texts)
    matrix = np.array(vectors, dtype=np.float32)
    faiss.normalize_L2(matrix)
    index = faiss.IndexFlatIP(EMBEDDING_DIMENSION)
    index.add(matrix)
    faiss.write_index(index, str(INDEX_PATH))
    return index, used_openai


def load_faiss_index() -> faiss.Index | None:
    if INDEX_PATH.exists():
        return faiss.read_index(str(INDEX_PATH))
    return None


def connect_neo4j():
    global neo4j_driver
    if not (NEO4J_URI and NEO4J_USER and NEO4J_PASSWORD):
        neo4j_driver = None
        return
    try:
        neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        with neo4j_driver.session() as session:
            session.run("RETURN 1 AS ok").single()
    except Exception:
        neo4j_driver = None


def sync_neo4j(catalog: list[CatalogItem]) -> None:
    if neo4j_driver is None:
        return

    categories = {}
    for item in catalog:
        categories.setdefault(item.category_name, [])
        categories[item.category_name].append(item)

    with neo4j_driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
        session.run("CREATE CONSTRAINT category_name IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE")
        session.run("CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE")
        for category_name, products in categories.items():
            session.run("MERGE (:Category {name: $name})", name=category_name)
            for product in products:
                session.run(
                    """
                    MERGE (p:Product {id: $id})
                    SET p.name = $name,
                        p.description = $description,
                        p.price = $price,
                        p.stock = $stock,
                        p.is_active = $is_active
                    WITH p
                    MATCH (c:Category {name: $category_name})
                    MERGE (p)-[:IN_CATEGORY]->(c)
                    """,
                    id=product.id,
                    name=product.name,
                    description=product.description,
                    price=product.price,
                    stock=product.stock,
                    is_active=product.is_active,
                    category_name=category_name,
                )


def sync_catalog() -> dict[str, Any]:
    ensure_data_dir()
    catalog = fetch_catalog()
    save_catalog(catalog)
    index, used_openai_embeddings = build_faiss_index(catalog)
    sync_neo4j(catalog)
    return {
        "catalog_size": len(catalog),
        "used_openai_embeddings": used_openai_embeddings,
        "faiss_index_ready": index.ntotal > 0,
        "neo4j_ready": neo4j_driver is not None,
    }


def ensure_runtime_state() -> dict[str, Any]:
    catalog = load_catalog()
    index = load_faiss_index()
    if not catalog or index is None:
        return sync_catalog()
    return {
        "catalog_size": len(catalog),
        "used_openai_embeddings": openai_client is not None,
        "faiss_index_ready": True,
        "neo4j_ready": neo4j_driver is not None,
    }


def score_item(item: CatalogItem, query: str | None, preferred_categories: list[str], recent_product_ids: list[str], similarity_score: float) -> float:
    score = float(similarity_score)
    category_lower = item.category_name.lower()
    name_lower = item.name.lower()
    description_lower = item.description.lower()
    query_lower = (query or "").lower()

    if category_lower in {category.lower() for category in preferred_categories}:
        score += 0.35
    if item.id in recent_product_ids:
        score += 0.15
    if query_lower and any(token in name_lower or token in description_lower or token in category_lower for token in query_lower.split()):
        score += 0.2
    if item.stock > 0:
        score += 0.05
    return score


def retrieve_products(
    query: str | None,
    preferred_categories: list[str],
    recent_product_ids: list[str],
    limit: int,
) -> tuple[list[RecommendationItem], bool, bool]:
    catalog = load_catalog()
    if not catalog:
        sync_catalog()
        catalog = load_catalog()

    index = load_faiss_index()
    if index is None or not catalog:
        raise HTTPException(status_code=503, detail="Catalog is not ready")

    search_text = query or " ".join(preferred_categories) or "popular products"
    query_vectors, used_openai_embeddings = embed_texts([search_text])
    query_vector = np.array(query_vectors, dtype=np.float32)
    faiss.normalize_L2(query_vector)

    top_k = min(max(limit * 5, limit), len(catalog))
    scores, indices = index.search(query_vector, top_k)
    scored_items: list[RecommendationItem] = []
    for raw_score, idx in zip(scores[0], indices[0]):
        if idx < 0 or idx >= len(catalog):
            continue
        item = catalog[idx]
        final_score = score_item(item, query, preferred_categories, recent_product_ids, float(raw_score))
        reason_parts = []
        if query and query.lower().split():
            reason_parts.append("semantic match to query")
        if item.category_name.lower() in {category.lower() for category in preferred_categories}:
            reason_parts.append("preferred category")
        if item.id in recent_product_ids:
            reason_parts.append("recently viewed")
        if item.stock > 0:
            reason_parts.append("in stock")
        if not reason_parts:
            reason_parts.append("catalog relevance")
        scored_items.append(
            RecommendationItem(
                id=item.id,
                name=item.name,
                description=item.description,
                price=item.price,
                stock=item.stock,
                category_name=item.category_name,
                score=final_score,
                reason=", ".join(reason_parts),
            )
        )

    scored_items.sort(key=lambda item: item.score, reverse=True)
    return scored_items[:limit], used_openai_embeddings, True


def neo4j_graph_context(product_ids: list[str]) -> dict[str, Any]:
    if neo4j_driver is None or not product_ids:
        return {"available": False, "related_categories": [], "related_products": []}

    with neo4j_driver.session() as session:
        category_rows = session.run(
            """
            MATCH (p:Product)-[:IN_CATEGORY]->(c:Category)
            WHERE p.id IN $product_ids
            RETURN c.name AS category_name, count(DISTINCT p) AS product_count
            ORDER BY product_count DESC, category_name ASC
            """,
            product_ids=product_ids,
        ).data()
        related_rows = session.run(
            """
            MATCH (p:Product)-[:IN_CATEGORY]->(c:Category)<-[:IN_CATEGORY]-(related:Product)
            WHERE p.id IN $product_ids AND related.id <> p.id
            RETURN DISTINCT related.id AS id, related.name AS name, c.name AS category_name
            LIMIT 10
            """,
            product_ids=product_ids,
        ).data()
    return {
        "available": True,
        "related_categories": category_rows,
        "related_products": related_rows,
    }


def build_rag_prompt(message: str, user_name: str | None, products: list[RecommendationItem], graph_context: dict[str, Any]) -> str:
    product_lines = "\n".join(
        f"- {item.name} ({item.category_name}) | price={item.price} | stock={item.stock}"
        for item in products
    )
    graph_lines = json.dumps(graph_context, ensure_ascii=False, indent=2)
    greeting = f"Người dùng {user_name} hỏi: " if user_name else "Người dùng hỏi: "
    return (
        f"{greeting}{message}\n\n"
        f"Ngữ cảnh sản phẩm liên quan:\n{product_lines}\n\n"
        f"Ngữ cảnh graph:\n{graph_lines}\n\n"
        "Trả lời ngắn gọn, hữu ích, và nếu có thể hãy gợi ý sản phẩm phù hợp."
    )


def generate_chat_answer(message: str, user_name: str | None, products: list[RecommendationItem], graph_context: dict[str, Any]) -> tuple[str, bool]:
    prompt = build_rag_prompt(message, user_name, products, graph_context)
    if openai_client is None:
        answer = "Mình chưa có OPENAI_API_KEY, nhưng đây là các gợi ý phù hợp: " + ", ".join(item.name for item in products[:3])
        return answer, False

    response = openai_client.responses.create(
        model=CHAT_MODEL,
        instructions=(
            "You are an e-commerce assistant. Use the supplied product and graph context "
            "to answer the user and recommend the best products."
        ),
        input=prompt,
    )
    return response.output_text, True


@app.on_event("startup")
def on_startup() -> None:
    try:
        connect_neo4j()
        ensure_runtime_state()
    except Exception:
        pass


@app.get("/health")
def health() -> dict[str, Any]:
    catalog = load_catalog()
    return {
        "status": "ok",
        "catalog_size": len(catalog),
        "openai_ready": openai_client is not None,
        "neo4j_ready": neo4j_driver is not None,
        "faiss_ready": INDEX_PATH.exists(),
    }


@app.post("/sync/catalog")
def sync_catalog_endpoint() -> dict[str, Any]:
    try:
        return sync_catalog()
    except Exception as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/recommendations", response_model=RecommendationResponse)
def recommendations(payload: RecommendationRequest) -> RecommendationResponse:
    try:
        items, used_openai_embeddings, used_faiss = retrieve_products(
            payload.query,
            payload.preferred_categories,
            payload.recent_product_ids,
            payload.limit,
        )
    except Exception as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return RecommendationResponse(
        query=payload.query,
        used_openai_embeddings=used_openai_embeddings,
        used_faiss=used_faiss,
        items=items,
    )


@app.post("/ai/recommend", response_model=RecommendationResponse)
def ai_recommend(payload: RecommendationRequest) -> RecommendationResponse:
    """Compatibility endpoint: POST /ai/recommend"""
    return recommendations(payload)


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    try:
        products, _, _ = retrieve_products(
            payload.message,
            payload.preferred_categories,
            payload.recent_product_ids,
            payload.limit,
        )
        graph_context = neo4j_graph_context([item.id for item in products])
        answer, used_openai = generate_chat_answer(payload.message, payload.user_name, products, graph_context)
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return ChatResponse(
        answer=answer,
        products=[
            ChatProductContext(
                id=item.id,
                name=item.name,
                category_name=item.category_name,
                price=item.price,
                stock=item.stock,
            )
            for item in products
        ],
        graph_context=graph_context,
        used_openai=used_openai,
        used_neo4j=graph_context.get("available", False),
    )


@app.post("/ai/chat", response_model=ChatResponse)
def ai_chat(payload: ChatRequest) -> ChatResponse:
    """Compatibility endpoint: POST /ai/chat"""
    return chat(payload)
