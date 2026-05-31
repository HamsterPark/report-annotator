# Ablation — adapter rank

We sweep the LoRA rank `r` and report validation accuracy (mean over 3 seeds).

> 🟦 **Explanation**: An *ablation* changes one knob at a time to see its effect. Here the knob
> is the LoRA *rank r* (adapter capacity). *Mean over 3 seeds* means each setting was trained 3
> times with different random seeds and averaged — so the numbers aren't a lucky single run.

| rank r | val_acc | params (M) |
|---|---|---|
| 4 | 0.69 | 0.4 |
| 8 | 0.71 | 0.8 |
| 16 | 0.71 | 1.6 |
| 32 | 0.70 | 3.1 |

> 🟦 **Explanation**: *params (M)* = trainable parameters in millions (more rank → more params).
> Accuracy peaks around r=8–16 (0.71) and stops improving — bigger adapters (r=32) add cost
> without gain. **Takeaway: r=8 is the sweet spot** (best accuracy-per-parameter).

**Conclusion**: ship r=8.

> 🟦 **Explanation**: The decision — use rank 8 in production, because it matches the best
> accuracy while keeping the adapter small (0.8M params).
