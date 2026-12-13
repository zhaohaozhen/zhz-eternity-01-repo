import torch
import torch.nn as nn
import torch.optim as optim
from torch_geometric.data import DataLoader
from my_gin_esm import GINESMNet 
from utils import TestbedDataset, mse, ci 
import numpy as np
import os

BATCH_SIZE = 32  
EPOCHS = 10      
LEARNING_RATE = 0.001
DATASET = 'davis' 

print("Loading data...")
train_data = TestbedDataset(root='data/processed', dataset=f'{DATASET}_train')
test_data = TestbedDataset(root='data/processed', dataset=f'{DATASET}_test')

train_loader = DataLoader(train_data, batch_size=BATCH_SIZE, shuffle=True)
test_loader = DataLoader(test_data, batch_size=BATCH_SIZE, shuffle=False)

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"Using device: {device}")

model = GINESMNet(n_output=1).to(device)
criterion = nn.MSELoss()
optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)

print("Start training...")
for epoch in range(EPOCHS):
    model.train()
    epoch_loss = 0
    for batch in train_loader:
        batch = batch.to(device)
        optimizer.zero_grad()
        

        pred = model(batch)
        loss = criterion(pred.view(-1), batch.y.view(-1))
        
        loss.backward()
        optimizer.step()
        epoch_loss += loss.item()
    
    avg_loss = epoch_loss / len(train_loader)
    print(f"Epoch {epoch+1}/{EPOCHS} | Train Loss: {avg_loss:.4f}")

    model.eval()
    test_loss = 0
    with torch.no_grad():
        for batch in test_loader:
            batch = batch.to(device)
            pred = model(batch)
            loss = criterion(pred.view(-1), batch.y.view(-1))
            test_loss += loss.item()
    print(f"Epoch {epoch+1} | Val Loss: {test_loss/len(test_loader):.4f}")

print("Training finished!")

torch.save(model.state_dict(), f'my_gin_esm_{DATASET}.pth')