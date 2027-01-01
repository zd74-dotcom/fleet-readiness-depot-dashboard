/* Fleet Readiness & Depot Performance Dashboard — Interactive App (Offline / Zero-CDN) */

(function () {
  "use strict";

  const DATA = window.FLEET_DASHBOARD_DATA;
  if (!DATA) {
    document.getElementById("header-subtitle").textContent =
      "Error: dashboard_data.js failed to load. Run python3 src/run_pipeline.py first.";
    return;
  }

  const DEPOT_COLORS = {
    "FCS-01": "#0f766e",
    "LAS-01": "#2563eb",
    "SFO-01": "#7c3aed",
    "SEA-01": "#0284c7",
    "LAS-02": "#d97706",
    "AUS-01": "#dc2626",
  };

  const CAUSE_COLORS = {
    "Pre-Trip Sensor Calibration Fail": "#7c3aed",
    "Charging Queue Delay": "#0284c7",
    "Late Return from Maintenance": "#dc2626",
    "Bay/Staging Congestion": "#d97706",
    "Software OTA Hold": "#64748b",
  };

  const RDYLGN_SCALE = [
    [0.0, "#dc2626"],
    [0.25, "#f97316"],
    [0.5, "#fef08a"],
    [0.75, "#34d399"],
    [1.0, "#059669"],
  ];

  const PLOT_CFG = { responsive: true, displayModeBar: false };
  const BASE_LAYOUT = {
    font: { family: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif", color: "#334155", size: 11.5 },
    paper_bgcolor: "#ffffff",
    plot_bgcolor: "#ffffff",
    margin: { t: 28, r: 22, b: 48, l: 56 },
    hoverlabel: { bgcolor: "#0f172a", font: { color: "#ffffff", size: 11.5 } },
  };

  const state = {
    activeTab: "launch",
    launchSize: 50,
    depot: "ALL",
    windowKey: "full_180d",
    trendMode: "focus",
    sortCol: "rank",
    sortAsc: true,
    selectedStageKey: "parts_wait_hrs",
    simScope: "network",
    simPreset: "base",
    regCpucUnit: "miles",
    regCpucScale: "linear",
    regDmvMetric: "drivered",
  };

  // ---------- Helpers ----------
  function getWindowObj() {
    return DATA.windows[state.windowKey];
  }

  function getScopedSlice() {
    const win = getWindowObj();
    if (state.depot === "ALL") return win.network;
    return win.by_depot[state.depot];
  }

  function fmtPct(v, dec = 2) {
    return `${Number(v).toFixed(dec)}%`;
  }

  function fmtNum(v, dec = 0) {
    return Number(v).toLocaleString("en-US", {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    });
  }

  function escHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // ---------- Populate global controls ----------
  function initControls() {
    const sizeButtons = document.querySelectorAll("#launch-size button");
    sizeButtons.forEach(btn => btn.addEventListener("click", () => {
      state.launchSize = Number(btn.dataset.size);
      sizeButtons.forEach(peer => {
        peer.classList.toggle("active", peer === btn);
        peer.setAttribute("aria-pressed", String(peer === btn));
      });
      renderLaunch();
    }));
    const depotSel = document.getElementById("global-depot-select");
    DATA.depots_meta.forEach((d) => {
      const opt = document.createElement("option");
      opt.value = d.depot_id;
      opt.textContent = `${d.depot_id} — ${d.depot_name} (${d.vehicle_count} AVs)`;
      depotSel.appendChild(opt);
    });
    depotSel.addEventListener("change", (e) => {
      state.depot = e.target.value;
      renderAllActive();
    });

    const winSel = document.getElementById("global-window-select");
    winSel.addEventListener("change", (e) => {
      state.windowKey = e.target.value;
      renderAllActive();
    });

    document.getElementById("header-subtitle").textContent =
      `Simulation · ${DATA.meta.vehicle_count} vehicles · ${DATA.meta.depot_count} depots · ${DATA.meta.sim_days} days`;
    document.getElementById("pill-fleet").textContent =
      `${DATA.meta.vehicle_count} AVs · ${DATA.meta.depot_count} Depots`;
    document.getElementById("pill-integrity").textContent =
      `24h err: ${DATA.meta.daily_24h_max_abs_err.toExponential(1)}`;

    // Tab navigation with ARIA tabpanel wiring & Arrow-key support
    const tabBtns = Array.from(document.querySelectorAll(".tab-btn"));
    const activateTab = (btn, moveFocus = false) => {
      const target = btn.dataset.tab;
      state.activeTab = target;
      tabBtns.forEach((b) => {
        const isAct = b === btn;
        b.classList.toggle("active", isAct);
        b.setAttribute("aria-selected", isAct ? "true" : "false");
        b.setAttribute("tabindex", isAct ? "0" : "-1");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => {
        const isAct = p.id === `tab-${target}`;
        p.classList.toggle("active", isAct);
        p.setAttribute("aria-hidden", isAct ? "false" : "true");
      });
      if (moveFocus) btn.focus();
      renderAllActive();
      setTimeout(() => {
        const panel = document.getElementById(`tab-${target}`);
        panel.querySelectorAll(".js-plotly-plot").forEach((el) => {
          Plotly.Plots.resize(el);
        });
      }, 40);
    };
    tabBtns.forEach((btn, idx) => {
      const target = btn.dataset.tab;
      const panel = document.getElementById(`tab-${target}`);
      if (!btn.id) btn.id = `tab-btn-${target}`;
      btn.setAttribute("aria-controls", `tab-${target}`);
      btn.setAttribute("tabindex", btn.classList.contains("active") ? "0" : "-1");
      if (panel) {
        panel.setAttribute("role", "tabpanel");
        panel.setAttribute("aria-labelledby", btn.id);
        panel.setAttribute("aria-hidden", panel.classList.contains("active") ? "false" : "true");
      }
      btn.addEventListener("click", () => activateTab(btn, false));
      btn.addEventListener("keydown", (e) => {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          e.preventDefault();
          const step = e.key === "ArrowRight" ? 1 : -1;
          activateTab(tabBtns[(idx + step + tabBtns.length) % tabBtns.length], true);
        } else if (e.key === "Home") {
          e.preventDefault();
          activateTab(tabBtns[0], true);
        } else if (e.key === "End") {
          e.preventDefault();
          activateTab(tabBtns[tabBtns.length - 1], true);
        }
      });
    });

    // Weekly trend segmented toggle
    document.querySelectorAll("#trend-mode .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.trendMode = btn.dataset.mode;
        document.querySelectorAll("#trend-mode .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderWeeklyTrend();
      });
    });

    // Depot scorecard sorting
    document.querySelectorAll("#depot-scorecard-table thead th[data-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const col = th.dataset.sort;
        if (state.sortCol === col) {
          state.sortAsc = !state.sortAsc;
        } else {
          state.sortCol = col;
          state.sortAsc = ["rank", "depot_id", "corrective_mttr_hrs", "maint_tat_hrs", "downtime_pct"].includes(col);
        }
        renderDepotTable();
      });
    });

    // Simulator controls
    document.querySelectorAll("#sim-scope-toggle .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.simScope = btn.dataset.scope;
        document.querySelectorAll("#sim-scope-toggle .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderSimulator();
      });
    });

    document.querySelectorAll("#sim-presets .preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const presetKey = btn.dataset.preset;
        state.simPreset = presetKey;
        const p = DATA.simulator.presets[presetKey];
        document.getElementById("sl-parts").value = Math.round(p.parts_intake_reduction * 100);
        document.getElementById("sl-calib").value = Math.round(p.calibration_diag_reduction * 100);
        document.getElementById("sl-fault").value = Math.round(p.fault_freq_reduction * 100);
        document.getElementById("sl-dispatch").value = Math.round(p.dispatch_staging_reduction * 100);
        document.querySelectorAll("#sim-presets .preset-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderSimulator();
      });
    });

    ["sl-parts", "sl-calib", "sl-fault", "sl-dispatch"].forEach((id) => {
      document.getElementById(id).addEventListener("input", () => {
        document.querySelectorAll("#sim-presets .preset-btn").forEach((b) => b.classList.remove("active"));
        renderSimulator();
      });
    });

    // Tab 6: Real CA Regulatory Benchmark toggles
    document.querySelectorAll("#reg-cpuc-unit .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.regCpucUnit = btn.dataset.unit;
        document.querySelectorAll("#reg-cpuc-unit .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderRegCpucChart();
      });
    });
    document.querySelectorAll("#reg-cpuc-scale .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.regCpucScale = btn.dataset.scale;
        document.querySelectorAll("#reg-cpuc-scale .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderRegCpucChart();
      });
    });
    document.querySelectorAll("#reg-dmv-metric .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.regDmvMetric = btn.dataset.metric;
        document.querySelectorAll("#reg-dmv-metric .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderRegDmvChart();
      });
    });
  }

  // ---------- TAB 1: EXECUTIVE OVERVIEW ----------
  function renderOverview() {
    const win = getWindowObj();
    const slice = getScopedSlice();
    const k = slice.kpis;
    const t = DATA.targets;

    document.getElementById("pill-window").textContent = `${win.days} Days`;
    const depotLabel =
      state.depot === "ALL"
        ? `All ${DATA.meta.depot_count} Depots (${k.vehicle_count} AVs)`
        : `${k.depot_id} · ${k.depot_name} (${k.vehicle_count} AVs · ${k.archetype})`;

    document.getElementById("scope-banner").innerHTML =
      `<span><strong>Active View:</strong> ${depotLabel} &nbsp;|&nbsp; <strong>Window:</strong> ${win.label} (${win.date_min} → ${win.date_max})</span>` +
      `<span>${fmtNum(k.total_work_orders)} Work Orders · ${fmtNum(k.total_dispatches)} Dispatches · ${fmtNum(k.total_revenue_km)} Revenue km</span>`;

    const cards = [
      {
        label: "Vehicle Readiness Rate",
        val: fmtPct(k.readiness_rate_pct),
        sub: `Pre-shift: ${fmtPct(k.pre_shift_ready_pct, 1)}`,
        ok: k.readiness_rate_pct >= t.readiness_rate_pct,
        badge: `Tgt ≥ ${t.readiness_rate_pct}%`,
      },
      {
        label: "Corrective repair time",
        val: `${k.corrective_mttr_hrs.toFixed(2)} h`,
        sub: `P50 ${k.corrective_mttr_p50_hrs.toFixed(2)}h · P90 ${k.corrective_mttr_p90_hrs.toFixed(1)}h`,
        ok: k.corrective_mttr_hrs <= t.corrective_mttr_hrs,
        badge: `Tgt ≤ ${t.corrective_mttr_hrs}h`,
      },
      {
        label: "Fleet Utilization (18h)",
        val: fmtPct(k.fleet_utilization_pct),
        sub: `Ready-fleet: ${fmtPct(k.ready_fleet_utilization_pct, 1)}`,
        ok: k.fleet_utilization_pct >= t.fleet_utilization_pct,
        badge: `Tgt ≥ ${t.fleet_utilization_pct}%`,
      },
      {
        label: "Maintenance TAT (All)",
        val: `${k.maint_tat_hrs.toFixed(2)} h`,
        sub: `PCE: ${fmtPct(k.pce_pct, 1)} · NVA: ${fmtPct(k.nva_pct, 1)}`,
        ok: k.maint_tat_hrs <= t.maint_tat_hrs,
        badge: `Tgt ≤ ${t.maint_tat_hrs}h`,
      },
      {
        label: "Vehicle Downtime",
        val: `${fmtPct(k.downtime_pct)}`,
        sub: `${fmtNum(k.total_downtime_hrs, 0)} h (${k.downtime_hrs_per_vehicle_month.toFixed(1)}h/AV/mo)`,
        ok: k.downtime_pct <= t.downtime_pct,
        badge: `Tgt ≤ ${t.downtime_pct}%`,
      },
      {
        label: "On-Time Dispatch Rate",
        val: fmtPct(k.ontime_dispatch_pct),
        sub: `Late ${fmtPct(k.late_dispatch_pct, 1)} · Missed ${fmtPct(k.missed_dispatch_pct, 1)}`,
        ok: k.ontime_dispatch_pct >= t.ontime_dispatch_pct,
        badge: `Tgt ≥ ${t.ontime_dispatch_pct}%`,
      },
      state.depot === "ALL"
        ? {
            label: "Depot Readiness Spread",
            val: `${k.depot_readiness_spread_pp.toFixed(2)} pp`,
            sub: `${k.best_depot_id} vs. ${k.worst_depot_id}`,
            ok: k.depot_readiness_spread_pp <= 5.0,
            badge: `Score Δ ${k.depot_score_spread}`,
          }
        : {
            label: "Peer Score",
            val: `${k.composite_score.toFixed(1)}`,
            sub: `Rank #${k.rank} of ${DATA.meta.depot_count} (${k.tier})`,
            ok: k.composite_score >= 65,
            badge: `${k.maintenance_bays} bays · ${k.dc_fast_chargers} chg`,
          },
    ];

    document.getElementById("exec-kpi-grid").innerHTML = cards
      .map(
        (c) => `
        <div class="kpi-card ${c.ok ? "" : "status-warn"}">
          <div class="kpi-label">${c.label}</div>
          <div class="kpi-value">${c.val}</div>
          <div class="kpi-sub">
            <span>${c.sub}</span>
            <span class="${c.ok ? "badge-ok" : "badge-warn"}">${c.badge}</span>
          </div>
        </div>`
      )
      .join("");

    renderWeeklyTrend();
    renderStateAllocation();
    renderHardwareGenPanel();
  }

  function renderWeeklyTrend() {
    const t = DATA.targets;
    const allWeeks = DATA.weekly_trends.ALL;
    const traces = [];
    const shapes = [];

    if (state.trendMode === "all_depots") {
      Object.keys(DATA.weekly_trends.by_depot).forEach((did) => {
        const s = DATA.weekly_trends.by_depot[did];
        traces.push({
          x: s.weeks,
          y: s.readiness_pct,
          name: did,
          mode: "lines+markers",
          line: { color: DEPOT_COLORS[did] || "#475569", width: state.depot === did ? 3.5 : 2 },
          marker: { size: 4 },
        });
      });
      shapes.push({
        type: "line",
        xref: "paper",
        x0: 0,
        x1: 1,
        y0: t.readiness_rate_pct,
        y1: t.readiness_rate_pct,
        line: { color: "#0f172a", width: 1.2, dash: "dash" },
      });
    } else {
      const s = state.depot === "ALL" ? allWeeks : DATA.weekly_trends.by_depot[state.depot];
      traces.push(
        {
          x: s.weeks,
          y: s.readiness_pct,
          name: "Readiness Rate %",
          mode: "lines+markers",
          line: { color: "#0f766e", width: 2.8 },
          marker: { size: 5 },
        },
        {
          x: s.weeks,
          y: s.utilization_pct,
          name: "Fleet Utilization % (18h)",
          mode: "lines+markers",
          line: { color: "#2563eb", width: 2.4 },
          marker: { size: 5 },
        },
        {
          x: s.weeks,
          y: s.ontime_dispatch_pct,
          name: "On-Time Dispatch %",
          mode: "lines",
          line: { color: "#7c3aed", width: 1.9, dash: "dot" },
        }
      );
      shapes.push(
        {
          type: "rect",
          xref: "x",
          yref: "paper",
          x0: "2026-07-31",
          x1: "2026-09-29",
          y0: 0,
          y1: 1,
          fillcolor: "#fef3c7",
          opacity: 0.35,
          line: { width: 0 },
          layer: "below",
        },
        {
          type: "line",
          xref: "paper",
          x0: 0,
          x1: 1,
          y0: t.readiness_rate_pct,
          y1: t.readiness_rate_pct,
          line: { color: "#0f766e", width: 1.1, dash: "dash" },
        }
      );
    }

    Plotly.newPlot(
      "chart-weekly-trend",
      traces,
      {
        ...BASE_LAYOUT,
        margin: { t: 22, r: 22, b: 48, l: 52 },
        yaxis: { title: "Percentage (%)", gridcolor: "#e2e8f0" },
        xaxis: { gridcolor: "#f1f5f9" },
        legend: { orientation: "h", y: 1.13, x: 0 },
        shapes,
        annotations:
          state.trendMode === "focus"
            ? [{ x: "2026-08-30", y: 0.96, yref: "paper", text: "SFO/SEA Sensor Wave → OTA Fix", showarrow: false, font: { size: 10.5, color: "#92400e" } }]
            : [],
      },
      PLOT_CFG
    );
  }

  function renderStateAllocation() {
    const s = state.depot === "ALL" ? DATA.weekly_trends.ALL : DATA.weekly_trends.by_depot[state.depot];
    const traces = [
      { x: s.weeks, y: s.active_hrs_day, name: "Active Service", stackgroup: "one", line: { width: 0.5, color: "#0f766e" }, fillcolor: "rgba(15,118,110,0.88)" },
      { x: s.weeks, y: s.idle_ready_hrs_day, name: "Idle-Ready", stackgroup: "one", line: { width: 0.5, color: "#14b8a6" }, fillcolor: "rgba(94,234,212,0.82)" },
      { x: s.weeks, y: s.charging_hrs_day, name: "Charging", stackgroup: "one", line: { width: 0.5, color: "#0284c7" }, fillcolor: "rgba(2,132,199,0.80)" },
      { x: s.weeks, y: s.pm_hrs_day, name: "Scheduled PM", stackgroup: "one", line: { width: 0.5, color: "#d97706" }, fillcolor: "rgba(217,119,6,0.85)" },
      { x: s.weeks, y: s.unsched_dt_hrs_day, name: "Unsched Downtime", stackgroup: "one", line: { width: 0.5, color: "#dc2626" }, fillcolor: "rgba(220,38,38,0.85)" },
    ];
    Plotly.newPlot(
      "chart-state-alloc",
      traces,
      {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 16, b: 48, l: 52 },
        yaxis: { title: "Hours / AV-Day (24.0h)", range: [0, 24.4], gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: -0.22, x: 0 },
      },
      PLOT_CFG
    );
  }

  function renderHardwareGenPanel() {
    const hw = DATA.hardware_gen;
    const rows = hw.comparison
      .map(
        (g) => `
        <tr>
          <td><strong>${g.hardware_gen}</strong></td>
          <td>${g.vehicle_count}</td>
          <td>${fmtPct(g.readiness_rate_pct)}</td>
          <td>${fmtPct(g.downtime_pct)}</td>
          <td>${g.faults_per_1k_km.toFixed(2)}</td>
          <td>${g.corrective_mttr_hrs.toFixed(2)} h</td>
          <td>${fmtPct(g.ontime_dispatch_pct)}</td>
        </tr>`
      )
      .join("");
    const tt = hw.gen_mttr_ttest;
    const bv = hw.best_vs_worst_readiness_ttest;
    document.getElementById("hw-gen-panel").innerHTML = `
      <table class="hw-table">
        <thead>
          <tr>
            <th>Hardware</th><th>AVs</th><th>Readiness</th><th>Downtime</th>
            <th>Faults / 1k km</th><th>MTTR</th><th>On-Time</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="hw-callout">
        <strong>Statistical Significance (Full 180 Days):</strong><br/>
        • <strong>Gen-3.1 vs. Gen-3.2 Corrective repair time:</strong> Δ = <code>+${tt.diff_hrs.toFixed(2)} h</code> (Welch's <em>t</em> = ${tt.t_stat.toFixed(2)}, <em>p</em> = ${tt.p_value.toExponential(2)}).<br/>
        • <strong>Best vs. Worst Depot Readiness:</strong> <code>${bv.best_depot}</code> (${bv.best_pct.toFixed(2)}%) vs. <code>${bv.worst_depot}</code> (${bv.worst_pct.toFixed(2)}%) — spread <strong>${bv.spread_pp.toFixed(2)} pp</strong> (Welch's <em>t</em> = ${bv.t_stat.toFixed(2)}, <em>p</em> &lt; 0.001).
      </div>
    `;
  }

  // ---------- TAB 2: DEPOT PERFORMANCE ----------
  function renderDepots() {
    renderDepotTable();
    const win = getWindowObj();
    const depots = win.depot_scorecard;
    document.getElementById("depot-spread-pill").textContent =
      `Peer score spread ${win.network.kpis.depot_score_spread.toFixed(1)} pts`;

    // Normalized Depot KPI Heatmap
    const normKeys = ["Readiness", "MTTR", "Utilization", "TAT", "Low Downtime", "On-Time Dispatch"];
    const actualKeys = [
      ["readiness_rate_pct", "%"],
      ["corrective_mttr_hrs", "h"],
      ["fleet_utilization_pct", "%"],
      ["maint_tat_hrs", "h"],
      ["downtime_pct", "%"],
      ["ontime_dispatch_pct", "%"],
    ];
    const z = depots.map((d) => normKeys.map((k) => d.norm_scores[k]));
    const text = depots.map((d) =>
      actualKeys.map(([k, u]) => `${Number(d[k]).toFixed(u === "h" ? 2 : 1)}${u}`)
    );
    Plotly.newPlot(
      "chart-depot-heatmap",
      [
        {
          type: "heatmap",
          z,
          x: ["Readiness", "MTTR", "Util. %", "TAT", "Downtime", "On-Time"],
          y: depots.map((d) => d.depot_id),
          text,
          texttemplate: "%{text}",
          textfont: { size: 12, color: "#0f172a" },
          colorscale: RDYLGN_SCALE,
          zmin: 0,
          zmax: 100,
          showscale: false,
          xgap: 3,
          ygap: 3,
        },
      ],
      { ...BASE_LAYOUT, margin: { t: 18, r: 16, b: 40, l: 70 }, yaxis: { autorange: "reversed" } },
      PLOT_CFG
    );

    // Radar chart: leader vs worst vs selected
    const leader = depots[0];
    const worst = depots[depots.length - 1];
    const rAxes = [...normKeys, normKeys[0]];
    const radarTraces = [
      {
        type: "scatterpolar",
        r: [...normKeys.map((k) => leader.norm_scores[k]), leader.norm_scores[normKeys[0]]],
        theta: rAxes,
        fill: "toself",
        name: `${leader.depot_id} (Leader)`,
        line: { color: "#0f766e", width: 2.2 },
        fillcolor: "rgba(15,118,110,0.16)",
      },
      {
        type: "scatterpolar",
        r: [...normKeys.map((k) => worst.norm_scores[k]), worst.norm_scores[normKeys[0]]],
        theta: rAxes,
        fill: "toself",
        name: `${worst.depot_id} (Lowest)`,
        line: { color: "#dc2626", width: 2.0 },
        fillcolor: "rgba(220,38,38,0.12)",
      },
    ];
    if (state.depot !== "ALL" && state.depot !== leader.depot_id && state.depot !== worst.depot_id) {
      const sel = win.by_depot[state.depot].kpis;
      radarTraces.push({
        type: "scatterpolar",
        r: [...normKeys.map((k) => sel.norm_scores[k]), sel.norm_scores[normKeys[0]]],
        theta: rAxes,
        fill: "toself",
        name: `${sel.depot_id} (Selected)`,
        line: { color: "#2563eb", width: 2.2, dash: "dash" },
        fillcolor: "rgba(37,99,235,0.12)",
      });
    }
    Plotly.newPlot(
      "chart-depot-radar",
      radarTraces,
      {
        ...BASE_LAYOUT,
        margin: { t: 22, r: 36, b: 36, l: 36 },
        polar: { radialaxis: { visible: true, range: [0, 100], tickfont: { size: 9 } } },
        legend: { orientation: "h", y: -0.14, x: 0.05 },
      },
      PLOT_CFG
    );

    // Bay saturation vs TAT scatter
    Plotly.newPlot(
      "chart-bay-scatter",
      [
        {
          x: depots.map((d) => d.bay_saturation_pct),
          y: depots.map((d) => d.maint_tat_hrs),
          text: depots.map((d) => d.depot_id),
          mode: "markers+text",
          textposition: "top center",
          marker: {
            size: depots.map((d) => Math.max(14, Math.sqrt(d.total_work_orders) * 0.9)),
            color: depots.map((d) => DEPOT_COLORS[d.depot_id]),
            opacity: 0.85,
            line: { color: "#ffffff", width: 1.5 },
          },
          hovertemplate: "<b>%{text}</b><br>Bay Saturation: %{x:.1f}%<br>Maint TAT: %{y:.2f}h<extra></extra>",
        },
      ],
      {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 22, b: 44, l: 52 },
        xaxis: { title: "Bay Saturation (%)", gridcolor: "#e2e8f0" },
        yaxis: { title: "Maintenance TAT (h)", gridcolor: "#e2e8f0" },
      },
      PLOT_CFG
    );

    // Charger saturation vs On-Time Dispatch scatter
    Plotly.newPlot(
      "chart-charger-scatter",
      [
        {
          x: depots.map((d) => d.charger_saturation_pct),
          y: depots.map((d) => d.ontime_dispatch_pct),
          text: depots.map((d) => d.depot_id),
          mode: "markers+text",
          textposition: "top center",
          marker: {
            size: depots.map((d) => Math.max(14, Math.sqrt(d.total_dispatches) * 0.28)),
            color: depots.map((d) => DEPOT_COLORS[d.depot_id]),
            opacity: 0.85,
            line: { color: "#ffffff", width: 1.5 },
          },
          hovertemplate: "<b>%{text}</b><br>Charger Saturation: %{x:.1f}%<br>On-Time Dispatch: %{y:.2f}%<extra></extra>",
        },
      ],
      {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 22, b: 44, l: 52 },
        xaxis: { title: "DC Charger Saturation (%)", gridcolor: "#e2e8f0" },
        yaxis: { title: "On-Time Dispatch (%)", gridcolor: "#e2e8f0" },
      },
      PLOT_CFG
    );
  }

  function renderDepotTable() {
    const depots = [...getWindowObj().depot_scorecard];
    const col = state.sortCol;
    depots.sort((a, b) => {
      const va = a[col];
      const vb = b[col];
      if (typeof va === "string") return state.sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
      return state.sortAsc ? va - vb : vb - va;
    });

    document.getElementById("depot-scorecard-tbody").innerHTML = depots
      .map((d) => {
        const tierCls = d.tier === "Leading" ? "tier-leading" : d.tier === "On Track" ? "tier-track" : "tier-action";
        const selCls = state.depot === d.depot_id ? "selected-row" : "";
        return `
          <tr class="${selCls}">
            <td>#${d.rank}</td>
            <td><strong>${d.depot_id}</strong> <span style="color:#64748b;font-size:11px;">${d.city}</span></td>
            <td>${d.vehicle_count}</td>
            <td><strong>${fmtPct(d.readiness_rate_pct)}</strong></td>
            <td>${d.corrective_mttr_hrs.toFixed(2)}</td>
            <td>${fmtPct(d.fleet_utilization_pct)}</td>
            <td>${d.maint_tat_hrs.toFixed(2)}</td>
            <td>${fmtPct(d.downtime_pct)}</td>
            <td>${fmtPct(d.ontime_dispatch_pct)}</td>
            <td>${fmtPct(d.pce_pct, 1)}</td>
            <td><strong>${d.composite_score.toFixed(1)}</strong></td>
            <td>${d.target_score.toFixed(2)}</td>
            <td><span class="tier-pill ${tierCls}">${d.tier}</span></td>
          </tr>`;
      })
      .join("");
  }

  // ---------- TAB 3: MAINTENANCE, MTTR & TAT ----------
  function renderMaintenance() {
    const win = getWindowObj();
    const slice = getScopedSlice();
    const stages = slice.stages;
    document.getElementById("pill-pce").textContent =
      `PCE ${fmtPct(slice.kpis.pce_pct, 1)} · NVA ${fmtPct(slice.kpis.nva_pct, 1)}`;

    // Build clickable 5-stage SVG workflow swimlane
    const boxW = 195;
    const gap = 36;
    const svgW = stages.length * boxW + (stages.length - 1) * gap + 40;
    const svgH = 148;
    let svg = `<svg viewBox="0 0 ${svgW} ${svgH}" width="100%" style="max-width:${svgW}px;display:block;margin:0 auto;">`;
    svg += `<defs><marker id="arrowHead" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#64748b"/></marker></defs>`;

    stages.forEach((st, i) => {
      const x = 20 + i * (boxW + gap);
      const y = 18;
      const isNva = st.classification === "NVA Wait";
      const isSel = state.selectedStageKey === st.key;
      const fill = isNva ? "#fef2f2" : "#f0fdfa";
      const stroke = isSel ? "#0f172a" : isNva ? "#dc2626" : "#0f766e";
      const badgeBg = isNva ? "#fee2e2" : "#ccfbf1";
      const badgeFg = isNva ? "#991b1b" : "#0f766e";

      svg += `
        <g class="swim-stage" data-stage-key="${st.key}">
          <rect class="stage-box" x="${x}" y="${y}" width="${boxW}" height="106" rx="10" fill="${fill}" stroke="${stroke}" stroke-width="${isSel ? 2.6 : 1.4}" />
          <rect x="${x + 12}" y="${y + 10}" width="72" height="19" rx="9" fill="${badgeBg}" />
          <text x="${x + 48}" y="${y + 23}" text-anchor="middle" font-size="9.5" font-weight="700" fill="${badgeFg}">${isNva ? "NVA WAIT" : "ACTIVE"}</text>
          <text x="${x + 12}" y="${y + 46}" font-size="11.5" font-weight="700" fill="#0f172a">${st.label.replace(" & ", " / ")}</text>
          <text x="${x + 12}" y="${y + 72}" font-size="20" font-weight="800" fill="#0f172a">${st.mean_hrs.toFixed(2)}h</text>
          <text x="${x + 12}" y="${y + 92}" font-size="10.5" fill="#475569">${st.share_of_tat_pct.toFixed(1)}% of TAT · P90 ${st.p90_hrs.toFixed(1)}h</text>
        </g>`;
      if (i < stages.length - 1) {
        const ax1 = x + boxW + 4;
        const ax2 = x + boxW + gap - 6;
        svg += `<line x1="${ax1}" y1="71" x2="${ax2}" y2="71" stroke="#64748b" stroke-width="2" marker-end="url(#arrowHead)" />`;
      }
    });
    svg += "</svg>";
    const svgWrap = document.getElementById("maint-swimlane-svg");
    svgWrap.innerHTML = svg;
    svgWrap.querySelectorAll(".swim-stage").forEach((g) => {
      g.addEventListener("click", () => {
        state.selectedStageKey = g.dataset.stageKey;
        renderMaintenance();
      });
    });

    const selStage = stages.find((s) => s.key === state.selectedStageKey) || stages[0];
    document.getElementById("stage-inspector").innerHTML = `
      <div class="insp-item"><div class="insp-k">Selected Stage</div><div class="insp-v" style="font-size:14.5px;">${selStage.label}</div></div>
      <div class="insp-item"><div class="insp-k">Classification</div><div class="insp-v" style="font-size:14.5px;color:${selStage.classification === "NVA Wait" ? "#dc2626" : "#0f766e"};">${selStage.classification}</div></div>
      <div class="insp-item"><div class="insp-k">Mean (All WOs)</div><div class="insp-v">${selStage.mean_hrs.toFixed(2)} h</div></div>
      <div class="insp-item"><div class="insp-k">Median / P90</div><div class="insp-v">${selStage.p50_hrs.toFixed(2)} / ${selStage.p90_hrs.toFixed(2)} h</div></div>
      <div class="insp-item"><div class="insp-k">Corrective Mean</div><div class="insp-v">${selStage.corrective_mean_hrs.toFixed(2)} h</div></div>
      <div class="insp-item"><div class="insp-k">Total Stage Hours</div><div class="insp-v">${fmtNum(selStage.total_hrs, 0)} h</div></div>
    `;

    // Stacked Corrective repair time by depot
    const depots = win.depot_scorecard;
    const depotIds = depots.map((d) => d.depot_id);
    const stageMeta = [
      ["intake_queue_hrs", "Intake Queue (NVA)", "#f59e0b"],
      ["diagnostics_hrs", "Diagnostics", "#2563eb"],
      ["parts_wait_hrs", "Parts Wait (NVA)", "#dc2626"],
      ["active_repair_hrs", "Active Repair", "#0f766e"],
      ["calibration_qa_hrs", "Sensor Calib & QA", "#7c3aed"],
    ];
    const barTraces = stageMeta.map(([key, label, color]) => ({
      type: "bar",
      orientation: "h",
      name: label,
      y: depotIds,
      x: depotIds.map((did) => win.by_depot[did].stages.find((s) => s.key === key).corrective_mean_hrs),
      marker: { color },
    }));
    Plotly.newPlot(
      "chart-mttr-stages",
      barTraces,
      {
        ...BASE_LAYOUT,
        barmode: "stack",
        margin: { t: 22, r: 22, b: 64, l: 70 },
        yaxis: { autorange: "reversed" },
        xaxis: { title: "Mean Hours per Corrective Work Order", gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: -0.26, x: 0 },
        shapes: [
          {
            type: "line",
            yref: "paper",
            y0: 0,
            y1: 1,
            x0: DATA.targets.corrective_mttr_hrs,
            x1: DATA.targets.corrective_mttr_hrs,
            line: { color: "#0f172a", width: 1.5, dash: "dash" },
          },
        ],
      },
      PLOT_CFG
    );

    // P50 vs Mean vs P90 grouped bar
    Plotly.newPlot(
      "chart-mttr-tail",
      [
        { type: "bar", orientation: "h", name: "Median (P50)", y: depotIds, x: depots.map((d) => d.corrective_mttr_p50_hrs), marker: { color: "#5eead4" } },
        { type: "bar", orientation: "h", name: "Mean MTTR", y: depotIds, x: depots.map((d) => d.corrective_mttr_hrs), marker: { color: "#0f766e" } },
        { type: "bar", orientation: "h", name: "Tail (P90)", y: depotIds, x: depots.map((d) => d.corrective_mttr_p90_hrs), marker: { color: "#dc2626" } },
      ],
      {
        ...BASE_LAYOUT,
        barmode: "group",
        margin: { t: 22, r: 22, b: 56, l: 70 },
        yaxis: { autorange: "reversed" },
        xaxis: { title: "Hours per Corrective Work Order", gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: -0.22, x: 0 },
      },
      PLOT_CFG
    );
  }

  // ---------- TAB 4: DOWNTIME & ON-TIME DISPATCH ----------
  function renderDispatch() {
    const win = getWindowObj();
    const slice = getScopedSlice();
    const pareto = slice.pareto;

    const shortLabel = (s) =>
      s
        .replace("Sensor & Calibration (LiDAR/Camera/Radar)", "Sensor &\nCalib")
        .replace("Compute & AV Stack Software", "Compute &\nAV Stack")
        .replace("HV Battery & Charging / Thermal", "HV Battery &\nThermal")
        .replace("Chassis, Brakes & Tires", "Chassis &\nBrakes")
        .replace("Doors, Cabin & Cleaning", "Doors &\nCabin")
        .replace("Connectivity & Teleoperations", "Teleops &\nComms")
        .replace("Scheduled Preventive Maintenance (PM)", "Scheduled\nPM");

    Plotly.newPlot(
      "chart-pareto-subsystems",
      [
        {
          type: "bar",
          x: pareto.map((p) => shortLabel(p.subsystem)),
          y: pareto.map((p) => p.total_downtime_hrs),
          name: "Downtime (h)",
          marker: { color: pareto.map((p) => (p.work_order_type === "Scheduled PM" ? "#d97706" : "#0f766e")) },
          hovertemplate: "<b>%{x}</b><br>%{y:,.1f} hrs<extra></extra>",
        },
        {
          type: "scatter",
          mode: "lines+markers",
          x: pareto.map((p) => shortLabel(p.subsystem)),
          y: pareto.map((p) => p.cum_share_pct),
          yaxis: "y2",
          name: "Cumulative %",
          line: { color: "#dc2626", width: 2.2 },
          marker: { size: 5 },
        },
      ],
      {
        ...BASE_LAYOUT,
        margin: { t: 20, r: 52, b: 56, l: 62 },
        yaxis: { title: "Downtime Hours", gridcolor: "#e2e8f0" },
        yaxis2: { title: "Cumulative %", overlaying: "y", side: "right", range: [0, 108] },
        legend: { orientation: "h", y: 1.12, x: 0 },
      },
      PLOT_CFG
    );

    const depots = win.depot_scorecard;
    const depotIds = depots.map((d) => d.depot_id);
    Plotly.newPlot(
      "chart-downtime-split",
      [
        { type: "bar", orientation: "h", name: "Unscheduled Corrective", y: depotIds, x: depots.map((d) => d.unscheduled_downtime_pct), marker: { color: "#dc2626" } },
        { type: "bar", orientation: "h", name: "Scheduled PM", y: depotIds, x: depots.map((d) => d.scheduled_pm_pct), marker: { color: "#d97706" } },
      ],
      {
        ...BASE_LAYOUT,
        barmode: "stack",
        margin: { t: 20, r: 22, b: 54, l: 70 },
        yaxis: { autorange: "reversed" },
        xaxis: { title: "% of Total 24h Vehicle-Hours", gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: -0.22, x: 0 },
        shapes: [
          {
            type: "line",
            yref: "paper",
            y0: 0,
            y1: 1,
            x0: DATA.targets.downtime_pct,
            x1: DATA.targets.downtime_pct,
            line: { color: "#0f172a", width: 1.4, dash: "dash" },
          },
        ],
      },
      PLOT_CFG
    );

    const hm = win.shift_depot_heatmap;
    Plotly.newPlot(
      "chart-shift-heatmap",
      [
        {
          type: "heatmap",
          z: hm.values,
          x: hm.depots,
          y: hm.shifts.map((s) => s.split(" (")[0]),
          text: hm.values.map((row) => row.map((v) => `${v.toFixed(1)}%`)),
          texttemplate: "%{text}",
          colorscale: RDYLGN_SCALE,
          zmin: 78,
          zmax: 97,
          xgap: 3,
          ygap: 3,
          showscale: true,
          colorbar: { title: "OTD %", thickness: 14 },
        },
      ],
      { ...BASE_LAYOUT, margin: { t: 18, r: 20, b: 42, l: 105 }, yaxis: { autorange: "reversed" } },
      PLOT_CFG
    );

    const rc = win.root_causes_by_depot;
    const causeTraces = rc.causes.map((cause) => ({
      type: "bar",
      orientation: "h",
      name: cause,
      y: rc.depots,
      x: rc.rows.map((r) => r.shares_pct[cause]),
      marker: { color: CAUSE_COLORS[cause] || "#64748b" },
    }));
    Plotly.newPlot(
      "chart-dispatch-causes",
      causeTraces,
      {
        ...BASE_LAYOUT,
        barmode: "stack",
        margin: { t: 18, r: 20, b: 78, l: 70 },
        yaxis: { autorange: "reversed" },
        xaxis: { title: "Share of Late / Missed Dispatches (%)", range: [0, 100], gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: -0.32, x: 0, font: { size: 10.5 } },
      },
      PLOT_CFG
    );
  }

  // ---------- TAB 5: OPTIMIZATION & WHAT-IF SIMULATOR ----------
  function evaluateSimulator(pi, cd, ff, ds, scope) {
    const sim = DATA.simulator;
    const targetSet = new Set(scope === "lagging" ? sim.lagging_depot_ids : Object.keys(sim.depot_params));
    const minRet = sim.min_diag_calib_retention;

    let totHours = 0, totReadyBase = 0, totReadyNew = 0, totDtBase = 0, totDtNew = 0;
    let totCCountBase = 0, totCCountNew = 0, totCTatBase = 0, totCTatNew = 0;
    let totDsp = 0, totOtBase = 0, totOtNew = 0;
    const perDepot = [];

    Object.keys(sim.depot_params).forEach((did) => {
      const p = sim.depot_params[did];
      const apply = targetSet.has(did);
      const piR = apply ? pi : 0;
      const cdR = apply ? Math.min(cd, 1 - minRet) : 0;
      const ffR = apply ? ff : 0;
      const dsR = apply ? ds : 0;

      const cSurv = 1 - ffR;
      const cCountNew = p.c_count * cSurv;
      const cTatBase = p.c_intake + p.c_parts + p.c_diag + p.c_calib + p.c_repair;
      const cTatNew = ((p.c_intake + p.c_parts) * (1 - piR) + (p.c_diag + p.c_calib) * (1 - cdR) + p.c_repair) * cSurv;

      const pTatBase = p.p_intake + p.p_parts + p.p_diag + p.p_calib + p.p_repair;
      const pTatNew = (p.p_intake + p.p_parts) * (1 - piR) + (p.p_diag + p.p_calib) * (1 - cdR) + p.p_repair;

      const cRatio = cTatBase > 0 ? cTatNew / cTatBase : 1;
      const pRatio = pTatBase > 0 ? pTatNew / pTatBase : 1;

      const dtBase = p.unsched_dt_hrs + p.pm_dt_hrs;
      const dtNew = p.unsched_dt_hrs * cRatio + p.pm_dt_hrs * pRatio;
      const hrsRec = Math.max(0, dtBase - dtNew);
      const readyNew = Math.min(p.total_hours - dtNew, p.ready_hrs + hrsRec);

      const indirect = apply ? Math.min(0.65, (1 - cRatio) * 0.9) : 0;
      const otNew = Math.min(p.n_dsp, p.n_ontime + p.n_staging_fail * dsR + p.n_maint_fail * indirect);

      perDepot.push({
        depot_id: did,
        targeted: apply,
        readiness_base: (p.ready_hrs / p.total_hours) * 100,
        readiness_new: (readyNew / p.total_hours) * 100,
      });

      totHours += p.total_hours;
      totReadyBase += p.ready_hrs;
      totReadyNew += readyNew;
      totDtBase += dtBase;
      totDtNew += dtNew;
      totCCountBase += p.c_count;
      totCCountNew += cCountNew;
      totCTatBase += cTatBase;
      totCTatNew += cTatNew;
      totDsp += p.n_dsp;
      totOtBase += p.n_ontime;
      totOtNew += otNew;
    });

    function stepHrs(sPi, sCd, sFf) {
      let rec = 0;
      Object.keys(sim.depot_params).forEach((did) => {
        if (!targetSet.has(did)) return;
        const p = sim.depot_params[did];
        const cdEff = Math.min(sCd, 1 - minRet);
        const cB = p.c_intake + p.c_parts + p.c_diag + p.c_calib + p.c_repair;
        const cN = ((p.c_intake + p.c_parts) * (1 - sPi) + (p.c_diag + p.c_calib) * (1 - cdEff) + p.c_repair) * (1 - sFf);
        const pB = p.p_intake + p.p_parts + p.p_diag + p.p_calib + p.p_repair;
        const pN = (p.p_intake + p.p_parts) * (1 - sPi) + (p.p_diag + p.p_calib) * (1 - cdEff) + p.p_repair;
        const dtN = p.unsched_dt_hrs * (cB > 0 ? cN / cB : 1) + p.pm_dt_hrs * (pB > 0 ? pN / pB : 1);
        rec += Math.max(0, p.unsched_dt_hrs + p.pm_dt_hrs - dtN);
      });
      return rec;
    }

    const h1 = stepHrs(pi, 0, 0);
    const h2 = stepHrs(pi, cd, 0) - h1;
    const h3 = stepHrs(pi, cd, ff) - (h1 + h2);
    const dtRec = totDtBase - totDtNew;

    return {
      readinessBase: (totReadyBase / totHours) * 100,
      readinessNew: (totReadyNew / totHours) * 100,
      mttrBase: totCTatBase / totCCountBase,
      mttrNew: totCTatNew / totCCountNew,
      otdBase: (totOtBase / totDsp) * 100,
      otdNew: (totOtNew / totDsp) * 100,
      dtRecovered180d: dtRec,
      annualizedHrs: dtRec * (365 / sim.sim_days),
      equivAvs: dtRec / (sim.sim_days * 24.0),
      waterfall: [
        { label: "Parts & Intake Triage", hrs: h1 },
        { label: "Auto-Calib & Diagnostics", hrs: h2 },
        { label: "Predictive / OTA", hrs: h3 },
      ],
      perDepot,
    };
  }

  function renderSimulator() {
    const pi = Number(document.getElementById("sl-parts").value) / 100;
    const cd = Number(document.getElementById("sl-calib").value) / 100;
    const ff = Number(document.getElementById("sl-fault").value) / 100;
    const ds = Number(document.getElementById("sl-dispatch").value) / 100;

    document.getElementById("val-parts").textContent = `${Math.round(pi * 100)}%`;
    document.getElementById("val-calib").textContent = `${Math.round(cd * 100)}%`;
    document.getElementById("val-fault").textContent = `${Math.round(ff * 100)}%`;
    document.getElementById("val-dispatch").textContent = `${Math.round(ds * 100)}%`;

    const res = evaluateSimulator(pi, cd, ff, ds, state.simScope);
    const rDelta = res.readinessNew - res.readinessBase;
    const mDelta = res.mttrNew - res.mttrBase;
    const oDelta = res.otdNew - res.otdBase;
    const fmtSigned = (v, unit) => `${v > 0.005 ? "+" : ""}${Math.abs(v) < 0.005 ? (0).toFixed(2) : v.toFixed(2)}${unit}`;
    const rBadge = rDelta > 0.005 ? "badge-ok" : "badge-neutral";
    const mBadge = mDelta < -0.005 ? "badge-ok" : "badge-neutral";
    const oBadge = oDelta > 0.005 ? "badge-ok" : "badge-neutral";
    const aBadge = res.equivAvs > 0.05 ? "badge-ok" : "badge-neutral";
    const avSign = res.equivAvs > 0.05 ? "+" : "";

    document.getElementById("sim-kpi-grid").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Projected Readiness</div>
        <div class="kpi-value">${res.readinessNew.toFixed(2)}%</div>
        <div class="kpi-sub"><span>Base: ${res.readinessBase.toFixed(2)}%</span><span class="${rBadge}">${fmtSigned(rDelta, " pp")}</span></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Projected Corrective repair time</div>
        <div class="kpi-value">${res.mttrNew.toFixed(2)} h</div>
        <div class="kpi-sub"><span>Base: ${res.mttrBase.toFixed(2)} h</span><span class="${mBadge}">${fmtSigned(mDelta, " h")}</span></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Projected On-Time Dispatch</div>
        <div class="kpi-value">${res.otdNew.toFixed(2)}%</div>
        <div class="kpi-sub"><span>Base: ${res.otdBase.toFixed(2)}%</span><span class="${oBadge}">${fmtSigned(oDelta, " pp")}</span></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Annualized Hrs Unlocked</div>
        <div class="kpi-value">${fmtNum(res.annualizedHrs, 0)} h</div>
        <div class="kpi-sub"><span>180d: ${fmtNum(res.dtRecovered180d, 0)} h</span><span class="${aBadge}">${avSign}${res.equivAvs.toFixed(1)} AVs</span></div>
      </div>
    `;

    Plotly.newPlot(
      "chart-sim-waterfall",
      [
        {
          type: "waterfall",
          x: [...res.waterfall.map((w) => w.label), "Total Recovered"],
          measure: ["relative", "relative", "relative", "total"],
          y: [...res.waterfall.map((w) => w.hrs), 0],
          text: [...res.waterfall.map((w) => `+${fmtNum(w.hrs, 0)}h`), `${fmtNum(res.dtRecovered180d, 0)}h`],
          textposition: "outside",
          increasing: { marker: { color: "#0f766e" } },
          totals: { marker: { color: "#2563eb" } },
          connector: { line: { color: "#cbd5e1" } },
        },
      ],
      {
        ...BASE_LAYOUT,
        margin: { t: 24, r: 20, b: 56, l: 62 },
        yaxis: { title: "Recovered Fleet Hours (180d)", gridcolor: "#e2e8f0" },
      },
      PLOT_CFG
    );

    const dOrder = res.perDepot.sort((a, b) => b.readiness_new - a.readiness_new);
    Plotly.newPlot(
      "chart-sim-depots",
      [
        { type: "bar", name: "Baseline %", x: dOrder.map((d) => d.depot_id), y: dOrder.map((d) => d.readiness_base), marker: { color: "#cbd5e1" } },
        { type: "bar", name: "Simulated %", x: dOrder.map((d) => d.depot_id), y: dOrder.map((d) => d.readiness_new), marker: { color: dOrder.map((d) => (d.targeted ? "#0f766e" : "#94a3b8")) } },
      ],
      {
        ...BASE_LAYOUT,
        barmode: "group",
        margin: { t: 22, r: 20, b: 48, l: 54 },
        yaxis: { title: "Readiness Rate %", range: [76, 98], gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: 1.12, x: 0 },
        shapes: [
          {
            type: "line",
            xref: "paper",
            x0: 0,
            x1: 1,
            y0: DATA.targets.readiness_rate_pct,
            y1: DATA.targets.readiness_rate_pct,
            line: { color: "#dc2626", width: 1.2, dash: "dash" },
          },
        ],
      },
      PLOT_CFG
    );
  }

  // ---------- TAB 6: REAL CA REGULATORY BENCHMARK ----------
  function renderRegulatory() {
    const reg = DATA.regulatory_benchmark;
    if (!reg) return;
    const h = reg.headlines;
    const prov = reg.provenance;

    document.getElementById("reg-source-banner").innerHTML =
      `<span><strong>REAL PUBLIC DATA:</strong> ${prov.cpuc_citation} (${prov.cpuc_date_range}, ${prov.cpuc_months} mos) &amp; ${prov.dmv_source}</span>` +
      `<span>Tabs 1–5 use simulated depot ops; Tab 6 uses real regulatory filings.</span>`;

    document.getElementById("reg-cpuc-desc").textContent = prov.cpuc_scope_note;

    const yoyStr = h.cpuc_latest_yoy_pct !== null ? `+${h.cpuc_latest_yoy_pct.toFixed(1)}% YoY` : "";
    const kpiCards = [
      {
        label: "Zoox 2024 CA Test Miles",
        val: `${(h.zoox_2024_drivered_miles / 1e3).toFixed(1)}k mi`,
        sub: `Drivered public-road testing`,
        badge: `+${h.zoox_2024_drivered_yoy_pct.toFixed(1)}% YoY`,
      },
      {
        label: "Zoox 2024 Driverless Miles",
        val: `${(h.zoox_2024_driverless_miles / 1e3).toFixed(1)}k mi`,
        sub: `${h.zoox_2023_driverless_vehicles} → ${h.zoox_2024_driverless_vehicles} driverless AVs`,
        badge: `+${h.zoox_2024_driverless_yoy_pct.toFixed(0)}% YoY`,
      },
      {
        label: "2024 MPI (Zoox vs Waymo)",
        val: `${Math.round(h.zoox_2024_mpi).toLocaleString()} mi`,
        sub: `Waymo 2024: ${Math.round(h.waymo_2024_mpi).toLocaleString()} mi`,
        badge: "See caveat",
      },
      {
        label: `CPUC Latest (${h.cpuc_latest_month})`,
        val: `${(h.cpuc_latest_passenger_miles / 1e6).toFixed(2)}M mi`,
        sub: `${(h.cpuc_latest_passenger_km / 1e6).toFixed(2)}M passenger-km`,
        badge: yoyStr || (h.cpuc_scale_since_sep2023_x ? `${h.cpuc_scale_since_sep2023_x}× vs Sep '23` : `${h.cpuc_scale_since_aug2023_x}× vs Aug '23`),
      },
      {
        label: "CPUC Cumulative Total",
        val: `${(h.cpuc_cumulative_passenger_miles / 1e6).toFixed(1)}M mi`,
        sub: `${prov.cpuc_months} months (${prov.cpuc_date_range})`,
        badge: "Real CSV",
      },
    ];
    document.getElementById("reg-kpi-grid").innerHTML = kpiCards
      .map(
        (c) => `
        <div class="kpi-card">
          <div class="kpi-label">${c.label}</div>
          <div class="kpi-value">${c.val}</div>
          <div class="kpi-sub"><span>${c.sub}</span><span class="badge-ok">${c.badge}</span></div>
        </div>`
      )
      .join("");

    // DMV Table
    document.getElementById("reg-dmv-tbody").innerHTML = reg.dmv_annual
      .map(
        (r) => `
        <tr>
          <td><strong>${r.report_year}</strong></td>
          <td><strong>${r.operator_short}</strong></td>
          <td>${fmtNum(r.drivered_miles, 0)}</td>
          <td>${fmtNum(r.disengagements, 0)}</td>
          <td>${fmtNum(r.miles_per_disengagement, 0)}</td>
          <td>${fmtNum(r.driverless_miles, 0)}</td>
          <td>${fmtNum(r.driverless_vehicles, 0)}</td>
        </tr>`
      )
      .join("");

    document.getElementById("reg-dmv-caveat").innerHTML = `<strong>CA DMV Caveat:</strong> ${reg.dmv_caveat}`;

    // Operational bridge table
    document.getElementById("reg-bridge-tbody").innerHTML = reg.operational_bridge
      .map(
        (b) => `
        <tr>
          <td><strong>${b.regulatory_metric}</strong></td>
          <td>${b.real_signal}</td>
          <td><span class="pill pill-teal">${b.internal_depot_kpi}</span></td>
          <td>${b.depot_link}</td>
        </tr>`
      )
      .join("");

    renderRegCpucChart();
    renderRegDmvChart();
  }

  function renderRegCpucChart() {
    const reg = DATA.regulatory_benchmark;
    const cpuc = reg.cpuc_monthly;
    const isMiles = state.regCpucUnit === "miles";
    const yVals = isMiles ? cpuc.passenger_miles : cpuc.passenger_km;
    const yLabel = isMiles ? "Monthly Passenger-Miles" : "Monthly Passenger-Kilometers";

    Plotly.newPlot(
      "chart-reg-cpuc",
      [
        {
          x: cpuc.months,
          y: yVals,
          type: "scatter",
          mode: "lines+markers",
          name: yLabel,
          fill: state.regCpucScale === "linear" ? "tozeroy" : "none",
          fillcolor: "rgba(15,118,110,0.14)",
          line: { color: "#0f766e", width: 2.6 },
          marker: { size: 4.5, color: "#0f766e" },
          customdata: cpuc.carrier_mix_note,
          hovertemplate: `<b>%{x}</b><br>${yLabel}: %{y:,.0f}<br><i>%{customdata}</i><extra></extra>`,
        },
      ],
      {
        ...BASE_LAYOUT,
        margin: { t: 26, r: 24, b: 48, l: 72 },
        yaxis: { title: yLabel, type: state.regCpucScale, gridcolor: "#e2e8f0" },
        xaxis: { title: "Reporting Month", gridcolor: "#f1f5f9" },
        shapes: [
          {
            type: "line",
            xref: "x",
            yref: "paper",
            x0: "2023-08",
            x1: "2023-08",
            y0: 0,
            y1: 1,
            line: { color: "#475569", width: 1.3, dash: "dash" },
          },
        ],
        annotations: [
          {
            x: "2023-08",
            y: 0.94,
            yref: "paper",
            xanchor: "left",
            text: " Aug 2023: Unrestricted Driverless Commercial",
            showarrow: false,
            font: { size: 10.5, color: "#334155" },
          },
        ],
      },
      PLOT_CFG
    );
  }

  function renderRegDmvChart() {
    const s = DATA.regulatory_benchmark.dmv_series;
    const metric = state.regDmvMetric;
    let yZoox, yWaymo, yTitle;
    if (metric === "drivered") {
      yZoox = s.zoox_drivered_miles;
      yWaymo = s.waymo_drivered_miles;
      yTitle = "Drivered Testing Miles";
    } else if (metric === "driverless") {
      yZoox = s.zoox_driverless_miles;
      yWaymo = s.waymo_driverless_miles;
      yTitle = "Driverless Testing Miles";
    } else {
      yZoox = s.zoox_mpi;
      yWaymo = s.waymo_mpi;
      yTitle = "Miles Per Disengagement (MPI)";
    }

    Plotly.newPlot(
      "chart-reg-dmv",
      [
        {
          type: "bar",
          name: "Waymo LLC",
          x: s.years.map(String),
          y: yWaymo,
          marker: { color: "#2563eb" },
        },
        {
          type: "bar",
          name: "Zoox, Inc.",
          x: s.years.map(String),
          y: yZoox,
          marker: { color: "#0f766e" },
        },
      ],
      {
        ...BASE_LAYOUT,
        barmode: "group",
        margin: { t: 22, r: 18, b: 48, l: 70 },
        yaxis: { title: yTitle, gridcolor: "#e2e8f0" },
        legend: { orientation: "h", y: 1.12, x: 0 },
      },
      PLOT_CFG
    );
  }

  function renderLaunch() {
    const launch = DATA.launch, size = state.launchSize, audit = DATA.release_audit;
    const period = DATA.windows.last_30d;
    const text = (id, value) => { document.getElementById(id).textContent = value; };
    const money = v => "$" + fmtNum(v);
    const rows = launch.scenarios.filter(r => r.vehicles === size);
    const passing = launch.gates.filter(g => g.passes).length;
    const hold = passing !== launch.gates.length;
    text("launch-range", `AUS-01   /   Last 30 days   ·   ${period.date_min} – ${period.date_max}`);
    text("launch-title", hold ? "Hold Austin at 25 vehicles" : "Review Austin’s next expansion step");
    const gaps = launch.gates.filter(g => !g.passes).map(g => g.unit === "h" ? "repair time" : g.label.toLowerCase());
    text("launch-summary", hold ? `Resolve the gaps in ${gaps.join(" and ")} before moving to 35 or 50 vehicles.` :
      "Verify operational sign-off before authorizing the next step.");
    text("launch-result", `${passing} of ${launch.gates.length} criteria met`);
    document.getElementById("launch-gates").innerHTML = launch.gates.map(g => {
      const hours = g.unit === "h", diff = Math.abs(g.value - g.threshold);
      const direction = g.value >= g.threshold ? "above" : "below";
      return `<article class="launch-gate ${g.passes ? "pass" : "miss"}">
        <div><span>${g.unit === "h" ? "Mean corrective repair time" : g.label}</span><strong>${g.passes ? "Meets" : "Misses"}</strong></div>
        <b>${g.value.toFixed(hours ? 3 : 2)}${hours ? " h" : "%"}</b>
        <p>Target ${g.operator === ">=" ? "≥" : "≤"} ${g.threshold}${g.unit} · ${diff.toFixed(hours ? 3 : 2)} ${hours ? "h" : "pp"} ${direction}</p>
      </article>`;
    }).join("");
    const labels = rows.map(r => r.scenario.replace("current allocation","Current").replace("technician","Tech").replace("bay","Bay").replace("stock","Parts"));
    const val = rows.map(r => r.ontime_dispatch_pct);
    const axisMin = Math.floor(Math.min(...rows.map(r => r.dispatch_p10))) - 1;
    Plotly.react("launch-chart", [{
      x: val, y: labels, type: "scatter", mode: "markers", marker: {color: "#087e78", size: 9},
      error_x: {type:"data", symmetric:false, array: rows.map(r => r.dispatch_p90-r.ontime_dispatch_pct),
        arrayminus:rows.map(r => r.ontime_dispatch_pct-r.dispatch_p10), color:"#58b7ac", thickness:2, width:4},
      hovertemplate:"%{y}<br>%{x:.2f}% on time<extra></extra>"
    }], {
      ...BASE_LAYOUT, height:283, margin:{l:120,r:14,t:24,b:26},
      xaxis:{ticksuffix:"%", range:[axisMin,Math.max(91, Math.ceil(Math.max(...val))+1)], gridcolor:"#e1e9ee",fixedrange:true},
      yaxis:{autorange:"reversed", fixedrange:true, tickfont:{size:11},automargin:true},
      shapes:[{type:"line",xref:"x",x0:90,x1:90,yref:"paper",y0:0,y1:1,line:{color:"#bc531b",dash:"dot",width:2}}],
      annotations:[{xref:"x",x:90,xanchor:"right",yref:"paper",y:1.10,text:"90% gate",showarrow:false,font:{color:"#9c4717",size:11}}]
    }, PLOT_CFG);
    const best = rows.reduce((a,b) => a.ontime_dispatch_pct >= b.ontime_dispatch_pct ? a : b);
    const cheap = rows.filter(r => r.usd_per_hour !== null).sort((a,b) => a.usd_per_hour - b.usd_per_hour)[0];
    const winner = launch.least_cost[size];
    const describe = r => r.scenario.replace("technician", "extra staffing").replace("bay", "a dedicated bay").replace("stock", "additional parts").replaceAll(" + ", ", ");
    document.getElementById("launch-insight").innerHTML = `<span class="eyebrow">${size} vehicles · scenario results</span>
      <h3>${winner ? "Lowest qualifying cost · " + winner : "No option clears all three criteria reliably"}</h3>
      <p>The best mean dispatch rate is <strong>${best.ontime_dispatch_pct.toFixed(2)}%</strong> with ${describe(best)}. A plan must pass all three criteria in at least ${Math.ceil(.9 * launch.seed_count)} of ${launch.seed_count} replays.</p>
      ${cheap ? `<p>Lowest cost per recovered hour · <strong>${describe(cheap)} at $${cheap.usd_per_hour.toFixed(2)}</strong>. These are available service hours. Demand and revenue could be lower.</p>` : ""}`;
    document.getElementById("launch-table").innerHTML = rows.map((r,i) => `<tr><td>${labels[i]}</td>
      <td>${r.readiness_rate_pct.toFixed(2)}%</td><td>${r.corrective_mttr_hrs.toFixed(2)} h</td><td>${r.p90_repair_hrs.toFixed(2)} h</td>
      <td>${r.ontime_dispatch_pct.toFixed(2)}%</td><td>${r.missed.toFixed(1)}</td><td>${money(r.monthly_usd)}</td>
      <td>${fmtNum(r.recovered_hours,1)}</td><td>${r.usd_per_hour === null ? "—" : "$" + r.usd_per_hour.toFixed(2)}</td>
      <td>${r.passing_seeds} / ${launch.seed_count}</td></tr>`).join("");
    text("launch-method", `The replay samples full vehicle histories, replaces intake waits with a ${launch.intake_hours * 60}-minute check and queues work for ${launch.base_bays} dedicated bays and ${launch.base_techs} simultaneous technicians. Monthly assumptions are ${money(launch.costs.bay)} per additional bay, ${money(launch.costs.technician)} per additional staffed position across shifts and ${money(launch.costs.stock)} to cut parts waits by ${launch.stock_reduction * 100}%. Hours back measure less maintenance during 06:00–24:00 versus the current allocation at this size. A dash means no positive recovery. The replay has its own baseline. The three cards above use the original simulation.`);
    text("launch-audit", `Across ${fmtNum(DATA.meta.dispatch_log_count)} scheduled shifts in 180 days, ${fmtNum(audit.missed)} were missed and ${fmtNum(audit.conflicts)} departures occurred during maintenance. Dispatch has a five-minute grace period. Network target ${DATA.targets.ontime_dispatch_pct}% · Austin launch minimum 90%.`);
    text("launch-scores", `Austin over 180 days · ${launch.peer_score.toFixed(1)} / 100 relative to peers and ${launch.fixed_score.toFixed(2)} / 100 against fixed workbook targets. Only the three 30-day criteria govern expansion.`);
  }

  function renderAllActive() {
    document.querySelector(".topbar-controls").hidden = ["launch", "regulatory", "simulator"].includes(state.activeTab);
    if (state.activeTab === "launch") renderLaunch();
    else if (state.activeTab === "overview") renderOverview();
    else if (state.activeTab === "depots") renderDepots();
    else if (state.activeTab === "maintenance") renderMaintenance();
    else if (state.activeTab === "dispatch") renderDispatch();
    else if (state.activeTab === "simulator") renderSimulator();
    else if (state.activeTab === "regulatory") renderRegulatory();
  }

  // Boot
  initControls();
  renderAllActive();
})();
