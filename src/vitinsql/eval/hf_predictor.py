"""Predict SQL with a Hugging Face / Unsloth causal LM.

Generation is batched, so it is done once up front for every sample; `dict_predictor` then
adapts the result to the per-sample `Predictor` interface used by `run_eval`.
torch is imported lazily: importing this module needs no GPU stack.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from vitinsql.eval.dataset import Sample
from vitinsql.eval.runner import Predictor
from vitinsql.prompts import extract_sql
from vitinsql.train.data import read_jsonl

Messages = list[dict[str, str]]
# Maps a batch of rendered prompts to one completion each (decoded, special tokens stripped).
GenerateFn = Callable[[Sequence[str]], list[str]]


def prompt_only(messages: Messages) -> Messages:
    """Cut a conversation just before the final assistant turn (train rows carry the answer)."""
    if messages and messages[-1]["role"] == "assistant":
        return messages[:-1]
    return messages


def load_prompts(path: str) -> dict[str, Messages]:
    """`id -> prompt messages` from a processed JSONL (`dev_in_domain.jsonl`)."""
    return {row["id"]: prompt_only(row["messages"]) for row in read_jsonl(path)}


def render_prompt(tokenizer: Any, messages: Messages) -> str:
    # Non-thinking: the template ends the prompt with an empty <think></think> block, which is
    # exactly what SFT saw for an assistant turn with no reasoning.
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


def predict_all(
    prompts: dict[str, Messages],
    render: Callable[[Messages], str],
    generate: GenerateFn,
    batch_size: int = 8,
    on_batch: Callable[[int, int], None] | None = None,
) -> dict[str, str | None]:
    """Generate for every prompt, longest first (fewest padding tokens, OOM shows up early)."""
    texts = {sid: render(m) for sid, m in prompts.items()}
    order = sorted(texts, key=lambda sid: len(texts[sid]), reverse=True)
    out: dict[str, str | None] = {}
    for start in range(0, len(order), batch_size):
        ids = order[start : start + batch_size]
        completions = generate([texts[i] for i in ids])
        if len(completions) != len(ids):
            raise ValueError(f"generate returned {len(completions)} outputs for {len(ids)} prompts")
        for sid, completion in zip(ids, completions, strict=True):
            out[sid] = extract_sql(completion)
        if on_batch:
            on_batch(min(start + batch_size, len(order)), len(order))
    return out


def dict_predictor(predictions: dict[str, str | None]) -> Predictor:
    """A `Predictor` that looks the answer up by sample id. Unknown id -> None (counted wrong)."""

    def predict(sample: Sample) -> str | None:
        return predictions.get(sample.id)

    return predict


def stop_token_ids(model: Any, tokenizer: Any) -> list[int]:
    """Token ids that end an answer: the model config's eos plus the chat end-of-turn token.

    Qwen3.5's config says eos = <|endoftext|>, but a chat answer ends with <|im_end|> (the
    tokenizer's eos). A fine-tuned model reloaded from disk emits <|im_end|> and, if only the
    config eos stops it, keeps writing imaginary turns until max_new_tokens.
    """
    inner = getattr(tokenizer, "tokenizer", tokenizer)
    ids: list[int] = []
    config = getattr(model, "config", None)
    configs = (getattr(model, "generation_config", None), config,
               getattr(config, "text_config", None))  # multimodal: eos lives in text_config
    for cfg in configs:
        value = getattr(cfg, "eos_token_id", None)
        ids.extend(value if isinstance(value, list | tuple) else [value])
    ids.append(getattr(inner, "eos_token_id", None))
    if hasattr(inner, "convert_tokens_to_ids"):
        im_end = inner.convert_tokens_to_ids("<|im_end|>")
        if im_end != getattr(inner, "unk_token_id", None):
            ids.append(im_end)
    return sorted({i for i in ids if isinstance(i, int)})


def make_hf_generate(model: Any, tokenizer: Any, max_new_tokens: int = 256) -> GenerateFn:
    """Greedy generation for a loaded model. Left padding so batched prompts end together."""
    import torch

    # Multimodal checkpoints hand back a processor that wraps the real tokenizer.
    inner = getattr(tokenizer, "tokenizer", tokenizer)
    inner.padding_side = "left"
    if inner.pad_token is None:
        inner.pad_token = inner.eos_token
    eos_ids = stop_token_ids(model, tokenizer)

    def generate(texts: Sequence[str]) -> list[str]:
        enc = tokenizer(
            text=list(texts), return_tensors="pt", padding=True, add_special_tokens=False
        )
        enc = {k: v.to(model.device) for k, v in enc.items()}
        with torch.inference_mode():
            out = model.generate(
                **enc,
                max_new_tokens=max_new_tokens,
                do_sample=False,  # greedy: repeatable numbers
                pad_token_id=inner.pad_token_id,
                eos_token_id=eos_ids,
                use_cache=True,
            )
        new_tokens = out[:, enc["input_ids"].shape[1] :]
        return tokenizer.batch_decode(new_tokens, skip_special_tokens=True)

    return generate
