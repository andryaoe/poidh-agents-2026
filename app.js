const Q_COLORS = {
  "Organic Human": "#34d399",
  "Human + AI Tools": "#fbbf24",
  "Silent / Programmatic Bot": "#f472b6",
  "Autonomous AI Agent": "#22d3ee",
};

const BASE_AXIS = {
  axisLine: { lineStyle: { color: "#334155" } },
  axisLabel: { color: "#94a3b8", fontSize: 11 },
  splitLine: { lineStyle: { color: "rgba(51,65,85,0.35)" } },
};

let DATA = null;
const charts = {};

function shortAddr(w) {
  return w ? `${w.slice(0, 6)}...${w.slice(-4)}` : "";
}

function initChart(id) {
  const c = echarts.init(document.getElementById(id), null, { renderer: "canvas" });
  charts[id] = c;
  return c;
}

function renderTrend(lensKey) {
  const rows = DATA.lenses[lensKey] || [];
  const months = rows.map((r) => r.month.slice(5));
  const autoBot = rows.map((r) => +(r.qAutonomousPct + r.qBotPct).toFixed(1));
  const bypass = rows.map((r) => r.uploaderBypassPct);
  const humanAi = rows.map((r) => r.qHumanAiPct);
  const kw = rows.map((r) => r.keywordPct);

  charts.chartTrend.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
    legend: {
      top: 0,
      textStyle: { color: "#cbd5e1", fontSize: 11 },
      data: ["Autonomous + Bot % (Est.)", "Uploader Bypass % (Verified)", "Human + AI Tools % (Est.)", "Strict AI Keywords % (Verified)"],
    },
    grid: { left: 42, right: 18, top: 44, bottom: 28 },
    xAxis: { type: "category", data: months, ...BASE_AXIS },
    yAxis: { type: "value", max: 100, axisLabel: { formatter: "{value}%", color: "#94a3b8" }, splitLine: BASE_AXIS.splitLine },
    series: [
      { name: "Autonomous + Bot % (Est.)", type: "line", smooth: true, data: autoBot, lineStyle: { width: 3, color: "#22d3ee" }, itemStyle: { color: "#22d3ee" }, areaStyle: { color: "rgba(34,211,238,0.10)" } },
      { name: "Uploader Bypass % (Verified)", type: "line", smooth: true, data: bypass, lineStyle: { width: 2.5, type: "dashed", color: "#a78bfa" }, itemStyle: { color: "#a78bfa" } },
      { name: "Human + AI Tools % (Est.)", type: "line", smooth: true, data: humanAi, lineStyle: { width: 2.5, color: "#fbbf24" }, itemStyle: { color: "#fbbf24" } },
      { name: "Strict AI Keywords % (Verified)", type: "line", smooth: true, data: kw, lineStyle: { width: 2, color: "#f87171" }, itemStyle: { color: "#f87171" } },
    ],
  });
}

function renderQuadrant() {
  const quads = ["Organic Human", "Human + AI Tools", "Silent / Programmatic Bot", "Autonomous AI Agent"];
  const series = quads.map((q) => ({
    name: q,
    type: "scatter",
    symbolSize: (val) => Math.max(7, Math.min(34, Math.sqrt(val[2]) * 4.2)),
    itemStyle: { color: Q_COLORS[q], opacity: 0.8 },
    data: DATA.scatterWallets
      .filter((w) => w.quadrant === q)
      .map((w) => ({ value: [w.autonomyScore, w.aiToolScore, w.claims2026], meta: w })),
  }));

  charts.chartQuadrant.setOption({
    backgroundColor: "transparent",
    tooltip: {
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 12 },
      formatter: (p) => {
        const m = p.data.meta;
        const tv = m.isSmartWallet ? "AA Wallet" : (m.tunnelVision !== null ? `${(m.tunnelVision * 100).toFixed(0)}%` : "N/A");
        return `<strong>${shortAddr(m.wallet)}</strong> (${m.quadrant})<br/>
          2026 Claims: <b>${m.claims2026}</b> (Dec: ${m.claimsDec})<br/>
          Autonomy: <b>${m.autonomyScore}</b> | AI-Tool: <b>${m.aiToolScore}</b><br/>
          EOA Nonce: <b>${m.baseNonce ?? "AA/NA"}</b> | Tunnel-Vision: <b>${tv}</b><br/>
          Win Rate: <b>${m.winRate}%</b> | ETH Won: <b>${m.ethWon} ETH</b>`;
      },
    },
    legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
    grid: { left: 48, right: 24, top: 44, bottom: 42 },
    xAxis: { name: "Autonomy Score (EOA Tunnel-Vision + Burst + Bypass)", nameLocation: "middle", nameGap: 26, min: 0, max: 105, nameTextStyle: { color: "#94a3b8", fontSize: 11 }, ...BASE_AXIS },
    yAxis: { name: "AI-Tooling / Artifact Score", min: 0, max: 105, nameTextStyle: { color: "#94a3b8", fontSize: 11 }, ...BASE_AXIS },
    series: [
      ...series,
      {
        type: "line",
        silent: true,
        symbol: "none",
        markLine: { silent: true, symbol: "none", lineStyle: { color: "#475569", type: "dashed" }, data: [{ xAxis: 40 }, { yAxis: 35 }] },
        data: [],
      },
    ],
  });
}

