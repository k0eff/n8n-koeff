# Real Estate Ingestion Platform Specification

## Status

- Owner: `n8n-koeff`
- Primary source in v1: `imot.bg`
- Spec status: draft
- Design posture: source-agnostic, event-oriented, replayable

## Problem

We want a system that continuously monitors listing sources, detects newly published listings, detects price changes, detects removals, and routes the right alerts into Discord in a way that stays usable as the number of listings, neighborhoods, sources, and subscribers grows.

The first source is `imot.bg`, but the system should be designed as a multi-source ingestion platform from day one. The first version should not trap us in a single-source or single-schema architecture.

## Product Goals

- Detect new listings quickly enough for Discord notifications to feel timely.
- Avoid reposting the same listing repeatedly.
- Track price evolution over time for the same listing.
- Detect when a listing disappears and publish a cautious "removed / possibly sold" alert.
- Support many future sources without reworking the entire storage model.
- Support Discord routing by channel, property type, neighborhood role, and future subscription rules.
- Make parser changes safe by allowing replay and backfill.

## Non-Goals For V1

- Perfect sold-state inference. In v1 we detect disappearance, not true legal sale.
- Full-text search portal for users.
- Historical analytics dashboard.
- End-user self-service subscription UI inside Discord.

## Core Design Principles

### 1. Source adapters are replaceable

Each source must be treated as an adapter with its own scraping logic, rate limits, parser rules, and identity extraction strategy.

### 2. Data contracts must be versioned

This spec needs explicit versioning, similar in spirit to `apiVersion` in Kubernetes.

Every persisted record that represents a normalized contract should carry:

- `apiVersion`: top-level platform contract version, for example `realestate.gstack/v1alpha1`
- `kind`: document type, for example `Listing`, `ListingEvent`, `SearchConfig`
- `sourceVersion`: source adapter contract version, for example `imot.bg/v1`
- `parserVersion`: parser implementation version, for example `imot.bg-html-parser/2026-06-05.1`
- `routingVersion`: Discord routing ruleset version

This matters because the meaning of fields will drift over time. We need to know which parser produced a document and which contract shape it used.

### 3. Immutable events, mutable projections

The system should prefer:

- append-only event records for facts we observed
- a separate latest-state projection for fast operational reads

This gives us replayability, auditing, safer parser evolution, and less schema fear.

### 4. Idempotency everywhere

Every workflow step should be safe to run twice.

We should assume:

- n8n workflows may retry
- source pages may partially fail
- Discord delivery may fail after DB write or vice versa
- replay and backfill will be needed later

### 5. Rate limiting is a first-class design concern

This is not a detail to patch later. Source scraping, detail-page fetching, and Discord posting all need explicit throttling policies from the first version.

## Why Not SQL As The Primary Model

A rigid SQL-first design is uncomfortable here for a good reason:

- source payloads differ
- parser output evolves
- some fields appear only on some sources
- future enrichers may add fields that do not exist today
- replayed historical data may contain partially normalized records from old parsers

A strict relational schema is very good for stable domains. This domain is not stable yet.

The better fit for the primary ingestion store is a document database with versioned envelopes and append-only events.

## Storage Recommendation

Use `MongoDB` as the primary operational store.

Why MongoDB fits better here:

- flexible schema for evolving source-specific payloads
- natural storage for raw source snapshots
- easy append-only event documents
- good fit for nested Discord routing metadata and parser metadata
- easier to tolerate source drift without schema migrations blocking work

Use carefully designed indexes, not laissez-faire JSON dumping.

Optional future split:

- MongoDB for ingestion, event log, and current listing projection
- Postgres or ClickHouse later for analytics if we outgrow operational reporting

That is a cleaner growth path than forcing everything into SQL up front.

## Media Storage Recommendation

Listing images should be persisted, not only referenced by remote source URLs.

Why this matters:

- source image URLs may expire, rotate, or start blocking hotlinks
- Discord previews are not a durable archive
- replay and historical inspection are much easier when images are locally owned
- image deduplication, thumbnail generation, and moderation become possible later

