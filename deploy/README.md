# Deploying Real-Time Energy Monitor

This puts the React dashboard + FastAPI backend on the public internet
behind HTTPS, while keeping Kafka, Spark, and the admin UIs locked down.

## What ships to the public

| Path                          | What                                  | Auth |
|-------------------------------|---------------------------------------|------|
| `https://<host>/`             | React dashboard                       | none |
| `https://<host>/api/*`        | FastAPI                               | none |
| `https://<host>/ws/*`         | WebSocket (live price updates)        | none |
| `https://<host>/kafka-ui/`    | Kafka UI                              | HTTP basic auth |
| Spark UIs (4040/4041/4042)    | Bound to 127.0.0.1 only — SSH tunnel  | n/a  |
| Streamlit dashboard           | Not deployed                          | n/a  |

The only ports open on the VM firewall are **22, 80, 443**. Everything
else runs on the Docker network and is reached only by Caddy.

## What you need before you start

1. A VM — **Hetzner CX42** recommended (€16/mo, 16 GB RAM, Ubuntu 22.04)
2. A DuckDNS subdomain (free at <https://duckdns.org>) pointed at the VM IP
3. An ENTSO-E security token (set up earlier in `.env`)
4. A few minutes

## Step 1 — Provision the VM

SSH in as `root` (or any sudoer):

```bash
curl -fsSL https://raw.githubusercontent.com/<you>/<repo>/main/deploy/setup-vm.sh | sudo bash
```

This script:
- Installs Docker
- Creates a 4 GB swapfile (Spark headroom)
- Sets up `ufw` (only 22, 80, 443 allowed inbound)
- Enables unattended security upgrades
- Creates a non-root `energy` user with Docker access

It's idempotent — safe to re-run.

## Step 2 — Point DuckDNS at the VM

1. Log in at <https://duckdns.org>
2. Register a subdomain (e.g. `myenergymon`)
3. Set the `current ip` field to your VM's public IP
4. Wait ~60 seconds for DNS to propagate

Verify from your laptop:
```bash
dig +short myenergymon.duckdns.org
```
Should return the VM's IP.

## Step 3 — Generate a basic-auth password hash

For the Kafka UI admin panel:

```bash
docker run --rm caddy:2-alpine caddy hash-password
# Enter password, confirm. Copy the full $2a$... output.
```

## Step 4 — Configure the app

On the VM, as `energy`:

```bash
git clone https://github.com/<you>/<repo>.git ~/app && cd ~/app
cp .env.example .env
nano .env   # fill in the four uppercase fields
```

Required fields:

```ini
ENTSOE_SECURITY_TOKEN=your-token
PUBLIC_HOSTNAME=myenergymon.duckdns.org
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH='$2a$14$...'    # the hash you just generated, in single quotes
ACME_EMAIL=you@example.com
```

> Use **single quotes** around the bcrypt hash so the shell doesn't expand `$2a`.

## Step 5 — Deploy

```bash
make deploy-up
```

First time will take 3–5 minutes (building images). Once everything's up:

```bash
make health    # one-shot status check
```

You should see:
- Caddy obtaining a Let's Encrypt certificate (look for "certificate obtained" in `docker logs caddy`)
- The 7 ENTSO-E topics created
- Producer fetching prices for all 7 zones
- Gold table populated within ~30 seconds

## Step 6 — Verify in a browser

| URL                                                | What you should see                     |
|----------------------------------------------------|-----------------------------------------|
| `https://myenergymon.duckdns.org/`                 | React dashboard with live data          |
| `https://myenergymon.duckdns.org/api/health`       | JSON `{status:"ok", ...}`               |
| `https://myenergymon.duckdns.org/api/zones`        | JSON array of 7 zones                   |
| `https://myenergymon.duckdns.org/kafka-ui/`        | Auth prompt → Kafka UI dashboard        |

## Day-to-day operations

| Task | Command (run on the VM in `~/app`) |
|------|-----------------------------------|
| Status check | `make health` |
| Tail producer logs | `docker logs -f simulator` |
| Tail Spark logs | `make logs-bronze` / `-silver` / `-gold` |
| Restart everything | `make restart` |
| Stop everything | `docker compose -f docker/docker-compose.yml -f docker/docker-compose.prod.yml --env-file .env down` |
| Pull updates & redeploy | `git pull && make deploy-up` |

To poke around the Spark UIs from your laptop, open an SSH tunnel:

```bash
ssh -L 4040:127.0.0.1:4040 -L 4041:127.0.0.1:4041 -L 4042:127.0.0.1:4042 energy@your-vm-ip
# then visit http://localhost:4040 etc. in your browser
```

## Costs

| Item | Cost |
|------|------|
| Hetzner CX42 VM | €16.41/mo |
| DuckDNS subdomain | Free |
| Let's Encrypt cert | Free |
| Domain (optional, replaces DuckDNS) | ~$10/yr |
| **Total** | **~€200/year** |

## Security notes

- **Token rotation:** Your ENTSO-E token is in `.env` on the VM. Don't commit it. If it leaks, rotate at <https://transparency.entsoe.eu/usrm/user/myProfile>.
- **No CORS protection on `/api/*`:** Currently `CORS_ORIGINS=*`. If you want only your domain to be able to make XHR calls, set `CORS_ORIGINS=https://myenergymon.duckdns.org` in `.env`. (Doesn't stop anyone from `curl`-ing the API.)
- **No API rate limiting:** Any visitor can hit `/api/generation` which proxies to ENTSO-E (limited to 400 req/min on your token). The server caches for 15 min so traffic spikes are mostly absorbed, but a deliberate attacker could exhaust the token. Add Caddy rate-limit middleware if this matters.
- **Kafka broker** is on the Docker network only — port 9092 is not exposed on the host in production mode.
- **Spark UIs** have no auth themselves; that's why they're bound to 127.0.0.1.
- **Caddy data volume** (`caddy_data`) holds the Let's Encrypt cert and account key — don't delete it casually or you'll be rate-limited by Let's Encrypt (50 issuances per registered domain per week).

## Troubleshooting

**`make health` says some services are unhealthy.** Look at the unhealthy
container's logs: `docker logs <name>`. Most common: out of memory →
upgrade to a bigger VM, or reduce `mem_limit` on a non-Spark service.

**WebSocket disconnects every few seconds.** Cloudflare or another CDN is
in front of Caddy with WebSocket timeouts. Use direct DNS or bump the
timeout in Caddy.

**Let's Encrypt cert fails.** Check that:
- `dig +short $PUBLIC_HOSTNAME` returns your VM's IP
- Port 80 is open (UFW + cloud firewall)
- You haven't requested >5 certs for the same domain in the past week
- `docker logs caddy` for the exact ACME error

**Spark jobs fail to start with `Resource Exhausted`.** Bump VM RAM or
reduce the Spark driver memory in the compose command lines from `1g`
to `512m`.

**ENTSO-E returns 401.** Token expired or revoked — rotate it on the
ENTSO-E platform and update `.env`, then `make restart`.
