"""Report held-out metrics without claiming real malware detection rates."""

from .train import split, matrix, xgb, np

model = xgb.Booster(model_file="models/xgb.json")
train, test = split()
d = matrix(test)
p = model.predict(d)
pos, neg = p[d.get_label() == 1], p[d.get_label() == 0]
tp, fp = sum(pos > 0.5), sum(neg > 0.5)
fn, tn = len(pos) - tp, len(neg) - fp
auc = np.mean([(a > b) * 1.0 + 0.5 * (a == b) for a in pos for b in neg])
print(f"""# Bootstrap evaluation

Stratified split with seed 31. Trained on {len(train)} rows and tested on {len(test)}.
The negatives are {len(neg) + sum(r[1] == 0 for r in train) - 120} locally installed npm dependencies assumed benign with simulated metadata.
Training includes an additional 120 synthetic clean hooks to reduce false positives. The 400 positives are synthetic patterns. This measures recognition of simulated signals only.

At a threshold above 0.50, TP {tp}, FP {fp}, TN {tn}, FN {fn}.
Precision {tp / max(1, tp + fp):.3f}, recall {tp / len(pos):.3f}, F1 {2 * tp / (2 * tp + fp + fn):.3f},
false positive rate {fp / len(neg):.3f}, ROC-AUC {auc:.3f}.
The 95% recall and 1% false positive targets are {"met" if tp / len(pos) >= 0.95 and fp / len(neg) <= 0.01 else "missed"} on this split.
""")
