# Deploying Alpha

Alpha is a standalone Flask + SQLite application served behind Apache (or any reverse proxy) at `/alpha/` on a single VM. It requires only `Flask`, `Pillow`, and `gunicorn`, with zero user accounts or external database server.

## Architecture on the VM

- **Service:** systemd `--user` unit `alpha.service` (from `deploy/alpha.service`), running `gunicorn -c deploy/gunicorn_config.py alpha.app_prod:app` on `127.0.0.1:5004`.
- **Settings:** `/opt/alpha/alpha.env` (mode 600, created from `deploy/alpha.env.example`).
- **Apache:** `/etc/apache2/service-locations/alpha.conf` (from `deploy/alpha.conf`), `AuthType None`, `Require all granted`, `RequestHeader unset X-Remote-Email`, flat `ProxyPass /alpha/static/ !` + `Alias` ahead of `ProxyPass /alpha/ http://127.0.0.1:5004/`.
- **Data:** `/opt/alpha/data/alpha.db` and `/opt/alpha/data/alpha-media/` (content-addressed chart PNG/JPEG files).

## First Install on the VM

1. Clone this repository to `/opt/alpha`, create `.venv`, and install dependencies:
   ```bash
   python3.11 -m venv /opt/alpha/.venv
   /opt/alpha/.venv/bin/pip install -r /opt/alpha/requirements.txt
   /opt/alpha/.venv/bin/pip install -e /opt/alpha
   ```
2. Create `/opt/alpha/alpha.env` from `deploy/alpha.env.example` (chmod 600, owned by `<SERVICE_USER>:<SERVICE_USER>`).
3. Copy `deploy/alpha.service` to `~/.config/systemd/user/alpha.service` for `<SERVICE_USER>`, then run `systemctl --user daemon-reload && systemctl --user enable --now alpha.service`.
4. Copy `deploy/alpha.conf` to `/etc/apache2/service-locations/alpha.conf`, run `apachectl configtest`, and reload Apache (`systemctl reload apache2`).
5. Copy `deploy/deploy.local.env.example` to `deploy/deploy.local.env` locally (gitignored) and fill in your VM identifiers.

## Publishing Companies

- Validate locally:
  ```bash
  .venv/bin/python -m alpha.scripts.push_company <folder> --dry-run
  ```
- Publish a new company to the live VM:
  ```bash
  .venv/bin/python -m alpha.scripts.push_company <folder> --deploy
  ```
- Update an existing company in place (after incremental research):
  ```bash
  .venv/bin/python -m alpha.scripts.push_company <folder> --deploy --replace
  ```
- Export a stored company back into an authoring folder:
  ```bash
  .venv/bin/python -m alpha.scripts.export_company <ticker> <out_dir>
  ```

## Smoke Checks After Deploy

```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5004/health      # expect 200
curl -sS -o /dev/null -w '%{http_code}\n' https://example.com/alpha/        # expect 200 (public)
curl -sS -o /dev/null -w '%{http_code}\n' https://example.com/alpha/nvda
```
