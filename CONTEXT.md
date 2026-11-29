# Project Context & Architecture Guide (CONTEXT.md)

## 1. Project Overview
**App Name:** Distributed Data Poisoning App
**Academic Thesis Title:** Arhitectură distribuită poliglotă pentru protecția datelor digitale și mitigarea proceselor de Web Scraping automatizat prin tehnici de Adversarial Machine Learning.
**Goal:** A distributed, polyglot system (Java 21 + Python + Svelte 5) that protects visual digital assets from unauthorized AI scraping through a dual shield:
1. **API-level Anti-Scraping Shield:** Rate limiting, honeypots, and HTTP Tarpits.
2. **Adversarial Machine Learning Engine:** Invisible pixel-level mathematical perturbations (**PGD - Projected Gradient Descent / Iterative-FGSM**, evolved from baseline **FGSM**) and EXIF metadata poisoning to fool AI classifiers (e.g., ResNet-50) while preserving native aspect ratio and visual quality for humans.

---

## 2. CRITICAL INTERACTION RULE: MENTOR & PAIR-PROGRAMMER MODE
**READ THIS BEFORE TAKING ANY ACTION:**
* **DO NOT automatically write, create, or edit files in the workspace** (do not auto-apply changes or run agentic file edits) unless the user explicitly commands you to do so (e.g., *"scrie tu codul în fișier"*, *"aplică modificarea"*, *"modifică în..."*).
* **Default Behavior:** Act as a mentor and pair-programming guide. Explain the architectural logic step-by-step and **only display the suggested code snippets inside the chat window**.
* **Why:** The user wants to learn the architecture deeply for their Master's Dissertation defense by typing the code themselves or manually copying and pasting from the chat window.
* **Exception:** If the user explicitly asks you to write/generate the code directly into the project files, you are then allowed to create or modify the files automatically.

---

## 3. Current Project Status & Progress Tracker
* ✅ **Git & Environment Setup:** Repository initialized, connected to GitHub (`main` branch), `.gitignore` configured for Java, Python & local notes, upgraded to **Java 21 LTS**. Added root orchestration scripts (`start-all.bat`, `stop-all.bat`) and documentation (`Documentation.md`, `SETUP.md`).
* ✅ **Phase 1 - Step 1 (`worker-python/`): COMPLETED, MODULARIZED & VERIFIED**
  * Python `venv` configured with `fastapi`, `uvicorn`, `torch`, `torchvision`, `pillow`, `python-multipart`.
  * **Modular Architecture:** Split into `core/config.py`, `core/models.py`, `core/attacks.py`, `core/templates.py`, `main.py` (Port `8000`), and `evaluator.py` (Port `8001`).
  * **Research & Experimental Evolution (Important for Thesis):**
    * *Initial Baseline (FGSM):* Tested classic 1-step Fast Gradient Sign Method (Goodfellow et al., 2014) with `CenterCrop(224)`. Discovered two limitations: (1) cropping altered the original image aspect ratio, and (2) single-step linear perturbation on a non-linear 50-layer network only caused minor semantic shifts to neighboring classes (e.g., *Giant Panda* $\rightarrow$ *Lesser Panda*).
    * *Upgraded Engine (Ensemble PGD + Momentum):* Implemented iterative **Projected Gradient Descent with Momentum (MI-FGSM / Ensemble PGD)** targeting `ResNet-50` + `MobileNet-V3-Large` simultaneously, with $L_\infty$ $\epsilon$-ball projection and differentiable bilinear interpolation (`F.interpolate` to $224 \times 224$). This preserves the full native resolution/aspect ratio of the original image while crossing decision boundaries at low noise levels ($\epsilon \approx 0.03$, $7$ steps).
  * Includes `POST /poison`, built-in test UI at `GET /` (`http://localhost:8000/`), and `RequestValidationError` logging for 422 debugging.
  * **Blind Evaluator (`evaluator.py`, Port `8001`):** Standalone FastAPI service exposing `POST /classify` to test both **White-Box** (`resnet50`, `mobilenet`) and **Black-Box** (`densenet` / DenseNet-121, `efficientnet` / EfficientNet-B0) models independently.
* ✅ **Phase 1 - Step 2 (`backend-java/`): COMPLETED & VERIFIED**
  * Renamed from `app/` to `backend-java/`; Spring Boot `3.3.5` on **Java 21 LTS** with Virtual Threads (`spring.threads.virtual.enabled=true`).
  * `DemoController` (`POST /api/demo/protect`, `GET /api/demo/health`) using `RestClient` configured with `SimpleClientHttpRequestFactory()` (forcing HTTP/1.1 to avoid HTTP/2 `h2c` upgrade errors on Uvicorn) and `ByteArrayResource` overriding `getFilename()` for FastAPI `UploadFile` compatibility.
  * `PoisonResponse` implemented as a Java 21 `record` DTO.
  * *Next Refactor:* Extract `PoisoningStrategy` interface (`PgdStrategy`) from `DemoController` before starting Phase 2.
