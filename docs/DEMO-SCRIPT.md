# Demo video script (target 4 minutes)

Record the screen at 1080p and talk over it. Before recording: start the lab, start the instance, put one or two listings on the board, and open these tabs: board, EC2, ECR, security group, an SSH terminal.

| Time | Show | Say (in your own words) |
|---|---|---|
| 0:00-0:30 | Title slide or the README diagram | The problem: a returning student meets a different attendant, so the desk needs a shared record. One user role (desk attendant), one entity (Listing). |
| 0:30-1:00 | Architecture diagram | One EC2 instance with Docker Compose. Nginx is the only public entry and proxies `/api` to the Python API on the internal network. SQLite sits on EBS at `/data`. The image comes from private ECR, pulled with temporary lab credentials that were deleted after deployment. |
| 1:00-2:15 | The board | Add a found blue umbrella. Refresh to show it persisted with its ID. Try a blank title to show the 400. Edit the location, mark it resolved. Delete → Cancel (stays), Delete → Confirm (gone). |
| 2:15-3:00 | AWS Console | ECR repo (private, immutable tag v1, scan). EC2 instance MonolithicAppServer (reused, because the lab blocks new instances and IAM roles). Security group with 80/22 limited to your /32. |
| 3:00-3:40 | SSH terminal | `docker compose ps`. Recreate the API container and show the resolved listing is still resolved (persistence). Kill the API process, show the 502, then the automatic restart (recovery). |
| 3:40-4:30 | Trade-offs slide | Why EC2 + Compose instead of ECS/ALB: cost and simplicity for one desk, but a single point of failure. Why SQLite instead of RDS: no server cost, one writer, backed by EBS snapshots, but it doesn't scale horizontally. No serverless (assignment rule). Next steps: HTTPS + login, CI pipeline, RDS if more desks join. |

Upload to YouTube as **Unlisted** (or Google Drive with "Anyone with the link") and check the link in a private window.
