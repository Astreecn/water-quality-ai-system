const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

// State Management
let currentTab = "dashboard";
let activeSampleId = null;
let samples = [];
let currentPage = 1;
const itemsPerPage = 8;

// Filters State
let filterSearch = "";
let filterType = "";
let filterStatus = "";
let sortBy = "registration_date";
let sortOrder = "desc";

// Chart Instances for Dashboard (so we can destroy them before recreating)
let charts = {};

// DOM Elements
const notificationContainer = document.getElementById("notification-container");
const samplesListManager = document.getElementById("samples-list-manager");
const btnPagePrev = document.getElementById("btn-page-prev");
const btnPageNext = document.getElementById("btn-page-next");
const txtPageInfo = document.getElementById("txt-page-info");

// Active Sample Workspace Elements
const detailsWelcomePanel = document.getElementById("details-welcome-panel");
const detailsActiveWorkspace = document.getElementById("details-active-workspace");
const activeSampleTitle = document.getElementById("active-sample-title");
const activeSampleMeta = document.getElementById("active-sample-meta");
const activeSampleStatusBadge = document.getElementById("active-sample-status-badge");
const lblParameterType = document.getElementById("lbl-parameter-type");
const dynamicParameterInputs = document.getElementById("dynamic-parameter-inputs");

// Dynamic forms
const editSampleMetadataForm = document.getElementById("edit-sample-metadata-form");
const dynamicMeasurementsForm = document.getElementById("dynamic-measurements-form");

// Validation elements
const valErrorsBox = document.getElementById("val-errors-box");
const valErrorsList = document.getElementById("val-errors-list");
const valWarningsBox = document.getElementById("val-warnings-box");
const valWarningsList = document.getElementById("val-warnings-list");

// Lab results elements
const secLabResultsDisplay = document.getElementById("sec-lab-results-display");
const tblLabResultsBody = document.getElementById("tbl-lab-results-body");
const btnTriggerAnalysis = document.getElementById("btn-trigger-analysis");

// Report elements
const analysisReportSection = document.getElementById("analysis-report-section");
const reportHistoryDropdown = document.getElementById("report-history-dropdown");
const activeWqiScore = document.getElementById("active-wqi-score");
const activeWqiClass = document.getElementById("active-wqi-class");
const activeComplianceLbl = document.getElementById("active-compliance-lbl");
const activeRiskLbl = document.getElementById("active-risk-lbl");
const activeRecommendationsLbl = document.getElementById("active-recommendations-lbl");
const activeReportMarkdown = document.getElementById("active-report-markdown");

// Global cached standard details per type
let cachedStandards = {};
// Selected sample's full payload
let activeSampleData = null;

// Initialize Application
document.addEventListener("DOMContentLoaded", () => {
    // Set default dates to now
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    const dateInput = document.getElementById("new-collection-date");
    if (dateInput) {
        dateInput.value = now.toISOString().slice(0, 16);
    }

    // Set search listener with debounce
    const searchField = document.getElementById("search-input");
    if (searchField) {
        let debounceTimer;
        searchField.addEventListener("input", (e) => {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                filterSearch = e.target.value.trim();
                currentPage = 1;
                loadSamples();
            }, 300);
        });
    }

    // Load initial views
    loadDashboard();
    loadLaboratoryProfile();
});

// Switch view tabs
function switchTab(tabId) {
    currentTab = tabId;
    
    // Update nav links
    document.querySelectorAll(".nav-item").forEach(item => {
        item.classList.remove("active");
    });
    const activeNav = document.getElementById(`nav-${tabId}`);
    if (activeNav) activeNav.classList.add("active");

    // Update views
    document.querySelectorAll(".tab-content").forEach(view => {
        view.classList.remove("active");
    });
    const activeView = document.getElementById(`tab-view-${tabId}`);
    if (activeView) activeView.classList.add("active");

    // Reload tab-specific actions
    if (tabId === "dashboard") {
        loadDashboard();
    } else if (tabId === "samples") {
        loadSamples();
    }
}