Recommended shape:

- object storage for binary assets
- MongoDB for media metadata and linkage
- a separate media-worker container for fetch, hash, transform, and upload

Good storage targets:

- S3-compatible object storage such as MinIO, AWS S3, Cloudflare R2, or Backblaze B2
- keep the interface S3-compatible so the backend can change without redesigning the contract

Avoid storing raw image binaries inside Mongo documents.

## Data Model

### Collection: `sources`

One document per upstream source.

Example fields:

- `apiVersion`
- `kind = Source`
- `sourceKey` for example `imot.bg`
- `displayName`
- `enabled`
- `adapterVersion`
- `rateLimitPolicy`
- `createdAt`
- `updatedAt`

### Collection: `searchConfigs`

One document per monitored search definition.

Example fields:

- `apiVersion`
- `kind = SearchConfig`
- `searchConfigId`
- `sourceKey`
- `name`
- `entryUrl`
- `neighborhoods`
- `propertyTypes`
- `channelKey`
- `enabled`
- `scanCadenceMinutes`
- `maxPages`
- `priority`
- `rateLimitPolicyOverride`
- `createdAt`
- `updatedAt`

Important note:

Do not tie one search config to one Discord channel forever. Treat routing as a separate concern so search strategy and notification strategy can evolve independently.

### Collection: `listings`

This is the latest-state projection, not the full history.

Example fields:

- `apiVersion`
- `kind = Listing`
- `listingUid`
- `sourceKey`
- `sourceListingId`
- `identityVersion`
- `canonicalUrl`
- `title`
- `neighborhood`
- `propertyType`
- `price`
- `currency`
- `sizeM2`
- `pricePerM2`
- `street`
- `imageUrl`
- `primaryMediaId`
- `status` with values like `active`, `missing`, `removed`
- `firstSeenAt`
- `lastSeenAt`
- `lastSuccessfulScanAt`
- `lastPublishedAt`
- `lastDiscordDelivery`
- `currentSnapshotId`
- `rawSourceSummary`
- `parserVersion`
- `routingVersion`
- `createdAt`
- `updatedAt`

Uniqueness:

- unique index on `sourceKey + sourceListingId`
- unique index on `listingUid`

`listingUid` is internal and stable. `sourceKey + sourceListingId` is the natural identity key from the source.

### Collection: `listingSnapshots`

A snapshot document captures what we knew about a listing at a specific scan time.

Example fields:

- `apiVersion`
- `kind = ListingSnapshot`
- `snapshotId`
- `listingUid`
- `sourceKey`
- `scanRunId`
- `capturedAt`
- `normalized`
- `raw`
- `parserVersion`
- `contentHash`
- `mediaRefs`

Use this for replay, debugging, and rebuilding the latest projection after parser changes.

### Collection: `mediaAssets`

One document per stored media object.

Example fields:

- `apiVersion`
- `kind = MediaAsset`
- `mediaId`
- `listingUid`
- `sourceKey`
- `sourceListingId`
- `sourceMediaUrl`
- `storageKey`
- `storageBucket`
- `storageProvider`
- `mimeType`
- `width`
- `height`
- `byteSize`
- `sha256`
- `perceptualHash`
- `variant`
- `status` with values like `queued`, `fetched`, `stored`, `failed`
- `fetchedAt`
- `createdAt`
- `updatedAt`

Important note:

- one listing may have many images
- one source image URL should not be trusted as a stable key
- binary dedupe should be based on content hash, not URL text

### Collection: `mediaJobs`

Use a dedicated collection for asynchronous image work.

Example fields:

- `apiVersion`
- `kind = MediaJob`
- `jobId`
- `jobType` for example `fetch_original`, `generate_thumbnail`, `reconcile_missing`
- `listingUid`
- `mediaId`
- `status`
- `attemptCount`
- `lastError`
- `scheduledAt`
- `startedAt`
- `finishedAt`

### Collection: `listingEvents`

This is the append-only event journal.

Example event types:

