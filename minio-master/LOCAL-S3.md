# Local MinIO for FactoryQuiz

MinIO is an S3-compatible object storage server. This Compose project builds
the server from the source in this directory using `Dockerfile.local`. Run
the commands from `minio-master` with Docker Desktop in Linux container mode.
On a fresh checkout, create the data directory and generate local credentials:

```powershell
New-Item -ItemType Directory -Force ../minio-data | Out-Null
if (-not (Test-Path .env.local)) {
    $secret = python -c "import secrets; print(secrets.token_hex(24))"
    @('MINIO_ROOT_USER=factoryquiz-local', "MINIO_ROOT_PASSWORD=$secret") |
        Set-Content -Encoding ascii .env.local
}
```

Start the service:

```powershell
docker compose -f compose.local.yaml up -d --build --wait
docker compose -f compose.local.yaml ps
```

Open the console at http://127.0.0.1:9001 and create a bucket such as
`factoryquiz`. Use the credentials in the local `.env.local` file. For your
application's S3 client, use `http://127.0.0.1:9000` as the endpoint, the
same access and secret keys, and path-style addressing.

Windows stores the objects and MinIO metadata in the sibling `minio-data`
folder on drive E. Compose mounts this folder at `/data`. Access objects
through MinIO Console or the S3 API.

```powershell
docker compose -f compose.local.yaml down
```

The bind-mounted data remains available after stopping and recreating the
container.
