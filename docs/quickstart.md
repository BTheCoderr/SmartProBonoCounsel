# Community Edition installer (development preview)

## Disposable native UI preview (experimental)

For a local walkthrough with fictional text only, use a clean Git checkout of the draft branch. This separate preview uses SQLite, debug mode and a mock provider with deterministic answers. It cannot verify real legal research or production configuration. Intel macOS compatibility is pending. The dependency audit is still blocked by Pillow CVE-2026-137940. Avoid uploads, real credentials, external integrations and sensitive data.

From the repository root with Python 3.11, Node 22.12+ and npm installed, run `bash scripts/native_preview.sh --check`. This checks prerequisites without installing packages. To download locked dependencies and launch the preview, run `bash scripts/native_preview.sh --run`. Native libraries and compatible wheels may still be required. The script uses committed HEAD, omits untracked files and runs the services with a clean environment. It binds to loopback ports 3000, 8000 and 8089. Open http://127.0.0.1:3000 in a private window. Close the window and press Ctrl+C in the terminal to discard the temporary database and application copy. Package caches may remain. A forced termination can leave the temporary directory behind.

## Docker installer

This is a fresh-installation candidate, not a supported production release. Use a disposable or dedicated encrypted host and fictional accounts and documents only. The draft PR's clean-install and HTTPS acceptance tests are still pending. Do not run it against an existing deployment. On macOS, verify the actual Colima/Docker Desktop virtual disk resides on an encrypted volume; on Linux, verify the Docker data directory is encrypted. Windows native and WSL installations have not yet been validated. Neither `--check` nor the installer certifies encryption or checks host/VPN route overlaps; manually check 172.29.0.0/24 against those routes before proceeding.

Prerequisites: Git, Python 3.9+, a running local Docker engine, and Compose 2.24.4 or newer. The installer does not install dependencies, request sudo, alter your firewall, trust a certificate, publish the service externally, or contact AI providers. Docker builds pull third-party dependencies and base images. Existing configuration and project resources are never overwritten or automatically removed.

From a clean checkout of the reviewed draft branch:

```sh
./install.sh --check
```

Only after verifying disk encryption and approving a local startup:

```sh
./install.sh --install --confirm-encrypted-storage
```

This generates `.env` with mode 0600 and secure random credentials, validates Compose, and builds the local image. It uses its own Compose project `smartprobonocounsel-quickstart`, publishes only `127.0.0.1:8443`, sets the expected browser origin, and leaves database, Redis and admin ports unpublished. Do not run multiple resource-intensive stacks on a small computer. Do not share the `.env` or Compose config output.

## Verify the new stack

```sh
export COUNSEL_SOURCE_COMMIT=$(git rev-parse HEAD)
docker compose -p smartprobonocounsel-quickstart -f docker-compose.prod.yml -f docker-compose.quickstart.yml ps -a
```

Expect four healthy long-running services and the frontend publisher to exit 0. Caddy's local CA is generated on first startup. Extract its **public root certificate only** and independently confirm it came from this local instance:

```sh
docker compose -p smartprobonocounsel-quickstart -f docker-compose.prod.yml -f docker-compose.quickstart.yml cp caddy:/data/caddy/pki/authorities/local/root.crt ./counsel-local-root.crt
openssl x509 -in counsel-local-root.crt -noout -subject -fingerprint -sha256
curl --cacert ./counsel-local-root.crt -fsS https://localhost:8443/health
curl --cacert ./counsel-local-root.crt -fsS https://localhost:8443/ready
```

The exported certificate is public, but the CA private key is not. Never copy its private key. For browser access, review the local certificate and trust it only in an isolated testing browser or OS profile according to its documentation. Remove that trust after testing; never bypass certificate warnings. Open `https://localhost:8443` only after certificate verification. Follow the first-admin bootstrap instructions in [deployment.md](deployment.md), without posting the token or credentials. No server-level AI keys are set. AI testing requires a separate, approved provider and spend limit, or separately configured local models.

## Recovery and stopping

If an install stops partway through, keep `.env` and volumes intact. Do not rerun the fresh installer, edit generated secrets, delete volumes, or prune Docker. After diagnosing the cause, use the same checked-out source and project/Compose files to resume manually (`up -d --build`). Use the `ps -a` command above to inspect status. To stop the preview without deleting persistent volumes:

```sh
docker compose -p smartprobonocounsel-quickstart -f docker-compose.prod.yml -f docker-compose.quickstart.yml down
```

Never add `-v`. Public distribution, production hosting, real-client use and binary publishing remain separate review gates.
