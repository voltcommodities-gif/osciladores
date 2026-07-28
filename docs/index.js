/* Página de screening: tabela-resumo com sinais ativos hoje, ordenável. */
(function () {
  OSC.setupThemeButton(document.getElementById("themeBtn"));

  const headEl = document.getElementById("screenHead");
  const bodyEl = document.getElementById("screenBody");

  fetch("data/index.json")
    .then((r) => { if (!r.ok) throw new Error("index.json não encontrado"); return r.json(); })
    .then(render)
    .catch((e) => {
      bodyEl.innerHTML = `<tr><td colspan="9" class="muted">Erro ao carregar dados: ${e.message}.
        Rode o pipeline (veja o README).</td></tr>`;
    });

  function render(idx) {
    const strats = idx.strategies; // [{key,label}]
    document.getElementById("asof").innerHTML =
      `Último pregão: <strong>${idx.end}</strong>. Selo verde = sinal de compra hoje. Clique num ativo para abrir o painel.`;
    document.getElementById("foot").textContent =
      `Gerado em ${idx.generated} · período ${idx.start} a ${idx.end} · ${idx.tickers.length} ativos.`;

    // cabeçalho
    let h = `<th data-k="name" data-t="s">Ativo</th>
             <th data-k="last_price" data-t="n">Preço</th>`;
    strats.forEach((s) => { h += `<th data-k="act:${s.key}" data-t="n" title="${s.label}">${s.label}</th>`; });
    h += `<th data-k="buy_hold_return" data-t="n">Buy &amp; Hold</th>`;
    headEl.innerHTML = h;

    const rows = idx.tickers.slice();
    let sortK = "actives", sortDir = -1; // por padrão, mais sinais ativos no topo

    // nº de sinais ativos (para ordenação padrão)
    rows.forEach((r) => {
      r._actives = strats.reduce((n, s) => n + (r.active[s.key] ? 1 : 0), 0);
    });

    function val(r, k) {
      if (k === "actives") return r._actives;
      if (k === "name") return r.name;
      if (k === "last_price") return r.last_price;
      if (k === "buy_hold_return") return r.buy_hold_return;
      if (k.startsWith("act:")) return r.active[k.slice(4)] ? 1 : 0;
      return 0;
    }

    function draw() {
      rows.sort((a, b) => {
        const x = val(a, sortK), y = val(b, sortK);
        if (typeof x === "string") return sortDir * x.localeCompare(y);
        return sortDir * (x - y);
      });
      bodyEl.innerHTML = rows.map((r) => {
        let cells = `<td class="metric-name">${r.name}</td>
                     <td>${r.last_price.toLocaleString("pt-BR")}</td>`;
        strats.forEach((s) => {
          const on = r.active[s.key];
          cells += `<td>${on ? '<span class="badge on">✓</span>'
                              : '<span class="badge off">·</span>'}</td>`;
        });
        const bh = r.buy_hold_return;
        cells += `<td class="${bh >= 0 ? "pos" : "neg"}">${OSC.pct(bh)}</td>`;
        return `<tr class="clickable" data-t="${r.ticker}">${cells}</tr>`;
      }).join("");

      bodyEl.querySelectorAll("tr.clickable").forEach((tr) => {
        tr.addEventListener("click", () =>
          location.href = `painel.html?t=${encodeURIComponent(tr.dataset.t)}`);
      });
    }

    headEl.querySelectorAll("th").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.k;
        if (sortK === k) sortDir *= -1;
        else { sortK = k; sortDir = th.dataset.t === "s" ? 1 : -1; }
        draw();
      });
    });

    draw();
  }
})();
