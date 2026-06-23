const API_BASE_URL = "http://127.0.0.1:8000/api/v1";
let activeSampleId = null;
let samples = [];

// DOM Elements
const registerForm = document.getElementById("register-sample-form");
const measurementsForm = document.getElementById("measurements-form");
const searchInput = document.getElementById("search-location");
const samplesList = document.getElementById("samples-list");
const samplesCount = document.getElementById("samples-count");

const welcomePanel = document.getElementById("welcome-panel");
const workspacePanel = document.getElementById("workspace-panel");

const currentSampleLocation = document.getElementById("current-sample-location");
const currentSampleMeta = document.getElementById("current-sample-meta");
const currentSampleStatus = document.getElementById("current-sample-status");

const triggerAnalysisBtn = document.getElementById("trigger-analysis-btn");
const valErrorsBox = document.getElementById("validation-errors-box");
const valErrorsList = document.getElementById("validation-errors-list");
const valWarningsBox = document.getElementById("validation-warnings-box");
const valWarningsList = document.getElementById("validation-warnings-list");

const analysisReportBox = document.getElementById("analysis-report-box");
const wqiScoreNum = document.getElementById("wqi-score-num");
const wqiClassGrade = document.getElementById("wqi-classification-grade");
const analysisSummaryPreview = document.getElementById("analysis-summary-preview");
const reportMarkdownPreview = document.getElementById("report-markdown-preview");

// Initialize application
document.addEventListener("DOMContentLoaded", () => {
    // Set default date to now
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    document.getElementById("reg-date").value = now.toISOString().slice(0, 16);

    loadSamples();

    // Event Listeners
    registerForm.addEventListener("submit", handleRegisterSample);
    measurementsForm.addEventListener("submit", handleSaveMeasurements);
    triggerAnalysisBtn.addEventListener("click", handleTriggerAnalysis);
    searchInput.addEventListener("input", (e) => loadSamples(e.target.value));
});

// Load registered samples list
async function loadSamples(searchLocation = "") {
    try {
        let url = `${API_BASE_URL}/samples`;
        if (searchLocation) {
            url += `?location=${encodeURIComponent(searchLocation)}`;
        }
        const res = await fetch(url);
        if (!res.ok) throw new Error("Failed to load samples.");
        samples = await res.json();
        
        samplesCount.textContent = samples.length;
        renderSamplesList();
    } catch (err) {
        console.error(err);
    }
}

// Render sample items in sidebar
function renderSamplesList() {
    if (samples.length === 0) {
        samplesList.innerHTML = `<p style="text-align: center; color: var(--text-secondary); margin-top: 20px; font-size: 13px;">No samples found.</p>`;
        return;
    }

    samplesList.innerHTML = samples.map(sample => {
        const dateStr = new Date(sample.collection_date).toLocaleDateString();
        const activeClass = sample.id === activeSampleId ? 'active' : '';
        const statusClass = `status-${sample.status.toLowerCase()}`;
        return `
            <div class="sample-item ${activeClass}" onclick="selectSample(${sample.id})">
                <div class="sample-meta">
                    <span class="sample-location">${escapeHTML(sample.location)}</span>
                    <span class="status-badge ${statusClass}">${sample.status}</span>
                </div>
                <div class="sample-details-row">
                    <span>${escapeHTML(sample.source_type)}</span>
                    <span>${dateStr}</span>
                </div>
            </div>
        `;
    }).join("");
}

// Register new sample
async function handleRegisterSample(e) {
    e.preventDefault();
    const location = document.getElementById("reg-location").value.trim();
    const collection_date = document.getElementById("reg-date").value;
    const source_type = document.getElementById("reg-source").value;
    const notes = document.getElementById("reg-notes").value.trim() || null;

    try {
        const res = await fetch(`${API_BASE_URL}/samples`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ collection_date, location, source_type, notes })
        });
        if (!res.ok) throw new Error("Registration failed.");
        const newSample = await res.json();
        
        registerForm.reset();
        // Reset default date
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        document.getElementById("reg-date").value = now.toISOString().slice(0, 16);

        await loadSamples();
        selectSample(newSample.id);
    } catch (err) {
        alert("Failed to register water sample: " + err.message);
    }
}

