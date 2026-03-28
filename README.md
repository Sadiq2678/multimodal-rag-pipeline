# Multi-Modal RAG Pipeline

An end-to-end notebook project that builds a Retrieval-Augmented Generation (RAG) pipeline over PDF documents containing text, tables, and images.

The pipeline:
- Partitions a PDF with Unstructured
- Creates semantic chunks
- Builds AI-enhanced summaries for mixed content
- Stores embeddings in ChromaDB
- Retrieves relevant chunks and generates a final answer with Groq models

## Project Files

- `multi_modal_rag.ipynb`: Main notebook with full ingestion + retrieval + answer flow
- `docs/`: Input documents (example: `attention-is-all-you-need.pdf`)
- `chunks_export.json`: Export of processed chunk data
- `rag_results.json`: Export of retrieved chunks for a query
- `dbv1/chroma_db/`: Vector store from step-by-step path
- `dbv2/chroma_db/`: Vector store from full pipeline function

## Prerequisites

System packages:
- `poppler-utils`
- `tesseract-ocr`
- `libmagic-dev`

Python packages (installed in notebook):
- `unstructured[all-docs]`
- `langchain`, `langchain-community`, `langchain-chroma`, `langchain-groq`, `langchain-huggingface`
- `python-dotenv`

## Environment Variables

Create a `.env` file in the project root with:

```env
GROQ_API_KEY=your_groq_api_key_here
```

The notebook calls `load_dotenv()`, so this key is picked up automatically.

## Quick Start

1. Open `multi_modal_rag.ipynb`.
2. Run cells top-to-bottom.
3. The notebook will:
	- Parse PDF elements (text, tables, images)
	- Chunk by title
	- Create enhanced content summaries
	- Build and persist a Chroma vector database
	- Retrieve top-k chunks for your query
	- Generate a final grounded answer

## API Server

The API now supports multi-document upload and retrieval. Users can upload PDFs, which are automatically processed into vector stores, then query each document individually.

### API Backend Setup

#### 1. Install API dependencies

```bash
pip install -r requirements-api.txt
```

#### 2. Ensure environment variables

Add to `.env` (or export in shell):

```env
GROQ_API_KEY=your_groq_api_key_here
# Optional (defaults shown)
RAG_TOP_K=3
# Update this to a Groq model available on your account
# Run: python test_models.py to find available models
GROQ_MODEL_CANDIDATES=llama-3.3-70b-versatile
```

#### 3. Start API Server

```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### Web UI Frontend

A modern web interface is included for uploading documents and chatting about them.

#### 1. Open the UI

The frontend files are in the repository:
- `index.html` – Main page
- `styles.css` – Styling
- `script.js` – All frontend logic

**Option A: Quick Start (Recommended)**
```bash
python serve.py
```
Then open `http://localhost:3000` in your browser.

**Option B: Direct File**
```bash
# Just open the HTML file in a browser
open index.html
# or
firefox index.html
```

**Option C: Use Another HTTP Server**
```bash
# Python
python -m http.server 3000

# Or Node.js
npx http-server -p 3000

# Or PHP
php -S localhost:3000
```

#### 2. API URL Configuration

The frontend connects to the API at `http://localhost:8000` by default.

To change this, edit `script.js`:
```javascript
const API_BASE_URL = 'http://your-api-server:8000';
```

#### 3. Web UI Features

- **Upload PDFs** – Drag & drop or click to upload
- **Auto-Processing** – PDFs are chunked and embedded automatically
- **Document List** – View all uploaded documents
- **Real-Time Chat** – Ask questions about each document
- **Source References** – Optionally show which chunks answered your question
- **Delete Documents** – Remove documents and their vector stores

### Complete Workflow

1. **Start the backend API:**
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8000 --reload
   ```

2. **Open the web UI in your browser:**
   - Quick: `python serve.py` → http://localhost:3000
   - Direct: `file:///path/to/index.html`
   - Via other server: `http://localhost:3000`

3. **Upload a PDF:**
   - Drag the file onto the upload zone or click to select

