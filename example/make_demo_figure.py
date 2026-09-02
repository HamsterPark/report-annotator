"""Example chart-generation step (Step 2 of the skill).

Renders a demo PNG into ``figures/`` and writes ``figures/captions.json``. Real projects write
their own version of this script. Requires matplotlib (``pip install matplotlib``).
"""

import json
from pathlib import Path

FIG_DIR = Path(__file__).resolve().parent / "figures"

RANKS = [4, 8, 16, 32]
VAL_ACC = [0.69, 0.71, 0.71, 0.70]
PARAMS_M = [0.4, 0.8, 1.6, 3.1]

CAPTIONS = {
    "demo_rank_ablation.png": (
        "🟦 <b>Explanation</b>: Green line = validation accuracy; purple bars = trainable "
        "parameters (millions) at each LoRA rank r. Accuracy plateaus at r=8–16 while params "
        "keep growing — so <b>r=8 is the sweet spot</b> (peak accuracy, smallest adapter). "
        "This is the visual version of the ablation table in report 02."
    )
}


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")  # headless backend; must be selected before importing pyplot
    import matplotlib.pyplot as plt

    FIG_DIR.mkdir(exist_ok=True)
    fig, ax_acc = plt.subplots(figsize=(6, 4))
    ax_acc.plot(RANKS, VAL_ACC, "-o", color="#1b9e77", lw=2, label="val_acc")
    ax_acc.set_xlabel("LoRA rank r")
    ax_acc.set_ylabel("val_acc", color="#1b9e77")
    ax_params = ax_acc.twinx()
    ax_params.bar(RANKS, PARAMS_M, width=1.5, alpha=0.25, color="#7570b3", label="params (M)")
    ax_params.set_ylabel("trainable params (M)", color="#7570b3")
    ax_acc.set_title("Adapter rank ablation — accuracy vs cost")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "demo_rank_ablation.png", dpi=110, bbox_inches="tight")
    plt.close(fig)

    with open(FIG_DIR / "captions.json", "w", encoding="utf-8") as handle:
        json.dump(CAPTIONS, handle, ensure_ascii=False, indent=2)
    print("wrote figures/demo_rank_ablation.png + figures/captions.json")


if __name__ == "__main__":
    main()
