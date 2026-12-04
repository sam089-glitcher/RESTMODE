"""Data models and constants for RestMode V2."""

from __future__ import annotations

from dataclasses import dataclass

LEVEL_THRESHOLDS: list[tuple[int, str, int]] = [
    (1, "Beginner", 0),
    (2, "Explorer", 200),
    (3, "Consistent", 500),
    (4, "Focus Master", 1000),
    (5, "Discipline Pro", 1800),
    (6, "Wellness Champion", 2800),
    (7, "Elite Restorer", 4200),
    (8, "Legend", 6000),
]

ACHIEVEMENT_DEFINITIONS: list[dict[str, object]] = [
    {
        "code": "first_rest",
        "name": "First Rest",
        "description": "Complete your first qualifying 30-minute break.",
        "condition_text": "1 qualifying break",
        "xp_reward": 50,
        "icon_name": "badge_first_rest",
    },
    {
        "code": "consistency_king",
        "name": "Consistency King",
        "description": "Maintain a 3-day consecutive rest streak.",
        "condition_text": "3-day streak",
        "xp_reward": 100,
        "icon_name": "badge_streak",
    },
    {
        "code": "discipline",
        "name": "Discipline",
        "description": "Complete 10 qualifying breaks.",
        "condition_text": "10 qualifying breaks",
        "xp_reward": 150,
        "icon_name": "badge_discipline",
    },
    {
        "code": "elite_rest",
        "name": "Elite Rest",
        "description": "Complete 30 qualifying breaks.",
        "condition_text": "30 qualifying breaks",
        "xp_reward": 300,
        "icon_name": "badge_elite",
    },
    {
        "code": "early_bird",
        "name": "Early Bird",
        "description": "Complete a qualifying break before 12:00 PM.",
        "condition_text": "Break completed before noon",
        "xp_reward": 75,
        "icon_name": "badge_early_bird",
    },
    {
        "code": "night_owl",
        "name": "Night Owl",
        "description": "Complete a qualifying break after 8:00 PM.",
        "condition_text": "Break completed at/after 20:00",
        "xp_reward": 75,
        "icon_name": "badge_night_owl",
    },
    {
        "code": "weekly_champion",
        "name": "Weekly Champion",
        "description": "Complete 7 qualifying breaks in a single calendar week.",
        "condition_text": "7 breaks in 1 week",
        "xp_reward": 250,
        "icon_name": "badge_weekly",
    },
    {
        "code": "rest_master",
        "name": "Rest Master",
        "description": "Complete 100 qualifying breaks.",
        "condition_text": "100 qualifying breaks",
        "xp_reward": 500,
        "icon_name": "badge_master",
    },
]

UNLOCKABLE_TITLES: list[tuple[int, str]] = [
    (1, "Beginner"),
    (2, "Explorer"),
    (3, "Consistent"),
    (4, "Focus Master"),
    (5, "Discipline Pro"),
    (6, "Wellness Champion"),
    (7, "Elite Restorer"),
    (8, "Legend"),
]


@dataclass(slots=True)
class UserProfile:
    id: int
    username: str
    xp: int
    level: int
    title: str
    current_streak: int
    longest_streak: int
    last_break_date: str | None
    total_active_seconds: float
    total_rest_seconds: float
    total_completed_breaks: int
    selected_theme: str
    selected_title: str


@dataclass(slots=True)
class AchievementStatus:
    code: str
    name: str
    description: str
    condition_text: str
    xp_reward: int
    icon_name: str
    unlocked: bool
    unlocked_at: str | None
    progress_current: int
    progress_target: int
