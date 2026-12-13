# graph_prompt_model.py
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn import Sequential, Linear, ReLU
from torch_geometric.nn import GINConv, global_add_pool
import esm

class GraphPromptMultiTaskGINESM(nn.Module):
    def __init__(self, n_output=1, num_features_xd=78, output_dim=128, dropout=0.2):
        super(GraphPromptMultiTaskGINESM, self).__init__()
        dim = 32
        self.dropout = nn.Dropout(dropout)
        self.relu = nn.ReLU()
        
        # 1. 药物塔 (GIN)
        nn1 = Sequential(Linear(num_features_xd, dim), ReLU(), Linear(dim, dim))
        self.conv1 = GINConv(nn1); self.bn1 = torch.nn.BatchNorm1d(dim)
        nn2 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv2 = GINConv(nn2); self.bn2 = torch.nn.BatchNorm1d(dim)
        nn3 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv3 = GINConv(nn3); self.bn3 = torch.nn.BatchNorm1d(dim)
        nn4 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv4 = GINConv(nn4); self.bn4 = torch.nn.BatchNorm1d(dim)
        nn5 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv5 = GINConv(nn5); self.bn5 = torch.nn.BatchNorm1d(dim)
        self.fc1_xd = Linear(dim, output_dim)

        # 2. 蛋白质塔 (ESM-2)
        print("Loading ESM-2 model for Graph Prompt...")
        self.esm_model, self.alphabet = esm.pretrained.esm2_t6_8M_UR50D()
        for param in self.esm_model.parameters():
            param.requires_grad = False
        self.protein_projection = nn.Linear(320, output_dim)

        # 3. 多任务共享层与预测头
        self.shared_fc = nn.Linear(256, 128)
        self.head_affinity = nn.Linear(128, 1)
        self.head_toxicity = nn.Linear(128, 1)

        # 4. 动态权重参数
        self.log_var1 = nn.Parameter(torch.zeros(1))
        self.log_var2 = nn.Parameter(torch.zeros(1))

        # ================= 第4周核心新增：Graph Prompt =================
        # 定义一个可学习的 Prompt 向量 (1, 128)，初始化为很小的随机数
        self.graph_prompt = nn.Parameter(torch.randn(1, output_dim))
        nn.init.normal_(self.graph_prompt, mean=0.0, std=0.1) 
        # =============================================================

    def forward(self, data):
        # --- 药物侧 ---
        x, edge_index, batch = data.x, data.edge_index, data.batch
        x = F.relu(self.conv1(x, edge_index)); x = self.bn1(x)
        x = F.relu(self.conv2(x, edge_index)); x = self.bn2(x)
        x = F.relu(self.conv3(x, edge_index)); x = self.bn3(x)
        x = F.relu(self.conv4(x, edge_index)); x = self.bn4(x)
        x = F.relu(self.conv5(x, edge_index)); x = self.bn5(x)
        x = global_add_pool(x, batch)
        drug_vec = F.relu(self.fc1_xd(x))
        drug_vec = self.dropout(drug_vec)

        # ================= 注入 Prompt =================
        # 将 Prompt 向量加到药物特征上 (Broadcasting 机制)
        drug_vec = drug_vec + self.graph_prompt 
        # ===============================================

        # --- 蛋白质侧 ---
        protein_seqs = data.protein_seq
        if isinstance(protein_seqs, str): protein_seqs = [protein_seqs]
        batch_converter = self.alphabet.get_batch_converter()
        data_esm = [(f"prot_{i}", seq) for i, seq in enumerate(protein_seqs)]
        _, _, batch_tokens = batch_converter(data_esm)
        batch_tokens = batch_tokens.to(drug_vec.device)

        with torch.no_grad():
            results = self.esm_model(batch_tokens, repr_layers=[6], return_contacts=False)
        protein_emb = results["representations"][6].mean(dim=1)
        protein_vec = self.protein_projection(protein_emb)

        # --- 融合与输出 ---
        xc = torch.cat((drug_vec, protein_vec), 1)
        shared_rep = self.relu(self.shared_fc(xc))
        
        out_affinity = self.head_affinity(shared_rep)
        out_toxicity = self.head_toxicity(shared_rep)

        return out_affinity, out_toxicity