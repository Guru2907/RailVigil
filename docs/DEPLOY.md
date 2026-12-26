# Deploying RailVigil (Vercel + AWS EC2, Neon as backup)

The live portfolio copy runs on free plans:

| Part | Where | Plan |
|---|---|---|
| Frontend (React build) | Vercel | Hobby (free) |
| API, AI models, PostgreSQL + PostGIS, photos and videos | one AWS EC2 server, Mumbai (`ap-south-1`) | AWS Free plan credit |
| Nightly copy of the database | Neon, Singapore | Free |

The browser only ever talks to the Vercel site. Vercel forwards every `/api/...` request to the EC2 server (`frontend/vercel.json`), so the login cookie stays on one site and needs no change to the app.

**Why the database is on the server.** A Free plan AWS account can only use its home region (Mumbai here), and Neon has no Mumbai region. From Mumbai each query to Neon in Singapore took 83 ms, so the landing overview took 1.5 s. With PostgreSQL on the server it takes about 0.1 s. Neon keeps a nightly copy instead.

## Cost and how it stays at zero

- The server is a fixed size, so it costs the same per hour however many people use it. In Mumbai, `t4g.small` (2 GB, arm64) is $0.0112 an hour, about $8 a month; with the 20 GB disk and the public IP it is about $14 a month. The AWS Free plan credit pays for it, and a Free plan account is never billed; when the credit or the 6 months run out, AWS stops the account.
- The one cost that grows with traffic is data sent out of AWS beyond 100 GB a month. Three things guard it: nginx slows every photo or video download to 1 MB/s after its first 2 MB, the app caps uploads per account and per day, and a CloudWatch alarm stops the server if it sends more than 2 GB in an hour (step 8).
- Vercel Hobby and Neon Free pause when their limits are reached; they do not bill.
- Never choose "Upgrade plan" or "Activate advanced features" in AWS: that is the paid plan.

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

Create accounts on [AWS](https://aws.amazon.com) (Free plan), [Vercel](https://vercel.com) (Hobby) and, for the backup, [Neon](https://neon.tech). On AWS, turn on MFA for the root user and create a zero-spend budget before anything else.

### 2. EC2 server

AWS console → EC2 (in the account's home region) → Launch instance:

- Name `railvigil`, image **Ubuntu Server 24.04 LTS**, architecture **64-bit (Arm)**, type **t4g.small**.
- New key pair (`.pem`), kept on the laptop only.
- Network: allow SSH **from My IP**, allow HTTP and HTTPS from anywhere.
- Storage: **20 GB gp3**.
- Advanced details → Credit specification: **Standard** (no extra charges for CPU bursts). Leave detailed monitoring off.

Then EC2 → Elastic IPs → Allocate, and associate it with the server, so its address never changes.

### 3. Install the app

```bash
ssh -i railvigil.pem ubuntu@<elastic-ip>
curl -fsSL https://raw.githubusercontent.com/Guru2907/RailVigil/main/deploy/aws/setup.sh -o setup.sh
bash setup.sh
```

The first run installs everything (PostgreSQL 17 + PostGIS included) and stops. Fill in `/etc/railvigil.env` (`sudo nano /etc/railvigil.env`): `SECRET_KEY` (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`), `CORS_ORIGINS` (the Vercel address) and the featured site. `DATABASE_URL` already points at the local database.

### 4. Copy the database

From the laptop (PostgreSQL 17 tools), stream the local database into the server's:

```powershell
pg_dump -Fc --no-owner --no-acl -d "<local database url>" | ssh -i railvigil.pem ubuntu@<elastic-ip> "cat > /tmp/rv.dump && sudo chown railvigil /tmp/rv.dump && sudo -u railvigil /usr/lib/postgresql/17/bin/pg_restore --no-owner --no-acl -d railvigil /tmp/rv.dump; sudo rm -f /tmp/rv.dump"
```

Two errors about the `postgis` extension and `spatial_ref_sys` are expected: PostGIS is already installed. Check the row counts of the main tables match, and that `alembic_version` is the latest revision.

### 5. Copy files and weights

From the laptop, copy the runtime weights and the stored files (never through git):

```bash
cd backend
tar -cf - storage outputs data -C models yolov8n.pt yolov8s-oiv7.pt yolov8s-world-railvigil.pt \
  | ssh -i railvigil.pem ubuntu@<elastic-ip> 'mkdir -p ~/upload && tar -xf - -C ~/upload'
```

On the server, copy `~/upload/{storage,outputs,data}` into `/var/lib/railvigil/` and the three `.pt` files into `/var/lib/railvigil/models/`, then `sudo chown -R railvigil:railvigil /var/lib/railvigil`. Run `bash setup.sh` again: it gets the HTTPS certificate for `<ip-with-dashes>.sslip.io`, starts the API and prints its address.

### 6. Vercel

1. Put the printed address into `frontend/vercel.json` and merge that change.
2. Vercel → Add New → Project → import `Guru2907/RailVigil`, root directory `frontend`, framework Vite. Deploy.
3. Put the Vercel address into `CORS_ORIGINS` on the server and `sudo systemctl restart railvigil`.

Open the Vercel site and check: landing page with live figures, sign up, log in, Sites, Reports, Incidents and the map, then upload a photo and a short video and wait for the results.

### 7. Backups

`railvigil-backup.timer` runs `deploy/aws/backup.sh` every night: a dump in `/var/lib/railvigil/backups` (the newest 7 are kept). For an off-server copy, create a Neon project (any region, PostgreSQL 17 or newer), run `CREATE EXTENSION postgis;` in its SQL editor, and put its direct (not pooled) connection string on the server:

```bash
echo 'NEON_DATABASE_URL="postgresql://..."' | sudo tee /etc/railvigil-backup.env >/dev/null
sudo chmod 600 /etc/railvigil-backup.env
sudo systemctl start railvigil-backup   # once now, to test
```

Each night's dump then replaces the copy in Neon. To restore: `pg_restore --clean --if-exists --no-owner --no-acl -d railvigil <dump>` as the `railvigil` user.

### 8. Alarms

- **Bandwidth stop:** CloudWatch → Alarms → Create alarm → EC2 → Per-Instance Metrics → `NetworkOut` for the server. Statistic Sum, period 1 hour, greater than `2000000000` (2 GB). Actions: email notification, and EC2 action **Stop this instance**.
- **Credit tracker:** Billing → Budgets → Create budget → Cost budget, $20 a month, with credits **excluded** (Advanced options), alerts at 80 % and 100 %. The zero-spend budget stays silent while credit pays the bills; this one shows how fast the credit goes.

## Updating

```bash
ssh -i railvigil.pem ubuntu@<elastic-ip>
cd /opt/railvigil && sudo git pull --ff-only && sudo systemctl restart railvigil
```

Vercel redeploys the frontend on every merge to `main`.

## Shutting down

Before the Free plan ends: EC2 → terminate the instance, release the Elastic IP, delete leftover volumes and snapshots. Delete the Vercel project and the Neon project if they are no longer wanted.
