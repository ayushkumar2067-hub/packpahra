# Bootstrap evaluation

Stratified split with seed 31. Trained on 623 rows and tested on 125.
The negatives are 228 locally installed npm dependencies assumed benign with simulated metadata.
Training includes an additional 120 synthetic clean hooks to reduce false positives. The 400 positives are synthetic patterns. This measures recognition of simulated signals only.

At a threshold above 0.50, TP 80, FP 0, TN 45, FN 0.
Precision 1.000, recall 1.000, F1 1.000,
false positive rate 0.000, ROC-AUC 1.000.
The 95% recall and 1% false positive targets are met on this split.

## Check for repeated feature vectors

After removing vectors seen in training and counting each remaining vector once, 124 of 124 classifications were correct at the same threshold. This leaves 80 synthetic positives and 44 assumed negatives. Identical numeric inputs can occur for different packages.

The split shares synthetic pattern families across training and evaluation. A score over 0.50 can trigger review. A model score must exceed 0.80 to block on its own. Neither result measures how often the full policy catches unseen threats in production.
