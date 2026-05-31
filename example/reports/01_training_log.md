# Run 7 — Training Log

**Config**: resnet50 backbone + LoRA r8, lr 3e-4, batch 64, 20K steps.

> 🟦 **Explanation**: This is the run's setup. *resnet50* is the image backbone (feature
> extractor); *LoRA r8* means we only fine-tune small rank-8 adapter matrices instead of the
> whole network (cheap + fast); *lr* is the learning rate; *batch* is images per step; *20K
> steps* is how long it trained. In short: a lightweight fine-tune of a standard vision model.

## Loss trajectory

| step | train_loss | val_acc |
|---|---|---|
| 2000 | 1.84 | 0.41 |
| 8000 | 0.92 | 0.63 |
| 20000 | 0.55 | 0.71 |

> 🟦 **Explanation**: *train_loss* is the error on training data (lower = better fit); *val_acc*
> is accuracy on held-out validation data (higher = better, 0–1 scale). The table shows healthy
> learning: loss falls 1.84→0.55 while validation accuracy rises 0.41→0.71 — no sign of
> divergence or collapse.

## Notes

Early stopping triggered at step 18K; val_acc plateaued afterward.

> 🟦 **Explanation**: *Early stopping* means training was halted once the validation metric
> stopped improving (*plateaued*), to avoid wasting compute and overfitting. So ~18K steps was
> effectively the useful budget for this run.
