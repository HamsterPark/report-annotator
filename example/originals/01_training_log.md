# Run 7 — Training Log

**Config**: resnet50 backbone + LoRA r8, lr 3e-4, batch 64, 20K steps.

## Loss trajectory

| step | train_loss | val_acc |
|---|---|---|
| 2000 | 1.84 | 0.41 |
| 8000 | 0.92 | 0.63 |
| 20000 | 0.55 | 0.71 |

## Notes

Early stopping triggered at step 18K; val_acc plateaued afterward.
