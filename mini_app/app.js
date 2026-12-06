const methodSelect = document.getElementById("method");
const rangeSelect = document.getElementById("range");

const chartElement = document.getElementById("chart");

const chart = LightweightCharts.createChart(chartElement, {
  width: chartElement.clientWidth,
  height: chartElement.clientHeight,
  layout: {
    background: { color: "#182332" },
    textColor: "#a9b8c9",
    fontFamily: "Arial",
  },
  grid: {
    vertLines: { color: "#263547" },
    horzLines: { color: "#263547" },
  },
  crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  rightPriceScale: { borderColor: "#34465b" },
  timeScale: {
    borderColor: "#34465b",
    timeVisible: false,
    rightOffset: 4,
  },
  handleScroll: true,
  handleScale: true,
});

let dollarSeries;
let tipsSeries;

const titles = {
  base_100: ["Base-100 comparison", "Baseline: 03 January 2006 = 100"],
  dual_axis: ["Dual-axis original values", "Original observations · separate scales"],
  z_score_full: ["Full-history Z-score", "Standard deviations from full-history mean"],
  z_score_rolling: ["Rolling 252-observation Z-score", "Rolling mean and population standard deviation"],
};

function clearSeries() {
  if (dollarSeries) chart.removeSeries(dollarSeries);
  if (tipsSeries) chart.removeSeries(tipsSeries);
}

function formatValue(value, method, indicator) {
  if (method === "dual_axis" && indicator === "tips") {
    return Number(value).toFixed(2) + "%";
  }
  if (method.includes("z_score")) {
    return Number(value).toFixed(3);
  }
  return Number(value).toFixed(2);
}

async function loadChart() {
  const method = methodSelect.value;
  const range = rangeSelect.value;

  document.getElementById("chart-title").textContent = titles[method][0];
  document.getElementById("chart-subtitle").textContent = titles[method][1];

  document.getElementById("notice").textContent =
    "Loading observations from your local Gold Chart data service...";

  try {
    const response = await fetch(
      `/api/data?method=${encodeURIComponent(method)}&range=${encodeURIComponent(range)}`
    );

    if (!response.ok) throw new Error(`Data service returned HTTP ${response.status}`);

    const data = await response.json();

    clearSeries();

    const isDual = method === "dual_axis";
    chart.applyOptions({
      leftPriceScale: { visible: isDual, borderColor: "#34465b" },
      rightPriceScale: { visible: true, borderColor: "#34465b" },
    });

    dollarSeries = chart.addLineSeries({
      title: isDual ? "Dollar index" : "Dollar index",
      color: "#56a6ff",
      lineWidth: 2,
      priceScaleId: isDual ? "left" : "right",
      lastValueVisible: true,
      priceLineVisible: false,
    });

    tipsSeries = chart.addLineSeries({
      title: "10Y TIPS real yield",
      color: "#e8b85d",
      lineWidth: 2,
      priceScaleId: "right",
      lastValueVisible: true,
      priceLineVisible: false,
    });

    dollarSeries.setData(data.dollar);
    tipsSeries.setData(data.tips);

    chart.timeScale().fitContent();

    document.getElementById("dollar-value").textContent =
      formatValue(data.latest.dollar, method, "dollar");

    document.getElementById("tips-value").textContent =
      formatValue(data.latest.tips, method, "tips");

    document.getElementById("dollar-label").textContent =
      isDual ? "DTWEXBGS · index points" :
      method.includes("z_score") ? "DTWEXBGS · standard deviations" :
      "DTWEXBGS · index (2006 = 100)";

    document.getElementById("tips-label").textContent =
      isDual ? "DFII10 · percent" :
      method.includes("z_score") ? "DFII10 · standard deviations" :
      "DFII10 · yield-level ratio (2006 = 100)";

    document.getElementById("start-date").textContent = data.start;
    document.getElementById("end-date").textContent = data.end;
    document.getElementById("count").textContent =
      data.count.toLocaleString();

    document.getElementById("notice").textContent =
      `Source: FRED · ${data.count.toLocaleString()} common observations · ` +
      `Latest common date: ${data.end}. ` +
      "DTWEXBGS is not ICE DXY. Historical observations are not live quotes.";

  } catch (error) {
    document.getElementById("notice").textContent =
      "Unable to load chart data: " + error.message;
    console.error(error);
  }
}

methodSelect.addEventListener("change", loadChart);
rangeSelect.addEventListener("change", loadChart);

new ResizeObserver(() => {
  chart.applyOptions({
    width: chartElement.clientWidth,
    height: chartElement.clientHeight,
  });
}).observe(chartElement);

loadChart();
