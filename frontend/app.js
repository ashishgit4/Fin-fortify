// FinFortify AI Client Logic — Stripe-Inspired UI, Chart.js & What-If Simulator

const API_BASE = "/api";
const inrFormatter = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2 });
const inrWholeFormatter = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
function formatINR(value, whole = false) {
    return (whole ? inrWholeFormatter : inrFormatter).format(Number(value) || 0);
}

// All text crossing the API boundary is untrusted, including audit messages.
function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[char]));
}

let cashflowChart = null;
let whatifChart = null;
let whatifDebounceTimer = null;
let _baseForecastCache = null;

document.addEventListener("DOMContentLoaded", () => {
    initTabs();
    initMobileNav();
    fetchSystemStatus();
    fetchDashboardData();
    fetchAuditData();
    initFileIngestion();
    initWhatIfSliders();
    initProtectionWorkspace();
    window.addEventListener('focus', fetchDashboardData);

    document.getElementById('btn-run-simulation').addEventListener('click', runWhatIfSimulation);
    document.getElementById('btn-reset-simulation').addEventListener('click', resetWhatIf);
    document.getElementById('btn-refresh').addEventListener('click', refreshDashboard);
    document.getElementById('btn-retry-dashboard').addEventListener('click', refreshDashboard);
    document.getElementById('btn-chat-send').addEventListener('click', sendMessage);
    document.getElementById('chat-input').addEventListener('keydown', event => {
        if (event.key === 'Enter') sendMessage();
    });
    document.getElementById('btn-upload-csv').addEventListener('click', () => {
        document.getElementById('file-input').click();
    });

    const prompts = {
        'prompt-runway': 'How is my cash health and runway?',
        'prompt-expenses': 'Give me some recommendations to reduce expenses',
        'prompt-forecast': 'What is the ML forecast for next month?'
    };
    Object.entries(prompts).forEach(([id, prompt]) => {
        document.getElementById(id).addEventListener('click', () => sendQuickPrompt(prompt));
    });
});

// ─── MOBILE NAVIGATION DRAWER ────────────────────────────────────────────────
function initMobileNav() {
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const toggleBtn = document.getElementById("btn-mobile-menu");
    if (!sidebar || !backdrop || !toggleBtn) return;

    function closeDrawer() {
        sidebar.classList.remove("open");
        backdrop.classList.remove("visible");
    }

    toggleBtn.addEventListener("click", () => {
        const isOpen = sidebar.classList.toggle("open");
        backdrop.classList.toggle("visible", isOpen);
    });

    backdrop.addEventListener("click", closeDrawer);
    document.querySelectorAll(".nav-btn").forEach(btn => {
        btn.addEventListener("click", closeDrawer);
    });
}

// ─── TAB SYSTEM ──────────────────────────────────────────────────────────────
function initTabs() {
    const tabs = document.querySelectorAll(".nav-btn");
    const panels = document.querySelectorAll(".tab-panel");
    const pageTitle = document.getElementById("page-title");
    const pageSubtitle = document.getElementById("page-subtitle");
    const breadcrumb = document.getElementById("breadcrumb-section");

    const meta = {
        "dashboard": {
            breadcrumb: "Overview",
            title: "Executive Dashboard",
            subtitle: "Overview of historical accounts and ML cash projections."
        },
        "chat": {
            breadcrumb: "AI CFO Agent",
            title: "AI CFO Analyst Agent",
            subtitle: "Interact with your virtual CFO assistant to audit the ledger."
        },
        "protection": {
            breadcrumb: "Protection",
            title: "Business Protection Workspace",
            subtitle: "Explore coverage gaps and hypothetical financial resilience scenarios."
        },
        "audit": {
            breadcrumb: "Audit & ETL",
            title: "NIST Audit & Ingestion",
            subtitle: "Governance audit trail and CSV ledger ETL ingestion pipeline."
        }
    };

    tabs.forEach(tab => {
        tab.addEventListener("click", () => {
            const target = tab.getAttribute("data-tab");

            tabs.forEach(t => t.classList.remove("active"));
            panels.forEach(p => p.classList.remove("active"));

            tab.classList.add("active");
            document.getElementById(`tab-${target}`).classList.add("active");

            if (breadcrumb && meta[target]) breadcrumb.textContent = meta[target].breadcrumb;
            pageTitle.textContent = meta[target].title;
            pageSubtitle.textContent = meta[target].subtitle;
        });
    });
}

