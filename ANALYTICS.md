# Analytics notes

This site sends cookieless analytics to **PostHog** (`persistence: memory`) and **Google Analytics 4** (`G-3NSNSP7D0Z`). Custom events go through the shared `trackEvent` helper (PostHog `capture` + `gtag('event', …)`). Failures are swallowed so a blocked or missing analytics script does not break the page.

Global PostHog property: `site = food-assistance-directory`.

## Session replay

PostHog session replay is enabled on the live site (still cookieless via `persistence: memory`). Recordings capture page navigation, clicks, scrolls, and DOM changes for troubleshooting and UX review.

**Masked / redacted**

- All form input values (`session_recording.maskAllInputs: true`)
- Query strings on captured network URLs (`maskCapturedNetworkRequestFn`), so Nominatim “Search near” requests do not retain the user’s address in replay network data

View recordings: [PostHog Session replay](https://us.posthog.com/project/762352/replay).

## Error tracking

Exception autocapture is enabled via `capture_exceptions` (unhandled errors and promise rejections; `console.error` is not captured). Manual `posthog.captureException` is also called for swallowed failures in Search near (Nominatim), geolocation, and service worker registration — without addresses or other user input in properties.

View issues: [PostHog Error tracking](https://us.posthog.com/project/762352/error-tracking).

## Existing events

| Event | When | Properties |
| --- | --- | --- |
| `view_changed` | List / map toggle | `view` |
| `search_used` | Search / near-address use | `query_length`, optional `kind` |
| `filter_changed` | Filter changes (e.g. radius) | `filter` |
| `data_downloaded` | Print | `format` |

## Location ranking events

| Event | When | Properties |
| --- | --- | --- |
| `location_click` | A directory location is opened | `location_id`, `location_name`, `location_town`, `source` |
| `location_action` | Call, Directions, or Website is clicked | `location_id`, `location_name`, `location_town`, `action`, `source` |

### `source` values (directory)

- `card` — list card body click, or Call / Directions / Website on a card
- `map_pin` — Leaflet marker click
- `details` — Details button on a card, or actions in the detail panel

Silent re-selects (favorites refresh, re-render) do **not** fire `location_click`.

### `action` values

- `call` — `tel:` links
- `directions` — Google Maps links
- `website` — external website links

### Archived Thanksgiving page

`archive/thanksgiving.html` fires `location_action` only (locations are always visible; there is no open/select flow). `source` is `thanksgiving`. `location_id` is derived from the section id and location name slug.

## GA4 custom dimensions (required for reporting)

Event parameters are available in GA4 DebugView immediately, but to use them in standard reports and explorations, register these **custom dimensions** in GA4 (Admin → Data display → Custom definitions) as event-scoped dimensions:

| Dimension name (suggested) | Event parameter |
| --- | --- |
| Location ID | `location_id` |
| Location name | `location_name` |
| Location town | `location_town` |
| Source | `source` |
| Action | `action` |

Without those registrations, you can still see the parameters on individual events in DebugView / Realtime, but they will not appear as breakout dimensions in Explorations and custom reports.
