# Mail Search

> ⚠️ **Disclaimer**: Everything in this project has been vibe coded. Use at your own risk!

A FastAPI-based mail search application that indexes mbox files into Meilisearch and provides a Vue.js frontend for searching and viewing emails.

## Setup

### 1. Install Backend Dependencies

```bash
pip install -e .
```

### 2. Install and Build Frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

### 3. Configure Environment

Create a `.env` file (or copy from `.env.example`):

```
MEILISEARCH_URL=http://localhost:7700
MEILISEARCH_API_KEY=your-super-secret-master-key-change-this
```

### 4. Start Meilisearch

```bash
docker-compose up -d
```

### 5. Index Your Mbox Files

```bash
python main.py /path/to/your/file.mbox
```

### 6. Start the Server

```bash
python server.py
```

Then open `http://localhost:8000` in your browser.

## Development

For frontend development with hot reload:

```bash
cd frontend
npm run dev
```

Then open `http://localhost:5173` in your browser. The dev server proxies API calls to `http://localhost:8000`.

## Production Build

```bash
cd frontend
npm run build
```

The built files will be in `static/dist` and will be served by the FastAPI server.

## Architecture

- **main.py** - Command-line tool to index mbox files into Meilisearch
- **server.py** - FastAPI server with REST API endpoints
- **frontend/** - Vue.js application (Vite + Vue 3)
  - `src/App.vue` - Main Vue component
  - `src/main.js` - App entry point
  - `vite.config.js` - Vite configuration

## API Endpoints

- `POST /api/search` - Search for emails
  - Query parameters: `query` (string), `limit` (int, default 50)

- `GET /api/emails/{email_id}` - Get a specific email

- `GET /api/emails` - List all emails (paginated)
  - Query parameters: `limit` (default 50), `offset` (default 0)

- `GET /api/health` - Health check

## Features

- Full-text search across email subject, sender, recipients, and content
- Email list with sender, subject, and content preview
- Email viewer with full metadata and body
- Smart date formatting (shows time for today, "Yesterday", etc.)
- Responsive email list selection
- Search result count display