// ----------------------------------------------------
// UI Notification Popups
// ----------------------------------------------------
function showNotification(message, type = "success") {
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    
    let icon = "";
    if (type === "success") {
        icon = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg>`;
    } else if (type === "error") {
        icon = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>`;
    } else {
        icon = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>`;
    }

    toast.innerHTML = `${icon} <span>${escapeHTML(message)}</span>`;
    notificationContainer.appendChild(toast);
    
    // Trigger animation
    setTimeout(() => toast.classList.add("show"), 10);
    
    // Dismiss automatically
    setTimeout(() => {
        toast.classList.remove("show");
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ----------------------------------------------------
// Dashboard Loading & Analytics
// ----------------------------------------------------
async function loadDashboard() {
    try {
        const res = await fetch(`${API_BASE_URL}/dashboard/stats`);
        if (!res.ok) throw new Error("Failed to load dashboard metrics.");
        const data = await res.json();
        
        // Populate Summary Cards
        document.getElementById("dash-total").textContent = data.total_samples;
        document.getElementById("dash-completed").textContent = data.completed_analysis;
        document.getElementById("dash-pending").textContent = data.pending_analysis;

        // Group counts
        document.getElementById("dash-type-drinking").textContent = data.drinking_water;
        document.getElementById("dash-type-surface").textContent = data.surface_water;
        document.getElementById("dash-type-waste").textContent = data.waste_water;
        document.getElementById("dash-type-industrial").textContent = data.industrial_effluent;
        document.getElementById("dash-type-irrigation").textContent = data.irrigation_water;
        document.getElementById("dash-type-ground").textContent = data.groundwater;

        // Render charts
        renderDashboardCharts(data);

        // Populate recent activities table
        const recentBody = document.getElementById("recent-activities-list");
        if (data.recent_activity.length === 0) {
            recentBody.innerHTML = `<tr><td colspan="5" style="text-align: center; color: var(--text-secondary);">No sample records.</td></tr>`;
        } else {
            recentBody.innerHTML = data.recent_activity.map(act => {
                const dateStr = new Date(act.date).toLocaleString();
                const statusClass = `status-${act.status.toLowerCase()}`;
                return `
                    <tr>
                        <td><b>#${act.id}</b></td>
                        <td>${escapeHTML(act.sample_name)}</td>
                        <td>${escapeHTML(act.sample_type)}</td>
                        <td>${dateStr}</td>
                        <td><span class="status-badge ${statusClass}">${act.status}</span></td>
                    </tr>
                `;
            }).join("");
        }

    } catch (err) {
        showNotification(err.message, "error");
    }
}

function renderDashboardCharts(data) {
    // Helper to destroy previous chart
    const resetChart = (key) => {
        if (charts[key]) {
            charts[key].destroy();
        }
    };

    Chart.defaults.color = "#9CA3AF";
    Chart.defaults.borderColor = "rgba(255, 255, 255, 0.05)";

    // 1. Samples Type Chart
    resetChart("types");
    const typeCanvas = document.getElementById("chart-samples-by-type");
    if (typeCanvas) {
        charts["types"] = new Chart(typeCanvas, {
            type: "doughnut",
            data: {
                labels: data.samples_by_type.map(x => x.type),
                datasets: [{
                    data: data.samples_by_type.map(x => x.count),
                    backgroundColor: ["#06B6D4", "#3B82F6", "#F59E0B", "#EF4444", "#10B981", "#8B5CF6"],
                    borderWidth: 1,
                    borderColor: "rgba(11, 15, 25, 0.8)"
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "right" } }
            }
        });
    }

    // 2. Monthly Registration Trends
    resetChart("monthly");
    const monthlyCanvas = document.getElementById("chart-monthly-trends");
    if (monthlyCanvas) {
        charts["monthly"] = new Chart(monthlyCanvas, {
            type: "bar",
            data: {
                labels: data.monthly_trends.map(x => x.month),
                datasets: [{
                    label: "Samples Registered",
                    data: data.monthly_trends.map(x => x.count),
                    backgroundColor: "rgba(6, 182, 212, 0.4)",
                    borderColor: "#06B6D4",
                    borderWidth: 1.5,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
            }
        });
    }

    // 3. WQI Trends (Line Chart)
    resetChart("wqi");
    const wqiCanvas = document.getElementById("chart-wqi-trends");
    if (wqiCanvas) {
        charts["wqi"] = new Chart(wqiCanvas, {
            type: "line",
            data: {
                labels: data.wqi_trends.map(x => x.sample_name),
                datasets: [{
                    label: "WQI Score",
                    data: data.wqi_trends.map(x => x.wqi),
                    fill: false,
                    borderColor: "#10B981",
                    tension: 0.3,
                    pointBackgroundColor: "#06B6D4",
                    pointRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, max: 150 } }
            }
        });
    }

    // 4. Compliance Ratio
    resetChart("compliance");
    const compCanvas = document.getElementById("chart-compliance-dist");
    if (compCanvas) {
        charts["compliance"] = new Chart(compCanvas, {
            type: "pie",
            data: {
                labels: data.compliance_distribution.map(x => x.status),
                datasets: [{
                    data: data.compliance_distribution.map(x => x.count),
                    backgroundColor: ["#10B981", "#EF4444", "#3B82F6"],
                    borderWidth: 1,
                    borderColor: "rgba(11, 15, 25, 0.8)"
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "right" } }
            }
        });
    }

    // 5. Top Failed Parameters
    resetChart("failed");
    const failedCanvas = document.getElementById("chart-failed-parameters");
    if (failedCanvas) {
        charts["failed"] = new Chart(failedCanvas, {
            type: "bar",
            data: {
                labels: data.failed_parameter_trends.map(x => x.parameter),
                datasets: [{
                    label: "Exceedance Count",
                    data: data.failed_parameter_trends.map(x => x.count),
                    backgroundColor: "rgba(239, 68, 68, 0.5)",
                    borderColor: "#EF4444",
                    borderWidth: 1
                }]
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { x: { beginAtZero: true, ticks: { precision: 0 } } }
            }
        });
    }
}

// ----------------------------------------------------
// Samples Management Tab
// ----------------------------------------------------
async function loadSamples() {
    try {
        let url = `${API_BASE_URL}/samples?page=${currentPage}&limit=${itemsPerPage}`;
        if (filterSearch) url += `&search=${encodeURIComponent(filterSearch)}`;
        if (filterType) url += `&type=${encodeURIComponent(filterType)}`;
        if (filterStatus) url += `&status=${encodeURIComponent(filterStatus)}`;
        url += `&sort_by=${sortBy}&sort_order=${sortOrder}`;

        const res = await fetch(url);
        if (!res.ok) throw new Error("Failed to load samples list.");
        samples = await res.json();
        
        renderSamplesSidebarList();
        updatePaginationUI();
    } catch (err) {
        showNotification(err.message, "error");
    }
}

function renderSamplesSidebarList() {
    if (samples.length === 0) {
        samplesListManager.innerHTML = `<p style="text-align: center; color: var(--text-secondary); margin-top: 20px;">No samples found.</p>`;
        return;
    }

    samplesListManager.innerHTML = samples.map(s => {
        const dateStr = new Date(s.collection_date).toLocaleDateString();
        const activeClass = s.id === activeSampleId ? 'active' : '';
        const statusClass = `status-${s.status.toLowerCase()}`;
        
        let wqiBadge = "";
        if (s.wqi !== null && s.wqi !== undefined) {
            wqiBadge = `<span class="status-badge" style="background: rgba(6, 182, 212, 0.08); color: var(--primary); margin-left: 6px;">WQI: ${s.wqi}</span>`;
        }

        return `
            <div class="sample-item ${activeClass}" onclick="selectSample(${s.id})">
                <div class="sample-meta">
                    <span class="sample-location" style="font-size: 13px;">${escapeHTML(s.sample_name)}</span>
                    <div>
                        <span class="status-badge ${statusClass}">${s.status}</span>
                        ${wqiBadge}
                    </div>
                </div>
                <div class="sample-details-row">
                    <span>${escapeHTML(s.sample_type)}</span>
                    <span>${dateStr}</span>
                </div>
            </div>
        `;
    }).join("");
}

function updatePaginationUI() {
    txtPageInfo.textContent = `Page ${currentPage}`;
    btnPagePrev.disabled = currentPage === 1;
    // If we received fewer items than limit, disable next button
    btnPageNext.disabled = samples.length < itemsPerPage;
}

function changePage(direction) {
    currentPage += direction;
    loadSamples();
}

function applyFilters() {
    filterType = document.getElementById("filter-type").value;
    filterStatus = document.getElementById("filter-status").value;
    sortBy = document.getElementById("sort-by").value;
    sortOrder = document.getElementById("sort-order").value;
    currentPage = 1;
    loadSamples();
}

// Select sample and open dynamic workspaces
async function selectSample(id) {
    activeSampleId = id;
    renderSamplesSidebarList(); // re-render selection highlighting
    
    detailsWelcomePanel.style.display = "none";
    detailsActiveWorkspace.style.display = "block";

    // Hide conditional elements during loading
    secLabResultsDisplay.style.display = "none";
    analysisReportSection.style.display = "none";
    valErrorsBox.style.display = "none";
    valWarningsBox.style.display = "none";
    
    try {
        const res = await fetch(`${API_BASE_URL}/samples/${id}`);
        if (!res.ok) throw new Error("Failed to load sample details.");
        const data = await res.json();
        activeSampleData = data;

        // 1. Populate Workspace header details
        activeSampleTitle.textContent = data.sample_name;
        const dateStr = new Date(data.collection_date).toLocaleString();
        activeSampleMeta.textContent = `ID: ${data.id} • Registered: ${dateStr} • Collected By: ${data.collected_by || 'N/A'}`;
        activeSampleStatusBadge.textContent = data.status;
        activeSampleStatusBadge.className = `status-badge status-${data.status.toLowerCase()}`;

        // 2. Populate Registry Form details
        document.getElementById("edit-sample-name").value = data.sample_name;
        document.getElementById("edit-sample-type").value = data.sample_type;
        document.getElementById("edit-source-location").value = data.source_location;
        
        // Format date string for local inputs
        const colDate = new Date(data.collection_date);
        colDate.setMinutes(colDate.getMinutes() - colDate.getTimezoneOffset());
        document.getElementById("edit-collection-date").value = colDate.toISOString().slice(0, 16);
        
        document.getElementById("edit-collected-by").value = data.collected_by || "";
        document.getElementById("edit-received-by").value = data.received_by || "";
        document.getElementById("edit-field-observation").value = data.field_observation || "";

        // 3. Dynamic parameter inputs loading
        lblParameterType.textContent = data.sample_type;
        await buildDynamicParameterForm(data.sample_type);

        // 4. Fill current measurements if present
        populateIngestedParameters(data.parameters);

        // 5. Render Laboratory Results table
        renderLabResultsTable(data.parameters);

        // 6. Report display mapping
        renderAIReportDetails(data);

    } catch (err) {
        showNotification(err.message, "error");
    }
}

// Build dynamic form inputs from standards
async function buildDynamicParameterForm(sampleType) {
    dynamicParameterInputs.innerHTML = `<div class="loading-indicator"><div class="spinner"></div>Loading standards...</div>`;
    
    try {
        let standards = cachedStandards[sampleType];
        if (!standards) {
            const res = await fetch(`${API_BASE_URL}/standards?sample_type=${encodeURIComponent(sampleType)}`);
            if (!res.ok) throw new Error("Failed to load standards config.");
            standards = await res.json();
            cachedStandards[sampleType] = standards;
        }

        // Group standards by category
        const categories = {};
        standards.forEach(std => {
            if (!categories[std.parameter_category]) {
                categories[std.parameter_category] = [];
            }
            categories[std.parameter_category].push(std);
        });

        // Generate HTML
        let html = "";
        for (const [catName, params] of Object.entries(categories)) {
            html += `
                <div class="param-category">
                    <h3>${escapeHTML(catName)} Parameters</h3>
            `;
            
            params.forEach(p => {
                const limitText = p.max_value ? `Max limit: ${p.max_value} ${p.unit || ''}` : (p.min_value ? `Min: ${p.min_value} ${p.unit || ''}` : 'No limit');
                
                // Decide input type (color and odor are text)
                const isText = ["color", "odor"].includes(p.parameter_name);
                const stepAttr = isText ? "" : `type="number" step="any"`;
                const textAttr = isText ? `type="text" placeholder="e.g. Clear, Odorless"` : `placeholder="${limitText}"`;

                html += `
                    <div class="form-group">
                        <label for="param-input-${p.parameter_name}">
                            ${escapeHTML(p.parameter_label)} ${p.unit ? `(${p.unit})` : ''}
                        </label>
                        <input id="param-input-${p.parameter_name}" data-param="${p.parameter_name}" data-unit="${p.unit || ''}" class="form-input dynamic-param-field" ${stepAttr} ${textAttr}>
                    </div>
                `;
            });
            
            html += `</div>`;
        }

        dynamicParameterInputs.innerHTML = html;

    } catch (err) {
        dynamicParameterInputs.innerHTML = `<p style="color: var(--danger); font-size: 13px;">Error building standards fields: ${err.message}</p>`;
    }
}

// Populate input values if sample has ingested parameters
function populateIngestedParameters(parameters) {
    if (!parameters || parameters.length === 0) return;
    parameters.forEach(p => {
        const input = document.getElementById(`param-input-${p.parameter_name}`);
        if (input) {
            input.value = p.parameter_value;
        }
    });
}

// Render Results display table
function renderLabResultsTable(parameters) {
    if (!parameters || parameters.length === 0) {
        secLabResultsDisplay.style.display = "none";
        return;
    }

    const type = activeSampleData.sample_type;
    const standards = cachedStandards[type] || [];
    const stdMap = {};
    standards.forEach(std => {
        stdMap[std.parameter_name] = std;
    });

    tblLabResultsBody.innerHTML = parameters.map(p => {
        const std = stdMap[p.parameter_name];
        const label = std ? std.parameter_label : p.parameter_name.replace("_", " ").title();
        const unit = p.parameter_unit || "";
        
        let statusBadge = `<span class="badge-ok">Compliant</span>`;
        let limitText = "No Limit";
        
        if (std) {
            const min_v = std.min_value;
            const max_v = std.max_value;
            if (min_v !== null && max_v !== null) {
                limitText = `${min_v} - ${max_v}`;
            } else if (min_v !== null) {
                limitText = `&ge; ${min_v}`;
            } else if (max_v !== null) {
                limitText = `&le; ${max_v}`;
            }

            try {
                const valFloat = parseFloat(p.parameter_value);
                if (!isNaN(valFloat)) {
                    if (min_v !== null && valFloat < min_v) {
                        statusBadge = `<span class="badge-exceeded">Exceeded (Low)</span>`;
                    } else if (max_v !== null && valFloat > max_v) {
                        statusBadge = `<span class="badge-exceeded">Exceeded</span>`;
                    }
                }
            } catch (err) {
                // String parameter warnings
                if (!["clear", "odorless", "none", "n/a", "no"].includes(p.parameter_value.toLowerCase())) {
                    statusBadge = `<span class="badge-exceeded">Anomaly</span>`;
                }
            }
        }

        return `
            <tr>
                <td><b>${escapeHTML(label)}</b></td>
                <td>${escapeHTML(p.parameter_value)}</td>
                <td>${limitText}</td>
                <td>${escapeHTML(unit)}</td>
                <td>${statusBadge}</td>
            </tr>
        `;
    }).join("");

    secLabResultsDisplay.style.display = "block";
}

// Render WQI scorecard & report preview
function renderAIReportDetails(sampleDetail) {
    const history = sampleDetail.reports || [];
    if (history.length === 0) {
        analysisReportSection.style.display = "none";
        return;
    }

    // Update history dropdown list
    reportHistoryDropdown.innerHTML = history.map((rep, idx) => {
        const dateStr = new Date(rep.generated_date).toLocaleString();
        return `<option value="${rep.id}">${idx === 0 ? 'Latest: ' : ''}${dateStr} (${rep.ai_model_used})</option>`;
    }).join("");

    // Render the latest report contents
    const latest = history[history.length - 1]; // reports is sorted chronologically
    renderReport(latest);
}

function renderReport(report) {
    activeWqiScore.textContent = report.wqi !== null ? report.wqi : "--";
    activeWqiClass.textContent = report.compliance_status || "N/A";
    
    // Style badge
    activeWqiClass.className = "wqi-grade";
    const gradeClass = (report.compliance_status || "Good").replace(" ", "").toLowerCase();
    activeWqiClass.classList.add(`grade-${gradeClass}`);

    activeComplianceLbl.textContent = report.compliance_status || "N/A";
    activeRiskLbl.textContent = report.risk_level || "Low";
    
    // Style Risk Level indicator
    activeRiskLbl.style.color = report.risk_level === "Critical" || report.risk_level === "High" ? "var(--danger)" : (report.risk_level === "Medium" ? "var(--warning)" : "var(--success)");

    activeRecommendationsLbl.innerHTML = parseMarkdown(report.recommendations || "Maintain typical checks.");
    activeReportMarkdown.innerHTML = parseMarkdown(report.report_text);
    
    analysisReportSection.style.display = "block";
}

// Select report history
function handleSelectHistoricalReport(reportId) {
    if (!reportId) return;
    const rep = activeSampleData.reports.find(r => r.id == reportId);
    if (rep) {
        renderReport(rep);
    }
}

// ----------------------------------------------------
// API Ingestion Submissions
// ----------------------------------------------------

// Register New Sample
async function handleRegisterNewSample(e) {
    e.preventDefault();
    const name = document.getElementById("new-sample-name").value.trim();
    const type = document.getElementById("new-sample-type").value;
    const location = document.getElementById("new-source-location").value.trim();
    const date = document.getElementById("new-collection-date").value;
    const collectedBy = document.getElementById("new-collected-by").value.trim();
    const receivedBy = document.getElementById("new-received-by").value.trim();
    const fieldObs = document.getElementById("new-field-observation").value.trim();

    try {
        const res = await fetch(`${API_BASE_URL}/samples`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                sample_name: name,
                sample_type: type,
                source_location: location,
                collection_date: date,
                collected_by: collectedBy,
                received_by: receivedBy,
                field_observation: fieldObs
            })
        });

        if (!res.ok) throw new Error("Sample registration endpoint error.");
        const newSample = await res.json();
        
        showNotification("Water sample registered successfully!");
        document.getElementById("new-sample-register-form").reset();
        
        // Reset default dates
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        document.getElementById("new-collection-date").value = now.toISOString().slice(0, 16);

        // Switch to browse tab and highlight
        activeSampleId = newSample.id;
        switchTab("samples");
        await selectSample(newSample.id);
    } catch (err) {
        showNotification(err.message, "error");
    }
}

// Save measurements
async function handleSaveMeasurements(e) {
    e.preventDefault();
    if (!activeSampleId) return;

    valErrorsBox.style.display = "none";
    valWarningsBox.style.display = "none";

    const payload = {};
    const inputs = dynamicParameterInputs.querySelectorAll(".dynamic-param-field");
    inputs.forEach(input => {
        const key = input.dataset.param;
        const val = input.value.trim();
        if (val === "") {
            payload[key] = null;
        } else {
            // Check if parameter is a text field
            if (["color", "odor"].includes(key)) {
                payload[key] = val;
            } else {
                payload[key] = parseFloat(val);
            }
        }
    });

    try {
        const res = await fetch(`${API_BASE_URL}/samples/${activeSampleId}/measurements`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (res.status === 422) {
            const errData = await res.json();
            const errors = errData.detail.errors || ["Laboratory bounds validation failed."];
            showValidationErrors(errors);
            showNotification("Measurements validation failed.", "error");
            return;
        }

        if (!res.ok) throw new Error("Failed to post measurements.");
        const data = await res.json();

        if (data.validation_warnings && data.validation_warnings.length > 0) {
            showValidationWarnings(data.validation_warnings);
        }

        showNotification("Laboratory readings committed successfully!");
        
        // Refresh details
        await selectSample(activeSampleId);
        loadSamples();
    } catch (err) {
        showNotification(err.message, "error");
    }
}

function showValidationErrors(errors) {
    valErrorsList.innerHTML = errors.map(err => `<li>${escapeHTML(err)}</li>`).join("");
    valErrorsBox.style.display = "block";
    valErrorsBox.scrollIntoView({ behavior: 'smooth' });
}

function showValidationWarnings(warnings) {
    valWarningsList.innerHTML = warnings.map(warn => `<li>${escapeHTML(warn)}</li>`).join("");
    valWarningsBox.style.display = "block";
}

// Save Metadata Updates
async function handleSaveSampleMetadata(e) {
    e.preventDefault();
    if (!activeSampleId) return;

    const name = document.getElementById("edit-sample-name").value.trim();
    const type = document.getElementById("edit-sample-type").value;
    const location = document.getElementById("edit-source-location").value.trim();
    const date = document.getElementById("edit-collection-date").value;
    const collectedBy = document.getElementById("edit-collected-by").value.trim();
    const receivedBy = document.getElementById("edit-received-by").value.trim();
    const fieldObs = document.getElementById("edit-field-observation").value.trim();

    try {
        const res = await fetch(`${API_BASE_URL}/samples/${activeSampleId}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                sample_name: name,
                sample_type: type,
                source_location: location,
                collection_date: date,
                collected_by: collectedBy,
                received_by: receivedBy,
                field_observation: fieldObs
            })
        });

        if (!res.ok) throw new Error("Failed to save registry updates.");
        showNotification("Sample registration metadata updated!");
        
        // Refresh details
        await selectSample(activeSampleId);
        loadSamples();
    } catch (err) {
        showNotification(err.message, "error");
    }
}

