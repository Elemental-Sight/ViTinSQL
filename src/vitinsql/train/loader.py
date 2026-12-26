"""Load Qwen3.5 with Unsloth and attach LoRA. Only meant to run on a GPU box (Kaggle/Colab).

Qwen3.5 checkpoints are multimodal (`Qwen3_5ForConditionalGeneration`). Unsloth's own notebook
loads the 2B with `FastVisionModel`; we use only text, so we try `FastLanguageModel` first and
fall back to the vision loader with the vision tower left frozen. Which one worked is returned
so the notebook can print it. This path has not been run by the author yet.
"""

from __future__ import annotations

from typing import Any

from vitinsql.train.config import SftConfig

LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def load_model(cfg: SftConfig) -> tuple[Any, Any, str]:
    """Return `(model, tokenizer_or_processor, loader_kind)` with kind `language` or `vision`."""
    try:
        from unsloth import FastLanguageModel

        model, tok = FastLanguageModel.from_pretrained(
            model_name=cfg.base_model,
            max_seq_length=cfg.max_seq_length,
            load_in_4bit=cfg.load_in_4bit,
            dtype=None,  # auto: fp16 on T4 (no bf16)
        )
        return model, tok, "language"
    except Exception as err:  # noqa: BLE001 - any failure means "try the other loader"
        print(f"FastLanguageModel failed ({type(err).__name__}: {err}); trying FastVisionModel")

    from unsloth import FastVisionModel

    model, tok = FastVisionModel.from_pretrained(
        cfg.base_model,
        load_in_4bit=cfg.load_in_4bit,
        use_gradient_checkpointing="unsloth",
    )
    return model, tok, "vision"


def add_lora(model: Any, cfg: SftConfig, kind: str) -> Any:
    lo = cfg.lora
    if kind == "language":
        from unsloth import FastLanguageModel

        return FastLanguageModel.get_peft_model(
            model,
            r=lo.r,
            target_modules=LORA_TARGETS,
            lora_alpha=lo.alpha,
            lora_dropout=lo.dropout,
            bias="none",
            use_gradient_checkpointing="unsloth",
            random_state=cfg.seed,
        )
    from unsloth import FastVisionModel

    return FastVisionModel.get_peft_model(
        model,
        finetune_vision_layers=False,  # text-only task
        finetune_language_layers=True,
        finetune_attention_modules=True,
        finetune_mlp_modules=True,
        r=lo.r,
        lora_alpha=lo.alpha,
        lora_dropout=lo.dropout,
        bias="none",
        random_state=cfg.seed,
    )


def text_tokenizer(tokenizer_or_processor: Any) -> Any:
    """The plain tokenizer inside a multimodal processor (or the object itself)."""
    return getattr(tokenizer_or_processor, "tokenizer", tokenizer_or_processor)


def to_inference(model: Any, kind: str) -> None:
    """Switch an Unsloth model to its fast inference mode (in place)."""
    if kind == "language":
        from unsloth import FastLanguageModel

        FastLanguageModel.for_inference(model)
    else:
        from unsloth import FastVisionModel

        FastVisionModel.for_inference(model)


def to_training(model: Any, kind: str) -> None:
    """Switch back to training mode after inference (in place)."""
    if kind == "language":
        from unsloth import FastLanguageModel

        FastLanguageModel.for_training(model)
    else:
        from unsloth import FastVisionModel

        FastVisionModel.for_training(model)


def forget_rope_deltas(model: Any) -> int:
    """Clear Qwen3.5's cached `rope_deltas` before every forward pass; returns the hooks added.

    `generate` stores one position offset per prompt of its batch. GRPO then trains on smaller
    batches, and transformers 5.2.0 tries to reuse the offsets and fails on the size. With text
    only they are all zero, and `generate` passes its own positions, so clearing them is safe.
    """

    def clear(module: Any, _args: Any) -> None:
        module.rope_deltas = None

    owners = [m for m in model.modules() if hasattr(m, "rope_deltas")]
    for module in owners:
        module.register_forward_pre_hook(clear)
    return len(owners)
