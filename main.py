# Undervisited Radar: ranks Roblox games by 30-day breakout potential.
# Level = median of the last 3 days of visits; growth = Theil-Sen slope of log daily visits.
# Emits an empty list when the platform-wide drift gate says nothing is breaking out.
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of small Roblox games and ranks the eligible ones
(under 25,000 total visits) by how likely they are to pass 100,000
visits within the 30 days after the snapshot.

Method
------
1. Platform drift gate.  The snapshot's week kind shows in how the
   whole platform's daily visits move between the first and second
   half of the two-week window.  When that drift factor is under 1.08
   the week is one where nothing breaks out, and the answer is an
   empty list.
2. Per game, the recent level is the median of the last three days of
   daily visits, which ignores a single day's spike.
3. The growth rate is the Theil-Sen slope of the log of daily visits
   over the days the game has data for: a robust trend that a one-day
   spike or a dead day cannot bend much.
4. Growth does not last forever.  Its duration in days is projected
   from the game's staying power, read from the share of its visits
   that became favorites: the more its players keep it, the longer it
   keeps growing.  After that many days the daily level holds flat.
5. The 30 days after the snapshot are projected day by day from the
   level and the growth rate.  A game is picked when its current
   visits plus the projected month reach 120,000, a margin over the
   100,000 breakout line that the day-to-day noise has to beat.
   Picks are ranked by projected total, surest first, at most ten.

Games with fewer than five days of visit history are skipped: a
shorter series cannot carry a trend.  Everything is plain arithmetic
on the input, so two runs write the same bytes.
"""

import json
import math
import os
import sys

ELIGIBLE_VISITS = 25000
PROJECTION_BAR = 120000.0
DRIFT_GATE = 1.08
MIN_HISTORY_DAYS = 5
MAX_PICKS = 10
PROJECTION_DAYS = 30
SLOPE_CAP = 0.45
DURATION_BASE_DAYS = 5.0
DURATION_PER_FAVORITE_POINT = 2.0
DURATION_MIN_DAYS = 2.0
DURATION_MAX_DAYS = 30.0


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def theil_sen_slope(log_values):
    """Median of all pairwise slopes of the series, per day."""
    slopes = []
    n = len(log_values)
    for i in range(n):
        for j in range(i + 1, n):
            slopes.append((log_values[j] - log_values[i]) / (j - i))
    if not slopes:
        return 0.0
    return median(slopes)


def platform_drift(games):
    """Second-half over first-half total daily visits, all games."""
    first = 0
    second = 0
    for game in games:
        daily = game["daily_visits"]
        half = len(daily) // 2
        first += sum(daily[:half])
        second += sum(daily[half:])
    if first <= 0:
        return 0.0
    return second / first


def visit_history(game):
    """Daily visits with the pre-release zero days dropped."""
    daily = game["daily_visits"]
    start = 0
    while start < len(daily) and daily[start] == 0:
        start += 1
    return daily[start:]


def growth_duration_days(game):
    """How long the current growth lasts, from staying power."""
    visits = game["visits"]
    favorite_share_points = 0.0
    if visits > 0:
        favorite_share_points = game["favorites"] / visits * 100.0
    days = DURATION_BASE_DAYS + DURATION_PER_FAVORITE_POINT * favorite_share_points
    return max(DURATION_MIN_DAYS, min(DURATION_MAX_DAYS, days))


def projected_total(game):
    """Current visits plus the projected next 30 days of visits."""
    history = visit_history(game)
    level = median(history[-3:])
    if level <= 0:
        return float(game["visits"])
    slope = theil_sen_slope([math.log(max(v, 1)) for v in history])
    if slope > SLOPE_CAP:
        slope = SLOPE_CAP
    duration = growth_duration_days(game)
    log_level = math.log(level)
    gained = 0.0
    for day in range(1, PROJECTION_DAYS + 1):
        if day <= duration:
            log_level += slope
        gained += math.exp(log_level)
    return game["visits"] + gained


def rank_breakouts(snapshot):
    games = snapshot["games"]
    if platform_drift(games) < DRIFT_GATE:
        return []
    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_VISITS:
            continue
        if len(visit_history(game)) < MIN_HISTORY_DAYS:
            continue
        total = projected_total(game)
        if total >= PROJECTION_BAR:
            scored.append((total, game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:MAX_PICKS]]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(name for name in os.listdir(input_dir) if name.endswith(".in"))
    os.makedirs(output_dir, exist_ok=True)
    for name in names:
        with open(os.path.join(input_dir, name), "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        answer = {"ranked": rank_breakouts(snapshot)}
        out_name = name[: -len(".in")] + ".out"
        with open(os.path.join(output_dir, out_name), "w", encoding="utf-8") as handle:
            handle.write(json.dumps(answer) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
