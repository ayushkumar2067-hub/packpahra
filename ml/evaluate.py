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
train_vectors = {tuple(row[0]) for row in train}
unique = {}
for row in test:
    key = tuple(row[0])
    if key not in train_vectors:
        unique.setdefault(key, row)
distinct = matrix(list(unique.values()))
scores = model.predict(distinct)
labels = distinct.get_label()
correct = int(np.sum((scores > 0.5) == labels))
negatives = int(np.sum(labels == 0))
positives = int(np.sum(labels == 1))
print(f"""# Bootstrap evaluation

Stratified split with seed 31. Trained on {len(train)} rows and tested on {len(test)}.
The negatives are {len(neg) + sum(r[1] == 0 for r in train) - 120} locally installed npm dependencies assumed benign with simulated metadata.
Training includes an additional 120 synthetic clean hooks to reduce false positives. The {len(pos) + sum(r[1] == 1 for r in train)} positives are synthetic patterns. This measures recognition of simulated signals only.

At a threshold above 0.50, TP {tp}, FP {fp}, TN {tn}, FN {fn}.
Precision {tp / max(1, tp + fp):.3f}, recall {tp / len(pos):.3f}, F1 {2 * tp / (2 * tp + fp + fn):.3f},
false positive rate {fp / len(neg):.3f}, ROC-AUC {auc:.3f}.
The 95% recall and 1% false positive targets are {"met" if tp / len(pos) >= 0.95 and fp / len(neg) <= 0.01 else "missed"} on this split.

## Check for repeated feature vectors

After removing vectors seen in training and counting each remaining vector once, {correct} of {len(unique)} classifications were correct at the same threshold. This leaves {positives} synthetic positives and {negatives} assumed negatives. Identical numeric inputs can occur for different packages.

The split shares synthetic pattern families across training and evaluation. A score over 0.50 can trigger review. A model score must exceed 0.80 to block on its own. Neither result measures how often the full policy catches unseen threats in production.
""")
