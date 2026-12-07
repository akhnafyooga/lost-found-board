# Campus Lost & Found Board

A shared board for a campus lost-and-found desk. Desk attendants record lost or found items, correct locations, mark items resolved when they are handed back, and delete mistakes. Every shift sees the same record.

Deployment track: **Track B** in the design brief, which means one EC2 instance running Docker Compose with an Nginx container and a Python API container. Data is stored in SQLite on an EBS-backed volume, and the API image comes from a private ECR repository. No serverless services (Lambda, DynamoDB, etc.) are used.

## As-built architecture

```mermaid
flowchart TB
    dev["Developer<br/>git push to GitHub"]
    browser["Desk browser<br/>(tester IP only)"]

    subgraph aws["AWS Learner Lab - us-east-1"]
        ecr[("Amazon ECR<br/>private repo lostfound-api<br/>scan on push, immutable tags")]
        iam["IAM instance profile<br/>LabInstanceProfile (LabRole)"]
        subgraph vpc["Default VPC - public subnet"]
            sg{{"Security group lostfound-web-sg<br/>in: 80 + 22 from tester IP/32 only"}}
            subgraph ec2["EC2 t3.micro - Amazon Linux 2023"]
                subgraph net["Docker Compose network 'internal'"]
                    web["web: nginx:1.27-alpine<br/>board UI + reverse proxy<br/>published :80"]
                    api["api: lostfound-api<br/>Flask + gunicorn :8000<br/>not published"]
                end
                ebs[("EBS gp3 (encrypted)<br/>/data/listings.db - SQLite")]
            end
        end
    end

    browser -- "HTTP 80" --> sg --> web
    web -- "/api/* over internal network" --> api
    api -- "read / write" --> ebs
    dev -. "build on EC2, docker push" .-> ecr
    ecr -. "docker pull (role credentials)" .-> api
    iam -. "attached to" .-> ec2
```

The original design diagram is in `docs/`. The as-built version above adds the security group, IAM instance profile and ECR settings that were chosen during deployment.

## AWS services used

| Service | What it is used for |
|---|---|
| Amazon EC2 (t3.micro, Amazon Linux 2023) | Runs Docker Engine and both containers |
| Amazon EBS (gp3, encrypted) | Root volume. Holds `/data/listings.db`, so data outlives any container |
| Amazon ECR (private repository) | Stores the versioned API image (`lostfound-api:v1`, `v2`, ...) |
| AWS IAM (LabInstanceProfile / LabRole) | Lets the instance push and pull ECR images without stored access keys |
| Amazon VPC + Security Group | Public subnet. Inbound HTTP 80 and SSH 22 allowed only from the tester's IP |
| (optional) EBS Snapshots | Backup used in the instance-loss recovery test |

## API endpoints

Base path: `http://<EC2-PUBLIC-IP>/api`

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/api/listings` | `{kind, title, location, observed_date}` | `201` + saved listing (with `id`, `status: "open"`) | `400` missing / invalid field |
| GET | `/api/listings` | - | `200` + array (empty if none) | - |
| PATCH | `/api/listings/{id}` | `{location}` and/or `{status}` | `200` + updated listing | `400` invalid value, `404` unknown id |
| DELETE | `/api/listings/{id}` | - | `204` empty body | `404` unknown id |
| GET | `/api/health` | - | `200 {"status":"ok"}` | - |

Validation rules: `kind` is `lost` or `found`. `title` and `location` must not be blank (maximum 200 characters). `observed_date` must be a real `YYYY-MM-DD` date. `status` is `open` or `resolved`. PATCH accepts only `location` and `status`.

## Repository layout

```
api/            Flask API, Dockerfile, requirements, pytest suite
web/            nginx.conf and the static board (index.html, app.js, style.css)
scripts/        ec2-user-data.sh (instance bootstrap), smoke-test.sh (API evidence)
docs/           TESTING.md (evidence checklist), DEMO-SCRIPT.md, design PDFs
docker-compose.yml
.env.example    API_IMAGE and DATA_DIR. Contains no secrets
```

## Run the tests locally

```bash
cd api
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v
```

## Deploy to AWS Learner Lab

> All steps are in **us-east-1**. Never paste the Learner Lab access key, secret key or session token into this repository. The instance uses its IAM role instead.

### 1. Create the ECR repository
ECR → **Create repository**
- Visibility: **Private**. Name: `lostfound-api`
- Tag immutability: **Immutable** (each version gets a new tag: v1, v2, ...)
- Image scan: **Scan on push**

### 2. Create the security group
EC2 → Security Groups → **Create security group** `lostfound-web-sg` in the default VPC.
- Inbound: **HTTP 80** source **My IP**
- Inbound: **SSH 22** source **My IP**
- Outbound: leave the default (all)

### 3. Launch the EC2 instance
EC2 → **Launch instance**
- Name `lostfound-board`. AMI **Amazon Linux 2023**. Type **t3.micro**
- Key pair **vockey**
- Network: default VPC, a public subnet, auto-assign public IP **Enable**, security group `lostfound-web-sg`
- Storage: 10 GiB **gp3**, **Encrypted** = Yes
- Advanced details → IAM instance profile **LabInstanceProfile**. Metadata version **V2 only**
- Advanced details → User data: paste the contents of `scripts/ec2-user-data.sh`

Wait until the status checks pass (about 2 minutes).

### 4. Connect
Learner Lab → **AWS Details** → **Download PEM** (`labsuser.pem`). On Windows PowerShell:

```powershell
icacls labsuser.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"
ssh -i labsuser.pem ec2-user@<EC2-PUBLIC-IP>
```

### 5. Build the image and push it to ECR (on the instance)

```bash
docker --version && docker compose version          # confirms user data finished
git clone https://github.com/<you>/lost-found-board.git && cd lost-found-board

ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REPO=$ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/lostfound-api
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com

