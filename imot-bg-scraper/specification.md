# imot.bg Scraper Specification

## Goal

Build an n8n-based real estate monitoring system that scans imot.bg search result pages, detects newly listed properties, tracks price changes, detects removed listings, and publishes relevant updates to Discord.

The system must support multiple sources over time, so imot.bg is only the first source implementation.

## Current Source

Initial imot.bg search URL:

```text
https://www.imot.bg/obiavi/prodazhbi/grad-sofiya/banishora/ednostaen?type_home=2~3~&raioni=4~7~8~10~11~14~15~17~19~20~21~22~23~24~28~29~30~31~32~33~34~35~36~37~38~39~40~41~42~43~44~46~47~48~49~50~51~52~53~54~55~57~58~59~60~61~62~63~65~66~67~70~71~72~74~76~77~79~80~82~83~85~86~101~102~103~106~107~108~109~111~112~113~114~115~117~118~119~120~129~130~135~136~137~144~148~156~160~6101~6136~
```

## Workflow Overview

### Workflow 1: Listing Scanner

Purpose:

- Run frequently, initially every 1-2 minutes.
- Scrape configured imot.bg search pages.
- Walk pagination up to a configured page limit.
- Detect new listings.
- Detect price changes for already indexed listings.
- Publish new listings and relevant price changes to Discord.

Important behavior:

- Respect rate limits with batching, delays, retries, and backoff.
- Do not publish already indexed listings again.
- Store every meaningful price change as its own history record.
- Support multiple source systems by using `source` plus `source_listing_id` as the unique source identity.

### Workflow 2: Removed/Sold Detector

Purpose:

- Run twice per day.
- Re-scan active listings over a long execution window.
- Detect listings that disappeared from the source.
- Store the last known state and last known price.
- Publish removed-listing updates to one shared Discord channel.

Important behavior:

- Use a longer rate-limit-safe window.
- Do not mark a listing removed from one flaky scan.
- Mark removed only after repeated absence from successful scans, for example two consecutive successful detector runs or a configurable missing threshold.
- Use cautious wording in Discord: "removed" or "possibly sold", not guaranteed sold.

## Storage Recommendation

Use Postgres for production.

Rationale:

- The data is relational: listings, sources, search configs, scan runs, price changes, seen events.
- SQL makes uniqueness, price history, missing-listing detection, and reporting straightforward.
- n8n has a built-in Postgres node.
- MongoDB is supported by n8n, but the current data model benefits more from relational constraints.
- Google Sheets can work for a short-lived prototype, but it is not ideal for frequent scans, pagination, and multi-source dedupe.

Temporary staticData may be used only for a parser proof-of-concept. It should not be used for production indexing.

## Identity Model

Every listing must have:

- Internal database ID.
- Source name or source ID, for example `imot.bg`.
- Source listing ID, extracted from the source page or canonical URL.
- Canonical source URL.

Uniqueness rule:

```text
UNIQUE(source_id, source_listing_id)
```

This keeps imot.bg IDs separate from future sources such as Homeheed, alo.bg, or others.

## Proposed Database Schema

### listing_sources

- `id`
- `name`
- `base_url`
- `enabled`
- `created_at`
- `updated_at`

### search_configs

- `id`
- `source_id`
- `name`
- `url`
- `neighborhood`
- `property_type`
- `enabled`
- `max_pages`
- `scan_interval_minutes`
- `last_scan_at`
- `created_at`
- `updated_at`

### listings

- `id`
- `source_id`
- `source_listing_id`
- `canonical_url`
- `title`
- `neighborhood`
- `property_type`
- `street`
- `size_m2`
- `price_eur`
- `eur_per_m2`
- `image_url`
- `status` (`active`, `removed`)
- `first_seen_at`
- `last_seen_at`
- `last_successfully_checked_at`
- `missing_scan_count`
- `removed_at`
- `raw_json`
- `created_at`
- `updated_at`

### listing_price_changes

- `id`
- `listing_id`
- `old_price_eur`
- `new_price_eur`
- `delta_eur`
- `delta_percent`
- `detected_at`
- `scan_run_id`

One listing can have many price-change records.

### listing_seen_events

- `id`
- `listing_id`
- `search_config_id`
- `scan_run_id`
- `seen_at`

### scan_runs

- `id`
- `source_id`
- `search_config_id`
- `workflow_name`
- `started_at`
- `finished_at`
- `status`
- `pages_scanned`
- `items_found`
- `error`

## Discord Strategy

The concept `#imoti-novi` is not preferred.

Recommended starting channels:

- `#имоти-feed`: main stream of newly detected listings.
- `#имоти-alerts`: price drops and subscription-worthy alerts.
- `#имоти-свалени`: removed or possibly sold listings across all neighborhoods and property types.

Avoid creating one channel per neighborhood initially. There are too many neighborhoods, and apartment type still needs another dimension.

