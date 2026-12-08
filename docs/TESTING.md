# Test plan and evidence

Every test below was run against the live deployment on 8 December 2026. The evidence files are in [`evidence/`](evidence/), and the [README](../README.md#testing-evidence) summarises the results. Replace `<IP>` with the instance's public IP. Run the commands on the EC2 instance unless a step says otherwise.

## A. Deployment

| # | What is checked | Evidence |
|---|---|---|
| A1 | ECR repository `lostfound-api`: private, immutable tags, `v1` image with its scan result | [`a1_D9_ecr_scan_1.png`](evidence/a1_D9_ecr_scan_1.png) |
| A2 | EC2 instance details: `MonolithicAppServer`, running, t2.micro, public IP, LabVPC public subnet, Ubuntu 20.04 AMI | [`a2_instance_details_1.png`](evidence/a2_instance_details_1.png), [`a2_instance_details_2.png`](evidence/a2_instance_details_2.png) |
| A3 | Security group inbound rules: 80 and 22 from the tester `/32` (plus the temporary EC2 Instance Connect range during deployment) | [`a3_security_group_rules.png`](evidence/a3_security_group_rules.png) |
| A4 | `docker compose up -d --no-build`, `docker compose ps` and `docker images`: the API runs from the ECR image, `api` healthy, `web` on port 80 | [`a4_compose_status.png`](evidence/a4_compose_status.png) |
| A6 | Board open in the browser at `http://<IP>/` | [`a6_board_empty.jpg`](evidence/a6_board_empty.jpg) |

## B. Functionality

| # | Given / When / Then | Evidence |
|---|---|---|
| B1 | Run `bash scripts/smoke-test.sh http://localhost` on the instance | [`B1_smoke_test.jpg`](evidence/B1_smoke_test.jpg): 10/10 checks (200, 201, 400, 400, 200, 200, 400, 204, 404, 404) |
| B2 | Add a *Found* "blue umbrella" in the UI → it appears as **open** with an ID → refresh the page → still there with the same ID | [`B2_blue_umbrella_saved.jpg`](evidence/B2_blue_umbrella_saved.jpg), [`B2_refresh_persists.jpg`](evidence/B2_refresh_persists.jpg) |
| B3 | Submit with a blank item → the server's error message is shown and no row is created | [`B3_validation_error.jpg`](evidence/B3_validation_error.jpg) |
| B4 | **Edit location** → the new location shows. **Mark resolved** → the status turns resolved | [`B4_edit_location.jpg`](evidence/B4_edit_location.jpg), [`B4_mark_resolved.jpg`](evidence/B4_mark_resolved.jpg) |
| B5 | **Delete** → confirmation dialog. **Cancel**: the row stays. **Delete**: the row is gone | [`B5_delete_modal.jpg`](evidence/B5_delete_modal.jpg), [`B5_cancel_row_stays.jpg`](evidence/B5_cancel_row_stays.jpg), [`B5_delete_confirmed.jpg`](evidence/B5_delete_confirmed.jpg) |
| B6 | Local unit tests: `cd api && pip install -r requirements-dev.txt && pytest -v` | 19 passed |

## C. Data persistence

| # | Scenario | Commands | Expected | Evidence |
|---|---|---|---|---|
| C1 | Recreate the API container | `docker compose up -d --force-recreate --no-build api && sleep 8 && curl -s localhost/api/listings` | The listing marked **resolved** earlier is still **resolved** | [`C1_recreate_persist.jpg`](evidence/C1_recreate_persist.jpg) |
| C2 | Data lives on the host, not in the container | `sudo ls -l /data && docker inspect lostfound-api --format '{{json .Mounts}}'` | `listings.db` on the host, owned by UID 10001, bind-mounted at `/data` | [`C2_data_volume_mounts.jpg`](evidence/C2_data_volume_mounts.jpg) |
| C3 | Remove both containers and the network | `docker compose down && docker compose up -d --no-build && sleep 15 && curl -s localhost/api/listings` | The same listings after the stack comes back | [`C3_down_up_persist.jpg`](evidence/C3_down_up_persist.jpg) |

## D. Security

| # | Test | How | Expected | Evidence |
|---|---|---|---|---|
| D1 | Only the tester IP can reach the board | From a phone on mobile data (Wi-Fi off), open `http://<IP>/` | Times out | Security group rules: [`a3`](evidence/a3_security_group_rules.png), [`Step13`](evidence/Step13_sg_rule_removed.jpg) |
| D2 | The API port is not reachable from outside | From the laptop: `curl.exe -m 5 http://<IP>:8000/api/health` | Times out | Shown in the demo video |
| D3 | The API is only on the internal network | `docker port lostfound-api` | Empty: no published port. Only `web` publishes `0.0.0.0:80->80/tcp` | [`D3_D8_D10_hardening_headers.jpg`](evidence/D3_D8_D10_hardening_headers.jpg) |
| D4 | No credentials left on the instance or in the repo | After deployment: `docker logout <registry>; rm -rf ~/.aws; ls ~/.aws`. In the repo: `git grep -nE "AKIA\|aws_secret\|aws_session_token"` | `No such file or directory`; no matches in the repo | [`D4_keys_removed.jpg`](evidence/D4_keys_removed.jpg) |
| D5 | Input validation | B1 checks 3, 4 and 7 | `400`, nothing saved | [`B1_smoke_test.jpg`](evidence/B1_smoke_test.jpg) |
| D6 | SQL injection is stored as plain text | Create a listing titled `x'); DROP TABLE listings; --` | `201`, the table still works, the title shows literally | [`D6_sqli_safe.jpg`](evidence/D6_sqli_safe.jpg) |
| D7 | Script injection is not executed | Create a listing titled `<img src=x onerror=alert(1)>` and open the board | The text shows literally, no alert | [`D7_xss_safe.jpg`](evidence/D7_xss_safe.jpg) |
| D8 | Container hardening | `docker inspect lostfound-api --format 'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}}'` | `user=api readonly=true` | [`D3_D8_D10_hardening_headers.jpg`](evidence/D3_D8_D10_hardening_headers.jpg) |
| D9 | Image scanning | ECR → `lostfound-api` → `v1` → Vulnerabilities | Scan complete, 0 critical | [`a1_D9_ecr_scan_1.png`](evidence/a1_D9_ecr_scan_1.png), details [`2`](evidence/a1_D9_ecr_scan_2.png) [`3`](evidence/a1_D9_ecr_scan_3.png) [`4`](evidence/a1_D9_ecr_scan_4.png) [`5`](evidence/a1_D9_ecr_scan_5.png) [`6`](evidence/a1_D9_ecr_scan_6.png) |
| D10 | Security headers | `curl -I localhost` | `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`; `Server: nginx` without a version | [`D3_D8_D10_hardening_headers.jpg`](evidence/D3_D8_D10_hardening_headers.jpg) |

## E. Failure and recovery

| # | Failure | How to cause it | Recovery observed | Evidence |
|---|---|---|---|---|
| E1 | API process crashes | `sudo kill -9 $(docker inspect -f '{{.State.Pid}}' lostfound-api)`, then `curl -s -o /dev/null -w '%{http_code}\n' localhost/api/listings` once a second | One `502` from Nginx, then `200`. `docker inspect -f 'restarts={{.RestartCount}}' lostfound-api` shows `restarts=1` | [`E1_api_crash_restart.jpg`](evidence/E1_api_crash_restart.jpg) |
| E2 | Web container crashes | `sudo kill -9 $(docker inspect -f '{{.State.Pid}}' lostfound-web)` | Restarts on its own, the board loads again | [`E2_web_crash_restart.jpg`](evidence/E2_web_crash_restart.jpg) |
| E3 | Docker daemon restarts | `sudo systemctl restart docker` | Both containers come back, data intact | [`E3_docker_daemon_restart.jpg`](evidence/E3_docker_daemon_restart.jpg) |
| E4 | Instance reboot | `sudo reboot`, wait 2 minutes, reconnect, `docker compose ps && curl -s localhost/api/listings` | Everything back with no manual steps | [`E4_reboot_recovery.jpg`](evidence/E4_reboot_recovery.jpg) |
| E5 | Bad deployment → rollback | Set `API_IMAGE=…:v999` in `.env`, run `docker compose up -d --no-build` (fails: `manifest unknown`). Set it back to `:v1` and run it again | `api` healthy and `web` up again on `v1`. Immutable tags guarantee `v1` is the same image | [`E5_rollback_v999_fails.jpg`](evidence/E5_rollback_v999_fails.jpg), [`E5_rollback_to_v1_ok.jpg`](evidence/E5_rollback_to_v1_ok.jpg) |

## Cleanup check

| # | What is checked | Evidence |
|---|---|---|
| F1 | The temporary EC2 Instance Connect rule (`18.206.107.24/29`) was removed after deployment; only the tester `/32` rules remain | [`Step13_sg_rule_removed.jpg`](evidence/Step13_sg_rule_removed.jpg) |

AWS account details are blacked out in the Console screenshots.