docker build -t $REPO:v1 ./api
docker push $REPO:v1
docker image rm $REPO:v1                             # force the next step to pull from ECR
```

> If `docker` says permission denied, run `exit` and SSH in again so the `docker` group membership takes effect.

### 6. Start the stack from the ECR image

```bash
cp .env.example .env
sed -i "s/<ACCOUNT_ID>/$ACCOUNT_ID/" .env && cat .env
docker compose pull api                               # pulled from private ECR with the instance role
docker compose up -d --no-build
docker compose ps                                     # both containers Up, api (healthy)
```

Open `http://<EC2-PUBLIC-IP>/` in your browser.

### Shipping a new version
Change the code, `git pull` on the instance, build and push `:v2`, set `API_IMAGE=...:v2` in `.env`, then `docker compose up -d --no-build`. The data in `/data` is kept.

### Learner Lab notes
- When the lab session ends, the instance is **stopped**. When you start the lab again, start the instance. Docker and both containers come back on their own (`systemctl enable docker` + `restart: unless-stopped`), but the **public IP changes**.
- If your own IP changes (new network), edit the security group's inbound rules to **My IP** again.

## Cleanup

Do this after the evidence and demo video are captured:

```bash
docker compose down            # on the instance
```

1. EC2 → Instances → `lostfound-board` → **Terminate** (this deletes the root EBS volume).
2. EC2 → Snapshots → delete any snapshots you created. EC2 → Volumes → delete any `available` volumes.
3. ECR → `lostfound-api` → **Delete** (type `delete` to confirm; this removes all images).
4. EC2 → Security Groups → delete `lostfound-web-sg` (after the instance has terminated).
5. If you allocated an Elastic IP: **Release** it.
6. Learner Lab → **End Lab**.

## Design trade-offs

| Decision | Why | What it costs |
|---|---|---|
| One EC2 + Docker Compose (not ECS/ALB) | One desk, one user role, low traffic. Cheapest and simplest to run and explain | One instance is a single point of failure. Recovery is restart / reboot / restore from snapshot, not automatic failover |
| SQLite on EBS (not RDS) | No separate server to pay for or secure. One writer is enough for one desk. The file lives outside the container | No multi-instance scaling, and backups are EBS snapshots instead of managed RDS backups |
| Nginx in front, API not published | One public port. Static UI and API share an origin (no CORS). The API is reachable only on the internal Docker network | One more container to configure |
| Private ECR + instance role | Versioned, scanned images. No access keys on the server or in git | Image must be pushed before deploying |
| Build on the instance | The developer laptop needs no AWS keys or Docker | The build uses the instance's CPU. A CI pipeline would be the next step |
| Security group limited to tester IP/32 | The brief has no student accounts, so network allow-listing is the access control | Must be updated when the tester's IP changes. Real use would add authentication + HTTPS |
