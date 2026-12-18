import os
import numpy as np
from Functions import generate_paths, load_and_filter_data

ROOT = '/home/zhaohaozhen/BCI_EEG_Project'
params = {
    'maxtriallen': 5,
    'windowlen': 1,
    'block_size': 128,
    'downsrate': 100,
    'bandpass_filt': [4, 40],
    'nclass': 2,
}
paths = generate_paths(1, 'MI', 2, 1, model_type='Orig', data_folder=os.path.join(ROOT, 'data/raw'))
print('training_paths:', paths, flush=True)
data, labels, params = load_and_filter_data(paths, params)
classes, counts = np.unique(labels, return_counts=True)
print('loaded_shape:', data.shape, flush=True)
print('label_counts:', dict(zip(classes.astype(int).tolist(), counts.astype(int).tolist())), flush=True)
print('sample_rate:', params['srate'], flush=True)
