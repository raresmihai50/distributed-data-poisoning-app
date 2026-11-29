"""
================================================================================
Microserviciu: evaluator.py (Blind AI Evaluator / Scraper Bot Simulator)
Port implicit: 8001 (Rulare: uvicorn evaluator:app --reload --port 8001)
Rol în proiect:
  - Simulează un bot de web scraping sau un clasificator terț complet independent.
  - Primește imagini „în orb” (fără să știe că au fost modificate sau ce clasă aveau).
  - Folosește registrul dinamic `core.models.get_model()` pentru a putea testa
    oricare dintre cele 11 arhitecturi (CNN Clasice, Mobile, Moderne, ViT) ca
    White-Box sau True Black-Box.
  - Expune `GET /models` și `POST /classify` (returnează Top-5 predicții).
================================================================================
"""

import io
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import torch
import torch.nn.functional as F
import torchvision.transforms as T

# Importăm constantele ImageNet și managerul dinamic de modele
from core.config import IMAGENET_MEAN, IMAGENET_STD
from core.models import get_model, list_available_models, categories
from core.templates import EVALUATOR_HTML

app = FastAPI(
    title="Blind AI Evaluator (Dynamic Multi-Model Scraper Simulator)",
    description="Microserviciu de testare oarbă pe toate cele 11 arhitecturi din registru",
    version="1.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
def index():
    """
    Rădăcina serviciului (http://localhost:8001/):
    Returnează interfața demonstrativă de testare oarbă.
    """
    return EVALUATOR_HTML


@app.get("/models")
def get_models():
    """Returnează lista tuturor celor 11 modele disponibile pentru evaluare."""
    return {"models": list_available_models()}


@app.post("/classify")
async def classify(file: UploadFile = File(...), model_name: str = "densenet"):
    """
    Endpoint de clasificare oarbă:
      - file: imaginea primită pentru evaluare.
      - model_name: ID-ul oricăruia dintre cele 11 modele din MODEL_REGISTRY.
      - Returnează Top-1 și Top-5 etichete prezise cu scorurile de confidență.
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Fișierul trebuie să fie o imagine.")

    try:
        # Citire și conversie în tensor [1, 3, H, W]
        image_bytes = await file.read()
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        tensor_img = T.ToTensor()(pil_image).unsqueeze(0)

        # Încărcăm (lazy) modelul cerut din registru
        selected_model = get_model(model_name)

        # Redimensionare la 224x224 și normalizare ImageNet
        resized = F.interpolate(tensor_img, size=(224, 224), mode="bilinear", align_corners=False)
        norm = (resized - IMAGENET_MEAN) / IMAGENET_STD

        # Inferență oarbă în mod no_grad (fără calcul de gradiente)
        with torch.no_grad():
            outputs = selected_model(norm)
            probs = F.softmax(outputs, dim=1)
            # Extragem primele 5 probabilități cele mai mari și indicii lor
            top_probs, top_indices = torch.topk(probs, k=5, dim=1)

        # Mapăm indicii la denumirile categoriilor ImageNet
        predictions = [
            {"class_name": categories[idx.item()], "confidence": round(p.item() * 100, 2)}
            for p, idx in zip(top_probs[0], top_indices[0])
        ]

        return {
            "model_used": model_name,
            "top1_label": predictions[0]["class_name"],
            "top1_confidence": predictions[0]["confidence"],
            "top_predictions": predictions
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Eroare la clasificare: {str(e)}")