4. **Query the document:**
   - Select it from the list (appears after upload completes)
   - Type a question in the chat input
   - Hit enter or click send

5. **View answers:**
   - The AI responds with grounded answers
   - Optionally toggle "Show sources" to see which chunks were used

## Quick Start (Everything in One Go)

### Terminal 1 – Backend API
```bash
cd /path/to/multi-modal-rag-pipeline
pip install -r requirements-api.txt
export GROQ_API_KEY="your_api_key_here"
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### Terminal 2 – Frontend Server
```bash
cd /path/to/multi-modal-rag-pipeline
python serve.py
```

### Browser
Open `http://localhost:3000` and start uploading PDFs and chatting!

### API Endpoints Reference

#### Health Check
`GET /health`

```bash
curl "http://localhost:8000/health"
```

Response:
```json
{
  "status": "ok",
  "uploaded_documents": 2,
  "top_k": 3,
  "model_candidates": ["llama-3.3-70b-versatile"]
}
```

#### Upload Document
`POST /upload`

Upload a PDF file. The API automatically:
- Partitions the PDF using Unstructured
- Creates semantic chunks
- Builds embeddings
- Stores in a per-document vector store

```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@/path/to/document.pdf"
```

Response:
```json
{
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "document.pdf",
  "status": "success",
  "chunks_created": 45,
  "message": "Successfully processed PDF and created vector store"
}
```

#### List All Documents
`GET /documents`

```bash
curl "http://localhost:8000/documents"
```

Response:
```json
[
  {
    "document_id": "550e8400-e29b-41d4-a716-446655440000",
    "filename": "document.pdf",
    "uploaded_at": "2026-03-28T10:30:45.123456",
    "chunk_count": 45
  }
]
```

#### Get Document Info
`GET /documents/{document_id}`

```bash
curl "http://localhost:8000/documents/550e8400-e29b-41d4-a716-446655440000"
```

Response:
```json
{
  "document_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "document.pdf",
  "uploaded_at": "2026-03-28T10:30:45.123456",
  "chunk_count": 45
}
```

#### Query a Document
`POST /documents/{document_id}/query`

Ask a question about a specific uploaded document.

```bash
curl -X POST "http://localhost:8000/documents/550e8400-e29b-41d4-a716-446655440000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the key points in this document?",
    "include_sources": true
  }'
```

Response:
```json
{
  "query": "What are the key points in this document?",
  "answer": "The document discusses... [AI-generated answer]",
  "model_used": "llama-3.3-70b-versatile",
  "source_count": 3,
  "sources": [
    {
      "chunk_index": 1,
      "preview": "First 400 characters of chunk...",
      "has_original_content": true
    }
  ]
}
```

#### Delete a Document
`DELETE /documents/{document_id}`

Remove a document and its vector store.

```bash
curl -X DELETE "http://localhost:8000/documents/550e8400-e29b-41d4-a716-446655440000"
```