// Delete Sample
async function handleDeleteSampleClick() {
    if (!activeSampleId) return;
    if (!confirm("Are you sure you want to permanently delete this water sample record, along with all results and historical reports?")) return;

    try {
        const res = await fetch(`${API_BASE_URL}/samples/${activeSampleId}`, {
            method: "DELETE"
        });
        if (!res.ok) throw new Error("Failed to delete sample.");
        
        showNotification("Water sample deleted successfully.");
        activeSampleId = null;
        
        detailsActiveWorkspace.style.display = "none";
        detailsWelcomePanel.style.display = "flex";
        
        loadSamples();
    } catch (err) {
        showNotification(err.message, "error");
    }
}

// Trigger AI Report Generation
async function handleTriggerAIReport(isRegen = false) {
    if (!activeSampleId) return;

    btnTriggerAnalysis.disabled = true;
    btnTriggerAnalysis.textContent = "Initiating Gemini AI Analysis Engine...";

    showNotification("Contacting Google Gemini API... This may take a moment.", "info");

    try {
        const res = await fetch(`${API_BASE_URL}/analysis/${activeSampleId}`, {
            method: "POST"
        });
        if (!res.ok) throw new Error("Gemini AI Engine encountered an error generating reports.");
        const report = await res.json();

        showNotification(isRegen ? "AI report regenerated successfully!" : "AI compliance assessment generated!");
        
        // Reload details
        await selectSample(activeSampleId);
    } catch (err) {
        showNotification(err.message, "error");
    } finally {
        btnTriggerAnalysis.disabled = false;
        btnTriggerAnalysis.textContent = "Generate Gemini AI Report";
    }
}