Instead, split by broad market clusters and keep the exact neighborhood as a role mention in the message.

Suggested channel groups:

- `#имоти-center`: Център, Оборище, Докторски паметник, Иван Вазов, Яворов, Лозенец, Медицинска академия, Сердика.
- `#имоти-east`: Изток, Изгрев, Гео Милев, Редута, Слатина, Дианабад, Дружба 1, Дървеница, Мусагеница, Младост 1, Младост 2, Младост 3, Младост 4.
- `#имоти-south`: Витоша, Кръстова вада, Манастирски ливади, Малинова долина, Студентски град, Гоце Делчев, Борово, Белите брези, Бъкстон, Павлово, Красно село, Лагера, Хиподрума, Гевгелийски.
- `#имоти-west`: Красна поляна 1-3, Западен парк, Илинден, Света Троица, Славия, Разсадника, Триъгълника, Толстой, Факултета, Зона Б-5, Зона Б-5-3, Зона Б-18, Зона Б-19, Люлин 1-10, Люлин - Център, Обеля, Обеля 1, Връбница 1, Връбница 2, НПЗ Средец, СПЗ Модерно предградие.
- `#имоти-north`: Подуяне, Хаджи Димитър, Суха река, Левски, Левски В, Левски Г, Орландовци, Малашевци, Военна рампа, Захарна фабрика, Фондови жилища, Свобода, Надежда 1-4.

If the feed becomes too noisy, split by property type inside each cluster instead of splitting further by neighborhood:

- `1-стайни`
- `2-стайни`
- `3-стайни`
- `other`

Use Discord roles for subscriptions:

- Neighborhood roles, for example `notify-бaнишора`.
- Property type roles, for example `notify-едностайни`, `notify-двустайни`, `notify-тристайни`.
- Optional price-based roles, for example `notify-under-120k`.
- Optional `notify-price-drop`.

Workflow messages can mention the relevant roles when needed.

For exact neighborhood subscriptions, use roles instead of channels. That keeps the channel count manageable while still allowing per-neighborhood notifications.

## Discord Message Format

Plain text grouped messages are preferred initially.

Example:

```text
**Банишора · 1-стаен · €93,000**
💰 €93,000  |  📐 35m²  |  📊 2,657€/m²
📍 бул. Ломско шосе
🏠 https://www.imot.bg/...


**Витоша · 2-стаен · €150,000**
💰 €150,000  |  📐 78m²  |  📊 1,923€/m²
🏠 https://www.imot.bg/...
```

Group messages dynamically:

- Prefer 10-12 listings per message.
- Keep each Discord message below a safe limit, for example 1850 characters.
- Split earlier when listing text is longer.

Images:

- If Discord embeds are stable through the webhook, use thumbnail images.
- If not, keep text stable and rely on link previews where available.

## Scraping Behavior

For each configured search URL:

1. Fetch the first search page.
2. Parse listings.
3. Find and follow pagination links.
4. Continue until:
   - `max_pages` is reached,
   - there is no next page,
   - or a stop condition is met, such as a page containing only known listings.
5. Normalize each listing.
6. Upsert into storage.
7. Publish only new listings and configured alert events.

Rate-limit protection:

- Add wait between page requests.
- Add retry and backoff for 429 and 5xx.
- Use small batches.
- Avoid overlapping runs.

## Removed Detector Behavior

Run twice daily.

For each active listing/search config:

1. Start a scan run.
2. Scrape active search pages with conservative batching.
3. Mark listings seen during this successful scan.
4. Increment `missing_scan_count` for active listings not seen.
5. Mark listings as removed only after threshold, for example `missing_scan_count >= 2`.
6. Store `removed_at` and keep last known price and listing metadata.
7. Publish removed-listing notification to `#имоти-свалени`.

Message wording should be cautious:

```text
**Свален имот / вероятно продаден**
Банишора · 1-стаен
Последна известна цена: €93,000
Последно видян: 2026-06-04 09:30
🏠 https://www.imot.bg/...
```

## Open Questions

- Which Postgres container/deployment will be used?
- What are the final Discord channel IDs?
- What role IDs should be mentioned for subscriptions?
- Should price changes always notify, or only price drops/significant changes?
- How many pages should the initial scanner cover per search config?
- Should the scanner support multiple search URLs immediately or start with one?

## Change Log

### 2026-06-04

- Created initial `imot-bg-scraper` specification.
- Chose Postgres as recommended production storage.
- Defined multi-source identity via `source_id + source_listing_id`.
- Added price-change history requirements.
- Added twice-daily removed detector requirements with rate-limit protection.
- Proposed Discord channel and role-based subscription model.
- Organized repository support files into `tooling/n8n/` and `workflows/`.
- Added guidance that n8n runtime artifacts, workflow responses, execution dumps, credentials, and webhook URLs must stay out of git.