- `listing.discovered`
- `listing.seen`
- `listing.price_changed`
- `listing.marked_missing`
- `listing.removed`
- `listing.restored`
- `listing.discord_published`
- `listing.discord_publish_failed`
- `listing.parse_failed`

Example fields:

- `apiVersion`
- `kind = ListingEvent`
- `eventId`
- `eventType`
- `listingUid`
- `sourceKey`
- `occurredAt`
- `scanRunId`
- `payload`
- `parserVersion`
- `routingVersion`

This is where price change history lives naturally.

### Collection: `scanRuns`

One document per scan execution.

Example fields:

- `apiVersion`
- `kind = ScanRun`
- `scanRunId`
- `workflowName`
- `sourceKey`
- `searchConfigId`
- `mode` for example `discovery` or `removed-detector`
- `startedAt`
- `finishedAt`
- `status`
- `pagesAttempted`
- `pagesSucceeded`
- `listingsExtracted`
- `newListings`
- `priceChanges`
- `missingCandidates`
- `errors`
- `rateLimitStats`

### Collection: `discordRoutes`

Routing rules should be data, not hardcoded logic.

Example fields:

- `apiVersion`
- `kind = DiscordRoute`
- `routeId`
- `routeKey`
- `channelKey`
- `channelId`
- `matchingRules`
- `mentionRoleIds`
- `enabled`
- `routingVersion`

### Collection: `deadLetters`

Keep a dead-letter collection from the beginning.

Examples:

- page fetch failed after retries
- parser produced invalid normalized record
- Discord publish failed permanently
- event replay failed due to incompatible handler

Without this, growth bugs become invisible.

## Versioning Model

This is the biggest missing piece in the earlier draft.

### Top-Level Version Envelope

Every persisted record should have:

```json
{
  "apiVersion": "realestate.gstack/v1alpha1",
  "kind": "ListingEvent"
}
```

Why:

- allows additive shape changes without ambiguity
- makes replay tooling explicit
- lets us introduce `v1beta1` later without hidden breakage

### Source Contract Version

Each source adapter should declare its own version, for example:

- `imot.bg/v1`
- `homeheed-email/v1`

That version changes when source-specific extraction semantics change.

### Parser Version

Parsers should be independently versioned. Example:

- `imot-bg-html/2026-06-05.1`

This lets us answer:

- which parser generated this document
- whether this listing should be replayed after a parser fix
- whether a field difference is source drift or parser drift

### Routing Version

Discord routing is business logic and will change. Persist the routing version used at publication time.

That gives us reproducibility for "why did this listing go to that channel?"

### Compatibility Policy

Versioning only helps if there are rules around it.

Recommended policy:

- additive field changes within the same `apiVersion` are allowed
- field removals or meaning changes require a new `apiVersion`
- source-specific extraction changes bump `sourceVersion`
- parser bugfixes or parsing logic changes bump `parserVersion`
- routing rule behavior changes bump `routingVersion`

This gives us a practical contract discipline without overengineering.

## Identity Strategy

The platform must support multiple sources early.

### External identity

Per source:

- `sourceKey`
- `sourceListingId`

### Internal identity

- `listingUid`

### Identity extraction rules

Each source adapter needs a deterministic identity extraction function.

For `imot.bg`, this is probably one of:

- listing ID from URL
- canonical URL stripped of tracking parameters

Do not key identity on mutable fields like title, price, or neighborhood text.

### Identity upgrades

We should reserve `identityVersion` now.

If we later discover that `imot.bg` URLs changed shape or old extraction was wrong, we will need a controlled migration path without corrupting uniqueness.

### Identity collision handling

Even with good extraction rules, collisions will eventually happen.

The system should support:

- recording suspected collisions in `deadLetters`
- marking a listing identity as `quarantined`
- preventing auto-publication until the conflict is resolved

It is better to hold one ambiguous listing than to corrupt the identity graph for many future scans.

## Workflow Topology

The old spec had two workflows. That is a little too compressed.

Recommended topology:

### Workflow A: Search Discovery Scanner

