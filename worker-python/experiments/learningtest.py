import time
import torch
import torch.nn.functional as F
import torchvision.transforms as T
from torchvision import models
from PIL import Image
from core.config import normalize_batch

# 1. Ansamblul SUROGAT (6-8 modele pe care calculăm gradientele)
# Mix eterogen: CNN-uri clasice + moderne + Vision Transformers
surrogate_loaders = {
    "resnet50": lambda: models.resnet50(weights="DEFAULT"),
    "mobilenet_v3": lambda: models.mobilenet_v3_large(weights="DEFAULT"),
    "vgg16": lambda: models.vgg16(weights="DEFAULT"),
    "convnext_tiny": lambda: models.convnext_tiny(weights="DEFAULT"),
    "vit_b_16": lambda: models.vit_b_16(weights="DEFAULT"),
    "swin_t": lambda: models.swin_t(weights="DEFAULT"),
}

# 2. Modele BLACK-BOX (nu le atingem la gradient, doar testăm la final)
blackbox_loaders = {
    "densenet121": lambda: models.densenet121(weights="DEFAULT"),
    "efficientnet_b0": lambda: models.efficientnet_b0(weights="DEFAULT"),
    "regnet_y_400mf": lambda: models.regnet_y_400mf(weights="DEFAULT"),
}

surrogates = [fn().eval() for fn in surrogate_loaders.values()]
blackboxes = {name: fn().eval() for name, fn in blackbox_loaders.items()}

import io, base64
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import HTMLResponse

app = FastAPI(title="Experiment 6-Model Ensemble")
categories = models.ResNet50_Weights.DEFAULT.meta["categories"]

def tensor_to_b64(tensor):
    buf = io.BytesIO()
    T.ToPILImage()(tensor.squeeze(0)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html><body style="font-family:sans-serif; background:#111; color:#eee; padding:24px;">
      <h2>Experiment: Ensemble PGD (6 Surrogates) + Black-Box</h2>
      <form action="/test" method="post" enctype="multipart/form-data">
        Imagine: <input type="file" name="file" required><br><br>
        Epsilon: <input type="number" step="0.01" name="epsilon" value="0.05">
        Steps: <input type="number" name="steps" value="10"><br><br>
        <button type="submit" style="padding:8px 16px;">Rulează Atac</button>
      </form>
    </body></html>
    """

@app.post("/test", response_class=HTMLResponse)
async def run_test(file: UploadFile = File(...), epsilon: float = Form(0.05), steps: int = Form(10)):
    pil_img = Image.open(io.BytesIO(await file.read())).convert("RGB")
    if max(pil_img.size) > 1000:
        pil_img.thumbnail((1000, 1000), Image.Resampling.LANCZOS)

    x_clean = T.ToTensor()(pil_img).unsqueeze(0)

    with torch.no_grad():
        c224 = normalize_batch(F.interpolate(x_clean, size=(224, 224), mode="bilinear", align_corners=False))
        ref_conf, ref_idx = torch.max(F.softmax(surrogates[0](c224), dim=1), dim=1)
        target_class = torch.tensor([ref_idx.item()])
        orig_text = f"{categories[ref_idx.item()]} ({ref_conf.item()*100:.1f}%)"

    alpha, decay = (epsilon / steps) * 1.5, 1.0
    momentum = torch.zeros_like(x_clean)
    x_adv = x_clean.clone().detach()

    t0 = time.time()
    for _ in range(steps):
        x_adv.requires_grad = True
        if x_adv.grad is not None:
            x_adv.grad.zero_()
        for model in surrogates:
            model.zero_grad()
            resized = F.interpolate(x_adv, size=(224, 224), mode="bilinear", align_corners=False)
            loss = F.cross_entropy(model(normalize_batch(resized)), target_class)
            loss.backward()
        with torch.no_grad():
            g = x_adv.grad.data
            momentum = decay * momentum + g / (torch.mean(torch.abs(g)) + 1e-8)
            x_adv = x_adv + alpha * momentum.sign()
            eta = torch.clamp(x_adv - x_clean, min=-epsilon, max=epsilon)
            x_adv = torch.clamp(x_clean + eta, min=0.0, max=1.0)
    elapsed = time.time() - t0

    # Evaluare Black-Box înainte vs după
    rows = ""
    with torch.no_grad():
        a224 = normalize_batch(F.interpolate(x_adv, size=(224, 224), mode="bilinear", align_corners=False))
        for name, bb in blackboxes.items():
            oc, oi = torch.max(F.softmax(bb(c224), dim=1), dim=1)
            ac, ai = torch.max(F.softmax(bb(a224), dim=1), dim=1)
            rows += f"<tr><td>{name}</td><td>{categories[oi.item()]} ({oc.item()*100:.1f}%)</td><td>{categories[ai.item()]} ({ac.item()*100:.1f}%)</td></tr>"

    return f"""
    <html><body style="font-family:sans-serif; background:#111; color:#eee; padding:24px;">
      <a href="/" style="color:#4af;">← Înapoi</a>
      <h3>Timp: {elapsed:.2f}s | Referință: {orig_text} | ε={epsilon}, steps={steps}</h3>
      <div style="display:flex; gap:20px;">
        <div><h4>Originală</h4><img src="{tensor_to_b64(x_clean)}" style="max-width:450px;"></div>
        <div><h4>Otrăvită</h4><img src="{tensor_to_b64(x_adv)}" style="max-width:450px;"></div>
      </div>
      <h3>Rezultate Black-Box</h3>
      <table border="1" cellpadding="8" style="border-collapse:collapse;">
        <tr><th>Model</th><th>Înainte</th><th>După atac</th></tr>{rows}
      </table>
    </body></html>
    """