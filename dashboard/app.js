// Agri IoT Studio — Frontend connecté aux 5 microservices via l'API Gateway
const API_BASE_URL = "http://127.0.0.1:8000/api/v1";
const REFRESH_INTERVAL_MS = 10000;

let devices = [];
let measurements = [];
let analyses = [];
let alerts = [];
let monitoringDevices = [];
let activeTab = "all";
let charts = { temperature: null, air: null, soil: null };

async function api(path, options = {}) {
    const response = await fetch(`${API_BASE_URL}${path}`, {
        headers: { "Accept": "application/json", ...(options.headers || {}) },
        ...options
    });
    if (!response.ok) {
        const detail = await response.text();
        throw new Error(`${response.status} ${response.statusText} — ${path} — ${detail}`);
    }
    return response.json();
}

function byNewest(a, b, field) {
    return new Date(b[field] || 0) - new Date(a[field] || 0);
}

function safe(value) {
    return String(value ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[c]);
}

function dateText(value) {
    if (!value) return "—";
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? safe(value) : d.toLocaleString("fr-FR");
}

function timeText(value) {
    if (!value) return "—";
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? "—" : d.toLocaleTimeString("fr-FR");
}

function setConnection(ok, message) {
    const el = document.getElementById("connection-status");
    el.textContent = ok ? "● Backend connecté" : `● ${message || "Backend indisponible"}`;
    el.classList.toggle("disconnected", !ok);
}

function setServiceHealth(results) {
    const el = document.getElementById("service-health");
    if (!el) return;
    el.innerHTML = results.map(x => `
      <span class="service-pill ${x.ok ? "service-ok" : "service-error"}">
        ${safe(x.name)} : ${x.ok ? "Disponible" : "Erreur"}
      </span>`).join("");
}

