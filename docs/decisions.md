# Decisions

Settled choices and why, newest last. Numbers and commands live in `devlog.md`; this file keeps
the reasons so they survive long sessions. Add a line when the owner settles something.

## Data and evaluation

- **No ViText2SQL.** Train data is ViSpider only (cleaned); derived data is CC BY-SA 4.0 with
  `translation_method` recorded.
- **Eval data never trains.** `dev_in_domain` and `test_ood` (5 custom DBs) are never used for
  SFT, distillation or RL; the distill CLI refuses `dev`/`test_ood` files.
- **test_ood questions** (2026-12): template questions rewritten by DeepSeek v4-pro, each checked
  by a round trip (DeepSeek, then GPT independently) and reviewed by the owner. Rewrites that lost
  meaning went back to the template question (16 in total). Gold SQL is never rewritten.
- **"Out of stock" / cancelled orders** (owner, 2026-12): "hết hàng" means stock is 0 at that
  moment; a customer with only cancelled orders has not bought anything.
- **GPT never writes data** (2026-12-20). OpenAI (gpt-6-luna) only checks eval questions; OpenAI's
  terms restrict using its output to build competing models. GPT was not used to rewrite the eval
  set: the current set already passed two independent checks and the owner's review, and keeping
  it keeps every past number comparable. Option kept for later: a parallel `test_ood_gpt` set
  (GPT rewrites of the same gold SQL) if v2's gain on test_ood looks suspicious.
- **Column order does not count** (owner, 2026-12-20), as in Spider's official script; duplicate
  rows and row order (when gold has ORDER BY) still count. Data checks keep the strict default.
  All saved reports were regraded with `vitinsql regrade`.

## Training plan

- **Order** (owner, 2026-12-20): baseline -> SFT v1 -> DeepSeek distillation (SFT v2) -> GRPO ->
  GGUF -> release.
- **SFT v2 starts from the base model**, with exactly the v1 settings (`configs/sft_v2.yaml`
  differs only in data and output). Then v1 vs v2 measures the answers alone, and v2 does not
  inherit v1's habits (extra/reordered columns, missing DISTINCT, guessed ids).
- **Teacher answers only for the same 5,071 train questions**; no new questions for now. The goal
  is to fix the answer style, not to add data. A teacher answer is kept only if its result matches
  the gold result, otherwise the gold SQL stays (`answer_source` records which).
- **Teacher = deepseek-flash** (owner, 2026-12-20): on the same 100 train questions it matched
  78 vs 79 for v4-pro at a fraction of the cost.
- **More data later only if needed**: after measuring v2, if one class stays weak (e.g. JOIN),
  generate extra questions on train DBs only, with a limit-100 trial first.
- **SFT v2 runs in its own Kaggle notebook** (`02b-sft-v2-distill-vitinsql`, 2026-12-21), same
  docker image and T4 as v1, so the v1 notebook's latest output keeps the v1 adapter that
  notebook 03 reads.
- **SFT v2 beats v1** (2026-12-22): test_ood 64.3% vs 50.0% (JOIN 34.1 -> 65.9), dev 71.5% vs
  70.8%. But the teacher rewrote 213 of 333 SET_OP train answers without INTERSECT/UNION/EXCEPT
  and v2 learned to avoid them (dev SET_OP 53.5 -> 38.0). Owner: make a v2.1 that fixes this,
  then GRPO from the better of v2/v2.1.
- **v2.1 only forces INTERSECT back** (owner, 2026-12-25): 14 of the 19 dev SET_OP items v2 lost
  against v1 are INTERSECT; EXCEPT -> NOT IN is usually good SQL, so it stays. Only the 98 answers
  that dropped INTERSECT were asked again (flash, then pro, else gold), not all 1,107 rejected
  ones: most of those have nothing to do with this problem. If v2.1 is not better, GRPO uses v2.
- **GRPO starts from v2.1, no v2.2 training** (owner, 2026-12-26). v2.1 is
  ahead on both sets (dev 72.9% vs 71.5%, test_ood 66.4% vs 64.3%) and fixed what it was made to fix
  (INTERSECT right on test_ood 2 -> 11 of 20); the rest is within noise. The v2.2 data differs in
  only 176 of 5,071 rows, spread over all classes, so its effect would be hard to tell from noise.
- **More train data before the long GRPO run** (owner, 2026-12-26): published models of this size
  that do better trained on far more data (SQLinguist-4B: 51k rows), while outcome-reward GRPO on top
  of SFT gave others little or nothing at 1.5B. The GRPO question filter also depends on the model,
  so it should wait for the best SFT.
- **First source: the 2,165 GPT-translated ViSpider questions, translated again by DeepSeek** from
  Spider's English. The license problem was only the GPT text, which is never read. New questions
  enter only if the teacher, seeing just the Vietnamese, gets the gold result: a miss may mean a bad
  translation, so there is no fallback to the gold SQL as in v2.
- **GPT stays out of train data**, also as a checker (the owner allowed using it, 2026-12-26):
  DeepSeek is enough here and OpenAI's terms restrict training on its output.
- **GRPO reuses the train questions with an execution reward**: 1 for the right result, 0.1 for SQL
  that runs but answers something else, 0 for broken SQL. Rewards are not rescaled per question, so
  "runs" stays worth much less than "right".
- **GRPO leaves out questions whose gold result is empty, NULL or 0** (2026-12-26): a wrong query
  often gives the same thing, so it would be rewarded for a mistake.
- **Measure v2.1 on the train questions before a long GRPO run**: it was trained on them, and GRPO
  learns nothing from a question whose sampled answers are all right or all wrong.
- **GRPO starts from v3.1 if v3.1 holds up on test_ood** (owner, 2026-12-27; replaces "starts from
  v2.1"): v3.1 is ahead on dev (74.8% vs 72.9%). The bar, set before seeing the result, is at least
  v2.1's 279/420 on test_ood. Below it, nothing starts and the owner decides. Result: 291/420, so
  the run started.
- **The GRPO run trains only on questions the model gets right some of the time**: the notebook
  samples 4 answers per question first and drops those that are all right or all wrong.

## Demo

- **Our own chat page instead of Gradio** (owner, 2026-12-27): the owner wants the look of a modern
  chatbot, and it will not be hosted on Hugging Face, which was the reason for Gradio. The page is
  plain HTML/CSS/JS and the server uses only the standard library, so the demo adds no dependency.
  Restyled 2026-12-28 to look more like current chat apps (owner's request): warm background, serif
  answers, database picker inside the message box. Our own logo and green are kept.
- **The model only sees the current question.** It was trained on single questions, so the page says
  that earlier ones are not remembered. A chatbot that calls `/api/ask` must first rewrite a
  follow-up as a full question.
- **Small talk is handled by extra system prompts, not by training** (owner, 2026-12-27). The SQL
  prompt stays as trained. When unsure, the message counts as a data question: missing a real question
  is worse than a needless query, and the page has a button to force the lookup.

## README

- **Short README in English, with a full Vietnamese copy** (owner, 2026-12-30). It answers what the
  project is, how good it is and how to run it. The rounds of training, including what did not work,
  are in `training-story.md`, so the effort is visible without making the front page long.
- **The name stays ViTinSQL** (owner, 2026-12-30): Vietnamese + Tiny + SQL. The tagline and the GitHub
  description say what it does; renaming would touch the CLI, the model name and every link.

## Process

- Paid APIs: limit-100 trial, report the cost, wait for approval before a full run. Budgets live
  only in the git-ignored `configs/budget.local.yaml`.
- Executed Kaggle notebooks are not committed (outputs stay on Kaggle); adapters go to private
  Hugging Face repos.