Response:
```json
{
  "status": "deleted",
  "document_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### 5. File Storage

- Uploaded PDFs: `uploads/`
- Vector stores: `vector_stores/{document_id}/chroma_db/`
- Document registry: `documents_registry.json`

### Workflow Example

1. Upload a document:
   ```bash
   DOC_RESPONSE=$(curl -s -X POST "http://localhost:8000/upload" -F "file=@my_paper.pdf")
   DOC_ID=$(echo $DOC_RESPONSE | jq -r '.document_id')
   ```

2. Query it:
   ```bash
   curl -X POST "http://localhost:8000/documents/$DOC_ID/query" \
     -H "Content-Type: application/json" \
     -d '{"query": "Summarize this paper", "include_sources": true}'
   ```

3. List all documents:
   ```bash
   curl "http://localhost:8000/documents"
   ```

4. Delete when done:
   ```bash
   curl -X DELETE "http://localhost:8000/documents/$DOC_ID"
   ```

1. `partition_document(pdf_path)`
	- Extracts structured elements from PDF with `strategy="hi_res"`
2. `create_chunks_by_title(elements)`
	- Creates chunked content with title-aware boundaries
3. `summarise_chunks(chunks)`
	- Detects text/table/image content and enriches mixed chunks
4. `create_vector_store(documents, persist_directory=...)`
	- Embeds and writes vectors to Chroma
5. `generate_final_answer(chunks, query)`
	- Builds multimodal prompt and calls Groq for final response

## Model Deprecation Resilience

Groq frequently retires models. The system is configured with fallback logic and includes an auto-detection tool.

**Find Available Models:**

Before starting the API, test which models work on your account:

```bash
python test_models.py
```

This script outputs available models and suggests the `.env` configuration. Update `GROQ_MODEL_CANDIDATES` with the recommended model.

**How Fallback Works:**

If configured with multiple models (comma-separated), the API tries each in order until one succeeds:

```env
GROQ_MODEL_CANDIDATES=llama-3.3-70b-versatile,llama-3.1-8b-instant
```

This way, if one model is deprecated, the next automatically takes over.

## Troubleshooting

### Error: `model_decommissioned` - All Groq models unavailable

This error means all configured models have been retired by Groq.

**Quick Fix:**

1. **Test available models:**
   ```bash
   python test_models.py
   ```
   This script will show you which models are currently available and suggest the best config.

2. **Manual fix - Check Groq's latest models:**
   - Visit: https://console.groq.com/docs/deprecations
   - Find currently supported models

3. **Update `.env`:**
   ```env
   GROQ_MODEL_CANDIDATES=llama-3.2-70b-text,llama-3.2-8b-text,mixtral-8x7b-32768
   ```
   (Replace with models from step 2 if different)

4. **Restart API:**
   ```bash
   # Kill current uvicorn process (Ctrl+C)
   # Then restart:
   uvicorn app:app --host 0.0.0.0 --port 8000 --reload
   ```

5. **Try your query again** - it will now try available models in fallback order.

### Empty or weak answers
Checks:
1. Confirm document was processed (check `documents_registry.json` has entries).
2. Increase retriever `k` value in `.env`:
   ```env
   RAG_TOP_K=5
   ```
3. Check that `original_content` metadata exists in retrieved chunks.

### OCR / PDF parse issues
Checks:
1. Ensure system dependencies are installed:
   ```bash
   apt-get install poppler-utils tesseract-ocr libmagic-dev
   ```
2. Confirm the PDF is valid and not corrupted.
3. Check PDF file size (very large PDFs may timeout).

### UI doesn't connect to API

Checks:

1. **Verify API is running:**
   ```bash
   curl http://localhost:8000/health
   ```
   Should return `{"status": "ok", ...}`

2. **Check CORS is enabled:**
   - The FastAPI backend includes CORS middleware (added in `app.py`)
   - This allows frontend (port 3000) to communicate with API (port 8000)

3. **Verify frontend server is running:**
   ```bash
   python serve.py
   ```

4. **Check browser console for errors:**
   - Open `http://localhost:3000` in browser
   - Press `F12` to open DevTools
   - Check the Console tab for CORS or network errors

5. **Update frontend API URL (if needed):**
   - Edit `script.js` line 2:
   ```javascript
   const API_BASE_URL = 'http://localhost:8000';
   ```

### CORS (Cross-Origin Request) Errors

If you see errors like "Access to XMLHttpRequest has been blocked by CORS policy":

- ✅ This is fixed in the current `app.py` with `CORSMiddleware`
- Restart the API if you're using an older version
- The middleware allows requests from all origins (safe for development)

### UI doesn't load documents or shows errors after upload

Steps to debug:

1. Open browser DevTools (F12) → Network tab
2. Try uploading a PDF - watch the network requests
3. Check if:
   - `POST /upload` returns 200 status
   - `GET /documents` returns a list
   - Check response for error messages

4. Check backend logs in the terminal running uvicorn
5. Verify `.env` has correct `GROQ_API_KEY` and `GROQ_MODEL_CANDIDATES`
