# Tarkov Code Watcher

Checks Reddit (r/EscapefromTarkov, r/EFT) and Google News every 15 minutes
for new Escape from Tarkov promo code posts and sends them to your Discord
channel. Runs for free on GitHub Actions – nothing to host.

## Setup (about 10 minutes, works from a phone browser too)

1. **Discord webhook**
   - Create your own server (or use one you already have) and a channel, e.g. `#tarkov-codes`.
   - Channel settings → Integrations → Webhooks → New Webhook → **Copy Webhook URL**.

2. **GitHub repo**
   - Create a free account at github.com and a new **public** repository
     (public = unlimited free Actions minutes; your webhook stays secret either way).
   - Upload `watcher.py`, `README.md` and the folder `.github/workflows/watch.yml`
     (keep exactly that path).

3. **Add the webhook as a secret**
   - Repo → Settings → Secrets and variables → Actions → New repository secret
   - Name: `DISCORD_WEBHOOK_URL`, value: the URL from step 1.

4. **Start it**
   - Repo → Actions tab → enable workflows if asked → "Tarkov code watcher" → **Run workflow**.
   - The first run only remembers the current posts (no spam). From then on,
     every new matching post lands in Discord.

## Notes

- Never share the webhook URL – anyone who has it can post into your channel.
- "Possible codes" in a message are guessed from the text; always check the post.
- If Reddit blocks GitHub's servers, the log shows `skipped: HTTP Error 403`
  for the Reddit feeds; Google News keeps working.
- GitHub pauses scheduled workflows in repos with no activity for 60 days.
  If that happens you get an e-mail – just click to re-enable it.
- Want a private repo instead? Change the cron to `*/30 * * * *` to stay
  within the free 2,000 minutes per month.