// Select a sample to load into workspace
async function selectSample(id) {
    activeSampleId = id;
    renderSamplesList(); // Highlight current selection

    welcomePanel.style.display = "none";
    workspacePanel.style.display = "block";
    
    // Hide details initially while loading
    analysisReportBox.style.display = "none";
    valErrorsBox.style.display = "none";
    valWarningsBox.style.display = "none";
    measurementsForm.reset();
    triggerAnalysisBtn.disabled = true;

    try {
        const res = await fetch(`${API_BASE_URL}/samples/${id}`);
        if (!res.ok) throw new Error("Failed to load sample details.");
        const sample = await res.json();

        // Update header details
        currentSampleLocation.textContent = sample.location;
        const dateStr = new Date(sample.collection_date).toLocaleString();
        currentSampleMeta.textContent = `ID: ${sample.id} • Registered: ${dateStr} • Source: ${sample.source_type}`;
        
        // Update status badge
        currentSampleStatus.textContent = sample.status;
        currentSampleStatus.className = `status-badge status-${sample.status.toLowerCase()}`;

        // Populate measurements if present
        if (sample.measurements) {
            const m = sample.measurements;
            document.getElementById("m-temp").value = m.temperature ?? "";
            document.getElementById("m-turbidity").value = m.turbidity ?? "";
            document.getElementById("m-conductivity").value = m.conductivity ?? "";
            document.getElementById("m-tds").value = m.tds ?? "";
            document.getElementById("m-color").value = m.color ?? "";
            document.getElementById("m-odor").value = m.odor ?? "";
            document.getElementById("m-ph").value = m.ph ?? "";
            document.getElementById("m-do").value = m.dissolved_oxygen ?? "";
            document.getElementById("m-bod").value = m.bod ?? "";
            document.getElementById("m-cod").value = m.cod ?? "";
            document.getElementById("m-nitrate").value = m.nitrate ?? "";
            document.getElementById("m-phosphate").value = m.phosphate ?? "";
            document.getElementById("m-chloride").value = m.chloride ?? "";
            document.getElementById("m-hardness").value = m.hardness ?? "";
            document.getElementById("m-alkalinity").value = m.alkalinity ?? "";
            document.getElementById("m-total-coliforms").value = m.total_coliforms ?? "";
            document.getElementById("m-fecal-coliforms").value = m.fecal_coliforms ?? "";
            document.getElementById("m-ecoli").value = m.e_coli ?? "";
            document.getElementById("m-plate-count").value = m.total_plate_count ?? "";
            
            triggerAnalysisBtn.disabled = false;
        }

        // Populate report if present
        if (sample.report) {
            renderReport(sample.report);
        }
    } catch (err) {
        alert(err.message);
    }
}

