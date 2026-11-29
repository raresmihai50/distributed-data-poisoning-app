"""
================================================================================
Microserviciu: main.py (Atacatorul Adversarial / AI Poisoning Worker)
Port implicit: 8000 (Rulare: uvicorn main:app --reload --port 8000)
Rol în proiect:
  - Reprezintă motorul de otrăvire a datelor în Phase 1 (și worker-ul din spatele
    cozilor Kafka în Phase 2).
  - Expune endpoint-ul `GET /models` cu lista tuturor celor 11 modele disponibile.
  - Expune endpoint-ul REST `POST /poison` apelat de Spring Boot (Java 21),
    acceptând dinamic lista de modele pentru ansamblul de atac.
  - Servește interfața grafică demonstrativă la `GET /` (http://localhost:8000/).
  - Deleagă calculele matematice către modulul `core.attacks.run_ensemble_pgd`.
================================================================================
"""

import io
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image

# Importăm logica decuplată din pachetul 'core'
from core.attacks import run_ensemble_pgd
from core.models import list_available_models
from core.templates import ATTACKER_HTML

# Inițializarea instanței FastAPI
app = FastAPI(
    title="Distributed Data Poisoning App - Dynamic Ensemble PGD Worker",
    description="Motor Adversarial bazat pe Ensemble PGD + Momentum cu selecție dinamică a modelelor",
    version="1.3.0"
)


# Handler pentru afișarea detaliată în consolă a oricărei erori 422 de validare
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    print("❌ EROARE VALIDARE 422 DETALIATĂ:", exc.errors())
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


# Activăm CORS (Cross-Origin Resource Sharing)
# Permite apelurile HTTP din frontend-ul Svelte 5 (port 5173) și din orchestratorul Java (port 8080)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
def index_page():
    """
    Rădăcina serviciului (http://localhost:8000/):
    Returnează pagina web demonstrativă pentru testare vizuală rapidă.
    """
    return ATTACKER_HTML


@app.get("/models")
def get_models():
    """
    Returnează lista tuturor celor 11 modele din MODEL_REGISTRY (id, label, family),
    folosită de Java (port 8080) și de interfața Svelte 5 (port 5173).
    """
    return {"models": list_available_models()}


@app.post("/poison")
async def poison_image(
    file: UploadFile = File(...),
    epsilon: float = Form(0.05),
    steps: int = Form(10),
    models: str = Form("resnet50,mobilenet")
):
    """
    Endpoint-ul principal de otrăvire adversarială:
      - file: fișierul imagine trimis ca multipart/form-data.
      - epsilon: intensitatea maximă a zgomotului (default 0.05).
      - steps: numărul de iterații PGD (default 10).
      - models: string cu ID-urile modelelor separate prin virgulă (ex: "resnet50,vit,swin").
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Fișierul încărcat trebuie să fie o imagine.")

    try:
        # Citim fluxul de octeți și deschidem imaginea ca obiect PIL RGB
        image_bytes = await file.read()
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        # Transformăm string-ul "resnet50,mobilenet" într-o listă curată de ID-uri
        model_list = [m.strip() for m in models.split(",") if m.strip()]

        # Delegăm calculul matematic către motorul specializat din core.attacks
        return run_ensemble_pgd(pil_image, epsilon=epsilon, steps=steps, model_names=model_list)
    except ValueError as ve:
        # Prindem eroarea dacă utilizatorul a trimis un ID de model inexistent
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Eroare internă la procesare: {str(e)}")