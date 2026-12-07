const fs = require("node:fs");
const { inspectSnapshot } = require("./engine.js");

const [input, output] = process.argv.slice(2);
const requests = JSON.parse(fs.readFileSync(input, "utf8"));
const byReason = {};
let passing = 0;
for (const request of requests) {
  const { reasons } = inspectSnapshot(request);
  if (!reasons.length) passing++;
  for (const reason of reasons) byReason[reason] = (byReason[reason] || 0) + 1;
}
const results = {
  approach: "First two historical open events per paid user with bank; date-available replay with observed alerts.",
  eligible_paying_users_seen_opening: new Set(requests.map(row => row.user)).size,
  projected_candidate_requests: requests.length,
  requests_passing_rules: passing,
  passing_share: passing / requests.length,
  flags_can_overlap: byReason,
};
fs.writeFileSync(output, JSON.stringify(results, null, 2) + "\n");