async function loadDashboardData() {
    const jobs = [
        ["Device", () => api("/devices/api/v1/devices?include_inactive=true")],
        ["Ingestion", () => api("/ingestion/api/v1/measurements?limit=150")],
        ["Analysis", () => api("/analysis/api/v1/analyses?limit=150")],
        ["Alert", () => api("/alerts?limit=100")],
        ["Monitoring résumé", () => api("/monitoring/api/v1/monitoring/summary")],
        ["Monitoring appareils", () => api("/monitoring/api/v1/monitoring/devices")]
    ];
    const settled = await Promise.allSettled(jobs.map(j => j[1]()));
    const health = settled.map((r, i) => ({ name: jobs[i][0], ok: r.status === "fulfilled" }));
    setServiceHealth(health);

    const failedNames = settled
        .map((r, i) => r.status === "rejected" ? jobs[i][0] : null)
        .filter(Boolean);
    const failed = settled
        .map((r, i) => r.status === "rejected" ? `${jobs[i][0]}: ${r.reason.message}` : null)
        .filter(Boolean);

    if (failed.length === jobs.length) {
        console.error("Erreurs API :", failed);
        setConnection(false, "Backend indisponible");
        document.getElementById("last-update").textContent = "Échec";
        return;
    }

    const okValue = (idx, expectArray = true) => {
        if (settled[idx].status !== "fulfilled") return null;
        const val = settled[idx].value;
        if (expectArray && !Array.isArray(val)) return null;
        return val;
    };

    const allDeviceRows = okValue(0, true);
    const measurementRows = okValue(1, true);
    const analysisRows = okValue(2, true);
    const alertRows = okValue(3, true);
    const monitoringSummary = okValue(4, false);
    const monitoringRows = okValue(5, true);

    const resolvedDeviceRows = allDeviceRows ?? devices;
    const inactiveIds = new Set(
        resolvedDeviceRows.filter(d => d.is_active === false).map(d => d.device_id)
    );
    const activeDeviceRows = resolvedDeviceRows.filter(d => d.is_active !== false);
    const resolvedMonitoringRows = monitoringRows ?? monitoringDevices;

    const deviceMap = new Map(activeDeviceRows.map(d => [d.device_id, { ...d }]));
    resolvedMonitoringRows.forEach(m => {
        if (!deviceMap.has(m.device_id) && !inactiveIds.has(m.device_id)) {
            deviceMap.set(m.device_id, {
                device_id: m.device_id,
                name: m.device_id,
                zone: "Non affectée",
                is_active: true,
                monitoring_only: true
            });
        }
    });

    devices = [...deviceMap.values()].map(d => {
        const m = resolvedMonitoringRows.find(x => x.device_id === d.device_id);
        const availability = (m?.availability || (d.status ? d.status.toLowerCase() : "unknown")).toLowerCase();
        return {
            ...d,
            status: availability.toUpperCase(),
            last_seen_at: m?.last_seen_at || d.last_seen_at || null,
            last_event_type: m?.last_event_type || d.last_event_type || null
        };
    }).sort((a, b) => {
        const onlineOrder = (a.status === "ONLINE" ? 0 : 1) - (b.status === "ONLINE" ? 0 : 1);
        if (onlineOrder !== 0) return onlineOrder;
        const zoneOrder = (a.zone || "Sans zone").localeCompare(b.zone || "Sans zone", "fr");
        if (zoneOrder !== 0) return zoneOrder;
        return a.device_id.localeCompare(b.device_id, "fr");
    });

    if (monitoringRows !== null) monitoringDevices = monitoringRows.filter(m => !inactiveIds.has(m.device_id));
    if (measurementRows !== null) measurements = measurementRows.filter(m => !inactiveIds.has(m.device_id));
    if (analysisRows !== null) analyses = analysisRows.filter(a => !inactiveIds.has(a.device_id));
    if (alertRows !== null) alerts = alertRows.filter(a => !inactiveIds.has(a.device_id));

    updateZoneFilter();
    renderDashboard(monitoringSummary);
    if (failed.length) {
        console.warn("Mode dégradé API :", failed);
        setConnection(false, `Mode dégradé (${failedNames.join(", ")} indisponible)`);
        document.getElementById("last-update").textContent = `${new Date().toLocaleTimeString("fr-FR")} (partiel)`;
    } else {
        setConnection(true);
        document.getElementById("last-update").textContent = new Date().toLocaleTimeString("fr-FR");
    }
}

function selectedZone() {
    return document.getElementById("zone-filter").value;
}

function searchQuery() {
    const input = document.getElementById("search-input");
    return (input ? input.value : "").trim().toLowerCase();
}

function zoneOf(deviceId) {
    return devices.find(d => d.device_id === deviceId)?.zone || "Sans zone";
}

function matchesSearch(fields) {
    const q = searchQuery();
    if (!q) return true;
    return fields.some(v => String(v ?? "").toLowerCase().includes(q));
}

function filteredDevices() {
    return devices.filter(d => {
        const zoneOk = selectedZone() === "ALL" || (d.zone || "Sans zone") === selectedZone();
        return zoneOk && matchesSearch([d.device_id, d.name, d.zone, d.status]);
    });
}

function filteredMeasurements() {
    return measurements.filter(m => {
        const zoneOk = selectedZone() === "ALL" || zoneOf(m.device_id) === selectedZone();
        return zoneOk && matchesSearch([m.device_id, zoneOf(m.device_id), m.temperature, m.air_humidity, m.soil_moisture]);
    });
}

function filteredAlerts() {
    return alerts.filter(a => {
        const zoneOk = selectedZone() === "ALL" || zoneOf(a.device_id) === selectedZone();
        return zoneOk && matchesSearch([a.device_id, a.alert_type, a.severity, a.message, a.status]);
    });
}

function filteredAnalyses() {
    return analyses.filter(a => {
        const zoneOk = selectedZone() === "ALL" || zoneOf(a.device_id) === selectedZone();
        return zoneOk && matchesSearch([a.device_id, a.measurement_id, a.severity, a.has_anomaly ? "anomalie" : "normal"]);
    });
}