Runs frequently, initially every 1-2 minutes.

Responsibilities:

- pick eligible `searchConfigs`
- fetch paginated result pages
- extract result-card listings
- emit `listing.discovered` or `listing.seen` events
- fetch details only for new or stale listings if needed

### Workflow B: Listing Enrichment And Publish

Triggered off discovered events or queued listing IDs.

Responsibilities:

- fetch detail page when needed
- normalize listing payload
- enqueue image fetch jobs for newly seen or changed media
- compare with current projection
- generate price change events
- update projection
- evaluate Discord routing
- publish grouped messages

This separation matters. It keeps high-frequency scanning lighter and isolates heavier detail fetch/publish logic.

### Workflow C: Removed Detector

Runs twice daily with a long safety window.

Responsibilities:

- rescan configured searches in a conservative mode
- update `lastSeenAt`
- increment `missingScanCount`
- mark listings `removed` only after threshold
- emit removed events
- publish to removed channel

### Workflow D: Replay / Rebuild Projection

Not user-facing, but worth designing for now.

Responsibilities:

- replay `listingSnapshots` or `listingEvents`
- rebuild `listings` projection after parser or routing changes
- optionally republish corrected data

If we do not design for replay early, we will avoid fixing parser bugs later because the backfill cost becomes scary.

### Workflow E: Media Fetch And Transform Worker

This should be a separate worker workflow or sidecar container, not part of the hot scan loop.

Responsibilities:

- download source images with source-aware rate limits
- compute content hashes
- upload originals to object storage
- optionally generate thumbnails or Discord-friendly derivatives
- update `mediaAssets`
- mark failures for retry or dead-lettering

This separation matters because image fetching is slow, bandwidth-heavy, and failure-prone in ways that should not block listing discovery.

## Scraping And Crawl Policy

For each `searchConfig`:

1. Start at `entryUrl`
2. Parse result page
3. Follow pagination
4. Stop at whichever comes first:
   - `maxPages`
   - no next page
   - time budget exhausted
   - "known-results saturation" threshold hit

### Known-results saturation

Stop early when a page is composed entirely or almost entirely of already-known listings and the previous page had the same pattern.

This gives us a practical crawl stop that scales better than always reading a fixed number of pages.

### Crawl window budgeting

Each run should have:

- max page count
- max runtime
- max detail fetch count
- max publish count

This prevents one noisy search from starving all other searches.

## Rate Limit Strategy

This needs to be explicit in the design, not left to implementation vibes.

### Source-side protection

Per source define:

- concurrent page fetch limit
- concurrent detail fetch limit
- min delay between page requests
- exponential backoff for `429` and `5xx`
- circuit breaker after repeated failures

### n8n-side protection

- no overlapping scans for the same `searchConfig`
- use lock documents in Mongo to coordinate long-running jobs
- stagger high-frequency search configs
- split discovery and enrichment workflows

### Removed detector protection

Because this one may read many pages across many search configs:

- run only twice daily
- assign a long execution window
- process search configs in batches
- wait between batches
- stop and resume safely if execution budget is exceeded

Do not let the removed detector compete directly with the hot discovery scanner.

### Media pipeline protection

Image fetching needs its own limits:

- per-source image concurrency cap
- global bandwidth budget
- retry with jitter for broken or throttled image URLs
- max image count per listing in v1

Without a separate budget, images will become the hidden thing that saturates the system.

## Price Change Semantics

Price changes are not just field diffs. They are domain events.

When a listing is rescanned:

- compare normalized current price to projected current price
- if changed, emit `listing.price_changed`
- store:
  - `oldPrice`
  - `newPrice`
  - `deltaAbsolute`
  - `deltaPercent`
  - `detectedAt`
  - `scanRunId`

One listing can have many such events.

Important nuance:

- if parser confidence is low, do not immediately emit a price change
- instead mark it for verification or compare against the detail page first

That protects us from parser glitches becoming false alert spam.

## Removed Listing Semantics

We should not mark a listing removed after one miss.

Recommended lifecycle:

