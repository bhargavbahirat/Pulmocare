import os
import warnings

os.environ["TF_CPP_MIN_LOG_LEVEL"]  = "3"
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
warnings.filterwarnings("ignore")

import torch
import torch.nn as nn
import torchaudio
import torchvision.models as models
import numpy as np
import joblib
import librosa
import tf_keras
from tf_keras.models import load_model
from tf_keras.preprocessing import image
from tensorflow.keras.applications.efficientnet import preprocess_input as efficientnet_preprocess
from huggingface_hub import hf_hub_download

# -------------------------------------------------
# Configuration
# -------------------------------------------------

BASE_DIR  = os.path.dirname(__file__)
XRAY_DIR  = os.path.join(BASE_DIR, "Xray")
CT_DIR    = os.path.join(BASE_DIR, "CT scan")
AUDIO_DIR = os.path.join(BASE_DIR, "Audio")
QUEST_DIR = os.path.join(BASE_DIR, "Questionaire")

HF_REPO_ID = os.getenv("HF_REPO_ID")
device     = torch.device("cuda" if torch.cuda.is_available() else "cpu")

ALLOWED_IMAGE    = {"jpg", "jpeg", "png"}
ALLOWED_AUDIO    = {"wav"}
MAX_FILE_SIZE    = 15 * 1024 * 1024
labels           = ["COPD", "NORMAL", "PNEUMONIA"]
UNKNOWN_LABEL    = "UNKNOWN_DISEASE"
FUSION_THRESHOLD = 0.35   # lowered — avoids UNKNOWN on borderline cases

# ── Modality weights ───────────────────────────────────────────────────────────
# Imaging gets highest weight. Audio raised — new SVM is 95% accurate.
# Questionnaire lowered slightly because it is rule-based, not ML.
MODALITY_WEIGHTS = {
    "Xray":          1.6,
    "CT":            1.6,
    "Audio":         1.4,
    "Questionnaire": 0.9,
}

# -------------------------------------------------
# RespireNet Feature Extractor
# -------------------------------------------------

SR         = 16000
N_MELS     = 128
HOP_LENGTH = 512
N_FFT      = 1024

class RespireNetFeatureExtractor(nn.Module):
    def __init__(self):
        super().__init__()
        base          = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
        self.features = nn.Sequential(*list(base.children())[:-2])
        self.pool     = nn.AdaptiveAvgPool2d((1, 1))

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x)
        return x.view(x.size(0), -1)

mel_transform   = torchaudio.transforms.MelSpectrogram(
    sample_rate=SR, n_fft=N_FFT, hop_length=HOP_LENGTH, n_mels=N_MELS
).to(device)
amplitude_to_db = torchaudio.transforms.AmplitudeToDB().to(device)

respirenet_model = RespireNetFeatureExtractor().to(device)
respirenet_model.eval()


def _wav_to_respirenet_embedding(waveform_np: np.ndarray) -> np.ndarray:
    wav = torch.tensor(waveform_np, dtype=torch.float32).unsqueeze(0).to(device)
    with torch.no_grad():
        mel  = mel_transform(wav)
        mel  = amplitude_to_db(mel)
        mel  = (mel - mel.min()) / (mel.max() - mel.min() + 1e-6)
        mel3 = mel.unsqueeze(0).repeat(1, 3, 1, 1)
        mel3 = torch.nn.functional.interpolate(
            mel3, size=(128, 224), mode="bilinear", align_corners=False
        )
        emb  = respirenet_model(mel3)
    return emb.squeeze(0).cpu().numpy()


# -------------------------------------------------
# Download models from Hugging Face if not present
# -------------------------------------------------

def ensure_model(local_path: str, filename: str):
    if not os.path.exists(local_path):
        print(f"Downloading {filename} from Hugging Face...")
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        hf_hub_download(
            repo_id=HF_REPO_ID, filename=filename,
            local_dir=os.path.dirname(local_path),
        )
        print(f"{filename} downloaded successfully!")
    else:
        print(f"{filename} found locally.")

