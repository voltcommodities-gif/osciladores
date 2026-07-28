/* Painel por ação: abas RSI/Estocástico/MACD, gráficos Chart.js, tabelas. */
(function () {
  OSC.setupThemeButton(document.getElementById("themeBtn"));

  // ---- configuração das abas ----
  const TABS = [
    { id: "rsi",   label: "RSI",         variants: ["rsi_basic", "rsi_trend"],   osc: "rsi" },
    { id: "stoch", label: "Estocástico", variants: ["stoch_basic", "stoch_trend"], osc: "stoch" },
    { id: "macd",  label: "MACD",        variants: ["macd_signal", "macd_zero"], osc: "macd" },
  ];

  let D = null;                 // dados do ticker
  let DATES = [];
  let priceChart = null, oscChart = null;
  const state = { tab: "rsi", variant: {} };
  TABS.forEach((t) => (state.variant[t.id] = t.variants[0]));

  const params = new URLSearchParams(location.search);

  // ---- plugin de zonas sombreadas + linhas de referência ----
  const zonesPlugin = {
    id: "zones",
    beforeDatasetsDraw(chart) {
      const z = chart.$zones;
      if (!z) return;
      const { ctx, chartArea: a, scales: { y } } = chart;
      ctx.save();
      (z.bands || []).forEach((b) => {
        const y1 = y.getPixelForValue(b.from), y2 = y.getPixelForValue(b.to);
        ctx.fillStyle = b.color;
        ctx.fillRect(a.left, Math.min(y1, y2), a.right - a.left, Math.abs(y2 - y1));
      });
      (z.lines || []).forEach((ln) => {
        const yy = y.getPixelForValue(ln.y);
        ctx.beginPath(); ctx.moveTo(a.left, yy); ctx.lineTo(a.right, yy);
        ctx.strokeStyle = ln.color; ctx.lineWidth = 1;
        ctx.setLineDash(ln.dash || []); ctx.stroke(); ctx.setLineDash([]);
      });
      ctx.restore();
    },
  };
  Chart.register(zonesPlugin);

  // ---- carregamento ----
  fetch("data/index.json").then((r) => r.json()).then((idx) => {
    const sel = document.getElementById("tickerSel");
    sel.innerHTML = idx.tickers
      .map((t) => `<option value="${t.ticker}">${t.name}</option>`).join("");
    let ticker = params.get("t");
    if (!ticker || !idx.tickers.some((t) => t.ticker === ticker))
      ticker = idx.tickers[0].ticker;
    sel.value = ticker;
    sel.addEventListener("change", () => {
      const u = new URL(location.href);
      u.searchParams.set("t", sel.value);
      location.href = u.toString();
    });
    document.getElementById("foot").textContent =
      `Gerado em ${idx.generated} · período ${idx.start} a ${idx.end}.`;
    loadTicker(ticker);
  }).catch((e) => fail(e.message));

  function loadTicker(ticker) {
    fetch(`data/${encodeURIComponent(ticker)}.json`)
      .then((r) => { if (!r.ok) throw new Error("dados do ativo não encontrados"); return r.json(); })
      .then((data) => { D = data; DATES = data.series.dates; boot(); })
      .catch((e) => fail(e.message));
  }

  function fail(msg) {
    document.getElementById("stats").innerHTML =
      `<span class="muted">Erro ao carregar: ${msg}. Rode o pipeline (README).</span>`;
  }

  function boot() {
    document.title = `${D.name} — Osciladores`;
    renderStats();
    renderTabs();
    renderVariant();
    renderAll();
    document.addEventListener("themechange", () => { if (D) renderCharts(); });
  }

  // ---- cabeçalho de estatísticas ----
  function renderStats() {
    const bh = D.buy_hold;
    const el = document.getElementById("stats");
    el.innerHTML = `
      <div class="stat"><span class="k">Ativo</span><span class="v">${D.name}</span></div>
      <div class="stat"><span class="k">Último preço</span><span class="v">${D.last_price.toLocaleString("pt-BR")}</span></div>
      <div class="stat"><span class="k">Data</span><span class="v">${D.last_date}</span></div>
      <div class="stat"><span class="k">Buy &amp; Hold (período)</span>
        <span class="v ${bh.total_return >= 0 ? "pos" : "neg"}">${OSC.pct(bh.total_return)}</span></div>
    `;
  }

  // ---- abas ----
  function renderTabs() {
    const el = document.getElementById("tabs");
    el.innerHTML = TABS.map((t) =>
      `<button class="tab" role="tab" data-tab="${t.id}"
        aria-selected="${t.id === state.tab}">${t.label}</button>`).join("");
    el.querySelectorAll(".tab").forEach((b) =>
      b.addEventListener("click", () => {
        state.tab = b.dataset.tab;
        renderTabs(); renderVariant(); renderAll();
      }));
  }

  // ---- seletor de variante ----
  function renderVariant() {
    const tab = TABS.find((t) => t.id === state.tab);
    const el = document.getElementById("variantSel");
    el.innerHTML = tab.variants.map((v) =>
      `<button data-v="${v}" aria-pressed="${v === state.variant[tab.id]}">${D.strategies[v].label}</button>`
    ).join("");
    el.querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", () => {
        state.variant[tab.id] = b.dataset.v;
        renderVariant(); renderAll();
      }));
  }

  function renderAll() {
    document.getElementById("chartTitle").textContent =
      `Preço & sinais — ${activeStrat().label}`;
    renderCharts();
    renderMetrics();
    renderSignals();
  }

  const activeVariantKey = () => state.variant[state.tab];
  const activeStrat = () => D.strategies[activeVariantKey()];

  // mapeia data->índice para posicionar marcadores
  function dateIndex() {
    if (!D._di) { D._di = new Map(); DATES.forEach((d, i) => D._di.set(d, i)); }
    return D._di;
  }

  // ---- gráficos ----
  function renderCharts() {
    const c = {
      ink: OSC.cssVar("--ink"), ink2: OSC.cssVar("--ink-2"),
      grid: OSC.cssVar("--grid"), accent: OSC.cssVar("--accent"),
      buy: OSC.cssVar("--buy"), sell: OSC.cssVar("--sell"),
      muted: OSC.cssVar("--ink-muted"), zone: OSC.cssVar("--zone"),
      surface: OSC.cssVar("--surface"),
    };
    Chart.defaults.color = c.ink2;
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;

    const N = DATES.length;
    const di = dateIndex();
    const trades = activeStrat().trades;
    const buys = new Array(N).fill(null);
    const sells = new Array(N).fill(null);
    trades.forEach((t) => {
      const ei = di.get(t.entry_date), xi = di.get(t.exit_date);
      if (ei != null) buys[ei] = t.entry_price;
      if (xi != null) sells[xi] = t.exit_price;
    });

    const xAxis = {
      type: "category",
      ticks: { maxTicksLimit: 8, autoSkip: true, maxRotation: 0, color: c.ink2 },
      grid: { color: c.grid, drawTicks: false },
    };
    const baseOpts = (yOpts) => ({
      responsive: true, maintainAspectRatio: false,
      animation: false, spanGaps: true,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: true, labels: { boxWidth: 12, boxHeight: 12, usePointStyle: true } },
        tooltip: { callbacks: { title: (it) => DATES[it[0].dataIndex] } },
      },
      scales: { x: xAxis, y: Object.assign({ grid: { color: c.grid } }, yOpts) },
    });

    // ---------- gráfico de preço ----------
    if (priceChart) priceChart.destroy();
    priceChart = new Chart(document.getElementById("priceChart"), {
      type: "line",
      data: {
        labels: DATES,
        datasets: [
          { label: "Preço", data: D.series.price, borderColor: c.accent,
            borderWidth: 1.4, pointRadius: 0, tension: 0.05, order: 3 },
          { label: "SMA 200", data: D.series.sma200, borderColor: c.muted,
            borderWidth: 1.2, borderDash: [5, 4], pointRadius: 0, order: 2 },
          { label: "Compra", data: buys, borderColor: "transparent",
            backgroundColor: c.buy, pointStyle: "triangle", pointRadius: 7,
            pointHoverRadius: 9, showLine: false, order: 1 },
          { label: "Saída", data: sells, borderColor: "transparent",
            backgroundColor: c.sell, pointStyle: "triangle", rotation: 180,
            pointRadius: 7, pointHoverRadius: 9, showLine: false, order: 0 },
        ],
      },
      options: baseOpts({ position: "left" }),
    });

    // ---------- gráfico do oscilador ----------
    if (oscChart) oscChart.destroy();
    const tab = TABS.find((t) => t.id === state.tab);
    const S = D.series;
    let cfg;
    if (tab.osc === "rsi") {
      cfg = {
        type: "line",
        data: { labels: DATES, datasets: [
          { label: "RSI (14)", data: S.rsi, borderColor: c.accent,
            borderWidth: 1.3, pointRadius: 0 } ] },
        options: Object.assign(baseOpts({ min: 0, max: 100,
          ticks: { stepSize: 25 } }), {}),
      };
      cfg.$zones = { bands: [
          { from: 0, to: 30, color: c.zone }, { from: 70, to: 100, color: c.zone }],
        lines: [{ y: 30, color: c.buy, dash: [4, 3] }, { y: 70, color: c.sell, dash: [4, 3] }] };
    } else if (tab.osc === "stoch") {
      cfg = {
        type: "line",
        data: { labels: DATES, datasets: [
          { label: "%K", data: S.stoch_k, borderColor: c.accent, borderWidth: 1.3, pointRadius: 0 },
          { label: "%D", data: S.stoch_d, borderColor: c.sell, borderWidth: 1.1,
            borderDash: [4, 3], pointRadius: 0 } ] },
        options: baseOpts({ min: 0, max: 100, ticks: { stepSize: 25 } }),
      };
      cfg.$zones = { bands: [
          { from: 0, to: 20, color: c.zone }, { from: 80, to: 100, color: c.zone }],
        lines: [{ y: 20, color: c.buy, dash: [4, 3] }, { y: 80, color: c.sell, dash: [4, 3] }] };
    } else { // macd
      const histColors = S.macd_hist.map((v) =>
        v == null ? "transparent" : (v >= 0 ? c.buy : c.sell));
      cfg = {
        type: "bar",
        data: { labels: DATES, datasets: [
          { type: "bar", label: "Histograma", data: S.macd_hist,
            backgroundColor: histColors, borderWidth: 0, order: 3,
            barPercentage: 1, categoryPercentage: 1 },
          { type: "line", label: "MACD", data: S.macd, borderColor: c.accent,
            borderWidth: 1.4, pointRadius: 0, order: 1 },
          { type: "line", label: "Sinal", data: S.macd_signal, borderColor: c.warn || c.muted,
            borderWidth: 1.2, borderDash: [4, 3], pointRadius: 0, order: 2 } ] },
        options: baseOpts({}),
      };
      cfg.$zones = { lines: [{ y: 0, color: c.ink2, dash: [] }] };
    }
    oscChart = new Chart(document.getElementById("oscChart"), cfg);
    oscChart.$zones = cfg.$zones;
    oscChart.update();
  }

  // ---- tabela de métricas (2 variantes + buy&hold) ----
  function renderMetrics() {
    const tab = TABS.find((t) => t.id === state.tab);
    const [vA, vB] = tab.variants;
    const A = D.strategies[vA].metrics, B = D.strategies[vB].metrics;
    const bh = D.buy_hold;

    document.getElementById("metricsHint").textContent = {
      rsi: "Comparação: RSI cruzando 30 sem filtro vs. com filtro de tendência (preço acima da SMA200).",
      stoch: "Comparação: estocástico <20 sem filtro vs. com filtro de tendência (preço acima da SMA200).",
      macd: "Comparação: cruzamento da linha de sinal vs. cruzamento da linha zero.",
    }[tab.id];

    const rows = [
      ["Nº de trades", A.n_trades, B.n_trades, "—", 0, false],
      ["Taxa de acerto", A.win_rate + "%", B.win_rate + "%", "—", 0, false],
      ["Retorno médio/trade", A.avg_return, B.avg_return, "—", 2, true],
      ["Retorno total", A.total_return, B.total_return, bh.total_return, 2, true],
      ["Drawdown máx.", A.max_drawdown, B.max_drawdown, bh.max_drawdown, 2, true],
    ];
    const fmt = (v, nd, signed) => {
      if (v === "—" || v == null) return '<td class="muted">—</td>';
      if (typeof v === "string") return `<td>${v}</td>`;
      const cls = signed ? (v >= 0 ? "pos" : "neg") : "";
      const txt = signed ? OSC.pct(v, nd) : v.toLocaleString("pt-BR");
      return `<td class="${cls}">${txt}</td>`;
    };
    const t = document.getElementById("metricsTable");
    t.innerHTML =
      `<thead><tr><th class="metric-name">Métrica</th>
        <th>${D.strategies[vA].label}</th>
        <th>${D.strategies[vB].label}</th>
        <th>Buy &amp; Hold</th></tr></thead><tbody>` +
      rows.map((r) =>
        `<tr><td class="metric-name">${r[0]}</td>${fmt(r[1], r[4], r[5])}${fmt(r[2], r[4], r[5])}${fmt(r[3], r[4], r[5])}</tr>`
      ).join("") + `</tbody>`;
  }

  // ---- tabela dos últimos 20 sinais da variante ativa ----
  function renderSignals() {
    const strat = activeStrat();
    document.getElementById("signalsHint").textContent =
      `Estratégia: ${strat.label} — últimos ${Math.min(20, strat.trades.length)} de ${strat.trades.length} trades (mais recentes primeiro).`;
    const last = strat.trades.slice(-20).reverse();
    const t = document.getElementById("signalsTable");
    if (last.length === 0) {
      t.innerHTML = `<tbody><tr><td class="muted">Nenhum trade nesta estratégia.</td></tr></tbody>`;
      return;
    }
    t.innerHTML =
      `<thead><tr><th>Entrada</th><th>Preço</th><th>Saída</th><th>Preço</th>
        <th>Resultado</th><th>Dias</th><th>Motivo</th></tr></thead><tbody>` +
      last.map((tr) =>
        `<tr><td>${tr.entry_date}</td><td>${tr.entry_price.toLocaleString("pt-BR")}</td>
          <td>${tr.exit_date}</td><td>${tr.exit_price.toLocaleString("pt-BR")}</td>
          <td class="${tr.return_pct >= 0 ? "pos" : "neg"}">${OSC.pct(tr.return_pct)}</td>
          <td>${tr.days}</td><td class="reason">${tr.reason}</td></tr>`
      ).join("") + `</tbody>`;
  }
})();