function initProtectionWorkspace() {
    const form = document.getElementById("protection-form");
    const crisisButton = document.getElementById("btn-run-crisis");
    if (form) form.addEventListener("submit", event => {
        event.preventDefault();
        runProtectionAnalysis();
    });
    if (crisisButton) crisisButton.addEventListener("click", runCrisisSimulation);
}

function numberValue(id) {
    const input = document.getElementById(id);
    const value = Number(input?.value);
    if (!input || input.value.trim() === '' || !Number.isFinite(value) || value < 0 || !input.checkValidity()) {
        throw new Error('Enter a valid value for ' + (input?.labels?.[0]?.textContent || id));
    }
    return value;
}

async function apiData(response) {
    const data = await response.json().catch(() => null);
    if (!response.ok) {
        const detail = data?.detail;
        throw new Error(Array.isArray(detail) ? detail.map(item => `${item.loc.join('.')}: ${item.msg}`).join('; ') : detail || `API request failed (HTTP ${response.status}).`);
    }
    if (data === null) throw new Error('API returned an invalid response.');
    return data;
}

async function runProtectionAnalysis() {
    const status = document.getElementById("protection-status");
    const summary = document.getElementById("protection-summary");
    if (status) status.textContent = "Calculating transparent exposure estimates...";
    try {
        const payload = {
            business_type: document.getElementById("protection-business-type").value,
            asset_value: numberValue("protection-assets"),
            inventory_value: numberValue("protection-inventory"),
            equipment_value: numberValue("protection-equipment"),
            monthly_operating_expenses: numberValue("protection-expenses"),
            employee_count: Math.round(numberValue("protection-employees")),
            interruption_months: Math.round(numberValue("protection-months")),
            coverages: { property: numberValue("protection-property-cover") },
            deductibles: {}
        };
        const response = await fetch(`${API_BASE}/protection/insurance-gap`, {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
        });
        const data = await apiData(response);
        const summaryData = data.summary || {};
        const kpiResponse = await fetch(`${API_BASE}/kpis`);
        const kpis = await apiData(kpiResponse);
        const scoreResponse = await fetch(`${API_BASE}/protection/score`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                gap_percent: Number(summaryData.weighted_gap_percent || 0),
                runway_months: typeof kpis.runway === "number" ? kpis.runway : null,
                cash_reserve: Number(kpis.current_cash || 0),
                monthly_expenses: Number(kpis.avg_monthly_expense || 0)
            })
        });
        const score = await apiData(scoreResponse);
        document.getElementById("protection-score").textContent = score ? `${score.score}/100 · ${score.label}` : `${Math.max(0, 100 - Number(summaryData.weighted_gap_percent || 0)).toFixed(0)}% covered`;
        summary.innerHTML = `
            <div class="protection-summary-metrics"><strong>${formatINR(summaryData.total_uncovered_exposure)}</strong><span>estimated uncovered exposure</span></div>
            <div class="protection-summary-metrics"><strong>${Number(summaryData.weighted_gap_percent || 0).toFixed(1)}%</strong><span>weighted coverage gap</span></div>
            ${score ? `<div class="protection-summary-metrics"><strong>${score.score}/100</strong><span>resilience score · ${escapeHTML(score.methodology)}</span></div>` : ""}
            <h4>Review first</h4>
            <ul>${(summaryData.review_priority || []).map(item => `<li>${escapeHTML(item)}</li>`).join("") || "<li>No uncovered exposure entered.</li>"}</ul>
            <p class="text-small text-secondary">${escapeHTML(data.assumptions?.disclaimer || "Illustrative estimate only.")}</p>`;
        if (status) status.textContent = "Analysis updated from your synthetic assumptions.";
    } catch (error) {
        if (status) status.textContent = error.message;
    }
}

