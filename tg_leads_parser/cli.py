from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from .exporters import write_csv, write_json
from .filtering import filter_and_dedupe
from .scoring import ScoreConfig, score_lead
from .telegram import TelegramLeadScraper, TelegramSettings


DEFAULT_LIMIT_PER_KEYWORD = 20
DEFAULT_MIN_PARTICIPANTS = 250
DEFAULT_DELAY = 3.0
DEFAULT_DETAIL_DELAY = 1.0
DEFAULT_MAX_KEYWORDS = 25
DEFAULT_MAX_LEADS = 250
DEFAULT_MAX_ABOUT_LOOKUPS = 40

SAFE_MAX_LIMIT_PER_KEYWORD = 50
SAFE_MIN_PARTICIPANTS = 100
SAFE_MIN_DELAY = 2.0
SAFE_MIN_DETAIL_DELAY = 0.5
SAFE_MAX_KEYWORDS = 50
SAFE_MAX_LEADS = 500
SAFE_MAX_ABOUT_LOOKUPS = 75


def main(argv: list[str] | None = None) -> int:
    load_env_file(Path(".env"))
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "discover":
        return asyncio.run(run_discover(args))

    parser.print_help()
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tg-leads",
        description="Discover public Telegram channels/groups for compliant ad research.",
    )
    subparsers = parser.add_subparsers(dest="command")

    discover = subparsers.add_parser("discover", help="Search public Telegram entities")
    discover.add_argument("--keywords", help="Comma-separated search terms")
    discover.add_argument("--keywords-file", type=Path, help="One search term per line")
    discover.add_argument("--api-id", type=int, default=_env_int("TELEGRAM_API_ID"))
    discover.add_argument("--api-hash", default=os.getenv("TELEGRAM_API_HASH"))
    discover.add_argument("--phone", default=os.getenv("TELEGRAM_PHONE"))
    discover.add_argument("--session", default=os.getenv("TG_LEADS_SESSION", "tg_leads"))
    discover.add_argument("--limit-per-keyword", type=int, default=DEFAULT_LIMIT_PER_KEYWORD)
    discover.add_argument("--min-participants", type=int, default=DEFAULT_MIN_PARTICIPANTS)
    discover.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    discover.add_argument("--detail-delay", type=float, default=DEFAULT_DETAIL_DELAY)
    discover.add_argument("--max-keywords", type=int, default=DEFAULT_MAX_KEYWORDS)
    discover.add_argument("--max-leads", type=int, default=DEFAULT_MAX_LEADS)
    discover.add_argument("--max-about-lookups", type=int, default=DEFAULT_MAX_ABOUT_LOOKUPS)
    discover.add_argument("--out", type=Path, default=Path("leads.csv"))
    discover.add_argument("--format", choices=("csv", "json"), default="csv")
    discover.add_argument("--include-restricted", action="store_true")
    discover.add_argument("--no-about", action="store_true", help="Skip full about lookups")
    discover.add_argument(
        "--include-no-contact-signal",
        action="store_true",
        help="Advanced: include leads without public ad/contact terms",
    )
    discover.add_argument(
        "--advanced",
        action="store_true",
        help="Allow broader search settings outside conservative defaults",
    )
    discover.add_argument("--dry-run", action="store_true", help="Print effective plan, no Telegram login")
    discover.add_argument("--positive-terms", help="Comma-separated score boost terms")
    discover.add_argument("--negative-terms", help="Comma-separated score penalty terms")
    return parser


async def run_discover(args: argparse.Namespace) -> int:
    keywords = load_keywords(args.keywords, args.keywords_file)
    if not keywords:
        raise SystemExit("No keywords. Use --keywords or --keywords-file.")
    keywords = apply_keyword_cap(keywords, args.max_keywords)
    validate_safety(args)

    if args.dry_run:
        print_plan(args, keywords)
        return 0

    if not args.api_id or not args.api_hash:
        raise SystemExit("Missing Telegram credentials. Set TELEGRAM_API_ID and TELEGRAM_API_HASH.")

    print_safety_notice(args, len(keywords))
    settings = TelegramSettings(
        api_id=args.api_id,
        api_hash=args.api_hash,
        phone=args.phone,
        session=args.session,
        delay=args.delay,
        detail_delay=args.detail_delay,
        fetch_about=not args.no_about,
        max_about_lookups=args.max_about_lookups,
    )
    score_config = ScoreConfig(
        positive_terms=tuple(_split_csv(args.positive_terms)) or ScoreConfig().positive_terms,
        negative_terms=tuple(_split_csv(args.negative_terms)) or ScoreConfig().negative_terms,
    )

    async with TelegramLeadScraper(settings) as scraper:
        raw_leads = await scraper.discover(keywords, args.limit_per_keyword)

    scored = [score_lead(lead, score_config) for lead in raw_leads]
    leads = filter_and_dedupe(
        scored,
        min_participants=args.min_participants,
        include_restricted=args.include_restricted,
        require_contact_signal=not args.include_no_contact_signal,
        score_config=score_config,
        max_leads=args.max_leads,
    )

    if args.format == "json":
        write_json(leads, args.out)
    else:
        write_csv(leads, args.out)

    print(f"Wrote {len(leads)} leads to {args.out}")
    return 0