function updateZoneFilter() {
    const select = document.getElementById("zone-filter");
    const previous = select.value;
    const zones = [...new Set(devices.map(d => d.zone || "Sans zone"))].sort();
    select.innerHTML = '<option value="ALL">Toutes les zones</option>';
    zones.forEach(zone => {
        const option = document.createElement("option");
        option.value = zone;
        option.textContent = zone;
        select.appendChild(option);
    });
    select.value = zones.includes(previous) ? previous : "ALL";
}

function renderDashboard(summary) {
    renderStatistics(summary);
    renderEnvironment();
    renderDevices();
    renderAlerts();
    renderMeasurements();
    renderAnalyses();
    renderCharts();
}

function renderStatistics() {
    const ds = filteredDevices();
    const as = filteredAlerts();
    const onlineList = ds.filter(d => d.status === "ONLINE");
    const offlineList = ds.filter(d => d.status === "OFFLINE" || d.status === "UNKNOWN");

    document.getElementById("total-devices").textContent = ds.length;
    document.getElementById("online-devices").textContent = onlineList.length;
    document.getElementById("offline-devices").textContent = offlineList.length;
    document.getElementById("active-alerts").textContent = as.filter(a => a.status !== "RESOLVED").length;

    const onlineEl = document.getElementById("online-zones-summary");
    if (onlineEl) {
        const zones = [...new Set(onlineList.map(d => d.zone || d.device_id))];
        onlineEl.textContent = zones.length ? zones.join(" · ") : "Aucune zone active";
    }
    const offlineEl = document.getElementById("offline-zones-summary");
    if (offlineEl) {
        const zones = [...new Set(offlineList.map(d => d.zone || d.device_id))];
        offlineEl.textContent = zones.length ? zones.join(" · ") : "Toutes en ligne";
    }
}

function latestMeasurements() {
    const sorted = [...filteredMeasurements()].sort((a, b) => byNewest(a, b, "measured_at") || byNewest(a, b, "received_at"));
    const map = new Map();
    sorted.forEach(m => { if (!map.has(m.device_id)) map.set(m.device_id, m); });
    return [...map.values()];
}

function average(rows, field) {
    const nums = rows.map(x => Number(x[field])).filter(Number.isFinite);
    return nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null;
}

function renderEnvironment() {
    const rows = latestMeasurements();
    const t = average(rows, "temperature");
    const a = average(rows, "air_humidity");
    const s = average(rows, "soil_moisture");
    document.getElementById("temperature-value").textContent = t === null ? "— °C" : `${t.toFixed(1)} °C`;
    document.getElementById("air-humidity-value").textContent = a === null ? "— %" : `${a.toFixed(1)} %`;
    document.getElementById("soil-moisture-value").textContent = s === null ? "— %" : `${s.toFixed(1)} %`;
}

function statusClass(status) {
    return ({
        ONLINE: "status-online",
        OFFLINE: "status-offline",
        UNKNOWN: "status-disabled",
        DISABLED: "status-disabled",
        RESOLVED: "status-resolved",
        CRITICAL: "status-critical",
        NORMAL: "status-normal"
    })[status] || "status-warning";
}

function renderDevices() {
    const body = document.getElementById("devices-table");
    const rows = filteredDevices();
    body.innerHTML = rows.length ? rows.map(d => `<tr>
      <td>${safe(d.device_id)}</td>
      <td>${safe(d.name)}</td>
      <td>${safe(d.zone)}</td>
      <td><span class="status ${statusClass(d.status)}">${safe(d.status)}</span></td>
      <td>${dateText(d.last_seen_at)}</td>
    </tr>`).join("") : '<tr><td colspan="5" class="empty-message">Aucun appareil correspondant.</td></tr>';
}

async function handleAlertAction(alertId, action) {
    try {
        await api(`/alerts/${encodeURIComponent(alertId)}/${action}`, { method: "POST" });
        await loadDashboardData();
    } catch (error) {
        console.error(`Action ${action} impossible :`, error);
        setConnection(false, "Action alerte refusée");
    }
}