async function runCrisisSimulation() {
    const result = document.getElementById("crisis-result");
    result.textContent = "Running hypothetical stress test...";
    try {
        const response = await fetch(`${API_BASE}/protection/crisis`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                revenue_drop_percent: numberValue("crisis-revenue-drop"),
                expense_increase_percent: numberValue("crisis-expense-rise"),
                recovery_months: Math.round(numberValue("crisis-months"))
            })
        });
        const data = await apiData(response);
        result.innerHTML = `<strong>Stressed monthly net: ${formatINR(data.stressed.monthly_net)}</strong><br><span>Cash difference at recovery: ${formatINR(data.impact.cash_difference_at_recovery)}</span><br><span class="text-small">${escapeHTML(data.disclaimer)}</span>`;
    } catch (error) {
        result.textContent = error.message;
    }
}

// ─── SYSTEM STATUS BADGE ─────────────────────────────────────────────────────
async function fetchSystemStatus() {
    const badge = document.getElementById("version-badge");
    if (!badge) return;
    try {
        const res = await fetch(`${API_BASE}/system/status`);
        if (!res.ok) return;
        const data = await res.json();
        const modeLabel = data.ai_mode === "llm" ? "LLM Mode" : "Offline Heuristics";
        const version = escapeHTML(data.version || "1.0.0");
        badge.innerHTML = `<span class="status-dot" aria-hidden="true"></span> ${modeLabel} · v${version}`;
    } catch (_err) {
        // Leave default local status label intact
    }
}

// ─── REFRESH DASHBOARD ───────────────────────────────────────────────────────
async function refreshDashboard() {
    const refreshBtn = document.getElementById("btn-refresh");
    if (refreshBtn) refreshBtn.disabled = true;
    await Promise.all([fetchDashboardData(), fetchAuditData(), fetchSystemStatus()]);
    if (refreshBtn) refreshBtn.disabled = false;
}

// ─── FETCH DASHBOARD DATA ────────────────────────────────────────────────────
async function fetchDashboardData() {
    const errorBanner = document.getElementById("dashboard-error");
    const errorText = document.getElementById("dashboard-error-text");
    if (errorBanner) errorBanner.hidden = true;

    try {
        const [kpisRes, txRes, forecastRes, historyRes] = await Promise.all([
            fetch(`${API_BASE}/kpis`),
            fetch(`${API_BASE}/transactions`),
            fetch(`${API_BASE}/forecast`),
            fetch(`${API_BASE}/transactions/monthly`)
        ]);

        if (!kpisRes.ok || !txRes.ok || !forecastRes.ok || !historyRes.ok) {
            throw new Error("Backend API returned a non-200 response.");
        }

        const [kpis, transactions, forecasts] = await Promise.all([
            kpisRes.json(),
            txRes.json(),
            forecastRes.json()
        ]);

        renderKPIs(kpis);
        renderTransactions(transactions);
        renderAdvisory(kpis);

        _baseForecastCache = forecasts;
        buildChart(await apiData(historyRes), forecasts);
        buildWhatIfChart(forecasts, forecasts);
    } catch (err) {
        console.error("Failed to load dashboard data:", err);
        clearSkeletons();
        if (errorBanner && errorText) {
            errorText.textContent = "Unable to load live financial metrics. Verify the local backend is running.";
            errorBanner.hidden = false;
        }
        const tbody = document.getElementById("transaction-rows");
        if (tbody) {
            tbody.innerHTML = `<tr><td colspan="5" class="text-center text-danger state-cell">Failed to load transactions. Click Refresh to retry.</td></tr>`;
        }
        const adv = document.getElementById("advisory-container");
        if (adv) {
            adv.innerHTML = `<div class="advisory-alert alert-red"><div>Unable to evaluate risk metrics right now.</div></div>`;
        }
    }
}

function clearSkeletons() {
    ["kpi-cash", "kpi-runway", "kpi-margin", "kpi-cashflow"].forEach(id => {
        const el = document.getElementById(id);
        if (el && el.classList) el.classList.remove("skeleton");
    });
}

