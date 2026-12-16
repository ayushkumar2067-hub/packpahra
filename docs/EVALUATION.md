# Bootstrap evaluation

Stratified split with seed 31. Trained on 623 rows and tested on 125.
The negatives are 228 locally installed npm dependencies assumed benign with simulated metadata.
Training includes an additional 120 synthetic clean hooks to reduce false positives. The 400 positives are synthetic patterns. This measures recognition of simulated signals only.

At a threshold above 0.50, TP 80, FP 0, TN 45, FN 0.
Precision 1.000, recall 1.000, F1 1.000,
false positive rate 0.000, ROC-AUC 1.000.
The 95% recall and 1% false positive targets are met on this split.