- `active`
- `missing_candidate`
- `removed`

Transition rules:

- `active -> missing_candidate` after one successful detector run where the listing is not observed
- `missing_candidate -> removed` after second consecutive successful detector run without observation
- `missing_candidate -> active` if the listing reappears

This is much safer than binary active/removed.

Removed alert payload should include:

- neighborhood
- property type
- last known price
- last seen timestamp
- canonical URL
- source

Wording:

- "removed from source"
- "possibly sold or withdrawn"

Avoid stronger wording unless future sources give us explicit sold-state signals.

## Discord Routing Model

The earlier channel split was directionally right but still too static.

The better model is:

- a small set of feed channels
- role-based exact subscriptions
- routing rules stored as data

### Base channels

- `#имоти-center`
- `#имоти-east`
- `#имоти-south`
- `#имоти-west`
- `#имоти-north`
- `#имоти-alerts`
- `#имоти-свалени`

### Why this works

- channel count stays manageable
- users can browse geographically
- exact targeting still happens through roles
- later we can split a hot cluster by property type without redesigning everything

### Role model

Use roles for:

- neighborhood
- property type
- optional budget bands
- optional price drop alerts

Example:

- `notify-банишора`
- `notify-едностайни`
- `notify-under-120k`
- `notify-price-drop`

### Routing rules

A route should be evaluated from data, not hardcoded conditions.

Example rule concepts:

- channel by cluster
- mention role by exact neighborhood
- mention role by property type
- mention role by price band
- publish removed events only to `#имоти-свалени`

### Grouped message policy

Grouped publishing is still the right call.

Policy:

- target 10-12 listings per Discord message
- hard cap by content length
- preserve whitespace between listings
- group only listings destined for the same channel and role set

Do not group cross-route items into one message.

## Source Adapter Contract

Every source adapter should output the same normalized envelope before persistence.

Required normalized fields:

- `sourceKey`
- `sourceListingId`
- `canonicalUrl`
- `title`
- `neighborhood`
- `propertyType`
- `price`
- `currency`
- `sizeM2`
- `imageUrl`
- `observedAt`
- `raw`

Optional fields:

- `pricePerM2`
- `street`
- `agencyName`
- `contactType`
- `floor`
- `constructionType`
- `publishedAt`
- `imageCandidates`

Missing optional fields should not block ingestion.

### Source capability flags

Different sources will not have the same richness.

Each source adapter should declare capabilities such as:

- `supportsResultPagination`
- `supportsDetailPages`
- `supportsPublishedAt`
- `supportsImageExtraction`
- `supportsExplicitRemovedDetection`
- `supportsStructuredPrice`
- `supportsMultipleImages`

This avoids baking `imot.bg` assumptions into the whole platform.

## Media Handling Model

The core contract should distinguish between:

- `imageCandidates`: raw image references extracted from a source page
- `mediaAssets`: internally managed stored objects
- `primaryMediaId`: the chosen default image for previews and Discord embeds

This distinction keeps the normalized listing contract clean.

Recommended policy:

- scanner extracts zero or more `imageCandidates`
- enrichment writes them into snapshot data
- media worker resolves them into durable `mediaAssets`
- listing projection stores only the chosen `primaryMediaId` and optionally a `primaryImageUrl` served from owned storage

That way the system can survive source URL churn.

## Retention And Storage Policy

Images will become one of the biggest cost surfaces if the product grows.

Plan for this now:

- store original image once per unique hash when possible
- store small derivatives only if they are operationally useful
- keep metadata forever unless compliance needs change
- define whether deleted listings keep their media indefinitely or move to colder storage

The first implementation does not need advanced lifecycle automation, but the contract should not prevent it.

## Parser Drift And Quality Controls

This is a growth problem we should plan for now.

Sources change markup. Parsers break silently.

Mitigations:

- store raw page snapshot or extractable raw fragments
- persist `parserVersion`
- add parser confidence score if useful
- sample failed parses into `deadLetters`
- add lightweight quality checks:
  - invalid price
  - impossible size
  - missing source identity
  - duplicate source identity in same page