// ─── RENDER KPIs (4 cards) ───────────────────────────────────────────────────
function renderKPIs(kpis) {
    clearSkeletons();
    document.getElementById('kpi-cashflow').title = kpis.cash_flow_period || '';

    document.getElementById("kpi-cash").textContent =
        formatINR(kpis.current_cash);

    document.getElementById("kpi-runway").textContent =
        typeof kpis.runway === 'number' ? `${kpis.runway} Months` : kpis.runway;

    document.getElementById("kpi-burnrate").textContent =
        kpis.burn_rate > 0
            ? `Burn: ${formatINR(kpis.burn_rate, true)}/mo`
            : `Cash Surplus: ${formatINR(Math.abs(kpis.net_cash_flow_3m), true)}/mo`;

    document.getElementById("kpi-margin").textContent = `${kpis.net_margin_percent}%`;
    document.getElementById("kpi-netprofit").textContent =
        `Net: ${formatINR(kpis.net_profit)}`;

    const cashflowEl = document.getElementById("kpi-cashflow");
    const cashflowLabelEl = document.getElementById("kpi-cashflow-label");
    const ncf = kpis.net_cash_flow_3m || 0;
    cashflowEl.textContent = `${ncf >= 0 ? '+' : '-'}${formatINR(Math.abs(ncf))}`;
    cashflowEl.style.color = ncf >= 0 ? 'var(--color-success)' : 'var(--color-danger)';
    cashflowLabelEl.textContent = ncf >= 0 ? 'Monthly surplus' : 'Monthly deficit';
}

// ─── RENDER TRANSACTIONS ─────────────────────────────────────────────────────
function renderTransactions(transactions) {
    const tbody = document.getElementById("transaction-rows");
    tbody.innerHTML = "";

    if (!Array.isArray(transactions) || transactions.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-secondary state-cell">No transaction records found. Upload a CSV ledger in NIST AI Audit &amp; ETL.</td></tr>`;
        return;
    }

    transactions.slice(0, 7).forEach(tx => {
        const row = document.createElement("tr");
        const isIncome = tx.type === "income";
        const typeClass = isIncome ? "text-success" : "text-danger";
        const pillClass = isIncome ? "type-income" : "type-expense";
        const prefix = isIncome ? "+" : "-";

        row.innerHTML = `
            <td>${escapeHTML(tx.date)}</td>
            <td><span class="cat-pill">${escapeHTML(tx.category)}</span></td>
            <td>${escapeHTML(tx.description || '—')}</td>
            <td><span class="type-pill ${pillClass}">${escapeHTML(String(tx.type || '').toUpperCase())}</span></td>
            <td class="text-right ${typeClass}"><strong>${prefix}${formatINR(tx.amount)}</strong></td>
        `;
        tbody.appendChild(row);
    });
}

// ─── RENDER ADVISORY ─────────────────────────────────────────────────────────
function renderAdvisory(kpis) {
    const container = document.getElementById("advisory-container");
    container.innerHTML = "";

    const items = [];
    const iconCheck = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;margin-top:2px;"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`;
    const iconWarn = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;margin-top:2px;"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
    const iconAlert = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;margin-top:2px;"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;

    if (typeof kpis.runway === 'number') {
        if (kpis.runway < 6) {
            items.push({
                type: "red",
                icon: iconAlert,
                text: `**Critical Runway Alert:** Cash will run out in **${kpis.runway} months**. Pause new hires immediately.`
            });
        } else if (kpis.runway < 12) {
            items.push({
                type: "orange",
                icon: iconWarn,
                text: `**Caution Runway:** Runway sits at **${kpis.runway} months**. Monitor expansion costs.`
            });
        } else {
            items.push({
                type: "green",
                icon: iconCheck,
                text: `**Healthy Cash Position:** Cash reserves project **${kpis.runway} months** of runway.`
            });
        }
    } else {
        items.push({
            type: "green",
            icon: iconCheck,
            text: `**No recent net burn:** The trailing three-month ledger has no net outflow. This does not guarantee future liquidity.`
        });
    }

    if (kpis.net_margin_percent < 15) {
        items.push({
            type: "orange",
            icon: iconWarn,
            text: `**Low Margin Warning:** Net margin is **${kpis.net_margin_percent}%**. Review infrastructure costs.`
        });
    } else {
        items.push({
            type: "green",
            icon: iconCheck,
            text: `**Leverage Stable:** Net margin is **${kpis.net_margin_percent}%**, ensuring robust margin retention.`
        });
    }

    items.forEach(item => {
        const div = document.createElement("div");
        div.className = `advisory-alert alert-${item.type}`;
        const parsedText = escapeHTML(item.text).replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        div.innerHTML = `${item.icon}<div>${parsedText}</div>`;
        container.appendChild(div);
    });
}

