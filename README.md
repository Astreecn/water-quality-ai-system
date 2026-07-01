<img src="images/banner.png" alt="Astrext AquaSentinel Banner" width="100%">

<div align="center">

# Astrext AquaSentinel

### AI-Powered Water Quality Analysis & Laboratory Management System

[![Version](https://img.shields.io/badge/Version-1.1.0-00d4ff?style=for-the-badge)](.)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Gemini AI](https://img.shields.io/badge/Gemini_2.5_Flash-AI_Engine-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://deepmind.google/technologies/gemini/)
[![License](https://img.shields.io/badge/License-Academic-purple?style=for-the-badge)](.)
[![Status](https://img.shields.io/badge/Status-Completed-success?style=for-the-badge)](.)

**Astrext AquaSentinel** is an intelligent environmental laboratory management platform that combines **FastAPI**, **SQLAlchemy**, **Google Gemini AI**, and a sleek **dark-mode web frontend** to automate the full lifecycle of water quality testing — from sample registration to AI-generated compliance reports and downloadable PDF exports.

[📸 Screenshots](#-screenshots) · [🚀 Quick Start](#-quick-start) · [🗂️ API Reference](#️-api-reference) · [🏗️ Architecture](#️-architecture) · [🧪 Running Tests](#-running-tests)

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Screenshots](#-screenshots)
- [Tech Stack](#-tech-stack)
- [Architecture](#️-architecture)
- [Quick Start](#-quick-start)
- [Environment Variables](#-environment-variables)
- [API Reference](#️-api-reference)
- [System Workflow](#-system-workflow)
- [Running Tests](#-running-tests)
- [Project Structure](#-project-structure)
- [Future Improvements](#-future-improvements)
- [Author & Acknowledgements](#-author--acknowledgements)

---

## 🌊 Overview

**Astrext AquaSentinel** is a capstone project developed for the **Industrial Laboratory and Technology** programme at the **Malawi University of Business and Applied Sciences (MUBAS)**. The platform enables environmental laboratories to:

- 📌 Register and track water samples (Drinking Water, Groundwater, Surface Water, Waste Water, Industrial Effluent, Irrigation Water)
- 🔬 Capture physical, chemical, microbiological, and heavy metal measurements
- 🤖 Perform **AI-assisted** water quality analysis using **Google Gemini 2.5 Flash**
- 📊 Calculate the **Water Quality Index (WQI)** mathematically
- 📈 Visualize laboratory statistics through interactive analytics dashboards (Chart.js)
- 📄 Generate **branded PDF laboratory reports** (ReportLab) with full compliance metadata

---

## ✨ Key Features

| Feature | Description |
|---|---|
| **Sample Management** | Register, search, filter, sort, and paginate water samples with full chain-of-custody tracking |
| **Multi-Category Measurements** | Capture physical, chemical, microbiological, and heavy metal parameters with standards validation |
| **AI Data Validation** | Gemini AI validates measurement data for physical/chemical inconsistencies before acceptance |
| **WQI Calculator** | Dynamic Water Quality Index (WQI) engine with WHO & US EPA compliance standards |
| **AI Analysis Reports** | Gemini 2.5 Flash generates comprehensive multi-section compliance and risk assessment reports |
| **PDF Report Export** | Branded, professionally formatted PDF reports with accreditation details and parameter tables |
| **Analytics Dashboard** | Interactive charts — distribution donuts, monthly trends, WQI line charts, failed parameter bar charts |
| **Laboratory Profile** | Configurable lab name, address, accreditation number, and contact details embedded in reports |
| **Offline Fallback** | Rule-based fallback engine when Gemini API is unavailable — no downtime |
| **REST API with Docs** | Auto-generated OpenAPI (Swagger) documentation at `/docs` |

---

## 📸 Screenshots

### 🖥️ Analytics Dashboard
> Live sample statistics, sample type distribution chart, monthly registration trends, and WQI trend analysis.

![Dashboard Overview](images/dashboard.PNG)

---

### 📊 Dashboard Analytics — Lower Panel
> Top failed laboratory parameters, compliance status distribution, and recent lab registration activity feed.

![Dashboard Analytics](images/dashboard-analytics.PNG)

---

### 🧪 Water Samples Manager & AI Report Viewer
> Browse, search, and filter registered samples. View the AI-generated compliance report with WQI score, risk level, and mitigation advice inline.

![Water Samples & AI Report](images/water-samples.PNG)

---

### 📝 Water Sample Registration
> Quick intake form for registering new water samples with sample classification type, source location, collection date, field observations, and personnel chain-of-custody.

![Sample Registration](images/sample-registration.PNG)

---

### 🏛️ Laboratory Profile Configuration
> Configure laboratory name, accreditation number, address, and contact details. These are automatically embedded into every generated PDF report.

![Laboratory Profile](images/laboratory-profile.PNG)

---

### 📄 Branded PDF Laboratory Report
> Professional, ISO/IEC 17025-ready PDF report with sample metadata, full parameter table with compliance status indicators, WQI evaluation, and AI-generated executive summary.

![PDF Report](images/pdf-report.PNG)

---

## 🛠️ Tech Stack

### Backend
| Technology | Purpose |
|---|---|
| **Python 3.12+** | Core runtime |
| **FastAPI 0.110+** | REST API framework with automatic OpenAPI docs |
| **SQLAlchemy 2.0+** | ORM and database abstraction layer |
| **Pydantic v2** | Data validation and serialization schemas |
| **Uvicorn** | ASGI server |
| **Google GenAI SDK** | Gemini 2.5 Flash AI integration |
| **ReportLab** | Professional PDF report generation |
| **SQLite** | Lightweight local relational database |

### Frontend
| Technology | Purpose |
|---|---|
| **HTML5** | Semantic markup |
| **Vanilla CSS3** | Custom dark glassmorphism UI theme |
| **Vanilla JavaScript (ES6+)** | SPA routing, API communication, and DOM manipulation |
| **Chart.js** | Interactive analytics charts (CDN) |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Frontend (Browser)                          │
│         HTML5 + CSS3 + Vanilla JS + Chart.js                    │
│   Dashboard │ Water Samples │ Register │ Lab Profile            │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTP REST API calls
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                               │
│                  (127.0.0.1:8000)                               │
│                                                                 │
│  ┌───────────┐  ┌────────────┐  ┌──────────┐  ┌─────────────┐  │
│  │  routes   │  │  agents    │  │ services │  │   models    │  │
│  │ (REST API)│  │(Collection │  │  ┌─────┐ │  │  (ORM)      │  │
│  │           │  │ + Report   │  │  │ WQI │ │  │             │  │
│  │ /samples  │  │ Agents)    │  │  │Calc │ │  │  Sample     │  │
│  │ /analysis │  │            │  │  └─────┘ │  │  Parameter  │  │
│  │ /reports  │  │  Gemini    │  │  ┌─────┐ │  │  AIReport   │  │
│  │ /dashboard│  │  2.5 Flash │  │  │ PDF │ │  │  Standards  │  │
│  │ /standards│  │            │  │  │ Gen │ │  │  LabProfile │  │
│  └───────────┘  └────────────┘  │  └─────┘ │  └─────────────┘  │
│                                 └──────────┘                    │
└────────────────────────────┬────────────────────────────────────┘
                             │ SQLAlchemy ORM
                             ▼
                    ┌────────────────┐
                    │  SQLite DB     │
                    │ local_data.db  │
                    └────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12 or higher
- A Google Gemini API key *(optional — system works offline without it)*

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/astrext-aquasentinel.git
cd astrext-aquasentinel
```

### 2. Create and Activate a Virtual Environment

```bash
# Create virtual environment
python -m venv .venv

# Activate — Windows
.venv\Scripts\activate

# Activate — Linux/macOS
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure Environment Variables

Create a `backend/.env` file (see [Environment Variables](#-environment-variables)):

```env
GEMINI_API_KEY=your_gemini_api_key_here
DATABASE_URL=sqlite:///./local_data.db
RESET_DATABASE=False
```

> ℹ️ The system runs fully offline without a Gemini API key using a built-in rule-based fallback engine.

### 5. Run the Backend Server

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 6. Open the Frontend

Open `frontend/index.html` directly in your browser:

```
file:///path/to/astrext-aquasentinel/frontend/index.html
```

Or serve it with a simple HTTP server:

```bash
cd frontend
python -m http.server 5500
# Then open: http://localhost:5500
```

### 7. Explore the API Docs

Interactive Swagger UI is available at:

```
http://127.0.0.1:8000/docs
```

---

## 🔐 Environment Variables

Create a `backend/.env` file with the following variables:

| Variable | Description | Default |
|---|---|---|
| `GEMINI_API_KEY` | Your Google Gemini API key for AI analysis | `""` (offline mode) |
| `DATABASE_URL` | SQLAlchemy database connection URL | `sqlite:///./local_data.db` |
| `RESET_DATABASE` | Set to `True` to drop and recreate tables on startup | `False` |

> ⚠️ **Never commit your `.env` file**. It is already listed in `.gitignore`.

---

## 🗂️ API Reference

All API routes are prefixed with `/api/v1`.

### 🧫 Water Samples

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/samples` | Register a new water sample |
| `GET` | `/api/v1/samples` | List samples (search, filter, paginate, sort) |
| `GET` | `/api/v1/samples/{id}` | Get a specific sample with full details |
| `PUT` | `/api/v1/samples/{id}` | Update a sample's metadata |
| `DELETE` | `/api/v1/samples/{id}` | Delete a sample and its data |

### 🔬 Laboratory Measurements

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/samples/{id}/measurements` | Submit and validate parameter measurements |

### 🤖 AI Analysis & Reports

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/analysis/{sample_id}` | Run AI analysis and generate a report |
| `GET` | `/api/v1/reports/{sample_id}` | Retrieve the latest AI report for a sample |
| `GET` | `/api/v1/reports/{sample_id}/pdf` | Download the branded PDF report |

### 📊 Dashboard

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/dashboard/stats` | Full dashboard statistics and chart data |

### 📏 Standards

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/standards` | List water quality standards (filterable by sample type) |

### 🏛️ Laboratory Profile

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/laboratory-profile` | Get the current lab profile |
| `PUT` | `/api/v1/laboratory-profile` | Create or update the lab profile |

---

## 🔄 System Workflow

```
Register Sample  →  Submit Measurements  →  AI Validation  →  AI Analysis
      │                     │                    │                  │
 (name, type,          (pH, TDS, E.coli,    (Gemini checks     (Gemini 2.5
  location,             turbidity, heavy      for physical/      generates
  personnel)             metals, etc.)       chemical errors)   full report)
                                                                      │
                                                                      ▼
                                              PDF Download  ←  View Report
                                              (ReportLab)      (WQI, Risk,
                                                              Compliance)
```

**Sample Status Lifecycle:** `Registered` → `Measured` → `Analyzed`

**Supported Water Types:**
- 🚰 Drinking Water
- 🌊 Surface Water
- 🌱 Groundwater
- ♻️ Waste Water
- 🏭 Industrial Effluent
- 🌾 Irrigation Water

---

## 🧪 Running Tests

```bash
# From the project root (with venv active)
pytest backend/tests/ -v
```

The test suite (`backend/tests/test_flow.py`) covers the full end-to-end workflow:
- Sample registration
- Measurement submission and validation
- AI analysis triggering
- Report retrieval

---

## 📁 Project Structure

```
astrext-aquasentinel/
│
├── backend/
│   ├── app/
│   │   ├── agents.py          # Gemini AI agents (collection + report)
│   │   ├── config.py          # Pydantic settings & environment loader
│   │   ├── database.py        # SQLAlchemy engine, session, migrations, seeding
│   │   ├── main.py            # FastAPI app factory & CORS middleware
│   │   ├── models.py          # ORM models (Sample, Parameter, AIReport, Standards, LabProfile)
│   │   ├── routes.py          # All API route handlers
│   │   ├── schemas.py         # Pydantic request/response schemas
│   │   └── services/
│   │       ├── pdf_generator.py   # ReportLab PDF report builder
│   │       └── wqi_calculator.py  # Water Quality Index calculation engine
│   ├── tests/
│   │   └── test_flow.py       # End-to-end integration tests
│   └── requirements.txt
│
├── frontend/
│   ├── index.html             # Single-page application shell
│   ├── styles.css             # Dark glassmorphism theme
│   └── app.js                 # SPA logic, API calls, Chart.js integration
│
├── images/
│   ├── banner.png             # Project banner
│   ├── dashboard.PNG          # Dashboard screenshot
│   ├── dashboard-analytics.PNG
│   ├── water-samples.PNG
│   ├── sample-registration.PNG
│   ├── laboratory-profile.PNG
│   └── pdf-report.PNG
│
├── local_data.db              # SQLite database (auto-generated, gitignored)
├── .env                       # Environment variables (gitignored)
├── .gitignore
└── README.md
```

---

## 🚧 Future Improvements

- [ ] **Multi-user authentication** (JWT-based login and role management)
- [ ] **PostgreSQL support** for production-grade deployments
- [ ] **GIS/mapping integration** to visualize sampling locations geographically
- [ ] **Mobile-responsive design** and PWA support
- [ ] **IoT sensor integration** for real-time continuous monitoring data ingestion
- [ ] **Predictive AI models** for water quality forecasting
- [ ] **Regulatory compliance automation** with country-specific standards databases
- [ ] **Cloud deployment** (Docker, AWS / GCP ready)
- [ ] **Export to CSV / Excel** in addition to PDF
- [ ] **Email notification system** for non-compliant sample alerts

---

## 👤 Author & Acknowledgements

**Author:** Noel Chikweza  
**Programme:** Industrial Laboratory and Technology  
**Institution:** Malawi University of Business and Applied Sciences (MUBAS)  
**Year:** 2026  
**Type:** Capstone Project

> Special thanks to the Department of Industrial Laboratory and Technology, MUBAS, for providing the academic environment and guidance necessary for the successful completion of this project.

---

<div align="center">

**⚠️ Academic Use Only**

*This project was developed for academic and research purposes as part of a university capstone project.*

---

Made with 💙 for cleaner water · **Astrext AquaSentinel v1.1.0**

</div>