If a parser starts producing obviously bad output, the system should fail closed for publication, not spray garbage into Discord.

## Replay Strategy

We should assume replay will be needed.

Reasons:

- parser bug fixed
- routing logic changed
- versioned contract updated
- historical reclassification needed

Replay inputs:

- `listingSnapshots`
- optionally `listingEvents`

Replay outputs:

- rebuilt `listings` projection
- optional rederived price change events
- optional republish decisions

Replay should be a separate administrative workflow, not bolted onto the hot scanner.

### Projection rebuild policy

Rebuilds should support at least three scopes:

- one listing
- one source
- one parser version range

That makes recovery and migration much cheaper than full-database replay every time.

## Growth Risks And Early Mitigations

### Risk: one source becomes many sources

Mitigation:

- source adapter abstraction
- source-specific rate limit policies
- source-agnostic normalized envelope

### Risk: schema evolves constantly

Mitigation:

- Mongo primary store
- `apiVersion`, `kind`, `parserVersion`, `routingVersion`
- append-only events plus mutable projections

### Risk: source-specific assumptions leak into the core model

Mitigation:

- source capability flags
- versioned adapter contracts
- source-specific raw payload retention
- normalized envelope limited to fields that are truly cross-source

### Risk: image storage costs and bandwidth explode quietly

Mitigation:

- separate media worker and rate budget
- object storage instead of database blobs
- content-hash dedupe
- clear retention policy
- max image count per listing in early versions

### Risk: Discord routing logic becomes unmaintainable

Mitigation:

- `discordRoutes` collection
- route evaluation from data
- versioned routing rules

### Risk: parser bugs create false alerts

Mitigation:

- raw snapshots
- parser versioning
- confidence checks
- fail-closed publication rules

### Risk: source site rate limits or blocks us

Mitigation:

- crawl budgets
- staggered scans
- adaptive backoff
- separated detector windows

### Risk: duplicate posting after retries

Mitigation:

- idempotency keys for Discord publication
- store delivery records
- event-driven publish flow

### Risk: backfills become impossible

Mitigation:

- snapshots
- event journal
- replay workflow

## Recommended First Implementation Slice

Build the first slice in this order:

1. `imot.bg` source adapter
2. Mongo collections and indexes
3. Search discovery scanner for one search config
4. Listing enrichment and normalized projection write
5. Discord grouped publishing
6. Price change events
7. Removed detector
8. Replay workflow

This is the smallest path that still preserves the right long-term shape.

## Open Questions

- Should the first Mongo deployment be local Docker, a sidecar container, or a managed instance?
- What is the exact list of property types we want to normalize in v1?
- Should price increase alerts be published, or only decreases?
- What is the tolerated notification delay for "new listing" alerts?
- How aggressively should grouped Discord messages mention roles?
- Should raw HTML snapshots be stored in full, or only relevant fragments?

## Change Log

### 2026-06-05

- Reframed the scraper as a multi-source ingestion platform instead of a single workflow.
- Switched the primary storage recommendation from SQL-first to MongoDB with versioned documents.
- Added explicit `apiVersion`, `kind`, `sourceVersion`, `parserVersion`, and `routingVersion` guidance.
- Introduced immutable `listingEvents` plus mutable `listings` projection.
- Added replay, dead-letter, and parser-drift planning.
- Expanded rate-limit, idempotency, and removed-listing lifecycle rules.
- Reworked Discord routing toward data-driven channel and role rules.

### 2026-06-04

- Created initial `imot-bg-scraper` specification.
- Chose Postgres as recommended production storage.
- Defined multi-source identity via `source_id + source_listing_id`.
- Added price-change history requirements.
- Added twice-daily removed detector requirements with rate-limit protection.
- Proposed Discord channel and role-based subscription model.
- Organized repository support files into `tooling/n8n/` and `workflows/`.
- Added guidance that n8n runtime artifacts, workflow responses, execution dumps, credentials, and webhook URLs must stay out of git.