ensure_model(os.path.join(XRAY_DIR,  "xray_model.pth"),               "xray_model.pth")
ensure_model(os.path.join(CT_DIR,    "ct_efficientnet_model.h5"),     "ct_efficientnet_model.h5")
ensure_model(os.path.join(AUDIO_DIR, "breathing_svm_model.joblib"),   "breathing_svm_model.joblib")
ensure_model(os.path.join(AUDIO_DIR, "breathing_svm_scaler.joblib"),  "breathing_svm_scaler.joblib")
ensure_model(os.path.join(QUEST_DIR, "model.pkl"),                    "model.pkl")

# -------------------------------------------------
# Load Models
# -------------------------------------------------

print("Loading models...")

breathing_model  = joblib.load(os.path.join(AUDIO_DIR, "breathing_svm_model.joblib"))
breathing_scaler = joblib.load(os.path.join(AUDIO_DIR, "breathing_svm_scaler.joblib"))
print("Audio SVM model loaded")

quest_model = joblib.load(os.path.join(QUEST_DIR, "model.pkl"))
print("Questionnaire model loaded")

ct_model = load_model(os.path.join(CT_DIR, "ct_efficientnet_model.h5"))
print("CT model loaded")

xray_model = models.resnet18(weights=None)
xray_model.fc = nn.Linear(xray_model.fc.in_features, 3)
xray_model.load_state_dict(
    torch.load(os.path.join(XRAY_DIR, "xray_model.pth"), map_location=device)
)
xray_model = xray_model.to(device)
xray_model.eval()
print("Xray model loaded")

print("All models loaded successfully")


# -------------------------------------------------
# File Validation
# -------------------------------------------------

def validate_file(path, allowed_ext):
    if path is None:          return False, "File not provided"
    if not os.path.exists(path): return False, "File not found"
    if os.path.getsize(path) > MAX_FILE_SIZE: return False, "File too large"
    ext = path.split(".")[-1].lower()
    if ext not in allowed_ext: return False, f"Invalid file type: .{ext}"
    return True, None


# -------------------------------------------------
# Preprocessing
# -------------------------------------------------

def prepare_xray(path):
    valid, err = validate_file(path, ALLOWED_IMAGE)
    if not valid: raise ValueError(f"Xray Error: {err}")
    try:
        from PIL import Image as PILImage
        import torchvision.transforms as T
        transform = T.Compose([
            T.Resize((224, 224)),
            T.Grayscale(num_output_channels=3),
            T.ToTensor(),
            T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        ])
        img    = PILImage.open(path).convert("RGB")
        tensor = transform(img).unsqueeze(0).to(device)
        return tensor
    except Exception as e:
        raise ValueError(f"Invalid or corrupted X-ray image: {e}")


def prepare_ct(path):
    valid, err = validate_file(path, ALLOWED_IMAGE)
    if not valid: raise ValueError(f"CT Error: {err}")
    try:
        img = image.load_img(path, target_size=(224, 224))
        arr = image.img_to_array(img)
        arr = efficientnet_preprocess(arr)
        return np.expand_dims(arr, axis=0)
    except Exception as e:
        raise ValueError(f"Invalid CT image: {e}")


def prepare_audio(path):
    valid, err = validate_file(path, ALLOWED_AUDIO)
    if not valid: raise ValueError(f"Audio Error: {err}")
    try:
        y, _        = librosa.load(path, sr=SR)
        y           = y.astype(np.float32)
        feat        = _wav_to_respirenet_embedding(y)
        feat_scaled = breathing_scaler.transform(feat.reshape(1, -1))
        return feat_scaled
    except Exception as e:
        raise ValueError(f"Invalid or corrupted audio file: {e}")


def prepare_questionnaire(data):
    return np.array(data).reshape(1, -1)


