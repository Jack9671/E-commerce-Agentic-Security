import { readdirSync, readFileSync } from "node:fs"; // Inspect source and public assets without changing them.
import { join, relative, resolve } from "node:path"; // Resolve paths from the actual frontend root.
import { fileURLToPath } from "node:url"; // Support Windows and Linux.

const root = resolve(fileURLToPath(new URL("../../", import.meta.url))); // Anchor independent of the shell's working directory.
function files(directory) { return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => entry.isDirectory() ? files(join(directory, entry.name)) : [join(directory, entry.name)]); } // Traverse only named source/asset trees.
const assets = new Set(files(join(root, "public")).map((path) => `/${relative(join(root, "public"), path).replaceAll("\\", "/")}`)); // Compare exact filename casing even on Windows.
const missing = []; // Collect invalid references for one clear failure report.
for (const file of files(join(root, "src")).filter((path) => /\.(tsx?|css)$/.test(path))) { // Check static application references.
  for (const match of readFileSync(file, "utf8").matchAll(/["'](\/images\/[^"'`]+\.[a-zA-Z0-9]+)["']/g)) if (!assets.has(match[1])) missing.push(`${relative(root, file)}: ${match[1]}`); // Detect Linux-only case failures.
} // End source inspection.
if (missing.length) throw new Error(`Missing or incorrectly cased assets:\n${missing.join("\n")}`); // Fail before Vercel deployment.
console.log("Static image references match public assets with exact filename casing."); // Report a bounded verification result.