// Ingest measurements
async function handleSaveMeasurements(e) {
    e.preventDefault();
    if (!activeSampleId) return;

    valErrorsBox.style.display = "none";
    valWarningsBox.style.display = "none";

    // Build payload: convert populated values to numbers, keep empty as null
    const payload = {};
    const inputMappings = {
        temperature: "m-temp",
        turbidity: "m-turbidity",
        conductivity: "m-conductivity",
        tds: "m-tds",
        color: "m-color",
        odor: "m-odor",
        ph: "m-ph",
        dissolved_oxygen: "m-do",
        bod: "m-bod",
        cod: "m-cod",
        nitrate: "m-nitrate",
        phosphate: "m-phosphate",
        chloride: "m-chloride",
        hardness: "m-hardness",
        alkalinity: "m-alkalinity",
        total_coliforms: "m-total-coliforms",
        fecal_coliforms: "m-fecal-coliforms",
        e_coli: "m-ecoli",
        total_plate_count: "m-plate-count"
    };

    for (const [key, elementId] of Object.entries(inputMappings)) {
        const val = document.getElementById(elementId).value.trim();
        if (val === "") {
            payload[key] = null;
        } else {
            // Check if parameter is a text field (color or odor)
            if (key === "color" || key === "odor") {
                payload[key] = val;
            } else {
                payload[key] = parseFloat(val);
            }
        }
    }

    try {
        const res = await fetch(`${API_BASE_URL}/samples/${activeSampleId}/measurements`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (res.status === 422) {
            const errData = await res.json();
            const errors = errData.detail.errors || ["Unknown validation failure."];
            showValidationErrors(errors);
            return;
        }

        if (!res.ok) throw new Error("Failed to commit measurements.");
        const result = await res.json();

        // Show warnings if any
        if (result.validation_warnings && result.validation_warnings.length > 0) {
            showValidationWarnings(result.validation_warnings);
        }

        // Refresh sample details
        await loadSamples();
        selectSample(activeSampleId);
        alert("Measurements recorded successfully!");
    } catch (err) {
        alert("Error saving measurements: " + err.message);
    }
}

// Trigger Agent Analysis
async function handleTriggerAnalysis() {
    if (!activeSampleId) return;

    triggerAnalysisBtn.disabled = true;
    triggerAnalysisBtn.textContent = "Analyzing Water Quality...";

    try {
        const res = await fetch(`${API_BASE_URL}/analysis/${activeSampleId}`, {
            method: "POST"
        });
        if (!res.ok) throw new Error("AI analysis run encountered an error.");
        const report = await res.json();

        // Refresh sample details
        await loadSamples();
        selectSample(activeSampleId);
        renderReport(report);
    } catch (err) {
        alert("Failed to analyze: " + err.message);
    } finally {
        triggerAnalysisBtn.textContent = "Generate AI Quality Report";
        triggerAnalysisBtn.disabled = false;
    }
}

// Display Agent Validation Rejections
function showValidationErrors(errors) {
    valErrorsList.innerHTML = errors.map(err => `<li>${escapeHTML(err)}</li>`).join("");
    valErrorsBox.style.display = "block";
    valErrorsBox.scrollIntoView({ behavior: 'smooth' });
}

// Display Agent Validation Warnings
function showValidationWarnings(warnings) {
    valWarningsList.innerHTML = warnings.map(warn => `<li>${escapeHTML(warn)}</li>`).join("");
    valWarningsBox.style.display = "block";
}

// Render the final report outputs
function renderReport(report) {
    wqiScoreNum.textContent = report.wqi_score;
    wqiClassGrade.textContent = report.wqi_classification;
    
    // Style the index badge based on classification
    wqiClassGrade.className = "wqi-grade";
    const gradeClass = report.wqi_classification.replace(" ", "").toLowerCase();
    wqiClassGrade.classList.add(`grade-${gradeClass}`);

    analysisSummaryPreview.innerHTML = parseMarkdown(report.diagnostic_summary + "\n\n### recommendations\n" + report.recommendations);
    reportMarkdownPreview.innerHTML = parseMarkdown(report.full_report_markdown);
    
    analysisReportBox.style.display = "block";
    analysisReportBox.scrollIntoView({ behavior: 'smooth' });
}

// Helper to escape HTML characters
function escapeHTML(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Lightweight Custom Markdown Renderer for rendering agent markdown directly in HTML
function parseMarkdown(md) {
    if (!md) return "";
    
    let html = md;

    // Headers
    html = html.replace(/^# (.*?)$/gm, "<h1>$1</h1>");
    html = html.replace(/^## (.*?)$/gm, "<h2>$1</h2>");
    html = html.replace(/^### (.*?)$/gm, "<h3>$1</h3>");
    
    // Bold
    html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
    
    // Bullets (handles lists beginning with - or *)
    html = html.replace(/^\s*[\-\*]\s+(.*?)$/gm, "<li>$1</li>");
    
    // Blockquotes
    html = html.replace(/^>\s?(.*?)$/gm, "<blockquote>$1</blockquote>");

    // Table parser
    const lines = html.split("\n");
    let inTable = false;
    let tableHTML = "";
    
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i].trim();
        if (line.startsWith("|") && line.endsWith("|")) {
            if (!inTable) {
                inTable = true;
                tableHTML = '<div style="overflow-x:auto;"><table>';
            }
            
            // Skip separators like |---|---|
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
    
    // Clean list formatting: wrap consecutive list tags into actual ul containers
    html = html.replace(/(<li>.*?<\/li>)/gs, "<ul>$1</ul>");
    
    // Clean up duplicate consecutive ul tags
    html = html.replace(/<\/ul>\s*<ul>/g, "");

    // Line breaks
    html = html.replace(/\n/g, "<br>");
    
    return html;
}