# -------------------------------------------------
# Individual Predictions
# -------------------------------------------------

def predict_xray(x):
    with torch.no_grad():
        out   = xray_model(x)
        probs = torch.softmax(out, dim=1)
    return probs.cpu().numpy().squeeze()


def predict_ct(x):
    probs = ct_model.predict(x, verbose=0)
    return np.squeeze(probs)


def predict_audio(x):
    probs = breathing_model.predict_proba(x)
    return np.squeeze(probs)


def predict_questionnaire(x):
    """
    Improved questionnaire scoring.

    Input array index map:
      0  = age
      1  = gender           (0=female, 1=male)
      2  = BMI category     (0=<21, 1=21-25, 2=>25)
      3  = height (m)
      4  = heart_failure    (0/1)
      5  = smoking_status   (0=never, 1=former, 2=current)
      6  = pack_history     (pack-years)
      7  = vaccination      (0/1)
      8  = depression       (0/1)
      9  = temperature      (0=normal, 1=fever)
      10 = respiratory_rate (breaths/min)
      11 = heart_rate       (0=low, 1=normal, 2=high)
      12 = oxygen_sat       (0.0–1.0)
      13 = sputum           (0=none, 1=normal, 2=excessive)
    """
    data = x[0]

    age              = float(data[0])
    gender           = int(data[1])
    bmi_cat          = int(data[2])
    heart_failure    = int(data[4])
    smoking_status   = int(data[5])
    pack_history     = float(data[6])
    vaccination      = int(data[7])
    depression       = int(data[8])
    temperature      = int(data[9])
    respiratory_rate = float(data[10])
    heart_rate       = int(data[11])
    oxygen_sat       = float(data[12])
    sputum           = int(data[13])

    # ── Clamp oxygen_sat: user may enter 95 instead of 0.95 ───────────────
    if oxygen_sat > 1.0:
        oxygen_sat = oxygen_sat / 100.0

    # ══════════════════════════════════════════════════════════════════════
    # STRONG NORMAL DETECTION
    # All conditions must be met — very healthy profile
    # ══════════════════════════════════════════════════════════════════════
    is_clearly_normal = (
        smoking_status == 0 and
        pack_history   == 0 and
        oxygen_sat     >= 0.96 and
        heart_failure  == 0 and
        respiratory_rate <= 18 and
        temperature    == 0 and
        heart_rate     == 1 and
        sputum         == 0
    )
    if is_clearly_normal:
        print("[Quest] Clearly normal profile detected")
        return np.array([0.03, 0.94, 0.03]), np.array([0.03, 0.0, 0.0, 0.0])

    # ══════════════════════════════════════════════════════════════════════
    # PNEUMONIA SCORE
    # Key indicators: fever, low SpO2, high resp rate, excessive sputum,
    # high heart rate, non-smoker with infection signs
    # Max score capped at 0.90 for strong cases
    # ══════════════════════════════════════════════════════════════════════
    pneumonia_score = 0.0

    # Fever is the single strongest pneumonia indicator
    if temperature == 1:
        pneumonia_score += 0.40

    # Sputum production
    if sputum == 2:
        pneumonia_score += 0.25
    elif sputum == 1:
        pneumonia_score += 0.08

    # Respiratory rate — tachypnea is classic in pneumonia
    if respiratory_rate > 30:
        pneumonia_score += 0.25
    elif respiratory_rate > 25:
        pneumonia_score += 0.18
    elif respiratory_rate > 20:
        pneumonia_score += 0.08

    # Oxygen saturation — hypoxemia
    if oxygen_sat < 0.90:
        pneumonia_score += 0.25
    elif oxygen_sat < 0.92:
        pneumonia_score += 0.18
    elif oxygen_sat < 0.95:
        pneumonia_score += 0.10

    # Heart rate — tachycardia from infection
    if heart_rate == 2:
        pneumonia_score += 0.15
    elif heart_rate == 0:
        pneumonia_score += 0.05   # bradycardia less common but possible

    # Non-smoker with fever → much more likely pneumonia than COPD
    if smoking_status == 0 and temperature == 1:
        pneumonia_score += 0.20

    # Non-smoker + no pack history + fever + high resp rate = strong pneumonia
    if smoking_status == 0 and pack_history == 0 and temperature == 1 and respiratory_rate > 20:
        pneumonia_score += 0.15

    # Vaccination lowers pneumonia risk significantly
    if vaccination == 1:
        pneumonia_score *= 0.70   # 30% reduction for vaccinated patients

    # BMI < 21 = malnourished, higher infection susceptibility
    if bmi_cat == 0:
        pneumonia_score += 0.05

    # Age — elderly more susceptible to pneumonia
    if age > 70:
        pneumonia_score += 0.10
    elif age > 60:
        pneumonia_score += 0.05

    pneumonia_score = min(pneumonia_score, 0.90)

    # ══════════════════════════════════════════════════════════════════════
    # COPD RISK SCORE
    # Key indicators: smoking history, pack-years, low SpO2, age,
    # heart failure, chronic high resp rate
    # Max score capped at 0.95
    # ══════════════════════════════════════════════════════════════════════
    copd_score = 0.0

    # Smoking — primary COPD cause
    if smoking_status == 2:
        copd_score += 0.40
    elif smoking_status == 1:
        copd_score += 0.22

    # Pack-years — dose-response relationship with COPD
    if pack_history > 30:
        copd_score += 0.30
    elif pack_history > 20:
        copd_score += 0.22
    elif pack_history > 10:
        copd_score += 0.14
    elif pack_history > 5:
        copd_score += 0.07
    elif pack_history > 0:
        copd_score += 0.03

    # Oxygen saturation — chronic hypoxemia in COPD
    if oxygen_sat < 0.88:
        copd_score += 0.25
    elif oxygen_sat < 0.92:
        copd_score += 0.18
    elif oxygen_sat < 0.95:
        copd_score += 0.10

    # Heart failure — common COPD comorbidity
    if heart_failure == 1:
        copd_score += 0.15

    # Respiratory rate — chronic increase in COPD
    if respiratory_rate > 28:
        copd_score += 0.12
    elif respiratory_rate > 24:
        copd_score += 0.08
    elif respiratory_rate > 20:
        copd_score += 0.04

    # Age — COPD rarely presents under 40
    if age > 65:
        copd_score += 0.15
    elif age > 55:
        copd_score += 0.10
    elif age > 45:
        copd_score += 0.05
    elif age < 35:
        copd_score *= 0.50   # strong penalty — COPD very unlikely under 35

    # Gender — slightly higher COPD risk in males historically
    if gender == 1:
        copd_score += 0.03

    # Depression as COPD comorbidity indicator
    if depression == 1:
        copd_score += 0.05

    # Obesity — BMI > 25 worsens COPD
    if bmi_cat == 2:
        copd_score += 0.05

    # Fever with no smoking history is NOT COPD — penalty
    if temperature == 1 and smoking_status == 0 and pack_history == 0:
        copd_score *= 0.40

    copd_score = min(copd_score, 0.95)

    # ── Get GOLD stage probabilities from ML model ─────────────────────────
    gold_probs = np.squeeze(quest_model.predict_proba(x))
    model_copd = float(np.sum(gold_probs))

    # Blend rule-based score with ML model output
    # Give more weight to rule-based (0.65) since it uses all 14 features
    copd_prob = min(0.65 * copd_score + 0.35 * model_copd, 0.95)

    # ══════════════════════════════════════════════════════════════════════
    # CONFLICT RESOLUTION
    # When both pneumonia and COPD score high, resolve based on the
    # dominant clinical picture
    # ══════════════════════════════════════════════════════════════════════
    if pneumonia_score > 0.55 and copd_prob > 0.55:
        # Fever is a strong tie-breaker toward pneumonia
        if temperature == 1 and smoking_status == 0:
            copd_prob       = copd_prob * 0.50
            pneumonia_score = min(pneumonia_score * 1.10, 0.90)
        # Heavy smoker, no fever — lean toward COPD
        elif smoking_status == 2 and temperature == 0:
            pneumonia_score = pneumonia_score * 0.50
            copd_prob       = min(copd_prob * 1.10, 0.95)

    # ── Build final probability vector ─────────────────────────────────────
    remaining    = 1.0 - pneumonia_score
    copd_share   = copd_prob * remaining
    normal_share = (1.0 - copd_prob) * remaining

    disease_probs = np.array([copd_share, normal_share, pneumonia_score])
    disease_probs = disease_probs / disease_probs.sum()

    # ── Sharpen predictions — avoid weak 33/33/33 splits ──────────────────
    # Apply temperature scaling (T=0.6 makes distribution sharper)
    T = 0.6
    log_probs     = np.log(disease_probs + 1e-9) / T
    exp_probs     = np.exp(log_probs - np.max(log_probs))
    disease_probs = exp_probs / exp_probs.sum()

    print(f"[Quest] COPD={disease_probs[0]:.2f}  NORMAL={disease_probs[1]:.2f}  PNEUMONIA={disease_probs[2]:.2f}")
    print(f"[Quest] raw scores — copd_score={copd_score:.2f}  pneumonia_score={pneumonia_score:.2f}")

    return disease_probs, gold_probs


