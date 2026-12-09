# Record the Week 10 demo

Record your screen and webcam together for 5–7 minutes. Start Docker Compose before recording and keep a terminal, the README diagram, and the dashboard open. Use these as talking points in your own words.

| Time | Show on screen | Explain |
| --- | --- | --- |
| 0:00–1:30 | README diagram and roadmap | “The retail monolith handles users, orders, and inventory. I move inventory reads first. The first AI draft could route to two services, but a route split by itself did not show how existing clients would move. I kept the same inventory URL and used a route switch. In production, I'd seed a separate inventory database, then use CDC to keep it current while the monolith owns writes.” |
| 1:30–3:15 | Dashboard, Run all requests, then the two inventory curl calls in the README | “Everything goes through port 8080. Users and orders come from legacy. Inventory can move from legacy to modern while the URL and JSON stay the same. The serving header changes, and version 2 shows which inventory backend answered.” |
| 3:15–5:15 | DevTools Network and Console, device toolbar at 390 px, then run `docker compose stop legacy` on screen | “All three requests use the gateway origin. Here is the mobile layout. Now I'm stopping the legacy container. Users and orders return 502 quickly. Inventory still returns 200 because its process and data are independent.” Run all requests again, click the failed users request and the successful inventory request, and restore legacy with `docker compose start legacy`. |
| 5:15–6:30 | Roadmap and terminal results | “One domain at a time gives us a way to validate and roll back a small change. Before moving production writes, I'd reconcile stock counts, check replication lag, and make sure only one service can update inventory. We can keep shipping while the rest of the monolith is still in service.” |

## LMS submission

Copy the block and replace the video placeholder after uploading your recording as Unlisted or Public. Update the timestamps if your actual recording differs.

```markdown
### Week 10 Hands-On Assignment Submission

* **Live Demo URL:** N/A - Local Docker Compose Strangler Topology
* **GitHub Repository:** https://github.com/Adeno2003/Legacy-Modernization-Strangler-Fig-Prototype-Migration-Strategy
* **Video Demonstration:** [Paste your video URL]

#### Video Timestamps

* 0:00 - Modernization Roadmap & AI Strategy Audit
* 1:30 - Strangler Fig Prototype: Ingress Gateway Routing Demo
* 3:15 - QA Testing: Fault Isolation & Monolith Failure Simulation
* 5:15 - Migration Governance & Takeaways
```