// ─── BUILD MAIN FORECAST CHART ───────────────────────────────────────────────
function buildChart(historical, forecasts) {
    const canvas = document.getElementById("cashflowChart");
    if (!canvas || typeof Chart === "undefined") return;
    const ctx = canvas.getContext("2d");

    const monthlyHist = {};
    historical.forEach(tx => {
        const m = tx.date.substring(0, 7);
        if (!monthlyHist[m]) monthlyHist[m] = { income: 0, expense: 0 };
        if (tx.type === 'income') monthlyHist[m].income += tx.amount;
        else monthlyHist[m].expense += tx.amount;
    });

    const sortedHistMonths = Object.keys(monthlyHist).sort();
    const labels = [], actualIncome = [], actualExpense = [], predIncome = [], predExpense = [];

    sortedHistMonths.forEach(m => {
        labels.push(m);
        actualIncome.push(monthlyHist[m].income);
        actualExpense.push(monthlyHist[m].expense);
        predIncome.push(null);
        predExpense.push(null);
    });

    if (labels.length > 0) {
        const lastMonth = labels[labels.length - 1];
        predIncome[labels.length - 1] = monthlyHist[lastMonth].income;
        predExpense[labels.length - 1] = monthlyHist[lastMonth].expense;
    }

    forecasts.forEach(f => {
        labels.push(f.month);
        actualIncome.push(null);
        actualExpense.push(null);
        predIncome.push(f.income);
        predExpense.push(f.expense);
    });

    if (cashflowChart) cashflowChart.destroy();

    const gradientInc = ctx.createLinearGradient(0, 0, 0, 310);
    gradientInc.addColorStop(0, 'rgba(5, 150, 105, 0.18)');
    gradientInc.addColorStop(1, 'rgba(5, 150, 105, 0.0)');

    const gradientExp = ctx.createLinearGradient(0, 0, 0, 310);
    gradientExp.addColorStop(0, 'rgba(223, 27, 65, 0.14)');
    gradientExp.addColorStop(1, 'rgba(223, 27, 65, 0.0)');

    cashflowChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [
                {
                    label: 'Actual Income',
                    data: actualIncome,
                    borderColor: '#059669',
                    backgroundColor: gradientInc,
                    borderWidth: 2.5,
                    pointRadius: 3,
                    pointHoverRadius: 5,
                    fill: true,
                    tension: 0.32,
                    spanGaps: false
                },
                {
                    label: 'Actual Expense',
                    data: actualExpense,
                    borderColor: '#DF1B41',
                    backgroundColor: gradientExp,
                    borderWidth: 2.5,
                    pointRadius: 3,
                    pointHoverRadius: 5,
                    fill: true,
                    tension: 0.32,
                    spanGaps: false
                },
                {
                    label: 'Predicted Income',
                    data: predIncome,
                    borderColor: '#059669',
                    borderDash: [5, 5],
                    borderWidth: 2,
                    pointRadius: 2,
                    fill: false,
                    tension: 0.32,
                    spanGaps: true
                },
                {
                    label: 'Predicted Expense',
                    data: predExpense,
                    borderColor: '#635BFF',
                    borderDash: [5, 5],
                    borderWidth: 2,
                    pointRadius: 2,
                    fill: false,
                    tension: 0.32,
                    spanGaps: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: '#0A2540',
                    titleColor: '#FFFFFF',
                    bodyColor: '#E2E8F0',
                    padding: 10,
                    cornerRadius: 8,
                    callbacks: {
                        label: context => {
                            if (context.parsed.y === null) return null;
                            return ` ${context.dataset.label}: ${formatINR(context.parsed.y)}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    border: { color: '#E3E8EE' },
                    ticks: { color: '#697386', font: { size: 11 } }
                },
                y: {
                    grid: { color: '#EEF2F6' },
                    border: { display: false },
                    ticks: {
                        color: '#697386',
                        font: { size: 11 },
                        callback: v => formatINR(v, true)
                    }
                }
            }
        }
    });
}

// ─── WHAT-IF SIMULATOR ───────────────────────────────────────────────────────
function initWhatIfSliders() {
    const incomeSlider = document.getElementById("income-slider");
    const expenseSlider = document.getElementById("expense-slider");
    const incomeDisplay = document.getElementById("income-delta-display");
    const expenseDisplay = document.getElementById("expense-delta-display");

    function updateSliderTrack(slider) {
        const val = slider.value;
        const min = slider.min || -50;
        const max = slider.max || 50;
        const pct = ((val - min) / (max - min)) * 100;
        slider.style.background = `linear-gradient(to right, var(--color-primary) ${pct}%, #E3E8EE ${pct}%)`;
    }

    function updateDisplay(slider, displayEl) {
        const val = parseFloat(slider.value);
        displayEl.value = String(val);
        displayEl.className = 'slider-value' + (val < 0 ? ' negative' : val > 0 ? ' positive' : '');
        updateSliderTrack(slider);
    }

    incomeSlider.addEventListener("input", () => {
        updateDisplay(incomeSlider, incomeDisplay);
        clearTimeout(whatifDebounceTimer);
        whatifDebounceTimer = setTimeout(runWhatIfSimulation, 280);
    });

    expenseSlider.addEventListener("input", () => {
        updateDisplay(expenseSlider, expenseDisplay);
        clearTimeout(whatifDebounceTimer);
        whatifDebounceTimer = setTimeout(runWhatIfSimulation, 280);
    });

    updateSliderTrack(incomeSlider);
    updateSliderTrack(expenseSlider);

    [[incomeSlider, incomeDisplay], [expenseSlider, expenseDisplay]].forEach(([slider, field]) => {
        field.addEventListener("input", () => {
            if (field.value === "") return;
            const value = Number(field.value);
            if (!Number.isFinite(value)) return;
            slider.value = String(Math.max(-50, Math.min(50, value)));
            updateDisplay(slider, field);
            clearTimeout(whatifDebounceTimer);
            whatifDebounceTimer = setTimeout(runWhatIfSimulation, 280);
        });
        field.addEventListener("change", () => updateDisplay(slider, field));
    });
}

async function runWhatIfSimulation() {
    const incomeDelta = parseFloat(document.getElementById("income-slider").value);
    const expenseDelta = parseFloat(document.getElementById("expense-slider").value);
    const statusEl = document.getElementById("whatif-status");
    const runBtn = document.getElementById("btn-run-simulation");

    statusEl.textContent = "Running simulation...";
    statusEl.style.color = 'var(--color-text-secondary)';
    if (runBtn) runBtn.disabled = true;

    try {
        const res = await fetch(`${API_BASE}/forecast/whatif`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ income_delta_pct: incomeDelta, expense_delta_pct: expenseDelta })
        });
        if (!res.ok) throw new Error("Simulation request failed");

        const data = await res.json();
        buildWhatIfChart(_baseForecastCache || [], data.scenario || []);

        const netImpact = (data.scenario || []).reduce((acc, m) => acc + m.net, 0);
        const prefix = netImpact >= 0 ? '+' : '-';
        statusEl.textContent = `Simulated 12-month net: ${prefix}${formatINR(Math.abs(netImpact))}`;
        statusEl.style.color = netImpact >= 0 ? 'var(--color-success)' : 'var(--color-danger)';
    } catch (_err) {
        statusEl.textContent = "Simulation failed — verify backend status.";
        statusEl.style.color = 'var(--color-danger)';
    } finally {
        if (runBtn) runBtn.disabled = false;
    }
}

function resetWhatIf() {
    document.getElementById("income-slider").value = 0;
    document.getElementById("expense-slider").value = 0;
    document.getElementById("income-delta-display").value = "0";
    document.getElementById("expense-delta-display").value = "0";
    document.getElementById("income-delta-display").className = "slider-value";
    document.getElementById("expense-delta-display").className = "slider-value";
    document.getElementById("whatif-status").textContent = "";

    ["income-slider", "expense-slider"].forEach(id => {
        const s = document.getElementById(id);
        s.style.background = `linear-gradient(to right, var(--color-primary) 50%, #E3E8EE 50%)`;
    });

    if (_baseForecastCache) buildWhatIfChart(_baseForecastCache, _baseForecastCache);
}

function buildWhatIfChart(base, scenario) {
    const canvas = document.getElementById("whatifChart");
    if (!canvas || typeof Chart === "undefined") return;
    const ctx = canvas.getContext("2d");

    const labels = (scenario.length > 0 ? scenario : base).map(m => m.month);
    const baseNet = base.map(m => m.net);
    const scenarioNet = scenario.map(m => m.net);

    if (whatifChart) whatifChart.destroy();

    whatifChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels,
            datasets: [
                {
                    label: 'Base Forecast (Net)',
                    data: baseNet,
                    backgroundColor: 'rgba(99, 91, 255, 0.22)',
                    borderColor: '#635BFF',
                    borderWidth: 1.5,
                    borderRadius: 5
                },
                {
                    label: 'Scenario (Net)',
                    data: scenarioNet,
                    backgroundColor: scenarioNet.map(v => v >= 0 ? 'rgba(5, 150, 105, 0.35)' : 'rgba(223, 27, 65, 0.32)'),
                    borderColor: scenarioNet.map(v => v >= 0 ? '#059669' : '#DF1B41'),
                    borderWidth: 1.5,
                    borderRadius: 5
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true,
                    labels: { color: '#425466', font: { size: 11.5, weight: '500' } }
                },
                tooltip: {
                    backgroundColor: '#0A2540',
                    titleColor: '#FFFFFF',
                    bodyColor: '#E2E8F0',
                    padding: 10,
                    cornerRadius: 8,
                    callbacks: {
                        label: context => ` ${context.dataset.label}: ${formatINR(context.parsed.y)}`
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    border: { color: '#E3E8EE' },
                    ticks: { color: '#697386', font: { size: 10.5 } }
                },
                y: {
                    grid: { color: '#EEF2F6' },
                    border: { display: false },
                    ticks: {
                        color: '#697386',
                        font: { size: 11 },
                        callback: v => formatINR(v, true)
                    }
                }
            }
        }
    });
}