# -------------------------------------------------
# Fusion Model
# -------------------------------------------------

def multimodal_predict(xray=None, ct=None, audio=None, quest=None):
    probs_list      = []
    weights         = []
    used_modalities = []
    gold_probs      = None

    extra_modalities = sum([xray is not None, ct is not None, audio is not None])

    # ── Thresholds: lower = more inclusive, higher = stricter ─────────────
    # With only questionnaire: be lenient so we always get a result
    # With multiple modalities: be stricter to filter low-quality inputs
    if extra_modalities == 0:
        thresholds = {"Xray": 0.38, "CT": 0.28, "Audio": 0.38, "Questionnaire": 0.28}
    elif extra_modalities == 1:
        thresholds = {"Xray": 0.42, "CT": 0.32, "Audio": 0.42, "Questionnaire": 0.32}
    else:
        thresholds = {"Xray": 0.50, "CT": 0.38, "Audio": 0.50, "Questionnaire": 0.38}

    def add_modality(name, probs):
        confidence = float(np.max(probs))
        threshold  = thresholds.get(name, 0.40)
        if confidence < threshold:
            print(f"[Fusion] {name} skipped — confidence {confidence:.2f} < threshold {threshold:.2f}")
            return
        # Square the confidence to amplify differences between strong/weak predictions
        weight = MODALITY_WEIGHTS.get(name, 1.0) * (confidence ** 1.5)
        probs_list.append(probs)
        weights.append(weight)
        used_modalities.append(name)
        print(f"[Fusion] {name} included — confidence {confidence:.2f}  weight {weight:.3f}")

    if xray is not None:
        try:   add_modality("Xray", predict_xray(xray))
        except Exception as e: print(f"[Fusion] Xray failed: {e}")

    if ct is not None:
        try:   add_modality("CT", predict_ct(ct))
        except Exception as e: print(f"[Fusion] CT failed: {e}")

    if audio is not None:
        try:   add_modality("Audio", predict_audio(audio))
        except Exception as e: print(f"[Fusion] Audio failed: {e}")

    if quest is not None:
        try:
            q_probs, gold_probs = predict_questionnaire(quest)
            add_modality("Questionnaire", q_probs)
        except Exception as e: print(f"[Fusion] Questionnaire failed: {e}")

    if len(probs_list) == 0:
        raise ValueError("No modality produced sufficient confidence. Please provide clearer inputs.")

    # ── Weighted fusion ────────────────────────────────────────────────────
    probs_array = np.vstack(probs_list)
    weights_arr = np.array(weights).reshape(-1, 1)
    final_prob  = np.sum(probs_array * weights_arr, axis=0) / np.sum(weights_arr)
    final_prob  = np.clip(final_prob, 0, 1)
    final_prob  = final_prob / final_prob.sum()

    # ── Apply temperature scaling to sharpen the final output ─────────────
    T           = 0.55
    log_probs   = np.log(final_prob + 1e-9) / T
    exp_probs   = np.exp(log_probs - np.max(log_probs))
    final_prob  = exp_probs / exp_probs.sum()

    confidence  = float(np.max(final_prob))
    final_class = int(np.argmax(final_prob))

    print(f"[Fusion] Final: COPD={final_prob[0]:.2f}  NORMAL={final_prob[1]:.2f}  PNEUMONIA={final_prob[2]:.2f}  conf={confidence:.2f}")

    predicted_label = labels[final_class] if confidence >= FUSION_THRESHOLD else UNKNOWN_LABEL

    result = {
        "Disease":           predicted_label,
        "Confidence_Vector": final_prob.tolist(),
        "Max_Confidence":    confidence,
        "Used_Modalities":   used_modalities,
    }

    if predicted_label == "COPD" and gold_probs is not None:
        gold_stage                = int(np.argmax(gold_probs)) + 1
        result["COPD_GOLD_Stage"] = f"GOLD {gold_stage}"
        result["GOLD_Confidence"] = gold_probs.tolist()

    return result


