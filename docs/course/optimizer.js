const gib = 2 ** 30;

function solve(configs, limits) {
  return configs.map(config => {
    const amortized = config.mean_seconds + config.load_seconds / limits.requests;
    const failed = [];
    if (config.peak_rss_bytes > limits.memory * gib) failed.push("RSS");
    if (config.p95_seconds > limits.p95) failed.push("p95");
    if (amortized > limits.mean) failed.push("Session mean");
    return { ...config, amortized, failed };
  }).sort((a, b) => (
    Number(Boolean(a.failed.length)) - Number(Boolean(b.failed.length))
    || b.quality - a.quality || a.amortized - b.amortized
  ));
}

function minimumRequests(config, meanBudget) {
  const headroom = meanBudget - config.mean_seconds;
  if (config.load_seconds === 0 && headroom >= 0) return 1;
  if (headroom <= 0) return null;
  let requests = Math.max(1, Math.ceil(config.load_seconds / headroom));
  if (!Number.isSafeInteger(requests)) return null;
  if (requests > 1 && config.mean_seconds + config.load_seconds / (requests - 1) <= meanBudget) requests--;
  if (config.mean_seconds + config.load_seconds / requests > meanBudget) requests++;
  return requests;
}

function nextAccuracyThreshold(results, selected, meanBudget, maxRequests) {
  const options = results
    .filter(row => row.quality > selected.quality && row.failed.every(reason => reason === "Session mean"))
    .map(row => ({ quality: row.quality, requests: minimumRequests(row, meanBudget) }))
    .filter(row => row.requests !== null && row.requests <= maxRequests);
  return options.sort((a, b) => a.requests - b.requests || b.quality - a.quality)[0] ?? null;
}

function verifySessionChecks(data) {
  for (const check of data.session_checks) {
    const [candidate] = solve(data.configs, {
      memory: 8, p95: 10, requests: check.requests, mean: check.mean_budget,
    });
    const id = candidate.failed.length ? null : candidate.id;
    if (id !== check.id || (id && (
      candidate.quality !== check.quality
      || Math.abs(candidate.amortized - check.amortized_seconds) > 1e-12
    ))) throw new Error("Recorded session check failed");
  }
  return data.session_checks.length;
}
