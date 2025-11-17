import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
import meilisearch
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Meilisearch configuration
MEILISEARCH_URL = os.getenv("MEILISEARCH_URL", "http://localhost:7700")
MEILISEARCH_API_KEY = os.getenv("MEILISEARCH_API_KEY", "zAWBmMM6uqNzVD0F7qDT9wZt-3fnhw-_GLvADieC65U")
MEILISEARCH_INDEX = "emails"

# Initialize Meilisearch client
meilisearch_client = meilisearch.Client(MEILISEARCH_URL, MEILISEARCH_API_KEY)


class SearchQuery(BaseModel):
    query: str
    limit: int = 50
    offset: int = 0


class EmailResponse(BaseModel):
    id: str
    subject: str
    from_addr: str
    to: str
    cc: str
    date: str
    date_str: str = ""
    content: str
    source_file: str
    message_index: int

    model_config = ConfigDict(populate_by_name=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI."""
    # Startup
    try:
        meilisearch_client.health()
        print("✓ Connected to Meilisearch")
    except Exception as e:
        print(f"✗ Failed to connect to Meilisearch: {e}")

    yield

    # Shutdown (if needed)
    pass


# Initialize FastAPI app with lifespan
app = FastAPI(lifespan=lifespan)


@app.get("/api/health")
async def health():
    """Health check endpoint."""
    try:
        meilisearch_client.health()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/search")
async def search(query: SearchQuery):
    """Search for emails."""
    try:
        index = meilisearch_client.index(MEILISEARCH_INDEX)
        print(f"Searching for: '{query.query}' (limit: {query.limit}, offset: {query.offset})")
        results = index.search(query.query, {
            "limit": query.limit,
            "offset": query.offset,
            "sort": ["date:desc"],
        })
        print(f"Found {len(results.get('hits', []))} results, total: {results.get('estimatedTotalHits', 0)}")
        return {
            "hits": results.get("hits", []),
            "total": results.get("estimatedTotalHits", 0),
        }
    except Exception as e:
        print(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/emails/{email_id}")
async def get_email(email_id: str):
    """Get a specific email by ID."""
    try:
        index = meilisearch_client.index(MEILISEARCH_INDEX)
        email = index.get_document(email_id)
        return email
    except Exception as e:
        raise HTTPException(status_code=404, detail="Email not found")


@app.get("/api/emails")
async def list_emails(limit: int = 50, offset: int = 0):
    """List all emails."""
    try:
        index = meilisearch_client.index(MEILISEARCH_INDEX)
        results = index.get_documents({
            "limit": limit,
            "offset": offset,
        })
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Serve static files
try:
    app.mount("/", StaticFiles(directory="static/dist", html=True), name="static")
except RuntimeError:
    # Fallback if dist doesn't exist yet
    @app.get("/")
    async def root():
        """Serve the frontend or fallback message."""
        try:
            return FileResponse("static/dist/index.html")
        except FileNotFoundError:
            return {
                "message": "Frontend not built yet. Run 'cd frontend && npm run build' first."
            }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

