/*
 * BEmodel — test runner. Run with: node test.js
 * No dependencies. Exits non-zero on failure, so it works as a CI step.
 *
 * The suites under tests/ read index.html directly and exercise the design
 * logic in isolation: window placement, PAM matching, bystander mapping,
 * codon consequences, scoring, the genome table, and the off-target filter.
 * Browser behaviour is tested separately under tests/browser/ (Playwright).
 */
"use strict";

const { execFileSync } = require("child_process");
const path = require("path");

const suites = ["logic", "format", "offtarget", "endpoint.mjs"];
let total = 0, failedSuites = 0;

for (const name of suites) {
  const file = path.join(__dirname, "tests", name.endsWith(".mjs") ? name : name + ".js");
  process.stdout.write(name.replace(/\.mjs$/, "").padEnd(12));
  try {
    const out = execFileSync(process.execPath, [file], { encoding: "utf8" });
    const line = out.trim().split("\n").pop();
    console.log(line);
    const m = /(\d+) passed/.exec(line);
    if (m) total += Number(m[1]);
  } catch (err) {
    failedSuites++;
    const out = (err.stdout || "") + (err.stderr || "");
    console.log("FAILED");
    console.log(out.trim());
  }
}

console.log("\n" + total + " assertions passed across " +
            (suites.length - failedSuites) + "/" + suites.length + " suites");
process.exit(failedSuites ? 1 : 0);
