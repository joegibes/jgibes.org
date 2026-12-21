#!/usr/bin/env node

/**
 * Remove the four Cloudflare DNS records created for the Mackinac ChatGPT Site
 * on jgibes.org, while verifying and preserving the apex SPF record and every
 * other DNS record in the zone.
 *
 * Usage:
 *   CLOUDFLARE_API_TOKEN=... node scripts/remove-mackinac-dns.mjs          # dry-run (default)
 *   CLOUDFLARE_API_TOKEN=... node scripts/remove-mackinac-dns.mjs --apply  # delete matched records
 */

const ZONE_NAME = "jgibes.org";
const API_BASE = "https://api.cloudflare.com/client/v4";

const MACKINAC_TARGETS = Object.freeze([
  {
    key: "apex-a-1",
    type: "A",
    name: "jgibes.org",
    content: "162.159.143.30",
    label: "ChatGPT Sites apex A record #1",
  },
  {
    key: "apex-a-2",
    type: "A",
    name: "jgibes.org",
    content: "172.66.3.26",
    label: "ChatGPT Sites apex A record #2",
  },
  {
    key: "txt-openai-verify",
    type: "TXT",
    name: "_openai-site-verification.jgibes.org",
    content: "openai-site-verification=JPFt-DRpyWsBztBoCDnYA5BfsNzbl0iBW8-KUyk-iiU",
    label: "ChatGPT Sites OpenAI verification TXT",
  },
  {
    key: "txt-cf-custom-hostname",
    type: "TXT",
    name: "_cf-custom-hostname.jgibes.org",
    content: "75f86ec4-20e3-4897-85c4-59cf85b3bd85",
    label: "ChatGPT Sites Cloudflare custom hostname TXT",
  },
]);

const PROTECTED_SPF = Object.freeze({
  type: "TXT",
  name: "jgibes.org",
  content: "v=spf1 -all",
});

function parseArgs(argv) {
  let apply = false;
  let help = false;

  for (const arg of argv) {
    if (arg === "--apply") {
      apply = true;
    } else if (arg === "--dry-run") {
      apply = false;
    } else if (arg === "--help" || arg === "-h") {
      help = true;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  return { apply, help };
}

function normalizeName(name) {
  return String(name ?? "").trim().toLowerCase().replace(/\.$/, "");
}

function normalizeContent(type, content) {
  const raw = String(content ?? "").trim();
  if (type === "TXT" && raw.length >= 2 && raw.startsWith('"') && raw.endsWith('"')) {
    return raw.slice(1, -1);
  }
  return raw;
}

function matchesSpec(record, spec) {
  const recType = String(record.type ?? "").toUpperCase();
  return (
    recType === spec.type &&
    normalizeName(record.name) === normalizeName(spec.name) &&
    normalizeContent(recType, record.content) === spec.content
  );
}

async function cfRequest(token, path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
  });

  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload || payload.success !== true) {
    const errors =
      payload?.errors?.map((e) => `${e.code}: ${e.message}`).join("; ") ||
      `${response.status} ${response.statusText}`;
    throw new Error(`Cloudflare API error for ${path}: ${errors}`);
  }

  return payload;
}

async function resolveZoneId(token) {
  const envZoneId = process.env.CLOUDFLARE_ZONE_ID?.trim();
  if (envZoneId) {
    return envZoneId;
  }

  const payload = await cfRequest(
    token,
    `/zones?name=${encodeURIComponent(ZONE_NAME)}&per_page=10`
  );
  const zone = payload.result?.find((z) => normalizeName(z.name) === ZONE_NAME);

  if (!zone?.id) {
    throw new Error(`Could not resolve Cloudflare zone ID for ${ZONE_NAME}.`);
  }

  return zone.id;
}

