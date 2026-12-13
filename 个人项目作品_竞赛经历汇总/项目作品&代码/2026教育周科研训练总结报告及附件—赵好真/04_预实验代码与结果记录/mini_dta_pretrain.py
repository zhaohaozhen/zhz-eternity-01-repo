import os
import json
import pickle
import hashlib
import re
import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))

try:
    from rdkit import Chem
    from rdkit.Chem import AllChem
    HAS_RDKIT = True
except ImportError:
    HAS_RDKIT = False

torch.manual_seed(42)
np.random.seed(42)

print(f"RDKit available: {HAS_RDKIT}", flush=True)

ligands = json.load(open(os.path.join(HERE, "data", "davis", "ligands_can.txt")))
proteins = json.load(open(os.path.join(HERE, "data", "davis", "proteins.txt")))
Y_raw = pickle.load(open(os.path.join(HERE, "data", "davis", "Y"), "rb"), encoding="latin1")
Y = -np.log10(np.asarray(Y_raw, dtype=np.float64) / 1e9)
drug_ids = list(ligands.keys())
prot_ids = list(proteins.keys())
rows, cols = np.where(~np.isnan(Y))
print(f"Davis: {len(drug_ids)} drugs, {len(prot_ids)} prots, {len(rows)} pairs", flush=True)

if HAS_RDKIT:
    def smiles_to_fp(sm):
        mol = Chem.MolFromSmiles(sm)
        if mol is None:
            return np.zeros(2048, np.float32)
        return np.asarray(AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048), np.float32)
else:
    ATOM_TYPES = list("CNOSFPClBrI") + ["[nH]", "[NH]", "[NH2]", "[NH3]", "[OH]", "[SH]", "[CH3]"]
    def _hb(f, n=2048):
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        b = np.zeros(n, np.float32)
        b[h % n] = 1.0
        return b
    def smiles_to_fp(sm):
        arr = np.zeros(2048, np.float32)
        for at in ATOM_TYPES:
            arr += _hb("ATOM:" + at) * sm.count(at)
        for bond in ["=", "#", "/", "\\", "~"]:
            arr += _hb("BOND:" + bond) * sm.count(bond)
        sc = re.sub(r"[0-9]", "", sm)
        for k in [2, 3, 4]:
            for i in range(len(sc) - k + 1):
                g = sc[i:i + k]
                if any(c.isalpha() for c in g):
                    arr += _hb("G" + str(k) + ":" + g)
        arr += _hb("LEN:" + str(len(sc)))
        arr += _hb("RING:" + str(sm.count("(") - sm.count(")")))
        return (arr > 0).astype(np.float32)
    print("Using numpy fallback hash fingerprints (2048-bit)", flush=True)

SEQ_VOC = "ABCDEFGHIKLMNOPQRSTUVWXYZ"
SEQ_D = {ch: i + 1 for i, ch in enumerate(SEQ_VOC)}
VOCAB = len(SEQ_VOC) + 1
MAX_SEQ = 1000

def enc_prot(seq):
    a = np.zeros(MAX_SEQ, np.int64)
    for i, ch in enumerate(seq[:MAX_SEQ]):
        a[i] = SEQ_D.get(ch, 0)
    return a

N_PAIRS = 500
dl, pl, yl = [], [], []
for i in range(N_PAIRS):
    r, c = rows[i], cols[i]
    dl.append(smiles_to_fp(ligands[drug_ids[r]]))
    pl.append(enc_prot(proteins[prot_ids[c]]))
    yl.append(Y[r, c])

Xd = torch.tensor(np.asarray(dl), dtype=torch.float32)
Xp = torch.tensor(np.asarray(pl), dtype=torch.int64)
y = torch.tensor(np.asarray(yl, dtype=np.float32))
print(f"Dataset: Xd={Xd.shape}, Xp={Xp.shape}, y=[{y.min():.3f},{y.max():.3f}]", flush=True)

class DrugNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(2048, 128), nn.ReLU(),
            nn.Linear(128, 32),
        )
    def forward(self, x):
        return self.net(x)

class ProtNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb = nn.Embedding(VOCAB, 8, padding_idx=0)
        self.conv = nn.Conv1d(8, 16, kernel_size=3, padding=1)
        self.pool = nn.AdaptiveMaxPool1d(1)
        self.fc = nn.Linear(16, 32)
    def forward(self, x):
        x = self.emb(x).transpose(1, 2)
        x = torch.relu(self.conv(x))
        x = self.pool(x).squeeze(-1)
        return self.fc(x)

class DualTower(nn.Module):
    def __init__(self):
        super().__init__()
        self.drug = DrugNet()
        self.prot = ProtNet()
        self.fuse = nn.Sequential(
            nn.Linear(64, 16), nn.ReLU(),
            nn.Linear(16, 1),
        )
    def forward(self, d, p):
        return self.fuse(torch.cat([self.drug(d), self.prot(p)], dim=1)).squeeze(-1)

model = DualTower()
print(f"Model params: {sum(p.numel() for p in model.parameters()):,}", flush=True)

opt = torch.optim.Adam(model.parameters(), lr=1e-2)
crit = nn.MSELoss()

EPOCHS = 5
losses = []
log_path = os.path.join(HERE, "training_loss.json")

print("\n===== Training (full-batch) =====", flush=True)
for ep in range(1, EPOCHS + 1):
    model.train()
    opt.zero_grad()
    pred = model(Xd, Xp)
    loss = crit(pred, y)
    loss.backward()
    opt.step()
    losses.append(float(loss))
    print(f"Epoch {ep}: MSE = {loss.item():.4f}", flush=True)
    with open(log_path, "w") as f:
        json.dump({"rdkit": HAS_RDKIT, "epochs": EPOCHS, "loss": losses}, f, indent=2)

print(f"\n===== Done! =====", flush=True)
print(f"Loss saved to: {log_path}", flush=True)
print("Epoch-wise MSE history:")
for i, l in enumerate(losses, 1):
    print(f"  Epoch {i}: {l:.4f}")
