# auction-bid-keepawake (Cloudflare Worker)
Deployed on Frank's Cloudflare account (free plan) as Worker `auction-bid-keepawake`, no route, workers.dev off.
Cron Triggers (UTC): `25-55/5 17 * * MON-SAT`, `*/5 18-22 * * MON-SAT` = every 5 min 01:25–06:55 Taipei, Tue–Sun.
Upload: Workers API `PUT /accounts/{acc}/workers/scripts/auction-bid-keepawake` (module worker.js) and `PUT …/schedules`.
Turn off: Cloudflare dashboard → Workers & Pages → auction-bid-keepawake → Settings → Triggers → delete the crons (or delete the Worker).
