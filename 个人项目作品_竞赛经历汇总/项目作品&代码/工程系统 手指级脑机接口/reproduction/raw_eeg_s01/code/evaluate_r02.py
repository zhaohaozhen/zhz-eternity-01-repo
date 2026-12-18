import os
import json
import csv
import numpy as np
import scipy.signal
from scipy.signal import resample
import tensorflow as tf
from Functions import generate_paths, load_and_filter_data, segment_data

ROOT = os.environ.get('BCI_PROJECT_ROOT', os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
DATA_ROOT = os.environ.get('BCI_DATA', os.path.join(ROOT, 'data', 'heldout'))
MODEL_ROOT = os.environ.get('BCI_MODELS', os.path.join(ROOT, 'results', 'models'))
params = {
    'maxtriallen': 5,
    'windowlen': 1,
    'block_size': 128,
    'downsrate': 100,
    'bandpass_filt': [4, 40],
    'nclass': 2,
}
paths = generate_paths(1, 'MI', 2, 1, model_type='Orig', data_folder=DATA_ROOT)
print('heldout_paths:', paths, flush=True)
data, labels, params = load_and_filter_data(paths, params)
trial_count = len(labels)
sample_rate = params['srate']
segment_size = int(params['windowlen'] * sample_rate)
step_size = 128
X, y, trial_ids = segment_data(data, labels, segment_size, step_size)
X = resample(X, int(params['windowlen'] * params['downsrate']), axis=2)
padding = 100
X = np.pad(X, ((0, 0), (0, 0), (padding, padding)), 'constant', constant_values=0)
b, a = scipy.signal.butter(4, params['bandpass_filt'], btype='bandpass', fs=params['downsrate'])
X = scipy.signal.lfilter(b, a, X, axis=-1)[:, :, padding:-padding]
X = scipy.stats.zscore(X, axis=2, nan_policy='omit')
X = X.reshape(X.shape[0], X.shape[1], X.shape[2], 1)
model_path = os.path.join(MODEL_ROOT, 'S01_Sess01_MI_2class_Orig.h5')
model = tf.keras.models.load_model(model_path, compile=False)
prob = model.predict(X, batch_size=32, verbose=0)
pred = np.argmax(prob, axis=1) + 1
window_acc = float(np.mean(pred == y))
trial_rows = []
for t in range(trial_count):
    m = trial_ids == t
    mean_prob = prob[m].mean(axis=0)
    actual = int(labels[t])
    predicted = int(np.argmax(mean_prob) + 1)
    trial_rows.append((t + 1, actual, predicted, int(m.sum()), float(mean_prob[0]), float(mean_prob[1])))
trial_acc = float(np.mean([r[1] == r[2] for r in trial_rows]))
classes = sorted(set(int(v) for v in labels))
confusion = {str(i): {str(j): sum(1 for r in trial_rows if r[1] == i and r[2] == j) for j in classes} for i in classes}
class_acc = {str(i): float(np.mean([r[1] == r[2] for r in trial_rows if r[1] == i])) for i in classes}
out = os.path.join(ROOT, 'results/heldout_r02')
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, 'trial_predictions.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['trial','actual_class','predicted_class','n_windows','mean_prob_class1','mean_prob_class2']); w.writerows(trial_rows)
with open(os.path.join(out, 'window_predictions.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['window','trial_index','actual_class','predicted_class','prob_class1','prob_class2']); w.writerows((i + 1, int(trial_ids[i]) + 1, int(y[i]), int(pred[i]), float(prob[i,0]), float(prob[i,1])) for i in range(len(y)))
metrics = {'test_file':'S01_OfflineImagery_R02.mat','train_file':'S01_OfflineImagery_R01.mat','subject':1,'task':'MI','classes':2,'n_trials':trial_count,'n_windows':int(len(y)),'window_accuracy':window_acc,'trial_accuracy_mean_probability':trial_acc,'class_accuracy':class_acc,'confusion_matrix':confusion,'sample_rate_hz':float(sample_rate),'window_seconds':1,'step_samples':step_size,'model_path':model_path}
with open(os.path.join(out, 'metrics.json'), 'w') as f: json.dump(metrics, f, indent=2)
print(json.dumps(metrics, indent=2), flush=True)