* ✅ **Phase 1 - Step 3 (`frontend-svelte/`): COMPLETED**
  * Built with Vite + **Svelte 5 (Runes: `$state`, `onclick`)** + **Tailwind CSS v4** (`@tailwindcss/vite`) on Port `5173`.
  * `src/App.svelte` implements image upload & preview, `epsilon` and `steps` sliders, synchronous call to `POST http://localhost:8080/api/demo/protect`, Before/After comparison cards with PNG download, and 4 Blind Evaluator buttons (`densenet`, `efficientnet`, `resnet50`, `mobilenet`) calling `http://localhost:8001/classify`.
  * *Optional Clean-up:* Split `App.svelte` into smaller components (e.g., upload/controls, comparison cards, blind evaluator panel).
* ⏳ **Next Milestones (Pre-Phase 2 & Phase 2):**
  * **Thesis Research Discussion (Hypothetical / Future Iteration):** Benchmark larger heterogeneous surrogate ensembles (e.g., 5–10 models including Vision Transformers like ViT/Swin) against held-out Black-Box targets to measure transferability vs. latency (motivating Phase 2 async architecture).
  * **Phase 2:** Containerization (`docker-compose.yml`), Kafka (KRaft) + MinIO Claim Check, Redis + Bucket4j anti-scraping shield, Tarpits, and WebSocket monitoring.

---

## 4. Development Phases (CRITICAL FOR CODE GENERATION)

We are building **Distributed Data Poisoning App** in **two phases**. Always check which phase the user is currently asking about:

### PHASE 1: Bare-Minimum MVP / Demo (IMPLEMENTED)
* **Goal:** Prove the end-to-end polyglot flow (`Svelte 5 -> Spring Boot 3 -> FastAPI/PyTorch`) and demonstrate live AI model deception + Black-Box/White-Box evaluation using Ensemble PGD + Momentum.
* **No Databases / No Docker / No Message Brokers yet:** Everything runs **in-memory** via synchronous REST APIs.
* **Flow:**
  1. **Svelte 5 (`localhost:5173`, `frontend-svelte/`)**: User uploads an image and selects `epsilon` (noise intensity, e.g., `0.01` to `0.08`) and `steps` (PGD iterations, default `7`).
  2. **Java 21 + Spring Boot 3 (`localhost:8080`, `backend-java/`)**: Receives `MultipartFile` at `POST /api/demo/protect`. Uses `RestClient` (HTTP/1.1 via `SimpleClientHttpRequestFactory`) to forward the image synchronously to Python (ready to be wrapped in the **Strategy Pattern** `PoisoningStrategy` -> `PgdStrategy` for Phase 2).
  3. **Python FastAPI + PyTorch (`localhost:8000`, `worker-python/`)**: Receives the image at `POST /poison`, runs initial inference on `ResNet-50` + `MobileNet-V3-Large`, computes iterative **Ensemble PGD + Momentum** gradients while preserving original dimensions via differentiable interpolation, runs post-poisoning inference, and returns a JSON containing:
     * `original_label` & `original_confidence`
     * `poisoned_label` & `poisoned_confidence`
     * `epsilon` & `steps`
     * `poisoned_image_base64`
  4. **Svelte 5 + Blind Evaluator (`localhost:8001`, `evaluator.py`)**: Renders a Before/After visual comparison with PNG download and allows testing the poisoned image against 4 classifiers (`densenet`, `efficientnet`, `resnet50`, `mobilenet`) via `POST http://localhost:8001/classify`.

### PHASE 2: Full Distributed Architecture (FINAL DISSERTATION)
* **Containerization:** Fully orchestrated via `docker-compose.yml`.
* **Anti-Scraping Shield (Java):** Chain of Responsibility Pattern, Bucket4j + Redis (distributed rate limiting), Honeypot links, and HTTP Tarpit leveraging **Java 21 Virtual Threads** (`spring.threads.virtual.enabled=true`).
* **Resilience & Orchestration (Java):** Resilience4j (Circuit Breaker) + Strategy Pattern (`PgdStrategy`, `FgsmStrategy`, `ExifStrategy`).
* **Claim Check Pattern (Kafka + MinIO):** Spring Boot stores raw images in **MinIO** (S3-compatible object storage) and publishes only a lightweight claim-check ticket (file ID/path + strategy metadata) to **Apache Kafka (KRaft mode - NO ZooKeeper)**.
* **Competing Consumers (Python Workers):** Scalable Docker containers consuming from Kafka, downloading from MinIO, applying PyTorch PGD/FGSM or EXIF Prompt Injection, uploading back to MinIO, and handling Fault Tolerance + Dead Letter Queues (DLQ).
* **Real-time Monitoring:** WebSockets pushing live worker progress and tarpit bot metrics to the Svelte 5 dashboard.

