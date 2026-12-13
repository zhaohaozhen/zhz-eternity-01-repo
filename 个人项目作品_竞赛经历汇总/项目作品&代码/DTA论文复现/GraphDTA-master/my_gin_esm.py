import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn import Sequential, Linear, ReLU
from torch_geometric.nn import GINConv, global_add_pool
import esm

# GINConv model
class GINESMNet(torch.nn.Module):
    def __init__(self, n_output=1,num_features_xd=78, num_features_xt=25,
                 n_filters=32, embed_dim=128, output_dim=128, dropout=0.2):

        super(GINESMNet, self).__init__()

        dim = 32
        self.dropout = nn.Dropout(dropout)
        self.relu = nn.ReLU()
        self.n_output = n_output

        # convolution layers
        nn1 = Sequential(Linear(num_features_xd, dim), ReLU(), Linear(dim, dim))
        self.conv1 = GINConv(nn1)
        self.bn1 = torch.nn.BatchNorm1d(dim)

        nn2 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv2 = GINConv(nn2)
        self.bn2 = torch.nn.BatchNorm1d(dim)

        nn3 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv3 = GINConv(nn3)
        self.bn3 = torch.nn.BatchNorm1d(dim)

        nn4 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv4 = GINConv(nn4)
        self.bn4 = torch.nn.BatchNorm1d(dim)

        nn5 = Sequential(Linear(dim, dim), ReLU(), Linear(dim, dim))
        self.conv5 = GINConv(nn5)
        self.bn5 = torch.nn.BatchNorm1d(dim)

        self.fc1_xd = Linear(dim, output_dim)

        print("Loading ESM-2 model (first time may take a while)...")
        self.esm_model, self.alphabet = esm.pretrained.esm2_t6_8M_UR50D() 
        for param in self.esm_model.parameters():
            param.requires_grad = False

        self.protein_projection = nn.Linear(320, output_dim) 

        # combined layers
        self.fc1 = nn.Linear(256, 1024)
        self.fc2 = nn.Linear(1024, 256)
        self.out = nn.Linear(256, self.n_output)        # n_output = 1 for regression task
        
    def forward(self, data):
        x, edge_index, batch = data.x, data.edge_index, data.batch

        x = F.relu(self.conv1(x, edge_index))
        x = self.bn1(x)
        x = F.relu(self.conv2(x, edge_index))
        x = self.bn2(x)
        x = F.relu(self.conv3(x, edge_index))
        x = self.bn3(x)
        x = F.relu(self.conv4(x, edge_index))
        x = self.bn4(x)
        x = F.relu(self.conv5(x, edge_index))
        x = self.bn5(x)

        x = global_add_pool(x, batch)
        drug_vec = F.relu(self.fc1_xd(x))
        drug_vec = F.dropout(drug_vec, p=0.2, training=self.training)

        protein_seqs = data.protein_seq
        if isinstance(protein_seqs, str):
            protein_seqs = [protein_seqs]
        
        batch_converter = self.alphabet.get_batch_converter()
        data_esm = [(f"prot_{i}", seq) for i, seq in enumerate(protein_seqs)]
        _, _, batch_tokens = batch_converter(data_esm)
        
        batch_tokens = batch_tokens.to(drug_vec.device)

        with torch.no_grad(): 
            results = self.esm_model(batch_tokens, repr_layers=[6], return_contacts=False)
        protein_emb = results["representations"][6].mean(dim=1) 
        
        protein_vec = self.protein_projection(protein_emb) 

        # concat
        xc = torch.cat((drug_vec, protein_vec), 1)
        # add some dense layers
        xc = self.fc1(xc)
        xc = self.relu(xc)
        xc = self.dropout(xc)
        xc = self.fc2(xc)
        xc = self.relu(xc)
        xc = self.dropout(xc)
        out = self.out(xc)
        return out
