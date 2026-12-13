import torch
import torch.nn as nn
import torch.optim as optim
import argparse
import random
import numpy as np
import os
import csv
from torch_geometric.data import DataLoader
from graph_prompt_model import GraphPromptMultiTaskGINESM
from utils import TestbedDataset

def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

def main():
    parser = argparse.ArgumentParser(description='Graph Prompt Multi-Task Training')
    parser.add_argument('--dataset', type=str, default='davis', help='Dataset name: davis, kiba')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    parser.add_argument('--epochs', type=int, default=50, help='Number of epochs')
    parser.add_argument('--gpu', type=int, default=0, help='GPU ID (0 or 1)')
    args = parser.parse_args()

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    set_seed(args.seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    print(f"=== Start Experiment ===")
    print(f"Dataset: {args.dataset}, Seed: {args.seed}, GPU: {args.gpu}")

    print("Loading data...")
    train_data = TestbedDataset(root='data', dataset=f'{args.dataset}_train')
    test_data = TestbedDataset(root='data', dataset=f'{args.dataset}_test')

    BATCH_SIZE = 8
    train_loader = DataLoader(train_data, batch_size=BATCH_SIZE, shuffle=True)
    test_loader = DataLoader(test_data, batch_size=BATCH_SIZE, shuffle=False)

    model = GraphPromptMultiTaskGINESM(n_output=1).to(device)
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    
    loss_affinity = nn.MSELoss()
    loss_toxicity = nn.BCEWithLogitsLoss()

    final_aff_loss = 0
    final_total_loss = 0
    
    for epoch in range(args.epochs):
        model.train()
        epoch_loss = 0
        epoch_aff_loss = 0
        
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
            epoch_aff_loss += l_aff.item()
            
        avg_loss = epoch_loss / len(train_loader)
        avg_aff = epoch_aff_loss / len(train_loader)
        
        if (epoch + 1) % 10 == 0 or epoch == 0:
            print(f"Epoch {epoch+1}/{args.epochs} | Total: {avg_loss:.4f} | Aff: {avg_aff:.4f}")
            
        final_aff_loss = avg_aff
        final_total_loss = avg_loss

    print("Training Finished!")
    
    model_path = f'ckpt_{args.dataset}_prompt_seed{args.seed}.pth'
    torch.save(model.state_dict(), model_path)
    print(f"Model saved to {model_path}")

    csv_file = 'experiment_results.csv'
    file_exists = os.path.isfile(csv_file)
    with open(csv_file, 'a', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['Dataset', 'Model', 'Seed', 'Final_Total_Loss', 'Final_Aff_Loss'])
        writer.writerow([args.dataset, 'GraphPrompt_MultiTask', args.seed, f"{final_total_loss:.4f}", f"{final_aff_loss:.4f}"])
    print(f"Results appended to {csv_file}")

if __name__ == '__main__':
    main()