def load_keywords(raw_keywords: str | None, keywords_file: Path | None) -> list[str]:
    keywords: list[str] = []
    keywords.extend(_split_csv(raw_keywords))

    if keywords_file:
        for line in keywords_file.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip()
            if cleaned and not cleaned.startswith("#"):
                keywords.append(cleaned)

    seen: set[str] = set()
    unique: list[str] = []
    for keyword in keywords:
        folded = keyword.casefold()
        if folded not in seen:
            seen.add(folded)
            unique.append(keyword)
    return unique


def apply_keyword_cap(keywords: list[str], max_keywords: int) -> list[str]:
    if max_keywords < 1:
        raise SystemExit("--max-keywords must be at least 1.")
    if len(keywords) <= max_keywords:
        return keywords

    print(
        f"Keyword cap active: using first {max_keywords} of {len(keywords)}. "
        "Use --max-keywords with --advanced for more.",
        file=sys.stderr,
    )
    return keywords[:max_keywords]


def validate_safety(args: argparse.Namespace) -> None:
    if args.limit_per_keyword < 1:
        raise SystemExit("--limit-per-keyword must be at least 1.")
    if args.delay < 0:
        raise SystemExit("--delay must be non-negative.")
    if args.detail_delay < 0:
        raise SystemExit("--detail-delay must be non-negative.")
    if args.min_participants < 0:
        raise SystemExit("--min-participants must be non-negative.")
    if args.max_leads < 1:
        raise SystemExit("--max-leads must be at least 1.")
    if args.max_about_lookups < 0:
        raise SystemExit("--max-about-lookups must be non-negative.")
    validate_terms(_split_csv(args.positive_terms), "--positive-terms")
    validate_terms(_split_csv(args.negative_terms), "--negative-terms")

    if args.advanced:
        return

    errors: list[str] = []
    if args.limit_per_keyword > SAFE_MAX_LIMIT_PER_KEYWORD:
        errors.append(f"--limit-per-keyword above {SAFE_MAX_LIMIT_PER_KEYWORD}")
    if args.min_participants < SAFE_MIN_PARTICIPANTS:
        errors.append(f"--min-participants below {SAFE_MIN_PARTICIPANTS}")
    if args.delay < SAFE_MIN_DELAY:
        errors.append(f"--delay below {SAFE_MIN_DELAY}")
    if args.detail_delay < SAFE_MIN_DETAIL_DELAY:
        errors.append(f"--detail-delay below {SAFE_MIN_DETAIL_DELAY}")
    if args.max_keywords > SAFE_MAX_KEYWORDS:
        errors.append(f"--max-keywords above {SAFE_MAX_KEYWORDS}")
    if args.max_leads > SAFE_MAX_LEADS:
        errors.append(f"--max-leads above {SAFE_MAX_LEADS}")
    if args.max_about_lookups > SAFE_MAX_ABOUT_LOOKUPS:
        errors.append(f"--max-about-lookups above {SAFE_MAX_ABOUT_LOOKUPS}")
    if args.include_restricted:
        errors.append("--include-restricted requires --advanced")
    if args.include_no_contact_signal:
        errors.append("--include-no-contact-signal requires --advanced")

    if errors:
        joined = "\n- ".join(errors)
        raise SystemExit(f"Safety limits blocked run:\n- {joined}\nAdd --advanced only if you accept ban/ToS risk.")


def validate_terms(terms: list[str], flag_name: str) -> None:
    too_short = [term for term in terms if len(term) < 2]
    if too_short:
        raise SystemExit(f"{flag_name} terms must be at least 2 characters: {', '.join(too_short)}")


def print_safety_notice(args: argparse.Namespace, keyword_count: int) -> None:
    mode = "advanced" if args.advanced else "conservative"
    print(
        f"Safety mode={mode}: public channels/groups only; no users, no members, no messages. "
        f"keywords={keyword_count}, per_keyword={args.limit_per_keyword}, "
        f"delay={args.delay}s, detail_delay={args.detail_delay}s, "
        f"about_cap={0 if args.no_about else args.max_about_lookups}, "
        f"max_leads={args.max_leads}, contact_signal={not args.include_no_contact_signal}."
    )


def print_plan(args: argparse.Namespace, keywords: list[str]) -> None:
    print_safety_notice(args, len(keywords))
    print("Dry run: no Telegram login, no API calls.")
    print("Keywords:")
    for keyword in keywords:
        print(f"- {keyword}")


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
            continue
        name, value = cleaned.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _env_int(name: str) -> int | None:
    value = os.getenv(name)
    if not value:
        return None
    return int(value)
