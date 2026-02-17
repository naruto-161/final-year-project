# Final Year Project – Setup & Run Guide

This document explains how to configure and run the Backend, Frontend, Testing, and Training modules.

---

## Prerequisites

Make sure the following versions are installed:

* Python 3.13.1 or higher
* Node.js 20.19.4 or higher
* npm 11.8.0 or higher

Check versions:

```powershell
python --version
node -v
npm -v
```

---

## Additional System Dependency

### FFmpeg (Required)

This project requires **FFmpeg** for audio decoding and conversion (used by the Backend).

Download from:
[https://ffmpeg.org/download.html](https://ffmpeg.org/download.html)

After installation, verify:

```powershell
ffmpeg -version
```

Make sure FFmpeg is added to your system PATH.

---

# Backend (FastAPI)

## 1. Navigate to backend directory

```powershell
cd path\to\Final Year Project\backend
```

## 2. Create virtual environment

```powershell
python -m venv venv
```

## 3. Activate virtual environment

```powershell
venv\Scripts\activate
```

## 4. Install dependencies

```powershell
pip install -r requirements.txt
```

## 5. Run server

```powershell
uvicorn app.main:app --reload
```

## 6. Access backend

API Base URL:

```
http://127.0.0.1:8000/
```

Swagger Docs:

```
http://127.0.0.1:8000/docs
```

---

# Frontend (React)

## 1. Navigate to frontend directory

```powershell
cd path\to\Final Year Project\frontend
```

## 2. Install dependencies

```powershell
npm install
```

## 3. Start development server

```powershell
npm run dev
```

Frontend will start on the local development port shown in the terminal.

---

# Testing (WebSocket Testing)

This module tests the ASR WebSocket endpoint from the backend.

## 1. Navigate to testing directory

```powershell
cd path\to\Final Year Project\testing
```

## 2. Create virtual environment

```powershell
python -m venv venv
```

## 3. Activate virtual environment

```powershell
venv\Scripts\activate
```

## 4. Install dependencies

```powershell
pip install -r requirements.txt
```

## 5. Run test script

```powershell
python test_ws.py
```

Ensure the backend server is running before executing this test.

---

# Training

The `training` directory contains the Google Colab notebook file used for model training.

To run training:

1. Open the `.ipynb` file in Google Colab.
2. Execute cells sequentially.

Training is designed for Google Colab and does not run locally by default.

---

## Live Demo

[https://rt-stt.vercel.app](https://rt-stt.vercel.app)

Open this URL in a browser to access the live application.

---
