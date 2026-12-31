# How ViTinSQL was trained

[Back to the README](../README.md) | [Tiếng Việt](training-story.vi.md)

![Correct answers after each round](images/results-en.svg)

The first training run made joins *worse* than no training at all. Everything after it came from the same
loop: read the wrong answers, find the cause, change the data or the method, train again, and measure on
the same questions. Rounds 1 to 4 each start from the base model, so each score reflects that round's data.

**Round 1: published data, and a hidden problem.** We fine-tuned on a set of 5,071 Vietnamese questions made for the
Spider databases. The score rose to 50.0%, but joins on new databases fell from 51% to 34% correct. The
model had copied the dataset's habits: it left out `DISTINCT`, and guessed an id instead of joining to
look it up.

**Round 2: same questions, better answers.** The questions were fine; the answers were the problem. DeepSeek
answered all 5,071 again, and its SQL replaced the original only when both returned the same result (4,177
times, or 82%). Joins went from 34% to 66%, and the total to 64.3%.

**Round 3: repairing what the teacher broke.** DeepSeek likes to avoid `INTERSECT`, so the model stopped using
it and got 2 of 20 such questions right. Checking results could not catch this, because the rewritten SQL
was also correct. We added a rule to keep `INTERSECT` and changed only 98 answers. That took it to 11 of 20.

**Round 4: more data where the model was weak.** DeepSeek translated more Spider questions and wrote
new ones that need joins. Each was kept only if DeepSeek, shown the question alone, reached the expected
result: 1,627 translated and 1,418 written ones passed, and a third of the written ones were dropped. The
training set grew to 8,116 questions and the score to 69.3%.

**Round 5: learning from its own attempts.** Starting from round 4, the model answered 3,957 training
questions four times each. We kept the 1,064 it got right only sometimes, since always right or always
wrong teaches nothing, and rewarded SQL that returned the correct result (GRPO). The gain is small on
unseen databases (3 more questions) and clearer on Spider (15 more).

**Compression.** The 8-bit file keeps the accuracy. Its 70.7% against 70.0% is chance, not a gain: 9 answers
turned right and 6 turned wrong, and on Spider it is one answer behind. The 4-bit file is smaller but loses 3 to 4 points, more
than the 1 point we had set as the limit, so 8-bit is the main version.

## What did not work

- **More data did not fix everything.** Over 500 new questions combining joins and sorting moved that group
  from 10 to only 12 of 36, and `INTERSECT` slipped back from 11 to 6 of 20 in round 4.
- **Our first test on new databases said 8.8%.** The model was fine: after reloading, it did not know where
  to stop writing. Fixing the stop token let us measure it properly.

## The data

| Set | Questions | Databases | Used for |
| --- | --- | --- | --- |
| Published Vietnamese questions for Spider | 5,071 | | training |
| Spider questions translated by DeepSeek | 1,627 | | training |
| Join questions written by DeepSeek | 1,418 | | training |
| **Training set in total** | **8,116** | **146** | round 4 |
| Spider development questions | 985 | 20 | testing |
| Our Vietnamese databases | 420 | 5 | testing |

In the training set, 7,204 answers were written by DeepSeek and 912 are the original SQL. Questions too long
for the model's input were left out, so round 4 trained on 7,761 of them.
Round 5 drew its questions from the first 5,071.

## How it is tested

Spider's databases have English table names, so we built five Vietnamese ones (a shop, a restaurant chain,
a company, a university, a library) with hand-written SQL templates. DeepSeek reworded the questions,
DeepSeek and GPT each checked all 420, and the doubtful ones were reviewed by hand.

Training ran on free Kaggle GPUs. No database is shared between training and testing, and an automated
test enforces it. We did look at the test results after each round to decide what to fix, so expect
somewhat lower scores on your own data. Read [why each choice was made](decisions.md) or the
[full log](devlog.md).
