import os
import random
import numpy as np
import librosa
import torch
import torch.nn as nn
import torchaudio
import torchvision.models as models
import joblib
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV

DEVICE         = torch.device("cuda" if torch.cuda.is_available() else "cpu")
SR             = 16000
N_MELS         = 128
HOP_LENGTH     = 512
N_FFT          = 1024
CHUNK_DURATION = 3

print("Loading RespireNet (ResNet18 backbone) feature extractor...")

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

respirenet = RespireNetFeatureExtractor().to(DEVICE)
respirenet.eval()
print("RespireNet feature extractor ready.")

dataset_dir = r"C:\Users\joshi\Desktop\Final Pumocare project\Dataset\Audio_data"
print("Dataset path:", dataset_dir)

label_map = {"COPD": 0, "Normal": 1, "Pneumonia": 2}

mel_transform   = torchaudio.transforms.MelSpectrogram(
    sample_rate=SR, n_fft=N_FFT, hop_length=HOP_LENGTH, n_mels=N_MELS,
).to(DEVICE)
amplitude_to_db = torchaudio.transforms.AmplitudeToDB().to(DEVICE)


def extract_respirenet_embedding(waveform_np: np.ndarray) -> np.ndarray:
    wav = torch.tensor(waveform_np, dtype=torch.float32).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        mel  = mel_transform(wav)
        mel  = amplitude_to_db(mel)
        mel  = (mel - mel.min()) / (mel.max() - mel.min() + 1e-6)
        mel3 = mel.unsqueeze(0).repeat(1, 3, 1, 1)
        mel3 = torch.nn.functional.interpolate(
            mel3, size=(128, 224), mode="bilinear", align_corners=False
        )
        emb  = respirenet(mel3)
    return emb.squeeze(0).cpu().numpy()


# ── Augmentations ─────────────────────────────────────────────────────────────

def aug_time_stretch(y):
    rate = random.uniform(0.85, 1.15)   # wider range than before
    return librosa.effects.time_stretch(y, rate=rate).astype(np.float32)

def aug_pitch_shift(y, sr):
    steps = random.choice([-3, -2, -1, 1, 2, 3])
    return librosa.effects.pitch_shift(y, sr=sr, n_steps=steps).astype(np.float32)

def aug_noise(y, level=0.005):
    return (y + level * np.random.randn(len(y))).astype(np.float32)

def aug_volume(y):
    factor = random.uniform(0.7, 1.3)
    return (y * factor).astype(np.float32)

def aug_reverse(y):
    # Reversed audio — trains model on non-causal patterns
    return y[::-1].copy().astype(np.float32)

def aug_lowpass(y, sr, cutoff=4000):
    # Simulate muffled recording / stethoscope variation
    from scipy.signal import butter, filtfilt
    b, a = butter(4, cutoff / (sr / 2), btype="low")
    return filtfilt(b, a, y).astype(np.float32)


# ── Feature extraction loop ───────────────────────────────────────────────────

X, y_labels = [], []
samples_per_chunk = CHUNK_DURATION * SR

print("\nExtracting RespireNet features from dataset...")

for label_name, label_idx in label_map.items():
    folder = os.path.join(dataset_dir, label_name)
    if not os.path.isdir(folder):
        print(f"  [WARNING] Folder not found: {folder}")
        continue
    print(f"  Reading: {folder}")

    files = [f for f in os.listdir(folder) if f.endswith(".wav")]
    print(f"  Found {len(files)} wav files")

    for fname in files:
        path = os.path.join(folder, fname)
        try:
            waveform, _ = librosa.load(path, sr=SR)
            waveform    = waveform.astype(np.float32)
        except Exception as e:
            print(f"    [SKIP] {fname}: {e}")
            continue

        n_chunks = max(1, int(np.ceil(len(waveform) / samples_per_chunk)))
        for i in range(n_chunks):
            start = i * samples_per_chunk
            chunk = waveform[start: start + samples_per_chunk]

            if len(chunk) < SR:
                continue
            if len(chunk) < samples_per_chunk:
                chunk = np.pad(chunk, (0, samples_per_chunk - len(chunk)))

            # Build augmentation list — 6 variants per chunk
            try:
                augmentations = [
                    chunk,                      # 1. original
                    aug_time_stretch(chunk),    # 2. time stretch
                    aug_pitch_shift(chunk, SR), # 3. pitch shift
                    aug_noise(chunk),           # 4. gaussian noise
                    aug_volume(chunk),          # 5. volume change
                    aug_reverse(chunk),         # 6. reversed
                ]
                # Add lowpass only if scipy is available
                try:
                    augmentations.append(aug_lowpass(chunk, SR))  # 7. lowpass
                except Exception:
                    pass
            except Exception as e:
                print(f"    [AUG WARN] {fname}: {e}")
                augmentations = [chunk]

            for variant in augmentations:
                try:
                    feat = extract_respirenet_embedding(variant)
                    X.append(feat)
                    y_labels.append(label_idx)
                except Exception as e:
                    print(f"    [FEAT WARN] {e}")

# ── Train SVM ─────────────────────────────────────────────────────────────────

X     = np.array(X)
y_arr = np.array(y_labels)

print(f"\nTotal samples : {X.shape[0]}")
print(f"Feature size  : {X.shape[1]}")
print(f"Class counts  : COPD={np.sum(y_arr==0)}  Normal={np.sum(y_arr==1)}  Pneumonia={np.sum(y_arr==2)}")

X_train, X_test, y_train, y_test = train_test_split(
    X, y_arr, test_size=0.2, stratify=y_arr, random_state=42
)

scaler         = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled  = scaler.transform(X_test)

print("\nTraining SVM (RBF kernel, class_weight=balanced)...")

# class_weight=balanced handles class imbalance automatically
# CalibratedClassifierCV gives better probability estimates than raw SVM
base_svm = SVC(
    kernel="rbf",
    C=15,             # slightly higher C — more aggressive fit
    gamma="scale",
    probability=True,
    class_weight="balanced",   # KEY: fixes bias toward majority class
    random_state=42,
)

# Isotonic calibration improves predict_proba reliability significantly
svm_model = CalibratedClassifierCV(base_svm, cv=3, method="isotonic")
svm_model.fit(X_train_scaled, y_train)

pred = svm_model.predict(X_test_scaled)

print("\nClassification Report:\n")
print(classification_report(y_test, pred, target_names=["COPD", "Normal", "Pneumonia"]))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, pred))

# ── Cross-validation to verify generalization ──────────────────────────────
print("\nRunning 5-fold cross-validation on training set...")
cv_scores = cross_val_score(svm_model, X_train_scaled, y_train, cv=5, scoring="f1_macro")
print(f"CV F1 scores: {cv_scores.round(3)}")
print(f"Mean CV F1  : {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")

# ── Save ───────────────────────────────────────────────────────────────────────
model_path  = "breathing_svm_model.joblib"
scaler_path = "breathing_svm_scaler.joblib"

joblib.dump(svm_model, model_path)
joblib.dump(scaler, scaler_path)

print(f"\n✅ SVM model  saved to : {model_path}")
print(f"✅ Scaler     saved to : {scaler_path}")