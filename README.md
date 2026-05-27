# 🫁 PulmoCare

<div align="center">

![PulmoCare Banner](https://img.shields.io/badge/PulmoCare-Respiratory%20AI%20Diagnostics-0ea5e9?style=for-the-badge&logo=lungs&logoColor=white)

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Next.js](https://img.shields.io/badge/Next.js-Frontend-000000?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org)
[![TailwindCSS](https://img.shields.io/badge/TailwindCSS-Styling-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com)
[![Flask](https://img.shields.io/badge/Flask-Backend-000000?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?style=flat-square&logo=mongodb&logoColor=white)](https://mongodb.com/atlas)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

> **An advanced multimodal AI diagnostic system for early detection and severity prediction of Chronic Obstructive Pulmonary Disease (COPD) and Pneumonia — integrating chest X-rays, CT scans, respiratory audio, and clinical questionnaire data.**

[Features](#-features) · [Architecture](#-system-architecture) · [Tech Stack](#-tech-stack) · [Installation](#-installation) · [Usage](#-usage) · [Team](#-team) · [Conference](#-publication)

</div>



---

## 🔍 Overview

**PulmoCare** is a web-based, AI-driven diagnostic platform developed to assist clinicians in the early and accurate detection of **Chronic Obstructive Pulmonary Disease (COPD)** and **Pneumonia** — two of the leading causes of mortality worldwide. The system addresses a critical gap in resource-limited healthcare environments by automating multimodal analysis without requiring access to specialized pulmonologists.

The platform fuses four diagnostic modalities through a late-stage fusion engine:

| Modality | Input | Model |
|---|---|---|
| 🩻 Medical Imaging | Chest X-ray / CT Scan (JPG, PNG) | CNN (ResNet/VGG) |
| 🎙️ Respiratory Audio | Breathing sounds via digital stethoscope (WAV) | 1D-CNN + BiLSTM |
| 📋 Clinical Data | Questionnaire scores (mMRC, CAT, HAD, SGRQ) | Random Forest |
| 🔀 Fusion | All modalities combined | Weighted ensemble |

**Output:** Disease label (COPD / Pneumonia / Normal) + Severity score (GOLD staging) + Confidence score + Downloadable diagnostic report.

> ⚠️ **Disclaimer:** PulmoCare is a clinical decision-support tool. All outputs are intended to assist, not replace, certified medical professionals.

---

## ✨ Features

- **Multimodal Diagnosis** — Combines imaging, audio, and clinical data for superior accuracy over single-modality baselines
- **Severity Classification** — GOLD-stage severity prediction (Mild / Moderate / Severe)
- **Confidence Scoring** — Per-prediction reliability scores from the fusion engine
- **Interactive Dashboard** — Real-time Grad-CAM heatmaps, MFCC spectrograms, and questionnaire trend charts
- **Automated Report Generation** — Downloadable PDF reports with full diagnostic breakdown
- **Doctor Consultation Module** — Secure, consent-based sharing of diagnostic results with registered pulmonologists
- **Role-Based Access Control** — Separate portals for Patients, Doctors, and System Administrators
- **Secure & Private** — AES-256 encryption at rest, TLS 1.3 in transit, JWT authentication
- **Responsive UI** — Works across desktop, tablet, and mobile browsers

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENT (Browser)                              │
│               PulmoCare UI  ·  React + Tailwind CSS                  │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ API Calls (REST)
          ┌───────────────▼──────────────────┐
          │          BACKEND SERVER           │
          │   Flask  ·  Auth  ·  Upload       │
          │   Service  ·  History Service     │
          └──────┬────────────────┬───────────┘
                 │ Store/Retrieve │ Send Data
    ┌────────────▼──────┐   ┌────▼──────────────────────┐
    │     DATABASE       │   │         AI SERVER          │
    │  MongoDB Atlas     │   │  Image Model (CNN)         │
    │  · User Data       │   │  Audio Model (1D-CNN+BiLSTM│
    │  · Medical Records │   │  Clinical Model (RF)       │
    │  · Reports         │   │  Fusion Engine             │
    └────────────────────┘   └────────────────────────────┘
```

The system follows a **client-server architecture** with three decoupled layers: a **Next.js frontend**, a **Flask REST API backend**, and a dedicated **AI inference server** housing the trained ML models and fusion logic.

---

## 🛠️ Tech Stack

### Frontend
| Technology | Purpose |
|---|---|
| Next.js 14 | React-based SSR framework |
| Tailwind CSS | Utility-first styling |
| JavaScript / TypeScript | UI logic |

### Backend
| Technology | Purpose |
|---|---|
| Python 3.11 | Core language |
| Flask / FastAPI | REST API server |
| JWT / OAuth | Authentication |

### Machine Learning
| Library | Purpose |
|---|---|
| TensorFlow / PyTorch | CNN model training & inference |
| Scikit-learn | Random Forest, evaluation metrics |
| Librosa | Audio feature extraction (MFCC) |
| OpenCV | Image preprocessing |
| NumPy / Pandas | Data manipulation |
| Matplotlib / Seaborn | Visualization |

### Database & Storage
| Service | Purpose |
|---|---|
| MongoDB Atlas | Patient records, metadata |
| Cloudinary | X-ray, CT scan, audio file storage |

### DevOps & Tools
| Tool | Purpose |
|---|---|
| Git / GitHub | Version control |
| Docker | Containerization |
| Nginx + Gunicorn | Production deployment |
| Postman | API testing |
| VS Code / PyCharm / Jupyter | Development |

---

## 🧩 Project Modules

### Module 1 — User Interface
Responsive web interface supporting questionnaire input, file uploads (X-ray, CT, audio), and dashboard visualization. Built with Next.js and Tailwind CSS.

### Module 2 — Data Acquisition
Handles structured questionnaire data (mMRC, CAT, HAD, SGRQ), medical images (JPEG/PNG/DICOM), and respiratory audio (WAV). Manages secure storage and user-record linking.

### Module 3 — Data Preprocessing
- **Images:** Resizing, normalization, contrast enhancement, noise removal
- **Audio:** Denoising, segmentation, amplitude normalization
- **Questionnaire:** Missing value handling, feature encoding, score standardization

### Module 4 — Feature Extraction
- **Images:** Spatial features via CNN convolutional layers
- **Audio:** MFCCs, spectral contrast, pitch, frequency components via Librosa
- **Clinical:** Symptom indicators and statistical features from questionnaire scores

### Module 5 — Disease Prediction
- **CNN** → X-ray and CT scan classification (Normal / COPD / Pneumonia)
- **1D-CNN + BiLSTM** → Respiratory audio classification
- **Random Forest** → Questionnaire-based risk scoring

### Module 6 — Multimodal Fusion
Late-stage fusion combining predictions from all three branches using weighted averaging and ensemble techniques. Generates a unified diagnosis and GOLD severity stage.

### Module 7 — Result Visualization & Reporting
Supports PDF report download and secure doctor-sharing with user consent.

---

## 🚀 Installation

### Prerequisites

Ensure your system meets the following requirements before installation:

- **OS:** Windows 10/11, Ubuntu 20.04+, or macOS
- **Python:** 3.11
- **Node.js:** v16 or higher
- **pnpm:** v8 or higher (`npm install -g pnpm`)
- **Git:** Any recent version
- **MongoDB Atlas:** Active account with a cluster
- **Cloudinary:** Active account for media storage

### Hardware Requirements

| Component | Minimum | Recommended |
|---|---|---|
| CPU | 2 GHz Quad Core | Intel i5 / Ryzen 5+ |
| RAM | 8 GB | 16 GB |
| Storage | 256 GB SSD | 512 GB SSD |
| GPU | Optional | NVIDIA GTX 1650+ |
| Internet | Required | Stable broadband |

---

### Step-by-Step Setup

#### 1. Clone the Repository

```bash
git clone https://github.com/ben10eyson/Pulmocare.git
cd Pulmocare
```

#### 2. Set Up Python Virtual Environment

```bash
# Create virtual environment
python3.11 -m venv venv

# Activate — Linux / macOS
source venv/bin/activate

# Activate — Windows
venv\Scripts\activate
```

#### 3. Install Backend Dependencies

```bash
pip install -r requirements.txt
```

#### 4. Configure Environment Variables

Create a `.env` file in the root directory:

```env
# Database
MONGODB_URI=<your_mongodb_atlas_connection_string>

# Cloudinary
CLOUDINARY_CLOUD_NAME=<your_cloud_name>
CLOUDINARY_API_KEY=<your_api_key>
CLOUDINARY_API_SECRET=<your_api_secret>

# Auth
JWT_SECRET_KEY=<your_jwt_secret>
```

> ⚠️ Never commit your `.env` file. It is already listed in `.gitignore`.

#### 5. Start the Backend Server

```bash
python app.py
```

The backend API will be available at `http://localhost:5000`.

#### 6. Set Up the Frontend

```bash
cd frontend
pnpm install
```

#### 7. Start the Frontend Development Server

```bash
pnpm dev
```

Open your browser and navigate to: **http://localhost:3000**

#### 8. Verify the Installation

Confirm the following after launch:
- [ ] Application loads without console errors
- [ ] Login / Signup flows work correctly
- [ ] File upload (image/audio) succeeds
- [ ] API responses are received for test inputs
- [ ] Diagnosis results are generated and displayed

---

### Uninstallation

```bash
# Stop all running servers with Ctrl+C, then:

# Deactivate virtual environment
deactivate

# Remove project directory — Linux / macOS
rm -rf Pulmocare

# Remove project directory — Windows
rmdir /S /Q Pulmocare
```

Optionally delete associated records from MongoDB Atlas and Cloudinary.

---

## 📖 Usage

### Patient Workflow

1. **Register / Login** at `http://localhost:3000`
2. Navigate to **Start Analysis**
3. **Fill the health questionnaire** (mMRC, CAT, HAD, SGRQ scales)
4. **Upload medical files** (optional but improves accuracy):
   - Chest X-ray (JPG/PNG)
   - CT Scan (JPG/PNG)
   - Respiratory audio — WAV recorded via digital stethoscope
5. **Submit** for AI analysis
6. View **diagnosis results** including disease label, severity, and confidence score
7. Optionally **share the report** with a registered doctor via the Consult module

### Doctor Workflow

1. Log in via the **Doctor portal**
2. Access **shared patient reports** from the dashboard
3. Review AI-generated heatmaps, spectrograms, and clinical summaries
4. Download PDF reports for records or further review



## 🤖 ML Models

### Image Model — Convolutional Neural Network (CNN)

- **Architecture:** ResNet / VGG with transfer learning
- **Input:** Preprocessed chest X-ray or CT scan (normalized, resized)
- **Output:** Class probabilities [Normal, COPD, Pneumonia]
- **Explainability:** Grad-CAM heatmaps for localization of abnormalities

### Audio Model — 1D-CNN + BiLSTM

- **Feature Extraction:** Mel-Frequency Cepstral Coefficients (MFCCs) via Librosa
- **Architecture:** 1D-CNN for local frequency patterns + BiLSTM for temporal context
- **Input:** Segmented and denoised WAV audio
- **Output:** Normal / Abnormal classification with anomaly markers (wheezes, crackles)

### Clinical Model — Random Forest

- **Input:** Encoded questionnaire features (mMRC, CAT, HAD, SGRQ scores, demographics)
- **Output:** Risk score and disease likelihood (Low / Medium / High)
- **Robustness:** Ensemble of decision trees, handles missing values

### Fusion Engine

```
Final Prediction = Weighted_Average(P_image, P_audio, P_clinical)
Severity Score   = w1·L_class + w2·L_regression
```

Weighted ensemble combines modality-specific outputs. Confidence scores reflect inter-model agreement.

---

## 🧪 Testing

Testing was conducted across all major system modules using a combination of manual, functional, and integration testing approaches.

### Test Cases Summary

| # | Test Case | Description | Expected Result |
|---|---|---|---|
| TC-1 | X-ray / CT Upload & Analysis | Upload valid medical image, trigger CNN inference | Disease prediction + confidence score displayed |
| TC-2 | Audio Upload & Respiratory Analysis | Upload WAV file, extract MFCCs, classify sounds | Normal / Abnormal output with anomaly markers |
| TC-3 | Questionnaire Submission | Submit complete mMRC/CAT/HAD/SGRQ form | Risk score generated correctly |
| TC-4 | Multimodal Diagnosis | Submit all three modalities simultaneously | Fused final diagnosis with GOLD severity stage |
| TC-5 | Invalid Input Handling | Upload unsupported formats, submit incomplete forms | Graceful error messages, no system crash |

### Running Tests

```bash
# Backend unit tests
python -m pytest tests/ -v

# API endpoint testing
# Import the provided Postman collection: /docs/PulmoCare.postman_collection.json
```

---

## 📊 Performance Requirements

| Operation | Target Response Time |
|---|---|
| Questionnaire-based prediction | ≤ 3–5 seconds |
| Chest X-ray analysis (CNN) | ≤ 5–7 seconds |
| CT Scan analysis | ≤ 10–12 seconds |
| Respiratory audio analysis | ≤ 4–6 seconds |
| ML model inference | ≤ 2–3 seconds |
| Concurrent users supported | Up to 50 simultaneous sessions |

---

## 🔒 Security

PulmoCare enforces a comprehensive security model throughout all layers:

- **Authentication:** Hashed passwords (bcrypt / SHA-256) + JWT tokens
- **Encryption:** AES-256 at rest · TLS 1.3 in transit
- **Data Privacy:** Explicit patient consent required before storing or sharing medical files
- **Protection Against:** SQL Injection, XSS, CSRF, brute-force attacks
- **Audit Logging:** All system events and diagnostic actions are logged




## 🔭 Future Work

Planned enhancements for upcoming versions of PulmoCare:

- **Transformer-based models** — Vision Transformers (ViT) and attention mechanisms for improved feature extraction
- **IoT Integration** — Real-time monitoring via smart stethoscopes and wearable respiratory sensors
- **Cloud Deployment** — Scalable AWS / GCP deployment for multi-user and enterprise use
- **Mobile Application** — Dedicated iOS/Android app for remote and rural accessibility
- **Expanded Disease Coverage** — Detection of Asthma, Tuberculosis, Lung Cancer, and other respiratory conditions
- **Telemedicine Integration** — Native video consultation and real-time doctor collaboration features
- **Larger Datasets** — Training on clinically validated, demographically diverse datasets to reduce model bias
- **DICOM Support** — Native handling of full DICOM imaging formats from hospital PACS systems

---
## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.


