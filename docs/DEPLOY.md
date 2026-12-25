# Deploying RailVigil (Vercel + AWS EC2 + Neon)

The live portfolio copy runs on three free plans:

| Part | Where | Plan |
|---|---|---|
| Frontend (React build) | Vercel | Hobby (free) |
| API, AI models, photos and videos | one AWS EC2 server, Singapore | AWS Free plan credit |
| Database (PostgreSQL + PostGIS) | Neon, Singapore | Free |

The browser only ever talks to the Vercel site. Vercel forwards every `/api/...` request to the EC2 server (`frontend/vercel.json`), so the login cookie stays on one site and needs no change to the app.

## Cost and how it stays at zero

- The server is a fixed size, so it costs the same per hour however many people use it: about $21 a month for `t4g.small` (2 GB, arm64) with a 20 GB disk and a public IP. The AWS Free plan credit pays for it, and a Free plan account is never billed; when the credit or the 6 months run out, AWS stops the account.
- The one cost that grows with traffic is data sent out of AWS beyond 100 GB a month. Three things guard it: nginx slows every photo or video download to 1 MB/s after its first 2 MB, the app caps uploads per account and per day, and a CloudWatch alarm stops the server if it sends more than 2 GB in an hour (step 9).
- Vercel Hobby and Neon Free pause when their limits are reached; they do not bill.

## Limits on the live site

Sign-up is open, so the server turns on `DEMO_LIMITS` (`deploy/aws/railvigil.env.example`):

| Limit | Value |
|---|---|
| API requests per visitor | 300 a minute (nginx: 10 a second, bursts of 80) |
| Login attempts per visitor | 10 a minute, and 5 wrong passwords lock an account for 15 minutes |
| Sign-ups | 3 an hour per visitor, 20 an hour and 50 a day for the site, 300 accounts in total |
| Photos | 20 a day per account, 200 a day for the site, 5 per upload, 10 MB each |
| Videos | 3 a day per account, 20 a day for the site, 50 MB and 60 seconds each |
| Uploads per visitor | 6 a minute (nginx) |
| Free disk | uploads stop below 2 GB free |

Per-account and site-wide limits are counted in the database, so they hold across restarts and changes of IP.

## Steps

### 1. Accounts

Create accounts on [AWS](https://aws.amazon.com) (Free plan), [Neon](https://neon.tech) and [Vercel](https://vercel.com) (Hobby). On AWS, turn on MFA for the root user and create a zero-spend budget before anything else.

### 2. Neon database

1. New project `railvigil`, Postgres 17, region **AWS Asia Pacific (Singapore)**.
2. In the SQL editor run `CREATE EXTENSION IF NOT EXISTS postgis;`
3. Copy the connection string (Dashboard → Connect). Keep it out of chat and git; put it in `backend/.env` on your laptop as `NEON_DATABASE_URL=...` for step 3.

### 3. Copy the local database to Neon

From the laptop (PostgreSQL 17 tools):

```powershell
pg_dump -Fc --no-owner --no-acl -d "$env:DATABASE_URL" -f railvigil.dump
pg_restore --no-owner --no-acl -d "$env:NEON_DATABASE_URL" railvigil.dump
```

Check the row counts of the main tables match, and that `alembic_version` is the latest revision.

### 4. EC2 server

In the AWS console, region **Asia Pacific (Singapore) ap-southeast-1** → EC2 → Launch instance:

- Name `railvigil`, image **Ubuntu Server 24.04 LTS (64-bit Arm)**, type **t4g.small**.
- New key pair (`.pem`), kept on the laptop only.
- Network: allow SSH **from My IP**, allow HTTP and HTTPS from anywhere.
- Storage: **20 GB gp3**.
- Advanced details → Credit specification: **Standard** (no extra charges for CPU bursts).

Then EC2 → Elastic IPs → Allocate, and associate it with the server, so its address never changes.

### 5. Install the app

```bash
ssh -i railvigil.pem ubuntu@<elastic-ip>
curl -fsSL https://raw.githubusercontent.com/Guru2907/RailVigil/main/deploy/aws/setup.sh -o setup.sh
bash setup.sh
```

The first run installs everything and stops. Fill in `/etc/railvigil.env` (`sudo nano /etc/railvigil.env`): `DATABASE_URL` (Neon), `SECRET_KEY` (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`), `CORS_ORIGINS` (the Vercel address) and the featured site.

### 6. Copy files and weights

From the laptop, copy the runtime weights and the stored files (never through git):

```powershell
ssh -i railvigil.pem ubuntu@<elastic-ip> mkdir -p /tmp/models
scp -i railvigil.pem backend/models/yolov8n.pt backend/models/yolov8s-oiv7.pt backend/models/yolov8s-world-railvigil.pt ubuntu@<elastic-ip>:/tmp/models/
scp -i railvigil.pem -r backend/storage backend/outputs backend/data ubuntu@<elastic-ip>:/tmp/
```

On the server, move them under `/var/lib/railvigil/` and `sudo chown -R railvigil:railvigil /var/lib/railvigil`. Run `bash setup.sh` again: it gets the HTTPS certificate for `<ip-with-dashes>.sslip.io`, starts the API and prints its address.

### 7. Vercel

1. Put the printed address into `frontend/vercel.json` in place of `__API_HOST__` and merge that change.
2. Vercel → Add New → Project → import `Guru2907/RailVigil`, root directory `frontend`, framework Vite. Deploy.
3. Put the Vercel address into `CORS_ORIGINS` on the server and `sudo systemctl restart railvigil`.

### 8. Check

Open the Vercel site: landing page with live figures, sign up, log in, Sites, Reports, Incidents and the map, then upload a photo and a short video and wait for the results.

### 9. Alarms

- **Bandwidth stop:** CloudWatch → Alarms → Create alarm → EC2 → Per-Instance Metrics → `NetworkOut` for the server. Statistic Sum, period 1 hour, greater than `2000000000` (2 GB). Actions: email notification, and EC2 action **Stop this instance**.
- **Credit tracker:** Billing → Budgets → Create budget → Cost budget, $25 a month, with credits **excluded** (Advanced options), alerts at 80 % and 100 %. The zero-spend budget stays silent while credit pays the bills; this one shows how fast the credit goes.

## Updating

```bash
ssh -i railvigil.pem ubuntu@<elastic-ip>
cd /opt/railvigil && sudo git pull --ff-only && sudo systemctl restart railvigil
```

Vercel redeploys the frontend on every merge to `main`.

## Shutting down

Before the Free plan ends: EC2 → terminate the instance, release the Elastic IP, delete leftover volumes and snapshots. Delete the Vercel project and the Neon project if they are no longer wanted.
