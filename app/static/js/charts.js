/**
 * Dashboard charts powered by Chart.js and /api/v1/dashboard with theme sync.
 */
import { apiRequest } from "./api.js";

function readThemeColors() {
  const styles = getComputedStyle(document.documentElement);
  return {
    textColor: styles.getPropertyValue("--text-muted").trim() || "#64748b",
    gridColor: styles.getPropertyValue("--border").trim() || "#e2e8f0",
  };
}

function applyChartTheme(chart, colors) {
  if (!chart) return;
  if (chart.options?.plugins?.legend?.labels) {
    chart.options.plugins.legend.labels.color = colors.textColor;
  }
  if (chart.options?.scales) {
    Object.values(chart.options.scales).forEach((axis) => {
      if (axis.ticks) axis.ticks.color = colors.textColor;
      if (axis.grid) axis.grid.color = colors.gridColor;
    });
  }
  chart.update("none");
}

document.addEventListener("DOMContentLoaded", async () => {
  const funnelCanvas = document.getElementById("leads-funnel-chart");
  const revenueCanvas = document.getElementById("revenue-line-chart");
  const performersCanvas = document.getElementById("top-performers-chart");
  if (!funnelCanvas || !revenueCanvas || !performersCanvas || !window.Chart) return;

  const charts = [];
  const colors = readThemeColors();

  try {
    const res = await apiRequest("/api/v1/dashboard");
    const data = res.data;

    const commonScales = {
      x: { ticks: { color: colors.textColor }, grid: { color: colors.gridColor } },
      y: { ticks: { color: colors.textColor }, grid: { color: colors.gridColor } },
    };

    // 1. Leads by Stage (Funnel horizontal bar chart)
    const stageLabels = Object.keys(data.leads_by_stage || {});
    const stageValues = Object.values(data.leads_by_stage || {});
    charts.push(
      new window.Chart(funnelCanvas, {
        type: "bar",
        data: {
          labels: stageLabels,
          datasets: [
            {
              label: "Leads",
              data: stageValues,
              backgroundColor: [
                "#3b82f6",
                "#6366f1",
                "#8b5cf6",
                "#f59e0b",
                "#16a34a",
                "#ef4444",
              ],
              borderRadius: 6,
            },
          ],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          scales: commonScales,
          plugins: { legend: { display: false } },
        },
      })
    );

    // 2. Revenue Won per Month (Line chart)
    const months = (data.monthly_revenue || []).map((m) => m.month);
    const revs = (data.monthly_revenue || []).map((m) => m.revenue);
    charts.push(
      new window.Chart(revenueCanvas, {
        type: "line",
        data: {
          labels: months,
          datasets: [
            {
              label: "Won Revenue ($)",
              data: revs,
              borderColor: "#3b82f6",
              backgroundColor: "rgba(59, 130, 246, 0.14)",
              fill: true,
              tension: 0.3,
            },
          ],
        },
        options: {
          responsive: true,
          scales: commonScales,
          plugins: { legend: { labels: { color: colors.textColor } } },
        },
      })
    );

    // 3. Top Performers (Bar chart from Top-K Heap)
    const repNames = (data.top_performers || []).map((r) => r.name);
    const repTotals = (data.top_performers || []).map((r) => r.total_revenue);
    charts.push(
      new window.Chart(performersCanvas, {
        type: "bar",
        data: {
          labels: repNames.length ? repNames : ["No won deals yet"],
          datasets: [
            {
              label: "Won Revenue ($)",
              data: repTotals.length ? repTotals : [0],
              backgroundColor: "#22c55e",
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          scales: commonScales,
          plugins: { legend: { labels: { color: colors.textColor } } },
        },
      })
    );

    window.addEventListener("crm:themechange", () => {
      const updated = readThemeColors();
      charts.forEach((c) => applyChartTheme(c, updated));
    });
  } catch (_err) {
    // Toast handled by apiRequest
  }
});
