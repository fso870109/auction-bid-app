// auction-bid-keepawake — Cloudflare Worker (free plan) that keeps the free Render sync server
// (auction-bid-sync) awake during the early-morning auctions only.
// Cron Triggers run in UTC and Cloudflare counts weekdays 1=SUN…7=SAT, so day names are used:
//   "25-55/5 17 * * MON-SAT"  → 01:25 … 01:55 Taipei, Tue–Sun
//   "*/5 18-22 * * MON-SAT"   → 02:00 … 06:55 Taipei, Tue–Sun
// (Taipei = UTC+8, no DST; Taipei Tue–Sun mornings are UTC Mon–Sat evenings.)
// Nothing runs on Taipei Monday mornings or in the daytime, so the server still sleeps
// most of the day (Render free-tier hours). GET /health reads/writes nothing.
// The GitHub Actions workflow .github/workflows/keep-sync-awake.yml is the second pinger.
const URL = 'https://auction-bid-sync.onrender.com/health?src=cf-keepawake';

async function ping() {
  for (let i = 1; i <= 2; i++) {
    try {
      const r = await fetch(URL, { signal: AbortSignal.timeout(75000), headers: { 'user-agent': 'auction-bid-keepawake' } });
      const body = (await r.text()).slice(0, 120);
      console.log(`try ${i}: HTTP ${r.status} ${body}`);
      if (r.ok) return true;
    } catch (e) {
      console.log(`try ${i}: ${e && e.message}`);
    }
  }
  return false;
}

export default {
  async scheduled(controller, env, ctx) {
    ctx.waitUntil(ping());
  }
};
