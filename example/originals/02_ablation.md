# Ablation — adapter rank

We sweep the LoRA rank `r` and report validation accuracy (mean over 3 seeds).

| rank r | val_acc | params (M) |
|---|---|---|
| 4 | 0.69 | 0.4 |
| 8 | 0.71 | 0.8 |
| 16 | 0.71 | 1.6 |
| 32 | 0.70 | 3.1 |

**Conclusion**: ship r=8.
