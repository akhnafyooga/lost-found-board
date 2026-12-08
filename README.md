# Campus Lost & Found Board

**Akhnaf Fawzan Yogatrisna**<br>
**24/536720/TK/59561**

Final Project Week 14: Cloud Computing Course

---

A shared board for a campus lost-and-found desk. Desk attendants record lost or found items, correct locations, mark items as resolved when they are handed back, and delete mistakes. Every shift sees the same record.

The app is a containerised two-tier web application on **AWS**. It uses **Track B** from the system architecture design: one EC2 instance running **Docker Compose** with an **Nginx** reverse proxy and a **Python (Flask) API**. Data is stored in **SQLite on the instance's EBS volume**, and the API image comes from a private **Amazon ECR** repository. **No serverless services** (Lambda, DynamoDB, etc.) are used.

| | |
|---|---|
| Live app | `http://3.215.180.46/` (only the tester IP is allowed, see [Security](#security)) |
| Source code | https://github.com/akhnafyooga/lost-found-board |
| Demo video | *link added after upload* |
| Region | `us-east-1` (AWS Academy Learner Lab) |

## Contents

1. [Documentation](#documentation)
2. [How the project meets the grading criteria](#how-the-project-meets-the-grading-criteria)
3. [As-built architecture](#as-built-architecture)
4. [AWS services used](#aws-services-used)
5. [API endpoints](#api-endpoints)
6. [Repository layout](#repository-layout)
7. [Deployment, step by step](#deployment-step-by-step)
8. [Shipping a new version and rolling back](#shipping-a-new-version-and-rolling-back)
9. [Testing](#testing)
10. [Security](#security)
11. [Failure and recovery](#failure-and-recovery)
12. [Testing evidence](#testing-evidence)
13. [Design trade-offs](#design-trade-offs)
14. [Cleanup](#cleanup)

## Documentation

| Document | What it contains |
|---|---|
| [`README.md`](README.md) | This file: as-built architecture, AWS services, API endpoints, deployment, cleanup, test results and trade-offs |
| [`docs/design-brief.pdf`](docs/design-brief.pdf) | Original design brief: problem, user role, entity, API contract |
| [`docs/system-architecture-design.pdf`](docs/system-architecture-design.pdf) | Original system architecture (Track B) |
| [`docs/TESTING.md`](docs/TESTING.md) | Test plan: every functionality, persistence, security and recovery test with its command and expected result |
| [`docs/evidence/`](docs/evidence/) | Screenshots and terminal logs from the live deployment (indexed in [Testing evidence](#testing-evidence)) |
| [`docs/DEMO-SCRIPT.md`](docs/DEMO-SCRIPT.md) | Outline of the demo video |
| [`api/test_app.py`](api/test_app.py) | 19 automated API tests (pytest) |
| [`scripts/smoke-test.sh`](scripts/smoke-test.sh) | End-to-end test of the live API with curl (10 checks) |
| [`docker-compose.yml`](docker-compose.yml), [`.env.example`](.env.example) | Deployment configuration (no secrets) |

## How the project meets the grading criteria

| Criterion | Points | What was built | Why it meets the criterion | Where to check |
|---|---|---|---|---|
| **AWS Deployment** | 25 | The app runs live on Amazon EC2 from a versioned image in a private Amazon ECR repository, as a Docker Compose stack, with its data on the instance's EBS volume | It is a real deployment on AWS, not a local demo: the image is built, pushed to ECR, pulled back and run on EC2, and it is reachable at the instance's public IP. Docker starts on boot and the containers restart themselves, so it keeps running without manual steps. Every step is written down and repeatable | [Deployment](#deployment-step-by-step), [AWS services](#aws-services-used), evidence [A1–A6](#a-deployment) |
| **Architecture Design** | 20 | Track B from the design: Nginx reverse proxy + Flask API in separate containers on an internal network, SQLite on EBS, ECR for images, a security group as the firewall. No serverless services | Each tier has one job and only Nginx is exposed. The design fits the problem (one desk, one role, low traffic) at minimal cost. The as-built diagram shows what was actually deployed, the changes from the original design are explained, and every major choice is justified with its cost | [As-built architecture](#as-built-architecture), [Changes from the original design](#changes-from-the-original-design), [Design trade-offs](#design-trade-offs) |
| **Application Functionality** | 20 | A board where desk attendants can create, view, edit, resolve and delete lost/found listings, backed by a REST API with 5 endpoints | The full create-read-update-delete cycle works in the UI and through the API, with the status codes defined in the design brief (201, 200, 204, 400, 404). Invalid input is rejected by the server, and data persists across refreshes, container recreation and reboots | [API endpoints](#api-endpoints), evidence [B1–B5](#b-functionality), [C1–C3](#c-data-persistence) |
| **Security & Testing** | 15 | Network allow-list, internal-only API, non-root read-only container, parameterised SQL, safe rendering, security headers, image scanning, no stored credentials. Tested with 19 unit tests, a 10-check smoke test, security tests and 5 failure scenarios | Security is applied at every layer (network, credentials, container, application, HTTP, supply chain) and each control is backed by a test with evidence. Testing covers normal use, bad input, attacks (SQL injection, script injection), data persistence, and crash, restart, reboot and rollback recovery | [Security](#security), [Testing](#testing), [Failure and recovery](#failure-and-recovery), evidence [D](#d-security), [E](#e-failure-and-recovery) |
| **Documentation** | 10 | This README, a test plan with expected results, an evidence index with 34 screenshots, design documents, and a Git history in Conventional Commits with one branch per change | Someone else can understand, deploy, test and clean up the system from the repository alone. Each claim in the README links to its evidence, and the commit history shows how the project was built step by step | [Documentation](#documentation), [Testing evidence](#testing-evidence), [Cleanup](#cleanup), [commit history](https://github.com/akhnafyooga/lost-found-board/commits/main) |
| **Demo & Understanding** | 10 | A 3–5 minute video: architecture, live use of the board, AWS Console walkthrough, persistence and crash-recovery demos, and the trade-offs | The video shows the system working live on AWS and explains why it was built this way, including its limits and what would change for production | Demo video (link at the top), [`docs/DEMO-SCRIPT.md`](docs/DEMO-SCRIPT.md) |

## As-built architecture

```mermaid
flowchart TB
    dev["Developer<br/>git push to GitHub"]
    browser["Desk browser<br/>(tester IP only)"]

    subgraph aws["AWS Learner Lab · us-east-1"]
        ecr[("Amazon ECR<br/>private repo lostfound-api<br/>immutable tags · scan on push")]
        subgraph vpc["LabVPC · Public Subnet 1"]
            sg{{"Security group Ec2AppNodeSecurityGroup<br/>inbound 80 + 22 from tester IP/32 only"}}
            subgraph ec2["EC2 MonolithicAppServer · t2.micro · Ubuntu 20.04"]
                subgraph net["Docker Compose network 'internal'"]
                    web["web: nginx:1.27-alpine<br/>board UI + reverse proxy<br/>published :80"]
                    api["api: lostfound-api:v1<br/>Flask + gunicorn :8000<br/>not published · non-root · read-only FS"]
                end
                ebs[("EBS root volume<br/>/data/listings.db · SQLite (WAL)")]
            end
        end
    end

    browser -- "HTTP :80" --> sg --> web
    web -- "/api/* over the internal network" --> api
    api -- "read / write (bind mount /data)" --> ebs
    dev -. "git clone · docker build · docker push" .-> ecr
    ecr -. "docker compose pull" .-> api
```

**How a request flows.** The browser loads the board from Nginx on port 80. Nginx serves the static files and forwards `/api/*` to the API container on the internal Docker network. The API validates the request and reads or writes SQLite in `/data`, a directory on the instance's EBS volume that is bind-mounted into the container. The API port (8000) is never published to the host, so Nginx is the only way in.

### Changes from the original design

The design is in [`docs/system-architecture-design.pdf`](docs/system-architecture-design.pdf). The lab environment forced these changes during deployment:

| Design | As built | Why |
|---|---|---|
| New EC2 instance (Amazon Linux 2023) | Existing lab instance **MonolithicAppServer** (Ubuntu 20.04, t2.micro) | The lab denies `ec2:RunInstances`, so no new instance could be launched |
| IAM instance profile for ECR access | **Temporary lab credentials**, used only while pushing and pulling the image, then deleted | The lab denies `iam:PassRole`, so no role could be attached to the instance |
| New security group | The instance's existing security group, with its inbound rules replaced by the tester's `/32` | Simpler than moving the instance to a new group; same effect |
| Docker installed by user data | Docker installed by hand over SSH ([step 5](#5-install-docker-compose-and-the-aws-cli)) | User data only runs on first boot of a new instance |

`scripts/ec2-user-data.sh` is kept for an account that allows launching instances: it bootstraps a fresh Amazon Linux 2023 instance, and with an instance role no credentials are needed at all.

## AWS services used

| Service | Resource | What it is used for |
|---|---|---|
| Amazon EC2 | `MonolithicAppServer`, t2.micro, Ubuntu 20.04, 1 vCPU | Runs Docker Engine and both containers |
| Amazon EBS | Root volume (8 GiB) | Holds `/data/listings.db`, so the data outlives any container |
| Amazon ECR | Private repository `lostfound-api`, tag `v1` | Stores the versioned API image. Tags are immutable and every push is scanned for vulnerabilities |
| Amazon VPC | `LabVPC`, public subnet, internet gateway | Network for the instance, with a public IPv4 address |
| Security group | `…Ec2AppNodeSecurityGroup-9N8NW9S3Hi6E` | Firewall: inbound HTTP 80 and SSH 22 from the tester's IP only |
| AWS IAM / STS | Learner Lab `voclabs` session credentials | Short-lived credentials to push and pull the image. Removed from the instance after deployment |

Not used, by design: Lambda, DynamoDB and other serverless services (assignment rule), RDS (see [trade-offs](#design-trade-offs)), load balancers.

## API endpoints

Base URL: `http://<EC2-PUBLIC-IP>/api`. Requests and responses are JSON. Errors return `{"error": "<message>"}`.

| Method | Path | Request body | Success | Errors |
|---|---|---|---|---|
| `GET` | `/api/health` | – | `200` `{"status":"ok"}` | – |
| `GET` | `/api/listings` | – | `200` + array of listings, newest first (empty array if none) | – |
| `POST` | `/api/listings` | `{kind, title, location, observed_date}` | `201` + the saved listing with `id`, `status: "open"`, timestamps | `400` missing or invalid field |
| `PATCH` | `/api/listings/{id}` | `{location}` and/or `{status}` | `200` + the updated listing | `400` invalid value or other field, `404` unknown id |
| `DELETE` | `/api/listings/{id}` | – | `204` empty body | `404` unknown id |

**Listing fields:** `id` (UUID), `kind`, `title`, `location`, `observed_date`, `status`, `created_at`, `updated_at`.

**Validation rules:**
- `kind` must be `lost` or `found`.
- `title` and `location` must not be blank, maximum 200 characters.
- `observed_date` must be a real date in `YYYY-MM-DD` format.
- `status` must be `open` or `resolved`.
- `PATCH` accepts only `location` and `status`.

**Example:**

```bash
curl -s -X POST http://<IP>/api/listings -H 'Content-Type: application/json' \
  -d '{"kind":"found","title":"blue umbrella","location":"Library desk","observed_date":"2026-12-08"}'
# 201 {"id":"15b70661-…","kind":"found","status":"open",…}

curl -s -X PATCH http://<IP>/api/listings/15b70661-… -H 'Content-Type: application/json' \
  -d '{"status":"resolved"}'
# 200 {"id":"15b70661-…","status":"resolved",…}
```

## Repository layout

```
api/                 Flask API (app.py), Dockerfile, requirements, pytest suite
web/                 nginx.conf and the static board (index.html, app.js, style.css)
scripts/             smoke-test.sh (live API test), ec2-user-data.sh (fresh-instance bootstrap)
docs/                Design PDFs, TESTING.md, DEMO-SCRIPT.md, evidence/ (screenshots and logs)
docker-compose.yml   The two-container stack
.env.example         API_IMAGE and DATA_DIR. Contains no secrets
```

## Deployment, step by step

This is exactly how the app was deployed in the AWS Academy Learner Lab. All steps are in **us-east-1**.

> Never commit or paste lab access keys, secret keys or session tokens into this repository. They are only used on the instance during steps 6–8 and deleted in step 9.

### 1. Create the ECR repository
ECR → **Create repository**:
- Visibility **Private**, name `lostfound-api`
- Tag immutability **Immutable** (every version gets a new tag: v1, v2, …)
- Image scanning **Scan on push**

### 2. Restrict the security group
EC2 → Instances → `MonolithicAppServer` → Security tab → its security group → **Edit inbound rules**. Leave only:
- **SSH 22** from **My IP** (`x.x.x.x/32`)
- **HTTP 80** from **My IP** (`x.x.x.x/32`)

To use the browser-based EC2 Instance Connect instead of SSH, also add SSH 22 from `18.206.107.24/29` (the EC2 Instance Connect range for us-east-1). Remove that rule after deployment.

### 3. Connect to the instance
Learner Lab → **AWS Details** → **Download PEM**. Then, in PowerShell:

```powershell
icacls "labsuser.pem" /inheritance:r /grant:r "$($env:USERNAME):(R)"
ssh -i "labsuser.pem" ubuntu@<EC2-PUBLIC-IP>
```

### 4. Free port 80
The lab's sample Node.js app already listens on port 80. Find it, disable it and stop it:

```bash
sudo ss -ltnp | grep ':80 '                     # note the pid
systemctl status <pid> --no-pager | head -3     # shows the unit that starts it, if any
sudo systemctl disable --now <unit>.service     # if it is a systemd service
sudo kill <pid>                                 # then confirm port 80 is free:
sudo ss -ltnp | grep ':80 '                     # prints nothing
```

### 5. Install Docker, Compose and the AWS CLI

```bash
sudo apt-get update && sudo apt-get install -y docker.io git
sudo systemctl enable --now docker && sudo usermod -aG docker ubuntu
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -fsSL https://github.com/docker/compose/releases/download/v2.29.7/docker-compose-linux-x86_64 \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
aws --version || sudo snap install aws-cli --classic

# Data directory on the EBS volume, owned by the API container's non-root user (UID 10001)
sudo mkdir -p /data && sudo chown 10001:10001 /data && sudo chmod 700 /data
```

Log out and back in so the `docker` group applies, then check: `docker --version && docker compose version`.

### 6. Add temporary credentials
Learner Lab → **AWS Details** → **AWS CLI**: copy the block, then on the instance:

```bash
mkdir -p ~/.aws && nano ~/.aws/credentials     # paste, save
aws sts get-caller-identity                    # shows assumed-role/voclabs/...
```

### 7. Build the image and push it to ECR

```bash
git clone https://github.com/akhnafyooga/lost-found-board.git && cd lost-found-board
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REPO=$ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/lostfound-api
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com

docker build -t $REPO:v1 ./api
docker push $REPO:v1
docker image rm $REPO:v1            # so the next step really pulls from ECR
```

### 8. Start the stack from the ECR image

```bash
cp .env.example .env && sed -i "s/<ACCOUNT_ID>/$ACCOUNT_ID/" .env
docker compose pull api
docker compose up -d --no-build
docker compose ps                   # api Up (healthy), web Up 0.0.0.0:80->80/tcp
```

Open `http://<EC2-PUBLIC-IP>/` in the browser.

### 9. Remove the credentials

```bash
docker logout $ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com
rm -rf ~/.aws
ls ~/.aws                           # No such file or directory
```

The stack keeps running without credentials. Docker starts on boot, and `restart: unless-stopped` brings both containers back after a crash, a Docker restart or a reboot.

### Learner Lab notes
- When a lab session ends, the instance is stopped. After starting it again, the containers come back on their own, but the **public IP may change**.
- If your own IP changes, update both inbound rules to your new `/32`.

## Shipping a new version and rolling back

1. Change the code and push it to GitHub.
2. On the instance: `git pull`, add temporary credentials (step 6), then build and push `:v2`.
3. Set `API_IMAGE=…/lostfound-api:v2` in `.env` and run `docker compose up -d --no-build`.
4. Delete the credentials (step 9).

**To roll back:** set `API_IMAGE` back to `:v1` and run `docker compose up -d --no-build`. Tags are immutable, so `v1` is guaranteed to be the exact image that ran before. The data in `/data` is untouched by either step.

## Testing

| Level | How | Result |
|---|---|---|
| Unit / API tests | `cd api && pip install -r requirements-dev.txt && pytest -v` | **19 passed**: create, validation (parametrised), non-JSON body, update, invalid update, 404s, delete then update, persistence across app restarts, SQL injection stored literally |
| Live smoke test | `bash scripts/smoke-test.sh http://localhost` on the instance | **10/10 checks passed** ([B1](docs/evidence/B1_smoke_test.jpg)) |
| UI tests | Manual, in the browser | Create, refresh, validation error, edit, resolve, delete with confirm ([B2–B5](#b-functionality)) |
| Persistence | Recreate the API container, `compose down` + `up`, reboot | Data intact every time ([C1–C3](#c-data-persistence), [E4](#e-failure-and-recovery)) |
| Security | Injection, XSS, port exposure, container user, headers, credentials | All passed ([D3–D9](#d-security)) |
| Recovery | Kill the API, kill Nginx, restart Docker, reboot, bad deployment | Recovered automatically every time ([E1–E5](#e-failure-and-recovery)) |

The full procedure for every test is in [`docs/TESTING.md`](docs/TESTING.md).

## Security

| Layer | Control |
|---|---|
| Network | The security group allows inbound **80 and 22 from the tester's `/32` only**. Everyone else times out. The API port 8000 is **not published**: the API is reachable only on the internal Docker network, behind Nginx |
| Credentials | No keys in the repository (`.env` and `*.pem` are git-ignored, `.env.example` has no secrets). Lab credentials existed on the instance only during deployment and were deleted afterwards ([D4](docs/evidence/D4_keys_removed.jpg)) |
| Container | The API runs as a **non-root user (UID 10001)** with a **read-only root filesystem**, `no-new-privileges` and a writable `/tmp` tmpfs. Only `/data` is writable |
| Application | Server-side validation on every field. **Parameterised SQL** for all queries, so SQL injection is stored as plain text ([D6](docs/evidence/D6_sqli_safe.jpg)). The UI writes values with `textContent`, never `innerHTML`, so script injection is shown as text ([D7](docs/evidence/D7_xss_safe.jpg)) |
| HTTP | Nginx sends `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` and `Referrer-Policy`, hides its version (`server_tokens off`) and limits request bodies to 16 KB |
| Supply chain | Private ECR repository, immutable tags, **scan on push**: 0 critical findings. The remaining findings are OS packages in the `python:3.12-slim` base image, fixed by rebuilding on a newer base image ([D9](docs/evidence/a1_D9_ecr_scan_1.png)) |

**Known limits:** there is no login and no HTTPS. The IP allow-list is the access control for this single-desk prototype. A production version would add authentication, TLS (ACM certificate behind a load balancer, or Let's Encrypt on Nginx) and SSH through Session Manager instead of port 22.

## Failure and recovery

| Failure | What happens | Evidence |
|---|---|---|
| API process crashes | Nginx returns one `502`. Docker restarts the API within a second (`restart: unless-stopped`) and requests return `200` again | [E1](docs/evidence/E1_api_crash_restart.jpg) |
| Nginx crashes | Docker restarts it on its own | [E2](docs/evidence/E2_web_crash_restart.jpg) |
| Docker daemon restarts | Both containers come back with the data intact | [E3](docs/evidence/E3_docker_daemon_restart.jpg) |
| Instance reboots | Docker starts on boot and both containers start themselves. No manual steps | [E4](docs/evidence/E4_reboot_recovery.jpg) |
| Bad deployment (wrong tag) | `v999` does not exist in ECR, so the pull fails with `manifest unknown`. Setting `.env` back to `v1` restores a healthy stack | [E5](docs/evidence/E5_rollback_v999_fails.jpg), [E5](docs/evidence/E5_rollback_to_v1_ok.jpg) |
| Container deleted | Data lives on the host in `/data`, so recreating the container loses nothing | [C1](docs/evidence/C1_recreate_persist.jpg), [C3](docs/evidence/C3_down_up_persist.jpg) |
| Instance lost | Not automatic: restore from an EBS snapshot. This is the single point of failure of this design | – |

## Testing evidence

All screenshots and logs are from the live deployment on 8 December 2026. The AWS account menu is blacked out in Console screenshots.

### A. Deployment

| # | Evidence | Shows |
|---|---|---|
| A1 | [a1_D9_ecr_scan_1.png](docs/evidence/a1_D9_ecr_scan_1.png) | Image `lostfound-api:v1` in the private ECR repository, with its URI, digest and scan status |
| A2 | [a2_instance_details_1.png](docs/evidence/a2_instance_details_1.png), [a2_instance_details_2.png](docs/evidence/a2_instance_details_2.png) | EC2 `MonolithicAppServer`: running, t2.micro, public IP, LabVPC public subnet, Ubuntu 20.04 AMI |
| A3 | [a3_security_group_rules.png](docs/evidence/a3_security_group_rules.png) | Inbound rules during deployment: 80 and 22 from the tester `/32`, plus the temporary Instance Connect range |
| A4 | [a4_compose_status.png](docs/evidence/a4_compose_status.png) | `docker compose up`: the API image from ECR, `api` healthy, `web` on port 80, `docker images` |
| A6 | [a6_board_empty.jpg](docs/evidence/a6_board_empty.jpg) | The board live at the instance's public IP |

### B. Functionality

| # | Evidence | Shows |
|---|---|---|
| B1 | [B1_smoke_test.jpg](docs/evidence/B1_smoke_test.jpg) | Smoke test, 10/10: 200, 201, 400, 400, 200, 200, 400, 204, 404, 404 |
| B2 | [B2_blue_umbrella_saved.jpg](docs/evidence/B2_blue_umbrella_saved.jpg), [B2_refresh_persists.jpg](docs/evidence/B2_refresh_persists.jpg) | Create a *found* listing; after a refresh it is still there with the same ID |
| B3 | [B3_validation_error.jpg](docs/evidence/B3_validation_error.jpg) | Blank item rejected by the server (`'title' is required`), no row created |
| B4 | [B4_edit_location.jpg](docs/evidence/B4_edit_location.jpg), [B4_mark_resolved.jpg](docs/evidence/B4_mark_resolved.jpg) | Location edited, then marked resolved |
| B5 | [B5_delete_modal.jpg](docs/evidence/B5_delete_modal.jpg), [B5_cancel_row_stays.jpg](docs/evidence/B5_cancel_row_stays.jpg), [B5_delete_confirmed.jpg](docs/evidence/B5_delete_confirmed.jpg) | Delete asks for confirmation; Cancel keeps the row; Delete removes it |

### C. Data persistence

| # | Evidence | Shows |
|---|---|---|
| C1 | [C1_recreate_persist.jpg](docs/evidence/C1_recreate_persist.jpg) | API container recreated: the umbrella is still *resolved* |
| C2 | [C2_data_volume_mounts.jpg](docs/evidence/C2_data_volume_mounts.jpg) | `listings.db` (+ WAL files) on the host in `/data`, owned by UID 10001, bind-mounted into the container |
| C3 | [C3_down_up_persist.jpg](docs/evidence/C3_down_up_persist.jpg) | `docker compose down` + `up`: the same listings come back |

### D. Security

| # | Evidence | Shows |
|---|---|---|
| D3, D8, D10 | [D3_D8_D10_hardening_headers.jpg](docs/evidence/D3_D8_D10_hardening_headers.jpg) | No published API port, `user=api readonly=true`, security headers from Nginx |
| D4 | [D4_keys_removed.jpg](docs/evidence/D4_keys_removed.jpg) | `docker logout` and `rm -rf ~/.aws`: no credentials left on the instance |
| D6 | [D6_sqli_safe.jpg](docs/evidence/D6_sqli_safe.jpg) | `x'); DROP TABLE listings; --` stored as plain text, the table still works |
| D7 | [D7_xss_safe.jpg](docs/evidence/D7_xss_safe.jpg) | `<img src=x onerror=alert(1)>` shown as text, no script runs |
| D9 | [a1_D9_ecr_scan_1.png](docs/evidence/a1_D9_ecr_scan_1.png), [scan details 1](docs/evidence/a1_D9_ecr_scan_2.png) · [2](docs/evidence/a1_D9_ecr_scan_3.png) · [3](docs/evidence/a1_D9_ecr_scan_4.png) · [4](docs/evidence/a1_D9_ecr_scan_5.png) · [5](docs/evidence/a1_D9_ecr_scan_6.png) | ECR scan on push: 0 critical, 13 high, 7 medium, 1 low; all in base-image OS packages |
| – | [Step13_sg_rule_removed.jpg](docs/evidence/Step13_sg_rule_removed.jpg) | After deployment the temporary Instance Connect rule was removed: only the tester `/32` remains |

### E. Failure and recovery

| # | Evidence | Shows |
|---|---|---|
| E1 | [E1_api_crash_restart.jpg](docs/evidence/E1_api_crash_restart.jpg) | API process killed: one `502`, then `200`; `restarts=1` |
| E2 | [E2_web_crash_restart.jpg](docs/evidence/E2_web_crash_restart.jpg) | Nginx killed: restarts on its own |
| E3 | [E3_docker_daemon_restart.jpg](docs/evidence/E3_docker_daemon_restart.jpg) | Docker daemon restarted: stack recovers |
| E4 | [E4_reboot_recovery.jpg](docs/evidence/E4_reboot_recovery.jpg) | Instance rebooted: both containers back, data intact |
| E5 | [E5_rollback_v999_fails.jpg](docs/evidence/E5_rollback_v999_fails.jpg), [E5_rollback_to_v1_ok.jpg](docs/evidence/E5_rollback_to_v1_ok.jpg) | Bad tag fails to pull; rolling back to `v1` makes it healthy again |

## Design trade-offs

| Decision | Why | What it costs |
|---|---|---|
| One EC2 instance + Docker Compose (not ECS, EKS or a load balancer) | One desk, one user role, low traffic. Cheapest and simplest to run and explain | A single point of failure. Recovery is restart, reboot or restore from a snapshot, not automatic failover |
| SQLite on EBS (not RDS) | No separate database server to pay for, patch or secure. One writer is enough for one desk | No horizontal scaling. Backups are EBS snapshots instead of managed RDS backups |
| Nginx in front, API not published | One public port. The UI and API share an origin, so there is no CORS. The API is reachable only on the internal network | One more container to configure |
| Private ECR with immutable tags | Versioned, scanned images, and a rollback is just a tag change | The image must be built and pushed before every deployment |
| Temporary lab credentials instead of an instance role | The lab blocks attaching IAM roles, so this was the only way to use ECR | Keys exist on the server for a few minutes. They are deleted afterwards, and in a normal account an instance role replaces them |
| Build on the instance (not CI) | The laptop needs no Docker and no AWS keys | Uses the instance's CPU. A CI pipeline (for example GitHub Actions pushing to ECR) is the next step |
| Security group limited to the tester `/32` | The brief has no student accounts, so a network allow-list is the access control | Must be updated when the tester's IP changes. Real use needs login and HTTPS |

## Cleanup

Do this after the evidence and the demo video are captured:

1. **Stop the stack** on the instance:
   ```bash
   cd ~/lost-found-board && docker compose down
   sudo rm -rf /data ~/lost-found-board     # only if the data is no longer needed
   ```
2. **ECR** → Repositories → `lostfound-api` → **Delete** (type `delete` to confirm). This removes all images.
3. **Security group**: remove the two `/32` rules, and any `18.206.107.24/29` rule if it is still there.
4. **EC2** → `MonolithicAppServer` → **Instance state → Stop**. The instance belongs to the lab, so it is stopped, not terminated. If you launched your own instance instead, **Terminate** it, which also deletes its EBS volume.
5. **EC2 → Snapshots / Volumes**: delete any snapshots or `available` volumes you created.
6. **Learner Lab** → **End Lab**.