// ─── CHAT SYSTEM ─────────────────────────────────────────────────────────────
async function sendMessage() {
    const input = document.getElementById("chat-input");
    const sendBtn = document.getElementById("btn-chat-send");
    const text = input.value.trim();
    if (!text) return;

    appendChatMessage(text, "outgoing");
    input.value = "";
    if (sendBtn) sendBtn.disabled = true;

    const loadingBubble = appendChatMessage("Analyzing ledger and projections...", "incoming loading-bubble");

    try {
        const res = await fetch(`${API_BASE}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text })
        });
        if (!res.ok) throw new Error("Chat request failed");

        const data = await res.json();
        loadingBubble.remove();

        const formattedText = escapeHTML(data.response)
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\n/g, '<br>');

        appendChatMessage(formattedText, "incoming", true);
    } catch (_err) {
        loadingBubble.remove();
        appendChatMessage("Unable to reach the CFO Agent right now. Verify backend status and try again.", "incoming");
    } finally {
        if (sendBtn) sendBtn.disabled = false;
    }
}

function sendQuickPrompt(promptText) {
    document.getElementById("chat-input").value = promptText;
    sendMessage();
}

function appendChatMessage(content, senderClass, isHtml = false) {
    const historyBox = document.getElementById("chat-history-box");
    const messageDiv = document.createElement("div");
    messageDiv.className = `chat-message ${senderClass}`;

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";

    if (isHtml) bubble.innerHTML = content;
    else bubble.textContent = content;

    messageDiv.appendChild(bubble);
    historyBox.appendChild(messageDiv);
    historyBox.scrollTop = historyBox.scrollHeight;

    return messageDiv;
}

// ─── FETCH AUDIT & LOGS DATA ─────────────────────────────────────────────────
async function fetchAuditData() {
    const grid = document.getElementById("nist-grid");
    const consoleBox = document.getElementById("logs-console-box");

    try {
        const res = await fetch(`${API_BASE}/nist-audit`);
        if (res.ok === false) throw new Error("Failed to fetch NIST audit data");
        const data = await res.json();

        grid.innerHTML = "";
        if (!Array.isArray(data.checklist) || data.checklist.length === 0) {
            grid.innerHTML = `<div class="nist-card"><div class="nist-desc">No governance checks available.</div></div>`;
        } else {
            data.checklist.forEach(item => {
                const card = document.createElement("div");
                card.className = "nist-card";
                const badgeClass = item.status === "PASSED" ? "nist-badge-pass" : "nist-badge-warn";
                card.innerHTML = `
                    <div class="nist-header">
                        <span class="nist-title">${escapeHTML(item.standard_prong)}</span>
                        <span class="nist-badge ${badgeClass}">${escapeHTML(item.status)}</span>
                    </div>
                    <div class="nist-name">${escapeHTML(item.metric_name)}</div>
                    <div class="nist-desc">${escapeHTML(item.details)}</div>
                `;
                grid.appendChild(card);
            });
        }

        consoleBox.innerHTML = "";
        if (!Array.isArray(data.recent_logs) || data.recent_logs.length === 0) {
            consoleBox.innerHTML = `<div class="log-line text-muted">No governance audit events recorded yet.</div>`;
        } else {
            data.recent_logs.forEach(log => {
                const div = document.createElement("div");
                div.className = "log-line";

                let lvlClass = "log-info";
                if (log.level === "WARNING") lvlClass = "log-warning";
                if (log.level === "ERROR") lvlClass = "log-error";

                div.innerHTML = `
                    <span class="log-ts">[${escapeHTML(String(log.timestamp || '').split('.')[0])}]</span>
                    <span class="${lvlClass}">[${escapeHTML(log.level)}]</span>
                    <span class="log-mod">[${escapeHTML(log.module)}]</span>
                    <span>${escapeHTML(log.message)}</span>
                    ${log.details ? `<br><span class="log-ts" style="margin-left:18px;">-> ${escapeHTML(log.details)}</span>` : ""}
                `;
                consoleBox.appendChild(div);
            });
        }
    } catch (err) {
        console.error("Failed to load audit logs:", err);
        if (grid) {
            grid.innerHTML = `<div class="nist-card"><div class="nist-desc text-danger">Unable to load NIST checklist.</div></div>`;
        }
        if (consoleBox) {
            consoleBox.innerHTML = `<div class="log-line log-error">Failed to retrieve audit logs from backend.</div>`;
        }
    }
}

// ─── FILE UPLOAD ETL ─────────────────────────────────────────────────────────
function initFileIngestion() {
    const fileInput = document.getElementById("file-input");
    const dropZone = document.getElementById("drop-zone");
    const statusDiv = document.getElementById("upload-status");

    fileInput.addEventListener("change", e => {
        if (e.target.files.length > 0) uploadFile(e.target.files[0]);
    });

    ["dragenter", "dragover"].forEach(event => {
        dropZone.addEventListener(event, e => {
            e.preventDefault();
            dropZone.classList.add("dragover");
        }, false);
    });

    ["dragleave", "drop"].forEach(event => {
        dropZone.addEventListener(event, e => {
            e.preventDefault();
            dropZone.classList.remove("dragover");
        }, false);
    });

    dropZone.addEventListener("drop", e => {
        const files = e.dataTransfer.files;
        if (files.length > 0) uploadFile(files[0]);
    });

    async function uploadFile(file) {
        if (file.size > 100_000_000) {
            statusDiv.textContent = 'CSV exceeds the 100 MB limit.';
            fileInput.value = '';
            return;
        }
        statusDiv.innerHTML = `<div class="loading-spinner"></div><p class="text-secondary">Executing ETL validation and retraining forecast model...</p>`;

        const formData = new FormData();
        formData.append("file", file);

        try {
            const res = await fetch(`${API_BASE}/ingest`, { method: "POST", body: formData });
            let data;
            try {
                data = await res.json();
            } catch {
                throw new Error(`Upload failed (HTTP ${res.status}).`);
            }

            if (res.ok && data.status === "success") {
                const s = data.summary;
                statusDiv.innerHTML = `
                    <span class="text-success"><strong>Ingestion Successful</strong></span><br>
                    <span>${escapeHTML(data.message)}</span><br>
                    <span class="text-small text-secondary">
                        Inserted: <strong>${escapeHTML(s.inserted)}</strong> |
                        Duplicates: <strong>${escapeHTML(s.duplicates)}</strong> |
                        Warnings: <strong>${escapeHTML(s.anomalies)}</strong> |
                        Rejected: <strong>${escapeHTML(s.rejected)}</strong>
                    </span>
                `;
                await Promise.all([fetchDashboardData(), fetchAuditData()]);
            } else {
                throw new Error(data.detail || data.message || "Failed ingestion");
            }
        } catch (err) {
            statusDiv.textContent = err.message || "Upload failed. Check that this is a valid CSV and try again.";
        } finally {
            fileInput.value = "";
        }
    }
}