# -------------------------------------------------
# Safe Wrapper for Flask
# -------------------------------------------------

def safe_multimodal_predict(xray=None, ct=None, audio=None, quest=None):
    try:
        result = multimodal_predict(xray=xray, ct=ct, audio=audio, quest=quest)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}


# -------------------------------------------------
# Test
# -------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*50)
    print("Running Fusion Model Tests")
    print("="*50)

    test_cases = [
        {
            "label": "Pneumonia — fever, high resp rate, low SpO2, non-smoker",
            # age  gen bmi  ht   hf  smk  pk   vac  dep  temp rr   hr   spo2  sput
            "data": [35, 1,  1, 1.75, 0,   0,   0,   0,   0,   1,   28,  2,  0.91, 2],
        },
        {
            "label": "COPD — heavy smoker, 25 pack-years, low SpO2, age 62",
            "data": [62, 1,  2, 1.72, 1,   2,  25,   0,   1,   0,   24,  1,  0.92, 1],
        },
        {
            "label": "Normal — young, non-smoker, perfect vitals",
            "data": [28, 0,  1, 1.65, 0,   0,   0,   1,   0,   0,   16,  1,  0.98, 0],
        },
        {
            "label": "Borderline — mild smoker, slightly low SpO2",
            "data": [50, 1,  1, 1.70, 0,   1,   5,   0,   0,   0,   21,  1,  0.94, 1],
        },
    ]

    for tc in test_cases:
        print(f"\n--- {tc['label']} ---")
        try:
            quest  = prepare_questionnaire(tc["data"])
            result = multimodal_predict(quest=quest)
            print(f"  Disease    : {result['Disease']}")
            print(f"  Confidence : {round(result['Max_Confidence'] * 100, 1)}%")
            print(f"  Vector     : COPD={result['Confidence_Vector'][0]:.2f}  NORMAL={result['Confidence_Vector'][1]:.2f}  PNEUMONIA={result['Confidence_Vector'][2]:.2f}")
            if "COPD_GOLD_Stage" in result:
                print(f"  COPD Stage : {result['COPD_GOLD_Stage']}")
        except Exception as e:
            print(f"  Error: {e}")