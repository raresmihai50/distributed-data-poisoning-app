"""
================================================================================
Modul: core.models
Descriere: Registru centralizat și manager cu Lazy Loading pentru modelele de
           viziune computerizată (Computer Vision) pre-antrenate pe ImageNet.
Rol în proiect:
  - Definește 11 arhitecturi AI grupate în 4 familii distincte:
      1. CNN-uri Clasice & Reziduale (ResNet-50, ResNet-101, VGG-16, DenseNet-121)
      2. CNN-uri Ușoare / Mobile (MobileNet-V3-Large, EfficientNet-B0, RegNet-Y-400MF, ShuffleNet-V2)
      3. CNN-uri Moderne (ConvNeXt-Tiny)
      4. Vision Transformers (ViT-B/16, Swin-T)
  - Folosește Lazy Loading + Cache în RAM: un model se încarcă doar la prima
    cerere, prevenind ocuparea inutilă a memoriei la pornirea serverului.
  - Pune automat fiecare model în mod `.eval()` (îngheață BatchNorm și Dropout).
  - Permite selecția dinamică a oricărui subset pentru atac (White-Box / Surrogate)
    și evaluare oarbă (True Black-Box).
================================================================================
"""

from torchvision import models
from torchvision.models import ResNet50_Weights

# ------------------------------------------------------------------------------
# Lista oficială cu cele 1000 de denumiri textuale ale claselor ImageNet.
# Citită direct din metadatele ponderilor (fără să încărcăm modelul în RAM).
# Este comună tuturor celor 11 arhitecturi de mai jos.
# ------------------------------------------------------------------------------
categories = ResNet50_Weights.DEFAULT.meta["categories"]

# ------------------------------------------------------------------------------
# MODEL_REGISTRY (Registry Pattern):
# Mapează un ID scurt (folosit în API/UI) la:
#   - "label": numele afișat în interfața web;
#   - "family": familia arhitecturală (utilă pentru comparații cross-architecture);
#   - "loader": o funcție lambda care știe CUM să încarce modelul, dar NU o
#               execută la importul fișierului (cheia Lazy Loading-ului).
# ------------------------------------------------------------------------------
MODEL_REGISTRY = {
    # === 1. CNN-uri Clasice & Reziduale (analiză locală în adâncime) ===
    "resnet50": {
        "label": "ResNet-50",
        "family": "CNN Clasic & Rezidual",
        "loader": lambda: models.resnet50(weights="DEFAULT"),
    },
    "resnet101": {
        "label": "ResNet-101",
        "family": "CNN Clasic & Rezidual",
        "loader": lambda: models.resnet101(weights="DEFAULT"),
    },
    "vgg16": {
        "label": "VGG-16",
        "family": "CNN Clasic & Rezidual",
        "loader": lambda: models.vgg16(weights="DEFAULT"),
    },
    "densenet": {
        "label": "DenseNet-121",
        "family": "CNN Clasic & Rezidual",
        "loader": lambda: models.densenet121(weights="DEFAULT"),
    },

    # === 2. CNN-uri Ușoare / Mobile (viteză mare, profil bot de scraping) ===
    "mobilenet": {
        "label": "MobileNet-V3-Large",
        "family": "CNN Mobil / Eficient",
        "loader": lambda: models.mobilenet_v3_large(weights="DEFAULT"),
    },
    "efficientnet": {
        "label": "EfficientNet-B0",
        "family": "CNN Mobil / Eficient",
        "loader": lambda: models.efficientnet_b0(weights="DEFAULT"),
    },
    "regnet": {
        "label": "RegNet-Y-400MF",
        "family": "CNN Mobil / Eficient",
        "loader": lambda: models.regnet_y_400mf(weights="DEFAULT"),
    },
    "shufflenet": {
        "label": "ShuffleNet-V2",
        "family": "CNN Mobil / Eficient",
        "loader": lambda: models.shufflenet_v2_x1_0(weights="DEFAULT"),
    },

    # === 3. CNN-uri Moderne (puntea dintre CNN și Transformere) ===
    "convnext": {
        "label": "ConvNeXt-Tiny",
        "family": "CNN Modern",
        "loader": lambda: models.convnext_tiny(weights="DEFAULT"),
    },

    # === 4. Vision Transformers (mecanism de atenție globală pe patches) ===
    "vit": {
        "label": "ViT-B/16",
        "family": "Vision Transformer",
        "loader": lambda: models.vit_b_16(weights="DEFAULT"),
    },
    "swin": {
        "label": "Swin-T",
        "family": "Vision Transformer",
        "loader": lambda: models.swin_t(weights="DEFAULT"),
    },
}

# ------------------------------------------------------------------------------
# Cache în memoria RAM:
# Stochează modelele deja încărcate { "resnet50": <ResNet object>, ... }
# pentru a evita reîncărcarea de pe disk la fiecare cerere HTTP.
# ------------------------------------------------------------------------------
_loaded_models: dict = {}


def get_model(name: str):
    """
    Returnează instanța PyTorch a modelului cerut, în mod `.eval()`.
    Dacă modelul nu a mai fost folosit până acum, îl încarcă în RAM (Lazy Loading)
    și îl salvează în cache-ul `_loaded_models`.

    Ridică ValueError dacă ID-ul cerut nu există în MODEL_REGISTRY.
    """
    if name not in MODEL_REGISTRY:
        raise ValueError(
            f"Model necunoscut: '{name}'. Modele disponibile: {list(MODEL_REGISTRY.keys())}"
        )

    if name not in _loaded_models:
        label = MODEL_REGISTRY[name]["label"]
        print(f"⏳ Se încarcă modelul '{label}' în RAM...")
        # Executăm lambda-ul și punem imediat rețeaua în mod inferență (.eval())
        _loaded_models[name] = MODEL_REGISTRY[name]["loader"]().eval()
        print(f"✅ Modelul '{label}' a fost încărcat cu succes în mod .eval()!")

    return _loaded_models[name]


def list_available_models() -> list[dict]:
    """
    Returnează lista tuturor modelelor disponibile (id, label, family)
    într-un format serializabil JSON, folosit de endpoint-ul `GET /models`
    și de interfața Svelte 5.
    """
    return [
        {"id": key, "label": info["label"], "family": info["family"]}
        for key, info in MODEL_REGISTRY.items()
    ]