async function listAllDnsRecords(token, zoneId) {
  const records = [];
  let page = 1;
  let totalPages = 1;

  while (page <= totalPages) {
    const payload = await cfRequest(
      token,
      `/zones/${encodeURIComponent(zoneId)}/dns_records?per_page=100&page=${page}`
    );
    records.push(...(payload.result ?? []));
    totalPages = payload.result_info?.total_pages ?? 1;
    page += 1;
  }

  return records;
}

async function main() {
  const { apply, help } = parseArgs(process.argv.slice(2));

  if (help) {
    console.log(
      [
        "Usage:",
        "  node scripts/remove-mackinac-dns.mjs [--dry-run | --apply]",
        "",
        "Environment:",
        "  CLOUDFLARE_API_TOKEN  Required. Token with Zone:Read and DNS:Edit on jgibes.org.",
        "  CLOUDFLARE_ZONE_ID    Optional. Auto-resolved for jgibes.org if omitted.",
      ].join("\n")
    );
    return;
  }

  const token = process.env.CLOUDFLARE_API_TOKEN?.trim();
  if (!token) {
    console.error("Missing CLOUDFLARE_API_TOKEN environment variable.");
    process.exitCode = 1;
    return;
  }

  const zoneId = await resolveZoneId(token);
  const allRecords = await listAllDnsRecords(token, zoneId);

  console.log(`Zone: ${ZONE_NAME} (${zoneId})`);
  console.log(`Mode: ${apply ? "APPLY (deleting exact matches)" : "DRY RUN (no changes)"}`);
  console.log(`Total DNS records inspected: ${allRecords.length}`);

  const spfRecord = allRecords.find((record) => matchesSpec(record, PROTECTED_SPF));
  if (spfRecord) {
    console.log(
      `Protected SPF record verified and preserved: TXT ${spfRecord.name} = "${normalizeContent("TXT", spfRecord.content)}" (id=${spfRecord.id})`
    );
  } else {
    console.log(
      `Notice: Expected SPF record (TXT ${PROTECTED_SPF.name} = "${PROTECTED_SPF.content}") was not found in zone.`
    );
  }

  const matched = [];
  const missing = [];

  for (const target of MACKINAC_TARGETS) {
    const found = allRecords.filter((record) => matchesSpec(record, target));
    if (found.length === 0) {
      missing.push(target);
      continue;
    }

    for (const record of found) {
      if (matchesSpec(record, PROTECTED_SPF)) {
        throw new Error("Safety abort: SPF record unexpectedly matched delete target.");
      }
      matched.push({ target, record });
    }
  }

  console.log("");
  if (matched.length === 0) {
    console.log("No Mackinac ChatGPT Sites DNS records remain in the zone.");
  } else {
    console.log(`Matched ${matched.length} Mackinac record(s):`);
    for (const { target, record } of matched) {
      console.log(
        `  - [${record.type}] ${record.name} -> ${normalizeContent(record.type, record.content)} (id=${record.id}, ${target.label})`
      );
    }
  }

  if (missing.length > 0) {
    console.log("");
    console.log(`Already absent (${missing.length}):`);
    for (const target of missing) {
      console.log(`  - [${target.type}] ${target.name} -> ${target.content}`);
    }
  }

  const untouchedCount = allRecords.length - matched.length;
  console.log("");
  console.log(`Untouched records in zone: ${untouchedCount}`);

  if (!apply) {
    if (matched.length > 0) {
      console.log("Dry run complete. Re-run with --apply to delete the matched records above.");
    }
    return;
  }

  for (const { record } of matched) {
    if (matchesSpec(record, PROTECTED_SPF)) {
      throw new Error("Safety abort: refusing to delete protected SPF record.");
    }

    await cfRequest(
      token,
      `/zones/${encodeURIComponent(zoneId)}/dns_records/${encodeURIComponent(record.id)}`,
      { method: "DELETE" }
    );
    console.log(`Deleted [${record.type}] ${record.name} (id=${record.id})`);
  }

  console.log("Mackinac DNS cleanup complete.");
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
});
