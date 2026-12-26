"""Rewards for reinforcement learning (GRPO): run the SQL and compare its result with gold."""

from vitinsql.rewards.execution import make_sql_reward, reward_from_grade

__all__ = ["make_sql_reward", "reward_from_grade"]
