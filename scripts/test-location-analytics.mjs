/**
 * Stub test for location_click / location_action tracking helpers.
 * Validates payloads and that trackEvent fans out to PostHog + gtag without throwing when blocked.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const template = readFileSync(path.join(root, "source/page.template.html"), "utf8");
const indexHtml = readFileSync(path.join(root, "index.html"), "utf8");
const thanksgiving = readFileSync(path.join(root, "archive/thanksgiving.html"), "utf8");

const phCaptures = [];
const gaEvents = [];
const sinks = {
  posthog: { capture: (e, p) => phCaptures.push({ e, p }) },
  gtag: (cmd, name, props) => {
    if (cmd === "event") gaEvents.push({ name, props });
  },
};

function locationProps(item, extra) {
  return Object.assign({
    location_id: item && item.id ? item.id : "",
    location_name: item && item.name ? item.name : "",
    location_town: item && item.town ? item.town : "",
  }, extra || {});
}

function trackEvent(event, properties) {
  try {
    if (sinks.posthog && typeof sinks.posthog.capture === "function") {
      sinks.posthog.capture(event, properties);
    }
  } catch (err) {}
  try {
    if (typeof sinks.gtag === "function") {
      sinks.gtag("event", event, properties || {});
    }
  } catch (err) {}
}

function trackLocationClick(item, source) {
  if (!item || !source) return;
  trackEvent("location_click", locationProps(item, { source }));
}

function trackLocationAction(item, action, source) {
  if (!item || !action) return;
  trackEvent("location_action", locationProps(item, {
    action,
    source: source || "details",
  }));
}

const sample = {
  id: "chester-community-pantry",
  name: "Chester Community Pantry",
  town: "Chester",
};

trackLocationClick(sample, "card");
trackLocationClick(sample, "map_pin");
trackLocationClick(sample, "details");
trackLocationClick(sample, null);
trackLocationAction(sample, "call", "card");
trackLocationAction(sample, "directions", "details");
trackLocationAction(sample, "website", "card");

assert.equal(phCaptures.length, 6);
assert.equal(gaEvents.length, 6);
assert.deepEqual(phCaptures[0].p, {
  location_id: "chester-community-pantry",
  location_name: "Chester Community Pantry",
  location_town: "Chester",
  source: "card",
});
assert.equal(phCaptures[0].e, "location_click");
assert.equal(phCaptures[3].e, "location_action");
assert.equal(phCaptures[3].p.action, "call");
assert.equal(phCaptures[3].p.source, "card");
assert.equal(phCaptures[4].p.action, "directions");
assert.equal(phCaptures[4].p.source, "details");
assert.deepEqual(
  gaEvents.map((g) => ({ e: g.name, p: g.props })),
  phCaptures.map((c) => ({ e: c.e, p: c.p })),
);

// Blocked analytics must not throw
sinks.posthog = null;
sinks.gtag = undefined;
assert.doesNotThrow(() => trackEvent("location_click", { location_id: "x" }));
assert.doesNotThrow(() => {
  sinks.posthog = { capture: () => { throw new Error("blocked"); } };
  sinks.gtag = () => { throw new Error("blocked"); };
  trackEvent("location_action", { action: "call" });
});

for (const html of [template, indexHtml]) {
  assert.match(html, /trackEvent\("location_click"/);
  assert.match(html, /trackEvent\("location_action"/);
  assert.match(html, /source:\s*"card"/);
  assert.match(html, /source:\s*"map_pin"/);
  assert.match(html, /source:\s*"details"/);
  assert.match(html, /data-loc-action="call"/);
  assert.match(html, /data-loc-action="directions"/);
  assert.match(html, /data-loc-action="website"/);
  assert.match(html, /window\.gtag\("event"/);
  assert.match(html, /selectItem\(card\.dataset\.id,\s*\{\s*source:\s*"card"\s*\}/);
  assert.match(html, /source:\s*"map_pin",\s*fromMap:\s*true/);
}

assert.match(thanksgiving, /"location_action"/);
assert.match(thanksgiving, /source:\s*"thanksgiving"/);
assert.match(thanksgiving, /action:\s*action/);

console.log("ok — location_click / location_action payloads dual-send to PostHog + gtag");
console.log(JSON.stringify({
  sample_location_click: phCaptures[0],
  sample_location_action: phCaptures[3],
}, null, 2));