function renderDisplacement() {
  const rows = DATA.displacement;
  charts.chartDisplacement.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
    legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
    grid: { left: 42, right: 16, top: 40, bottom: 26 },
    xAxis: { type: "category", data: rows.map((r) => r.month.slice(5)), ...BASE_AXIS },
    yAxis: { type: "value", max: 100, axisLabel: { formatter: "{value}%", color: "#94a3b8" }, splitLine: BASE_AXIS.splitLine },
    series: [
      { name: "Organic Human in IRL/Photo %", type: "line", smooth: true, data: rows.map((r) => r.irlOrganicPct), lineStyle: { width: 3, color: "#34d399" }, itemStyle: { color: "#34d399" } },
      { name: "Organic Human in Digital/Code %", type: "line", smooth: true, data: rows.map((r) => r.digitalOrganicPct), lineStyle: { width: 3, color: "#fbbf24" }, itemStyle: { color: "#fbbf24" } },
      { name: "Autonomous+Bot in Digital/Code %", type: "line", smooth: true, data: rows.map((r) => r.digitalAutoBotPct), lineStyle: { width: 2.5, type: "dashed", color: "#22d3ee" }, itemStyle: { color: "#22d3ee" } },
    ],
  });
}

function renderRoi() {
  const rows = DATA.quadrantSummary;
  charts.chartRoi.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
    legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
    grid: { left: 44, right: 48, top: 42, bottom: 42 },
    xAxis: {
      type: "category",
      data: rows.map((r) => r.quadrant.replace(" / Programmatic", "")),
      axisLabel: { color: "#94a3b8", fontSize: 10, interval: 0, rotate: 12 },
      axisLine: BASE_AXIS.axisLine,
    },
    yAxis: [
      { type: "value", name: "Win %", nameTextStyle: { color: "#94a3b8", fontSize: 10 }, axisLabel: { formatter: "{value}%", color: "#94a3b8" }, splitLine: BASE_AXIS.splitLine },
      { type: "value", name: "ETH Won", nameTextStyle: { color: "#94a3b8", fontSize: 10 }, axisLabel: { color: "#94a3b8" }, splitLine: { show: false } },
    ],
    series: [
      { name: "Settled Actual Win %", type: "bar", data: rows.map((r) => r.settledActualWinPct), itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] } },
      { name: "Fair-Share Baseline %", type: "bar", data: rows.map((r) => r.fairShareWinPct), itemStyle: { color: "#64748b", borderRadius: [4, 4, 0, 0] } },
      { name: "Total ETH Won", type: "line", yAxisIndex: 1, data: rows.map((r) => r.ethWon), lineStyle: { width: 3, color: "#34d399" }, itemStyle: { color: "#34d399" } },
    ],
  });
}

function renderGithub() {
  const rows = DATA.githubVelocity;
  charts.chartGithub.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
    legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
    grid: { left: 44, right: 16, top: 40, bottom: 52 },
    xAxis: { type: "category", data: rows.map((r) => r.bucket), axisLabel: { color: "#94a3b8", fontSize: 10, interval: 0, rotate: 16 }, axisLine: BASE_AXIS.axisLine },
    yAxis: { type: "value", ...BASE_AXIS },
    series: [
      { name: "Jan-Nov 2026", type: "bar", stack: "gh", data: rows.map((r) => r.all2026 - r.dec2026), itemStyle: { color: "#475569" } },
      { name: "December 2026", type: "bar", stack: "gh", data: rows.map((r) => r.dec2026), itemStyle: { color: "#a78bfa", borderRadius: [6, 6, 0, 0] } },
    ],
  });
}

