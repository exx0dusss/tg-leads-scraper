# tg-leads-parser

Public Telegram channel/group lead discovery for bot advertising research.

Scope: this tool collects public channel/group metadata from Telegram search. It does not scrape private users, group members, or send messages. Use results for compliant outreach through public contact/admin details only.

## Setup

Create Telegram API credentials at https://my.telegram.org, then:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
```

Export credentials:

```bash
export TELEGRAM_API_ID=123456
export TELEGRAM_API_HASH=your_api_hash
export TELEGRAM_PHONE=+15551234567
```

Or put same values in `.env`; CLI auto-loads it from current directory.

First run prompts for Telegram login code and creates `tg_leads.session`.

## Usage

```bash
tg-leads discover \
  --keywords "ai,marketing,startups" \
  --out leads.csv
```

JSON output:

```bash
tg-leads discover --keywords "crypto,defi" --format json --out leads.json
```

Keyword file:

```bash
tg-leads discover --keywords-file keywords.txt --out leads.csv
```

## Safety Defaults

Default run is conservative:

- public channels/groups only
- public usernames only
- no user/member scraping
- no automated messages or posting
- `--limit-per-keyword 20`
- `--min-participants 250`
- `--delay 3.0`
- `--detail-delay 1.0`
- `--max-keywords 25`
- `--max-leads 250`
- `--max-about-lookups 40`
- contact/ad signal required in public title, handle, or about text

Preview without login or API calls:

```bash
tg-leads discover --keywords "ai,marketing,startups" --dry-run
```

## Advanced Flags

Use `--advanced` only when you accept higher Telegram ban/ToS risk.

```bash
tg-leads discover \
  --keywords-file keywords.txt \
  --advanced \
  --limit-per-keyword 75 \
  --max-keywords 100 \
  --max-leads 1000 \
  --include-no-contact-signal \
  --out leads.csv
```

Other advanced knobs:

- `--include-restricted`
- `--no-about`
- `--max-about-lookups`
- `--positive-terms`
- `--negative-terms`
- `--delay`
- `--detail-delay`

## Output Fields

- `source_query`: keyword that found lead
- `kind`: `channel`, `group`, or `chat`
- `title`: public title
- `username`: public handle
- `url`: `https://t.me/<username>`
- `participants`: visible subscriber/member count when Telegram returns it
- `description`: public about text when requested
- `score`: rough ad-fit score
- `reason`: score explanation
- `scraped_at`: UTC timestamp

## Notes

- Telegram search is not exhaustive. Better keywords produce better leads.
- Default filtering skips fake/scam entities and restricted channels/groups.
- Use `--no-about` for fewer API calls.
- Use `--delay` to slow requests if account hits flood limits.
- Safer outreach means manual contact through public ad/contact info, not unsolicited DMs.
