"""Example chart-generation step (Step 2 of the skill). Renders a demo PNG into figures/ and
writes a captions.json. Real projects write their own version of this. Needs matplotlib."""
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

ranks = [4, 8, 16, 32]
val_acc = [0.69, 0.71, 0.71, 0.70]
params = [0.4, 0.8, 1.6, 3.1]

fig, ax1 = plt.subplots(figsize=(6, 4))
ax1.plot(ranks, val_acc, "-o", color="#1b9e77", lw=2, label="val_acc")
ax1.set_xlabel("LoRA rank r"); ax1.set_ylabel("val_acc", color="#1b9e77")
ax2 = ax1.twinx()
ax2.bar(ranks, params, width=1.5, alpha=0.25, color="#7570b3", label="params (M)")
ax2.set_ylabel("trainable params (M)", color="#7570b3")
ax1.set_title("Adapter rank ablation — accuracy vs cost")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "demo_rank_ablation.png"), dpi=110, bbox_inches="tight")
plt.close(fig)

captions = {
    "demo_rank_ablation.png":
        "🟦 <b>Explanation</b>: Green line = validation accuracy; purple bars = trainable "
        "parameters (millions) at each LoRA rank r. Accuracy plateaus at r=8–16 while params "
        "keep growing — so <b>r=8 is the sweet spot</b> (peak accuracy, smallest adapter). "
        "This is the visual version of the ablation table in report 02."
}
with open(os.path.join(FIG, "captions.json"), "w", encoding="utf-8") as f:
    json.dump(captions, f, ensure_ascii=False, indent=2)
print("wrote figures/demo_rank_ablation.png + figures/captions.json")
