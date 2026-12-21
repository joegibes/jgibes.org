# jgibes.org

Minimal, dark-mode-only personal site for **Joe Gibes**, hosted on Cloudflare Workers with Static Assets.

## Structure

- `public/` — Static HTML, CSS, JS, favicon, `robots.txt`, and `404.html`.
- `src/worker.ts` — Cloudflare Worker handling `www.jgibes.org` -> `https://jgibes.org` 301 redirect, security headers, and Static Assets delivery.
- `wrangler.jsonc` — Cloudflare Workers configuration bound to `jgibes.org` and `www.jgibes.org`.
- `scripts/remove-mackinac-dns.mjs` — Targeted Cloudflare API cleanup script to remove the old Mackinac ChatGPT Sites DNS records while preserving the existing SPF record (`v=spf1 -all`).
- `scripts/deploy.ps1` — One-shot PowerShell script to check Wrangler auth, preview/apply Mackinac DNS cleanup, and deploy `jgibes.org`.

## Local Development

```powershell
npm install
npm run dev
```

Typecheck the Worker:

```powershell
npm run typecheck
```

## Deploy to Cloudflare & Remove Old Mackinac DNS Records

1. Authenticate Wrangler (one-time browser OAuth):

```powershell
npx wrangler login
```

2. Remove the four old Mackinac ChatGPT Sites DNS records (`A 162.159.143.30`, `A 172.66.3.26`, `TXT _openai-site-verification.jgibes.org`, `TXT _cf-custom-hostname.jgibes.org`). Your existing SPF record (`v=spf1 -all`) and the ChatGPT Sites backup are left untouched.

Using a Cloudflare API token with **Zone:DNS:Edit** permission on `jgibes.org`:

```powershell
$env:CLOUDFLARE_API_TOKEN = "<your-cloudflare-api-token>"
# Safe dry-run preview
npm run dns:cleanup:dry
# Apply deletion
npm run dns:cleanup:apply
```

3. Deploy `jgibes.org`:

```powershell
npm run deploy
```

Or run the guided one-shot script:

```powershell
.\scripts\deploy.ps1
# Or with automated DNS cleanup applied:
.\scripts\deploy.ps1 -ApplyDnsCleanup
```
