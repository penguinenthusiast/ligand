// The published artifact wraps its page in a document skeleton of its own, so handing it a whole
// HTML document nests one inside another. This turns the built index.html into the fragment that
// skeleton expects: the same links, script and root element, without the outer document.
//
// Generated from the build so the asset hashes can never go stale.

import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const dir = process.argv[2] ?? "dist-static";
const html = readFileSync(join(dir, "index.html"), "utf8");

const pick = (pattern) => [...html.matchAll(pattern)].map((m) => m[0].trim());
const head = [
  ...pick(/<title>[\s\S]*?<\/title>/g),
  ...pick(/<link\b[^>]*>/g),
  ...pick(/<script\b[^>]*><\/script>/g),
];
if (!head.some((tag) => tag.startsWith("<script"))) {
  throw new Error("no module script found in the build output");
}

const fragment = [...head, '<div id="root"></div>', ""].join("\n");
writeFileSync(join(dir, "page.html"), fragment);
console.log(`wrote ${join(dir, "page.html")} (${fragment.length} bytes, ${head.length} head tags)`);
