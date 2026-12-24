from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
import os
import trafilatura
import xml.etree.ElementTree as ET
import cohere
import requests
from dotenv import load_dotenv

load_dotenv()

qdrant_api_key = os.getenv("QDRANT_API_KEY")
qdrant_url = os.getenv("QDRANT_URL")
cohere_api_key = os.getenv("COHERE_API_KEY")

COLLECTION_NAME = os.getenv("COLLECTION_NAME")

cohere_client = cohere.Client(cohere_api_key)
EMBED_MODEL = "embed-english-v3.0"

# Connect to Qdrant Cloud
qdrant = QdrantClient(
    url=qdrant_url,
    api_key=qdrant_api_key,
)


# -------------------------------------
# Step 1: Extract URLs from the sitemap
# -------------------------------------
def get_all_urls(sitemap_url):
    try:
        xml = requests.get(sitemap_url).text
        root = ET.fromstring(xml)

        urls = []
        for child in root:
            loc_tag = child.find("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
            if loc_tag is not None:
                urls.append(loc_tag.text)

        return urls
    except Exception as e:
        print(f"Error fetching sitemap: {e}")
        return []


# -------------------------------------
# Step 2: Download the page and extract its text
# -------------------------------------
def extract_text_from_url(url):
    try:
        html = requests.get(url, timeout=10).text  # Timeout prevents hanging on slow pages
        text = trafilatura.extract(html)
        if not text:
            print(f"[SKIP] No text extracted from: {url}")
        return text
    except Exception as e:
        print(f"[ERROR] Failed to extract {url}: {e}")
        return None


# -------------------------------------
# Step 3: Split the text into chunks
# -------------------------------------
def chunk_text(text, max_chars=1000, overlap=150):
    """
    Split text into chunks of up to `max_chars` characters.

    - Each chunk ends at a sentence boundary when possible.
    - Consecutive chunks share `overlap` characters, so no text is skipped
      and context is kept across chunk boundaries.
    - The start pointer always moves forward, so the loop cannot run forever.
    """
    if not text:
        return []

    chunks = []
    start = 0
    n = len(text)

    while start < n:
        end = min(start + max_chars, n)

        # Prefer to cut at the last sentence end, then at the last space
        if end < n:
            split = text.rfind(". ", start, end)
            if split == -1:
                split = text.rfind(" ", start, end)
            if split > start:
                end = split + 1  # Keep the period or space in this chunk

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= n:
            break

        # Step back by `overlap` characters, but always make progress
        next_start = end - overlap
        start = next_start if next_start > start else end

    return chunks


# -------------------------------------
# Step 4: Create embeddings
# -------------------------------------
def embed(text, input_type="search_query"):
    """
    Embed text with Cohere.

    Cohere v3 embedding models use different input types:
    - "search_document": for text that is stored and searched later (book chunks)
    - "search_query": for the user's question at search time
    """
    response = cohere_client.embed(
        model=EMBED_MODEL,
        input_type=input_type,
        texts=[text],
    )
    return response.embeddings[0]


# -------------------------------------
# Step 5: Store the chunks in Qdrant
# -------------------------------------
def create_collection():
    print("\nCreating Qdrant collection...")

    # Do not overwrite an existing collection
    if qdrant.collection_exists(COLLECTION_NAME):
        print("Collection already exists.")
        return

    qdrant.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=1024,  # Output size of embed-english-v3.0
            distance=Distance.COSINE,
        ),
    )
    print("Collection created successfully.")


def save_chunk_to_qdrant(chunk, chunk_id, url):
    # Book chunks are documents, so they use the "search_document" input type
    vector = embed(chunk, input_type="search_document")

    qdrant.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=chunk_id,
                vector=vector,
                payload={
                    "url": url,
                    "text": chunk,
                    "chunk_id": chunk_id,
                },
            )
        ],
    )