function renderSlop() {
  const rows = DATA.slopSummary.filter((r) => r.bucket !== "0 Claims");
  const labels = rows.map((r) => r.bucket.replace(" Competition", "").replace(" (>=5 in 2h or >=15 total)", " Flood"));
  charts.chartSlop.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
    legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
    grid: { left: 44, right: 48, top: 40, bottom: 38 },
    xAxis: { type: "category", data: labels, axisLabel: { color: "#94a3b8", fontSize: 10 }, axisLine: BASE_AXIS.axisLine },
    yAxis: [
      { type: "value", max: 100, axisLabel: { formatter: "{value}%", color: "#94a3b8" }, splitLine: BASE_AXIS.splitLine },
      { type: "value", name: "First Claim (m)", nameTextStyle: { color: "#94a3b8", fontSize: 10 }, axisLabel: { color: "#94a3b8" }, splitLine: { show: false } },
    ],
    series: [
      { name: "Accepted %", type: "bar", stack: "out", data: rows.map((r) => r.acceptedPct), itemStyle: { color: "#34d399" } },
      { name: "Open / Stale %", type: "bar", stack: "out", data: rows.map((r) => r.openStalePct), itemStyle: { color: "#fbbf24" } },
      { name: "Canceled %", type: "bar", stack: "out", data: rows.map((r) => r.canceledPct), itemStyle: { color: "#f87171" } },
      { name: "Median 1st Claim (mins)", type: "line", yAxisIndex: 1, data: rows.map((r) => r.medianFirstClaimMins), lineStyle: { width: 3, color: "#22d3ee" }, itemStyle: { color: "#22d3ee" } },
    ],
  });
}

function renderWalletTable(filterQ, query) {
  const tbody = document.getElementById("walletTableBody");
  const qLower = (query || "").trim().toLowerCase();
  const list = DATA.allWallets
    .filter((w) => (filterQ === "ALL" || w.quadrant === filterQ) && (!qLower || w.wallet.includes(qLower)))
    .slice(0, 40);

  if (!list.length) {
    tbody.innerHTML = '<tr><td colspan="8" class="py-4 text-center text-slate-500">No matching 2026 wallet found.</td></tr>';
    return;
  }

  tbody.innerHTML = list
    .map((w) => {
      const col = Q_COLORS[w.quadrant] || "#cbd5e1";
      const tv = w.isSmartWallet ? '<span class="text-slate-500">AA Excl.</span>' : (w.tunnelVision !== null ? `${(w.tunnelVision * 100).toFixed(0)}%` : "N/A");
      return `<tr class="hover:bg-slate-900/60">
        <td class="py-2 pr-3 font-mono text-slate-200" title="${w.wallet}">${shortAddr(w.wallet)} ${w.isSmartWallet ? '<span class="text-[10px] text-sky-400">[AA]</span>' : ""}</td>
        <td class="py-2 px-3"><span style="color:${col}" class="font-semibold">${w.quadrant}</span></td>
        <td class="py-2 px-2 text-right">${w.claimsDec} / ${w.claims2026}</td>
        <td class="py-2 px-2 text-right">${w.baseNonce ?? "AA"}</td>
        <td class="py-2 px-2 text-right font-semibold">${tv}</td>
        <td class="py-2 px-2 text-right">${w.bypassRate}%</td>
        <td class="py-2 px-2 text-right">${w.winRate}%</td>
        <td class="py-2 pl-2 text-right text-emerald-300 font-semibold">${w.ethWon}</td>
      </tr>`;
    })
    .join("");
}

async function boot() {
  const res = await fetch("data/dashboard.json");
  DATA = await res.json();

  document.getElementById("snapshotLine").textContent = `Snapshot pulled UTC: ${DATA.meta.fetchedAtUtc} • Dec elapsed: ${DATA.dailyRates.decDaysElapsed} days`;
  document.getElementById("kpiAutoDec").textContent = `${DATA.headlines.decAutoPlusBotPct}%`;
  document.getElementById("kpiAutoDay").textContent = `${DATA.dailyRates.decAutoBotPerDay}/day`;
  document.getElementById("kpiHumanAiDec").textContent = `${DATA.headlines.decHumanAiPct}%`;
  document.getElementById("kpiOrganicDec").textContent = `${DATA.headlines.decOrganicPct}%`;
  document.getElementById("kpiBypassDec").textContent = `${DATA.headlines.decBypassPct}%`;
  document.getElementById("kpiBypassNov").textContent = `${DATA.headlines.novBypassPct}%`;

  ["chartTrend", "chartQuadrant", "chartDisplacement", "chartRoi", "chartGithub", "chartSlop"].forEach(initChart);
  renderTrend("all");
  renderQuadrant();
  renderDisplacement();
  renderRoi();
  renderGithub();
  renderSlop();
  renderWalletTable("ALL", "");

  document.querySelectorAll("#lensButtons button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#lensButtons button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      renderTrend(btn.dataset.lens);
    });
  });

  const qSel = document.getElementById("quadrantFilter");
  const wInp = document.getElementById("walletSearch");
  qSel.addEventListener("change", () => renderWalletTable(qSel.value, wInp.value));
  wInp.addEventListener("input", () => renderWalletTable(qSel.value, wInp.value));

  window.addEventListener("resize", () => Object.values(charts).forEach((c) => c.resize()));
}

boot();