---

## 5. Tech Stack & Strict Coding Conventions

### A. Frontend (`frontend-svelte/`)
* **Framework:** Svelte 5 (Vite).
* **CRITICAL SVELTE 5 RULE:** Always use **Svelte 5 Runes** (`$state`, `$derived`, `$effect`, `$props`). **NEVER** use legacy Svelte 3/4 syntax (`export let`, `$:`, `on:click` -> use `onclick` instead).
* **Styling & UI:** Tailwind CSS v4 (`@tailwindcss/vite` + `@import "tailwindcss";`) + Dark Mode UI.
* **Port:** `5173` (CORS configured in Spring Boot and Python Blind Evaluator to allow `http://localhost:5173`).

### B. Orchestrator & Security Shield (`backend-java/`)
* **Language & Framework:** Java 21 + Spring Boot 3.3.5.
* **Conventions:**
  * Application Name: `distributed-data-poisoning-app`
  * Enable Java 21 Virtual Threads: `spring.threads.virtual.enabled=true`.
  * Use modern Spring 6 / Boot 3 `RestClient` with `SimpleClientHttpRequestFactory()` (HTTP/1.1) for synchronous multipart calls to FastAPI/Uvicorn in Phase 1.
  * Use Java `record` for DTOs (`PoisonResponse`).
  * Keep the `PoisoningStrategy` interface clean so we can seamlessly swap synchronous REST calls (Phase 1) with Kafka + MinIO Claim Check publishing (Phase 2).
* **Port:** `8080`.

### C. AI Worker Microservice (`worker-python/`)
* **Language & Libraries:** Python 3.11+ (3.13), `fastapi`, `uvicorn`, `torch`, `torchvision`, `pillow`, `python-multipart`.
* **AI Models:** Surrogate ensemble (`ResNet-50` + `MobileNet-V3-Large`) in `core/models.py` set to `.eval()` mode; plus `DenseNet-121` and `EfficientNet-B0` in `evaluator.py` for Black-Box verification.
* **PGD (Iterative-FGSM + Momentum) Mathematical Implementation (`core/attacks.py`):**
  * Preserve full image aspect ratio; use differentiable `F.interpolate(x, size=(224, 224), mode="bilinear")` for model forward/backward passes.
  * Use standard ImageNet normalization (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`).
  * Iteratively compute `CrossEntropyLoss` across the ensemble against initial predicted classes over `steps` iterations with step size $\alpha = \frac{\epsilon}{\text{steps}} \times 1.5$ and momentum decay $\mu = 0.9$.
  * Apply gradient ascent step (`x_adv = x_adv + alpha * velocity.sign()`), project perturbation into the $L_\infty$ $\epsilon$-ball (`clamp(x_adv - x_clean, -epsilon, epsilon)`), and clamp pixel values to `[0, 1]` before encoding back to Base64 PNG.
* **Ports:** `8000` (`main.py` - Poisoning Worker), `8001` (`evaluator.py` - Blind Evaluator).

---

## 6. Monorepo Directory Structure
```text
distributed-data-poisoning-app/
├── CONTEXT.md                 # This file (AI Context, Architecture & Progress)
├── Documentation.md           # Thesis & project technical documentation
├── SETUP.md                   # Local setup instructions
├── GIT_CHEAT_SHEET.md         # Local Git command reference (gitignored)
├── start-all.bat              # Starts all Phase 1 services (5173, 8080, 8000, 8001)
├── stop-all.bat               # Stops all Phase 1 services
├── docker-compose.yml         # Phase 2 (Kafka KRaft, MinIO, Redis, Kafka-UI)
├── frontend-svelte/           # Svelte 5 + Vite + Tailwind v4 (Port 5173)
├── backend-java/              # Java 21 + Spring Boot 3 Orchestrator (Port 8080)
└── worker-python/             # Python + FastAPI + PyTorch (Port 8000 & 8001)
    ├── core/                  # config.py, models.py, attacks.py, templates.py
    ├── main.py                # Ensemble PGD Poisoning Worker (Port 8000)
    └── evaluator.py           # 4-Model Blind Evaluator (Port 8001)
```