// Download PDF Report
function handleDownloadPDF() {
    if (!activeSampleId) return;
    window.open(`${API_BASE_URL}/reports/${activeSampleId}/pdf`, "_blank");
}

// ----------------------------------------------------
// Laboratory Profile Settings Tab
// ----------------------------------------------------
async function loadLaboratoryProfile() {
    try {
        const res = await fetch(`${API_BASE_URL}/laboratory-profile`);
        if (res.status === 404) return;
        if (!res.ok) throw new Error("Failed to load laboratory profile details.");
        
        const data = await res.json();
        document.getElementById("prof-lab-name").value = data.laboratory_name;
        document.getElementById("prof-lab-address").value = data.laboratory_address;
        document.getElementById("prof-lab-email").value = data.laboratory_email;
        document.getElementById("prof-lab-phone").value = data.laboratory_phone;
        document.getElementById("prof-lab-accreditation").value = data.accreditation_number;
    } catch (err) {
        console.error(err);
    }
}

async function handleSaveLabProfile(e) {
    e.preventDefault();
    const name = document.getElementById("prof-lab-name").value.trim();
    const address = document.getElementById("prof-lab-address").value.trim();
    const email = document.getElementById("prof-lab-email").value.trim();
    const phone = document.getElementById("prof-lab-phone").value.trim();
    const accreditation = document.getElementById("prof-lab-accreditation").value.trim();

    try {
        const res = await fetch(`${API_BASE_URL}/laboratory-profile`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                laboratory_name: name,
                laboratory_address: address,
                laboratory_email: email,
                laboratory_phone: phone,
                accreditation_number: accreditation
            })
        });

        if (!res.ok) throw new Error("Failed to update profile configurations.");
        showNotification("Laboratory profile configurations saved!");
        loadLaboratoryProfile();
    } catch (err) {
        showNotification(err.message, "error");
    }
}

