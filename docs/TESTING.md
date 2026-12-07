# Testing evidence

Save each screenshot or log into `docs/evidence/` with the file name shown. Replace `<IP>` with the instance's public IP. Run the commands on the EC2 instance unless a step says otherwise.

## A. Deployment (AWS Deployment, 25 pts)

| # | What to capture | File |
|---|---|---|
| A1 | ECR repo `lostfound-api`: private, immutable tags, `v1` image with scan result | `a1-ecr-image.png` |
| A2 | EC2 instance details: t3.micro, running, IAM role `LabInstanceProfile`, security group | `a2-ec2-instance.png` |
| A3 | Security group inbound rules: 80 and 22 from `x.x.x.x/32` only | `a3-security-group.png` |
| A4 | `docker compose ps` + `docker images` showing the ECR-tagged image | `a4-compose-ps.png` |
| A5 | `docker compose pull api` output pulling from `*.dkr.ecr.us-east-1.amazonaws.com` | `a5-ecr-pull.png` |
| A6 | Board open in the browser at `http://<IP>/` | `a6-board.png` |

## B. Functionality (Application Functionality, 20 pts)

| # | Given / When / Then | Evidence |
|---|---|---|
| B1 | Run `bash scripts/smoke-test.sh http://<IP> \| tee docs/evidence/b1-api-smoke-test.txt` (from your laptop with Git Bash, or on the instance with `http://localhost`) | Text log: 201, 400, 400, 200, 200, 400, 204, 404, 404 |
| B2 | Add a *Found* "blue umbrella" in the UI â†’ it appears as **open** â†’ refresh the page â†’ still there with the same ID | `b2-create-refresh.png` + DevTools Network tab showing `GET /api/listings` 200 |
| B3 | Submit with a blank title â†’ error message, no row created | `b3-blank-title-400.png` (Network tab shows 400) |
| B4 | **Edit location** â†’ new location shows. **Mark resolved** â†’ status turns resolved | `b4-edit-resolve.png` |
| B5 | **Delete** â†’ **Cancel**: the row stays. **Delete** â†’ **Delete**: the row is gone | `b5-delete-before.png`, `b5-delete-after.png` |
| B6 | Local unit tests: `cd api && pytest -v` (19 passed) | `b6-pytest.png` |

## C. Data persistence

| # | Scenario | Commands | Expected |
|---|---|---|---|
| C1 | Recreate the API container | `docker compose up -d --force-recreate --no-build api` then `curl -s localhost/api/listings` | The listing marked **resolved** earlier is still **resolved** |
| C2 | Data lives on the host, not in the container | `sudo ls -l /data` and `docker inspect lostfound-api --format '{{json .Mounts}}'` | `listings.db` on the host, bind-mounted at `/data` |
| C3 | Remove both containers completely | `docker compose down && docker compose up -d --no-build` | Same listings after the stack comes back |
| C4 | Stop / start the instance (also happens when the Learner Lab session ends) | EC2 console â†’ Stop â†’ Start, open the board at the **new** public IP | Containers start on their own and the data is intact |

## D. Security (Security & Testing, 15 pts)

| # | Test | How | Expected |
|---|---|---|---|
| D1 | Only the tester IP can reach the board | From your phone on **mobile data** (Wi-Fi off) open `http://<IP>/` | Times out. Screenshot the phone |
| D2 | The API port is not exposed | From your laptop: `curl -m 5 http://<IP>:8000/api/health` | Times out / connection refused |
| D3 | The API is only on the internal network | `docker compose ps` (api has no published port) and `docker port lostfound-api` (empty) | Only `0.0.0.0:80->80/tcp` on web |
| D4 | No credentials in the instance or repo | `ls ~/.aws` (missing) + `aws sts get-caller-identity` shows `assumed-role/LabRole/i-...`. In the repo: `git grep -nE "AKIA|aws_secret|password"` | No keys. Access comes from the role |
| D5 | Input validation | B1 log lines 3, 4, 7 (400s) | Rejected, nothing saved |
| D6 | SQL injection is stored as plain text | POST title `x'); DROP TABLE listings; --` | 201, the table still works, the title shows literally |
| D7 | XSS is not executed | POST title `<img src=x onerror=alert(1)>` and open the board | The text shows literally, no alert |
| D8 | Container hardening | `docker inspect lostfound-api --format '{{.Config.User}} {{.HostConfig.ReadonlyRootfs}}'` | `api true` (non-root, read-only filesystem) |
| D9 | Image scanning | ECR â†’ image â†’ Vulnerabilities | Screenshot the scan summary |
| D10 | Security headers | `curl -I http://<IP>/` | `X-Frame-Options`, `X-Content-Type-Options`, `Content-Security-Policy`. No nginx version shown |

## E. Failure and recovery

| # | Failure | How to cause it | Recovery observed |
|---|---|---|---|
| E1 | API process crashes | `sudo kill -9 $(docker inspect -f '{{.State.Pid}}' lostfound-api)` then right away `curl -s -o /dev/null -w '%{http_code}\n' localhost/api/listings` a few times | Brief `502` from Nginx, then `docker compose ps` shows the API restarted (`restart: unless-stopped`) and `200` again. Show `docker inspect -f '{{.RestartCount}}' lostfound-api` |
| E2 | Web container crashes | `sudo kill -9 $(docker inspect -f '{{.State.Pid}}' lostfound-web)` | Restarts on its own. The board loads again |
| E3 | Docker daemon restart | `sudo systemctl restart docker` | Both containers come back, data intact |
| E4 | Instance reboot | `sudo reboot`, wait 1 min, open the board | Everything back with no manual steps (same IP on reboot) |
| E5 | Bad deployment â†’ rollback | Set `API_IMAGE=...:v999` in `.env` â†’ `docker compose up -d --no-build` fails to pull. Set it back to `:v1` â†’ `docker compose up -d --no-build` | The old version runs again. Immutable tags make rollback safe |
| E6 *(optional)* | Instance lost | EC2 â†’ Volumes â†’ root volume â†’ **Create snapshot**. Launch a new instance from the snapshot (Snapshots â†’ Create image â†’ Launch) | The new instance serves the same listings |

For each E-test, take one screenshot of the terminal showing the failure and one showing the recovery.