function renderAlerts() {
    const body = document.getElementById("alerts-table");
    const rows = [...filteredAlerts()].sort((a, b) => byNewest(a, b, "created_at")).slice(0, 50);
    body.innerHTML = rows.length ? rows.map(a => {
        const id = safe(a.alert_id);
        const st = String(a.status || "").toUpperCase();
        const actions = st === "RESOLVED"
            ? '<span class="action-done">Clôturée</span>'
            : `<div class="action-group">
                ${st === "NEW" ? `<button type="button" class="alert-action-btn" data-alert-id="${id}" data-action="acknowledge">Acquitter</button>` : ""}
                <button type="button" class="alert-action-btn resolve" data-alert-id="${id}" data-action="resolve">Résoudre</button>
               </div>`;
        return `<tr>
          <td><div class="device-cell"><strong>${safe(a.device_id)}</strong><small>${safe(zoneOf(a.device_id))}</small></div></td>
          <td>${safe(a.alert_type)}</td>
          <td><span class="status ${statusClass((a.severity || "WARNING").toUpperCase())}">${safe(a.severity)}</span></td>
          <td>${safe(a.message)}</td>
          <td><span class="status ${statusClass(st)}">${safe(st)}</span></td>
          <td>${dateText(a.created_at)}</td>
          <td>${actions}</td>
        </tr>`;
    }).join("") : '<tr><td colspan="7" class="empty-message">Aucune alerte enregistrée.</td></tr>';
}

function renderMeasurements() {
    const body = document.getElementById("measurements-table");
    const analysisByMeasurement = new Map(analyses.map(a => [a.measurement_id, a]));
    const rows = [...filteredMeasurements()].sort((a, b) => byNewest(a, b, "received_at")).slice(0, 50);
    body.innerHTML = rows.length ? rows.map(m => {
        const a = analysisByMeasurement.get(m.measurement_id);
        const anomaly = Boolean(a?.has_anomaly);
        return `<tr>
          <td><div class="device-cell"><strong>${safe(m.device_id)}</strong><small>${safe(zoneOf(m.device_id))}</small></div></td>
          <td>${m.temperature ?? "—"} °C</td>
          <td>${m.air_humidity ?? "—"} %</td>
          <td>${m.soil_moisture ?? "—"} %</td>
          <td><span class="status ${anomaly ? "status-critical" : "status-normal"}">${anomaly ? "ANOMALIE" : (a ? "NORMAL" : "NON ANALYSÉE")}</span></td>
          <td>${dateText(m.measured_at || m.received_at)}</td>
        </tr>`;
    }).join("") : '<tr><td colspan="6" class="empty-message">Aucune mesure enregistrée.</td></tr>';
}

function renderAnalyses() {
    const body = document.getElementById("analyses-table");
    if (!body) return;
    const rows = [...filteredAnalyses()].sort((a, b) => byNewest(a, b, "analyzed_at")).slice(0, 50);
    body.innerHTML = rows.length ? rows.map(a => `<tr>
      <td><div class="device-cell"><strong>${safe(a.device_id)}</strong><small>${safe(zoneOf(a.device_id))}</small></div></td>
      <td>${safe(a.measurement_id)}</td>
      <td><span class="status ${a.has_anomaly ? "status-critical" : "status-normal"}">${a.has_anomaly ? "ANOMALIE" : "NORMAL"}</span></td>
      <td>${safe(a.severity || "—")}</td>
      <td>${safe(Array.isArray(a.anomalies) ? a.anomalies.map(x => typeof x === "string" ? x : (x.message || x.type || x.field || JSON.stringify(x))).join(", ") : "—")}</td>
      <td>${dateText(a.analyzed_at)}</td>
    </tr>`).join("") : '<tr><td colspan="6" class="empty-message">Aucune analyse disponible.</td></tr>';
}