// ----------------------------------------------------
// Helper Utilities
// ----------------------------------------------------
function escapeHTML(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Custom Markdown Parser for browser rendering
function parseMarkdown(md) {
    if (!md) return "";
    
    let html = md;

    // Remove markdown code blocks if any
    html = html.replace(/```markdown/g, "").replace(/```/g, "");

    // Headers
    html = html.replace(/^# (.*?)$/gm, "<h1>$1</h1>");
    html = html.replace(/^## (.*?)$/gm, "<h2>$1</h2>");
    html = html.replace(/^### (.*?)$/gm, "<h3>$1</h3>");
    
    // Bold
    html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
    
    // Bullet items
    html = html.replace(/^\s*[\-\*]\s+(.*?)$/gm, "<li>$1</li>");
    
    // Quotes
    html = html.replace(/^>\s?(.*?)$/gm, "<blockquote>$1</blockquote>");

    // Table parsing
    const lines = html.split("\n");
    let inTable = false;
    let tableHTML = "";
    
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i].trim();
        if (line.startsWith("|") && line.endsWith("|")) {
            if (!inTable) {
                inTable = true;
                tableHTML = '<div class="results-table-container"><table class="results-table">';
            }
            
            // Skip separators
            if (line.includes("---")) {
                continue;
            }
            
            const cells = line.split("|").slice(1, -1);
            const isHeader = !tableHTML.includes("<thead>");
            const tag = isHeader ? "th" : "td";
            
            let row = "<tr>" + cells.map(c => `<${tag}>${c.trim()}</${tag}>`).join("") + "</tr>";
            
            if (isHeader) {
                tableHTML += "<thead>" + row + "</thead><tbody>";
            } else {
                tableHTML += row;
            }
        } else {
            if (inTable) {
                inTable = false;
                tableHTML += "</tbody></table></div>";
                lines[i] = tableHTML + "\n" + lines[i];
                tableHTML = "";
            }
        }
    }
    
    if (inTable) {
        tableHTML += "</tbody></table></div>";
        lines[lines.length - 1] += tableHTML;
    }
    
    html = lines.join("\n");
    
    // Lists grouping
    html = html.replace(/(<li>.*?<\/li>)/gs, "<ul>$1</ul>");
    html = html.replace(/<\/ul>\s*<ul>/g, "");

    // Line breaks
    html = html.replace(/\n/g, "<br>");
    
    return html;
}
