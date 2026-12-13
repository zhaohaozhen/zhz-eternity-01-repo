# train_prompt_model.py
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "1"
import torch
import torch.nn as nn
import torch.optim as optim
from torch_geometric.data import DataLoader
from graph_prompt_model import GraphPromptMultiTaskGINESM
from utils import TestbedDataset

BATCH_SIZE = 8
EPOCHS = 50
LEARNING_RATE = 0.001
DATASET = 'davis'

print("Loading data...")
train_data = TestbedDataset(root='data', dataset=f'{DATASET}_train')
test_data = TestbedDataset(root='data', dataset=f'{DATASET}_test')

train_loader = DataLoader(train_data, batch_size=BATCH_SIZE, shuffle=True)
test_loader = DataLoader(test_data, batch_size=BATCH_SIZE, shuffle=False)

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"Using device: {device}")

# 使用新模型
model = GraphPromptMultiTaskGINESM(n_output=1).to(device)
optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)

loss_affinity = nn.MSELoss()
loss_toxicity = nn.BCEWithLogitsLoss()

print("Start Graph Prompt Multi-Task Training...")
for epoch in range(EPOCHS):
    model.train()
    epoch_loss = 0
    epoch_aff_loss = 0 # 专门记录亲和力 Loss
    
    for batch in train_loader:
        batch = batch.to(device)
        optimizer.zero_grad()
        
        pred_aff, pred_tox = model(batch)
        
        l_aff = loss_affinity(pred_aff.view(-1), batch.y.view(-1))
        
        median_aff = torch.median(batch.y)
        true_tox = (batch.y > median_aff).float()
        l_tox = loss_toxicity(pred_tox.view(-1), true_tox)
        
        log_var1 = model.log_var1
        log_var2 = model.log_var2
        
        total_loss = (l_aff * 0.5 * torch.exp(-log_var1) + 0.5 * log_var1 +
                      l_tox * 0.5 * torch.exp(-log_var2) + 0.5 * log_var2)
        
        total_loss.backward()
        optimizer.step()
        
        epoch_loss += total_loss.item()
        epoch_aff_loss += l_aff.item() # 累加亲和力 Loss
        
    avg_loss = epoch_loss / len(train_loader)
    avg_aff = epoch_aff_loss / len(train_loader)
    
    w1 = torch.exp(-log_var1).item()
    w2 = torch.exp(-log_var2).item()
    
    # 重点：打印 Affinity Loss 用于对比
    print(f"Epoch {epoch+1}/{EPOCHS} | Total: {avg_loss:.4f} | Aff Loss: {avg_aff:.4f} | Weights: [{w1:.2f}, {w2:.2f}]")

print("Graph Prompt Training Finished!")
torch.save(model.state_dict(), f'graph_prompt_multi_task_{DATASET}.pth')