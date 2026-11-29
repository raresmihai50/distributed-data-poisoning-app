"""
================================================================================
Modul: core.attacks
Descriere: Implementarea matematică a algoritmului dinamic de Adversarial
           Machine Learning (Ensemble PGD + Momentum / MI-FGSM).
Rol în proiect:
  - Execută atacul iterativ PGD cu Momentum pe orice subset de modele ales
    dinamic de utilizator (din registrul core.models).
  - Păstrează raportul de aspect și rezoluția imaginii originale prin
    interpolare biliniară diferențiabilă (F.interpolate).
  - Acumulează gradientele secvențial (model cu model) pentru a reduce
    consumul de memorie RAM la ansambluri mari (4–11 modele).
  - Constrânge zgomotul în bila L-infinit (|x_adv - x_clean| <= epsilon)
    pentru a rămâne invizibil ochiului uman.
================================================================================
"""

import io
import time
import base64
from PIL import Image
import torch
import torch.nn.functional as F
import torchvision.transforms as T

from core.config import normalize_batch
from core.models import get_model, categories


def run_ensemble_pgd(
    pil_image: Image.Image,
    epsilon: float = 0.05,
    steps: int = 10,
    model_names: list[str] | None = None
) -> dict:
    """
    Execută atacul iterativ PGD cu Momentum pe ansamblul de modele selectat.

    Parametri:
      - pil_image: Imaginea originală încărcată de utilizator (format PIL.Image).
      - epsilon: Magnitudinea maximă a zgomotului cumulat per pixel (bila L_inf).
      - steps: Numărul de iterații de optimizare adversarială.
      - model_names: Lista ID-urilor de modele folosite la atac (ex: ["resnet50", "vit"]).
                     Dacă lipsește, folosește implicit ["resnet50", "mobilenet"].

    Returnează:
      - Dicționar JSON cu eticheta/confidența inițială și finală, parametrii,
        modelele folosite, timpul de execuție și imaginea perturbată Base64 PNG.
    """
    if not model_names:
        model_names = ["resnet50", "mobilenet"]

    # Încărcăm (lazy) doar modelele cerute pentru acest atac
    selected_models = [get_model(name) for name in model_names]
    # Primul model din listă este folosit ca referință pentru predicția inițială/finală
    ref_model = selected_models[0]

    orig_w, orig_h = pil_image.size

    # --------------------------------------------------------------------------
    # Pasul A: Redimensionare preventivă opțională
    # Dacă fotografia depășește 1000px pe latura mare, o scalăm proporțional
    # pentru a menține un timp rezonabil de calcul pe CPU.
    # --------------------------------------------------------------------------
    max_dim = 1000
    if max(orig_w, orig_h) > max_dim:
        scale = max_dim / max(orig_w, orig_h)
        new_w, new_h = int(orig_w * scale), int(orig_h * scale)
        pil_image = pil_image.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Conversie PIL [0..255] -> Tensor PyTorch [0.0..1.0] de formă [Batch=1, C=3, H, W]
    x_clean = T.ToTensor()(pil_image).unsqueeze(0)

    # --------------------------------------------------------------------------
    # Pasul B: Inferență de referință pe imaginea curată (Ground Truth)
    # --------------------------------------------------------------------------
    resized_clean = F.interpolate(x_clean, size=(224, 224), mode="bilinear", align_corners=False)
    with torch.no_grad():
        out_clean = ref_model(normalize_batch(resized_clean))
        probs_clean = F.softmax(out_clean, dim=1)
        orig_conf, orig_idx = torch.max(probs_clean, dim=1)
        orig_label = categories[orig_idx.item()]

    # target_class este clasa adevărată față de care vrem să MAXIMIZĂM eroarea
    target_class = torch.tensor([orig_idx.item()])

    # --------------------------------------------------------------------------
    # Pasul C: Inițializarea parametrilor PGD și a vectorului de Momentum
    # --------------------------------------------------------------------------
    # alpha: dimensiunea pasului per iterație (step size)
    alpha = (epsilon / steps) * 1.5
    # decay: factorul de păstrare a impulsului acumulat (1.0 = păstrează 100% din viteză)
    decay = 1.0
    momentum = torch.zeros_like(x_clean)

    # x_adv pornește ca o clonă detașată a imaginii curate
    x_adv = x_clean.clone().detach()

    # --------------------------------------------------------------------------
    # Pasul D: Bucla de Optimizare Adversarială (Ensemble PGD + Momentum)
    # --------------------------------------------------------------------------
    start_time = time.time()

    for _ in range(steps):
        # Activăm calculul gradientelor direct pe pixelii imaginii
        x_adv.requires_grad = True
        if x_adv.grad is not None:
            x_adv.grad.zero_()

        # Acumulăm gradientele secvențial (model cu model) pentru a economisi RAM:
        # PyTorch adună automat fiecare nou gradient peste x_adv.grad
        for model in selected_models:
            model.zero_grad()
            resized = F.interpolate(x_adv, size=(224, 224), mode="bilinear", align_corners=False)
            norm = normalize_batch(resized)
            loss = F.cross_entropy(model(norm), target_class)
            loss.backward()

        with torch.no_grad():
            grad = x_adv.grad.data

            # Normalizare L1 medie: aduce gradientele la aceeași scară între iterații
            grad_norm = grad / (torch.mean(torch.abs(grad)) + 1e-8)

            # Acumulare impuls (Momentum - MI-FGSM): stabilizează direcția de urcare
            momentum = decay * momentum + grad_norm

            # Gradient Ascent (+ alpha): împingem pixelii în direcția creșterii erorii
            x_adv = x_adv + alpha * momentum.sign()

            # Proiecție în Bila L_infinit: |x_adv - x_clean| <= epsilon
            eta = torch.clamp(x_adv - x_clean, min=-epsilon, max=epsilon)

            # Păstrăm pixelii în intervalul valid de culoare [0.0, 1.0]
            x_adv = torch.clamp(x_clean + eta, min=0.0, max=1.0)

    elapsed = round(time.time() - start_time, 2)

    # --------------------------------------------------------------------------
    # Pasul E: Verificare finală pe imaginea perturbată (cu modelul de referință)
    # --------------------------------------------------------------------------
    with torch.no_grad():
        resized_adv = F.interpolate(x_adv, size=(224, 224), mode="bilinear", align_corners=False)
        out_adv = ref_model(normalize_batch(resized_adv))
        probs_adv = F.softmax(out_adv, dim=1)
        adv_conf, adv_idx = torch.max(probs_adv, dim=1)
        adv_label = categories[adv_idx.item()]

    # --------------------------------------------------------------------------
    # Pasul F: Exportul imaginii perturbate în format Base64 PNG
    # --------------------------------------------------------------------------
    perturbed_pil = T.ToPILImage()(x_adv.squeeze(0))
    buffered = io.BytesIO()
    perturbed_pil.save(buffered, format="PNG")
    img_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")

    return {
        "original_label": orig_label,
        "original_confidence": round(orig_conf.item() * 100, 2),
        "poisoned_label": adv_label,
        "poisoned_confidence": round(adv_conf.item() * 100, 2),
        "epsilon": epsilon,
        "steps": steps,
        "models_used": model_names,
        "elapsed_seconds": elapsed,
        "poisoned_image_base64": f"data:image/png;base64,{img_base64}"
    }