function chartGradient(ctx, topColor, bottomColor) {
    const gradient = ctx.createLinearGradient(0, 0, 0, 240);
    gradient.addColorStop(0, topColor);
    gradient.addColorStop(1, bottomColor);
    return gradient;
}

function chart(canvasId, key, label, field, unit) {
    if (typeof Chart === "undefined") return;
    const palette = {
        temperature: { line: "#c6562f", top: "rgba(198, 86, 47, 0.24)", bottom: "rgba(198, 86, 47, 0.01)" },
        air:         { line: "#226b93", top: "rgba(34, 107, 147, 0.24)", bottom: "rgba(34, 107, 147, 0.01)" },
        soil:        { line: "#176649", top: "rgba(23, 102, 73, 0.24)", bottom: "rgba(23, 102, 73, 0.01)" }
    };
    const colors = palette[key] || palette.soil;
    const canvas = document.getElementById(canvasId);
    const ctx = canvas.getContext("2d");
    const rows = [...filteredMeasurements()]
        .filter(m => (m.measured_at || m.received_at) && m[field] != null && Number.isFinite(Number(m[field])))
        .sort((a, b) => new Date(a.measured_at || a.received_at) - new Date(b.measured_at || b.received_at))
        .slice(-30);

    const data = {
        labels: rows.map(m => timeText(m.measured_at || m.received_at)),
        datasets: [{
            label,
            data: rows.map(m => Number(m[field])),
            borderColor: colors.line,
            backgroundColor: chartGradient(ctx, colors.top, colors.bottom),
            borderWidth: 2.5,
            pointRadius: 3,
            pointHoverRadius: 5,
            pointBackgroundColor: "#ffffff",
            pointBorderColor: colors.line,
            pointBorderWidth: 2,
            fill: true,
            tension: 0.36
        }]
    };

    if (charts[key]) {
        charts[key].data = data;
        charts[key].update();
        return;
    }

    charts[key] = new Chart(canvas, {
        type: "line",
        data,
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: "#0c1f18",
                    titleColor: "#f2dfba",
                    bodyColor: "#ffffff",
                    padding: 10,
                    cornerRadius: 8
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: "#7f8d84", font: { size: 11 } }
                },
                y: {
                    grid: { color: "rgba(18, 44, 34, 0.06)" },
                    ticks: { color: "#7f8d84", font: { size: 11 } },
                    title: { display: true, text: unit, color: "#506157", font: { size: 11, weight: "600" } }
                }
            }
        }
    });
}

function renderCharts() {
    chart("temperature-chart", "temperature", "Température", "temperature", "°C");
    chart("air-chart", "air", "Humidité de l'air", "air_humidity", "%");
    chart("soil-chart", "soil", "Humidité du sol", "soil_moisture", "%");
}

function setActiveTab(tab) {
    activeTab = tab;
    document.querySelectorAll(".tab-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.tab === tab);
    });
    document.querySelectorAll(".data-panel").forEach(panel => {
        const show = tab === "all" || panel.dataset.panel === tab;
        panel.classList.toggle("is-hidden", !show);
    });
}

document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
});

document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", () => {
        document.querySelectorAll(".nav-link").forEach(el => el.classList.remove("active"));
        link.classList.add("active");
        const target = link.dataset.tabTarget;
        if (target && target !== "all") {
            setActiveTab(target);
        } else if (target === "all") {
            setActiveTab("all");
        }
    });
});

document.getElementById("alerts-table").addEventListener("click", event => {
    const btn = event.target.closest(".alert-action-btn");
    if (!btn) return;
    handleAlertAction(btn.dataset.alertId, btn.dataset.action);
});

document.getElementById("zone-filter").addEventListener("change", () => renderDashboard());
document.getElementById("search-input").addEventListener("input", () => renderDashboard());
document.getElementById("refresh-button").addEventListener("click", loadDashboardData);

document.addEventListener("DOMContentLoaded", () => {
    loadDashboardData();
    window.setInterval(loadDashboardData, REFRESH_INTERVAL_MS);
});
