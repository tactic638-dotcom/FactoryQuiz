# ContentProcessor

ContentProcessor stores versioned source metadata, text chunks with embeddings,
and quiz or poll drafts. PostgreSQL owns the draft state and stores the draft
payload as JSONB. Drafts refer to the exact source version used to create them.

From this directory, create a Python environment and configure the local database.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env.local)) {
    $secret = python -c "import secrets; print(secrets.token_hex(24))"
    @('POSTGRES_USER=contentprocessor','POSTGRES_DB=ContentProcessorDb',"POSTGRES_PASSWORD=$secret") |
        Set-Content -Encoding ascii .env.local
}
docker compose up -d --wait
$settings = Get-Content .env.local -Raw | ConvertFrom-StringData
$env:PGPASSWORD = $settings.POSTGRES_PASSWORD
$env:CONTENT_DATABASE_URL = 'postgresql+psycopg://contentprocessor@127.0.0.1:5434/ContentProcessorDb'
.\.venv\Scripts\python.exe -m app.database
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Open Swagger at http://127.0.0.1:8002/docs. This local API has no authentication.

| Operation | Purpose |
| --- | --- |
| `POST /sources` | Store an immutable source version and its chunks in one transaction. |
| `GET /sources/{version_id}` | Read source metadata by its version UUID. |
| `POST /chunks/search` | Retrieve the closest chunks using L2 distance among vectors from the same model. |
| `POST /drafts` | Save a JSON draft for an existing source version. |
| `GET /drafts/{draft_id}` | Read a draft by its stable UUID. |
| `PATCH /drafts/{draft_id}/status` | Set the draft review status. |

The API accepts 384- or 1536-dimensional embeddings supplied by the
caller. Search considers only vectors from the requested model with the
same dimension as the query vector.

## Import WebCrawler snapshots

Apply the schema again with `.\.venv\Scripts\python.exe -m app.database`
to create `raw_snapshots` in an existing database. Both the producer and
worker use the same `CONTENT_DATABASE_URL` and queue settings.

Set these variables for the consumer. Use the same bucket and endpoint as
WebCrawler, and supply local MinIO credentials:

```powershell
$minio = Get-Content ../minio-master/.env.local -Raw | ConvertFrom-StringData
$env:CONTENT_S3_ACCESS_KEY = $minio.MINIO_ROOT_USER
$env:CONTENT_S3_SECRET_KEY = $minio.MINIO_ROOT_PASSWORD
.\.venv\Scripts\huey_consumer.exe app.tasks.huey -w 1
```

Queue an import from the ContentProcessor directory:

```powershell
.\.venv\Scripts\python.exe -c "from app.tasks import import_key_page; import_key_page()"
```

`CONTENT_CRAWLER_URL` defaults to `http://127.0.0.1:8001`.
`CONTENT_S3_ENDPOINT` defaults to `http://127.0.0.1:9000`.
`CONTENT_S3_BUCKET` defaults to `factoryquiz`.
`CONTENT_QUEUE_PATH` defaults to `ContentProcessor/data/huey.sqlite3`.

Each run reads WebCrawler's key pages from the beginning. A key gets its own
Huey job. The worker downloads its JSON directly from S3 and preserves the
document in `raw_snapshots.payload`. The unique bucket/key pair makes repeat
imports safe. Retry failures are scoped to one key or one index page.

After a snapshot is saved, its processing job is queued by snapshot UUID.
The same PostgreSQL transaction saves the snapshot and a pending record in
`snapshot_processing`. The Huey dispatcher checks pending records once per
minute to recover pending jobs. A dispatch reservation prevents scheduling
the same snapshot again during Huey's retry window. If the enqueue call fails,
the reservation is released. If the worker exits between reservation and
enqueue, the dispatcher can take it again after 20 minutes.

The processing job splits the article into sentences and groups adjacent
sentences by similarity. It starts a new chunk at a topic change or when
the token limit is reached. FastEmbed computes multilingual MiniLM
embeddings locally on CPU. The model emits 384-dimensional vectors.

Source metadata, chunk positions, text, vectors and the completion marker
are committed together. Existing snapshots are eligible for normalization
even if they were prepared by the earlier fingerprint-only worker. Re-run
the database initializer to update the schema and restart the consumer.

The model is downloaded on first use. Model files default to
`ContentProcessor/data/models`. Set `CONTENT_EMBEDDING_CACHE` to override it.
For vector search with these chunks, supply a 384-dimensional query embedding
from `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.

## Generate drafts from a normalized article

Send `POST /drafts/generate` with `source_version_id`, `kind`
(`quiz` or `poll`), and optional `question_count` (1 to 5, default 3).
The endpoint saves a reviewable draft with status `draft` in PostgreSQL.

Quiz questions use grounded fill-in-the-blank prompts and store the correct
option, supporting quote, and an API link to its chunk. Polls use neutral
multiple-choice templates about the article topic. The generator runs
locally using rules and does not require an LLM. Read a generated draft
using `GET /drafts/{draft_id}`.

## Generate drafts from popular articles

After applying the schema, restart the Huey consumer. It queries WebCrawler's
`GET /articles/popular` at minute 15 of every hour and picks up to five
articles ranked by views. Set `CONTENT_POPULAR_AUTORUN=0` to disable the
schedule. You can also trigger a targeted run:

```powershell
.\.venv\Scripts\python.exe -c "from app.tasks import import_popular_articles; import_popular_articles(limit=5, sort_by='positive_votes')"
```

The job reuses existing snapshots and chunks, then generates a quiz and poll
per source version. A version can have one new draft of each kind. Repeat
generation returns the existing draft, including manually created drafts.
If source evidence is insufficient for a quiz, the processing record stores
the reason and the poll can still be saved. Both outputs remain review drafts.
