"""
Training plan generation logic.

Generates dynamic, ability-calibrated training plans:
- Classifies athlete tier from target race pace
- Scales peak weekly volume to tier (Elite/Advanced/Intermediate/Beginner)
- Uses all available weeks (extra weeks = base building at the front)
- Rotates through 8+ specific session types per distance for variety
- Proper taper structure keyed to race distance
"""
from datetime import date

RACE_DISTANCES_KM = {
    '5k': 5.0,
    '10k': 10.0,
    'half': 21.1,
    'marathon': 42.2,
    'ultra': 50.0,
}

RACE_DISTANCE_LABELS = {
    '5k': '5K',
    '10k': '10K',
    'half': 'Half Marathon',
    'marathon': 'Marathon',
    'ultra': 'Ultra 50K',
}

# ---------------------------------------------------------------------------
# Ability classification
# ---------------------------------------------------------------------------
def classify_ability(pace_secs_per_km):
    """
    Classify athlete tier from target race pace (seconds/km).
    Thresholds tuned so:
      - sub-13:45 5K / sub-27:30 10K / sub-58 HM  → elite
      - 15-min 5K / 75-min HM                       → advanced
      - 25-min 5K                                    → intermediate
    """
    if pace_secs_per_km < 165:
        return 'elite'
    elif pace_secs_per_km < 245:
        return 'advanced'
    elif pace_secs_per_km < 315:
        return 'intermediate'
    else:
        return 'beginner'


# Peak weekly running volume at plan peak (km)
PEAK_VOLUME = {
    'elite':        90.0,
    'advanced':     70.0,
    'intermediate': 48.0,
    'beginner':     30.0,
}

# Scale factor for quality session base distances (1.0 = intermediate)
ABILITY_SCALE = {
    'elite':        1.40,
    'advanced':     1.15,
    'intermediate': 1.00,
    'beginner':     0.80,
}

# Taper weeks + race week combined (final N weeks of plan)
TAPER_TOTAL = {
    '5k': 3,        # 2 taper + 1 race
    '10k': 3,       # 2 taper + 1 race
    'half': 4,      # 3 taper + 1 race
    'marathon': 4,  # 3 taper + 1 race
    'ultra': 5,     # 4 taper + 1 race
}

# Minimum build weeks (before taper) for a coherent plan
MIN_BUILD_WEEKS = {
    '5k': 3,
    '10k': 4,
    'half': 6,
    'marathon': 8,
    'ultra': 10,
}

# Maximum long run distances (km) at peak, by distance × ability
MAX_LONG_RUN = {
    '5k':       {'elite': 16, 'advanced': 13, 'intermediate': 10, 'beginner': 8},
    '10k':      {'elite': 22, 'advanced': 18, 'intermediate': 14, 'beginner': 11},
    'half':     {'elite': 22, 'advanced': 20, 'intermediate': 19, 'beginner': 16},
    'marathon': {'elite': 36, 'advanced': 35, 'intermediate': 32, 'beginner': 28},
    'ultra':    {'elite': 42, 'advanced': 40, 'intermediate': 36, 'beginner': 30},
}

# Pace multipliers relative to race pace (1.0 = race pace)
PACE_EASY = 1.30
PACE_LONG = 1.35
PACE_TEMPO = 1.08
PACE_INTERVAL = 0.97     # at / just faster than race pace
PACE_FAST = 0.93         # significantly faster — VO2max work

# ---------------------------------------------------------------------------
# Quality session pools
# ---------------------------------------------------------------------------
# Format: (session_type, description, base_km_for_intermediate, pace_mult)
# base_km includes warm-up and cool-down unless description says otherwise.

QUALITY_POOL = {
    '5k': [
        (
            'intervals',
            '5×1km at 5K pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            7.5,
            PACE_INTERVAL,
        ),
        (
            'intervals',
            '8×400m at faster than 5K pace with 60s standing recovery. 1.5km warm-up, 1km cool-down.',
            7.0,
            PACE_FAST,
        ),
        (
            'intervals',
            '6×800m at 5K pace with 2min jog recovery. 1.5km warm-up, 1km cool-down.',
            8.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '3×2km at tempo pace with 3min jog recovery. Tempo should feel comfortably hard — you can speak in short phrases. 1km warm-up, 1km cool-down.',
            9.0,
            PACE_TEMPO,
        ),
        (
            'tempo',
            'Fartlek: after 1.5km warm-up run 8×(2min hard effort / 90s easy jog). Finish with 1km cool-down. Hard efforts should feel like 8/10 effort.',
            7.0,
            PACE_TEMPO,
        ),
        (
            'tempo',
            '2×12min continuous tempo with 3min jog recovery. 1.5km warm-up, 1km cool-down.',
            8.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '10×400m at 5K race pace with 75s jog recovery. 1.5km warm-up, 1km cool-down.',
            8.0,
            PACE_INTERVAL,
        ),
        (
            'intervals',
            '4×1.2km at 5K pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            8.5,
            PACE_INTERVAL,
        ),
    ],

    '10k': [
        (
            'intervals',
            '6×1km at 10K race pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            8.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '4×2km at tempo pace with 3min jog recovery. 1.5km warm-up, 1km cool-down.',
            11.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '8×800m at 5K pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            9.0,
            PACE_FAST,
        ),
        (
            'intervals',
            '10×400m at faster than 10K pace with 75s recovery. 1.5km warm-up, 1km cool-down.',
            8.5,
            PACE_FAST,
        ),
        (
            'long_run',
            'Progressive long run: first two-thirds at easy pace, final third at 10K race pace. Great race rehearsal.',
            11.0,
            PACE_LONG,
        ),
        (
            'tempo',
            '3×3km at tempo pace with 3min jog recovery. 1km warm-up, 1km cool-down.',
            12.0,
            PACE_TEMPO,
        ),
        (
            'tempo',
            'Fartlek: 1.5km warm-up then 8×(3min hard / 90s easy). Finish with 1km cool-down.',
            9.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '5×1km at 5K pace with 2min jog recovery. 1.5km warm-up, 1km cool-down.',
            8.5,
            PACE_FAST,
        ),
    ],

    'half': [
        (
            'tempo',
            '3×5km at half marathon race pace with 3min jog recovery. 1km warm-up, 1km cool-down.',
            18.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '2×8km at tempo pace with 4min jog recovery. 1km warm-up, 1km cool-down.',
            19.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '6×1mile (1.6km) at 10K pace with 2min jog recovery. 1.5km warm-up, 1km cool-down.',
            13.0,
            PACE_FAST,
        ),
        (
            'long_run',
            'Long run with race-pace finish: easy for the first 70%, then run the final 5km at half marathon race pace. Excellent confidence builder.',
            17.0,
            PACE_LONG,
        ),
        (
            'tempo',
            '4×3km at half marathon pace with 2min jog recovery. 1km warm-up, 1km cool-down.',
            15.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '30min continuous tempo run at comfortably hard effort. 1.5km warm-up, 1.5km cool-down.',
            12.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '8×800m at 10K pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            10.0,
            PACE_FAST,
        ),
        (
            'tempo',
            'Progression run: 2km easy → 2km at half marathon pace → 2km at tempo pace → 1km cool-down.',
            8.0,
            PACE_TEMPO,
        ),
    ],

    'marathon': [
        (
            'tempo',
            '3×10km at marathon race pace with 5min jog recovery. 1km warm-up, 1km cool-down.',
            32.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '2×9km (≈6 miles) at marathon pace with 4min jog recovery. 1km warm-up, 1km cool-down.',
            20.0,
            PACE_INTERVAL,
        ),
        (
            'long_run',
            'Marathon pace long run: first 60% at easy pace, then finish the final portion at marathon race pace. Practice your race-day nutrition during this run.',
            25.0,
            PACE_LONG,
        ),
        (
            'intervals',
            '10×1km at half marathon pace with 90s jog recovery. 1.5km warm-up, 1km cool-down.',
            13.5,
            PACE_FAST,
        ),
        (
            'tempo',
            '4×5km at marathon pace with 3min jog recovery. 1km warm-up, 1km cool-down.',
            22.0,
            PACE_INTERVAL,
        ),
        (
            'tempo',
            '35min continuous tempo run at comfortably hard effort. 1.5km warm-up, 1.5km cool-down.',
            13.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '3×3km at 10K effort with 3min jog recovery. 1.5km warm-up, 1km cool-down.',
            12.5,
            PACE_FAST,
        ),
        (
            'tempo',
            'Marathon pace build: 2km easy → 3km MP → 3km MP → 3km MP → 1km cool-down. Steady accumulation of marathon pace work.',
            13.0,
            PACE_INTERVAL,
        ),
    ],

    'ultra': [
        (
            'tempo',
            'Trail tempo: 6×(4min hard effort / 2min easy walk/jog) on mixed terrain. Include hills if available. 1.5km warm-up, 1.5km cool-down.',
            9.0,
            PACE_TEMPO,
        ),
        (
            'long_run',
            'Back-to-back day 1: long easy trail run. Focus on time on feet, not pace. Walk all steep uphills.',
            22.0,
            PACE_LONG,
        ),
        (
            'tempo',
            '4×3km at half marathon effort on varied terrain with 3min jog/walk recovery. 1km warm-up, 1km cool-down.',
            15.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '6×1km at marathon effort with 90s recovery. 1.5km warm-up, 1km cool-down.',
            9.5,
            PACE_FAST,
        ),
        (
            'tempo',
            'Progressive hill tempo: 8×3min uphill effort / jog down recovery. Builds the quad and glute strength critical for ultra terrain.',
            8.0,
            PACE_TEMPO,
        ),
        (
            'tempo',
            '40min continuous easy-tempo run on trails. Not fast — sustained aerobic effort. 1km warm-up, 1km cool-down.',
            11.0,
            PACE_TEMPO,
        ),
        (
            'intervals',
            '5×1.5km at half marathon effort with 2min jog recovery. 1.5km warm-up, 1km cool-down.',
            11.0,
            PACE_FAST,
        ),
        (
            'tempo',
            'Fartlek on trails: 1.5km warm-up then 10×(2min hard / 2min easy) over undulating terrain. Cool-down 1km.',
            10.0,
            PACE_TEMPO,
        ),
    ],
}


# ---------------------------------------------------------------------------
# Helper builders
# ---------------------------------------------------------------------------
def _run(day, stype, dist, pace_mult, desc):
    return {
        'day': day, 'type': stype, 'distance_km': round(dist, 1),
        'pace_mult': pace_mult, 'duration_mins': None, 'description': desc,
    }


def _gym(day, mins, desc):
    return {
        'day': day, 'type': 'strength', 'distance_km': None,
        'pace_mult': None, 'duration_mins': mins, 'description': desc,
    }


def _rest(day):
    return {
        'day': day, 'type': 'rest', 'distance_km': None,
        'pace_mult': None, 'duration_mins': None,
        'description': 'Rest day. Light stretching or a short walk is fine.',
    }


# ---------------------------------------------------------------------------
# Plan generation
# ---------------------------------------------------------------------------
def gym_sessions_per_week(gym_level):
    if gym_level <= 3:
        return 1
    elif gym_level <= 6:
        return 2
    return 3


def soften_session_type(session_type):
    mapping = {
        'tempo': 'easy_run',
        'intervals': 'easy_run',
        'long_run': 'easy_run',
        'easy_run': 'rest',
    }
    return mapping.get(session_type, session_type)


def _build_week_sessions(
    role, week_km, ability, distance, gym_pw,
    quality_idx, quality_pool, race_pace_secs, long_run_max, is_back_to_back=False,
):
    """
    Build the session list for one week.
    Returns (sessions_list, quality_idx_after).

    Day layout:
      0 Mon  — always rest
      1 Tue  — easy run (medium-long)
      2 Wed  — strength (if gym_pw>=2) else easy or rest
      3 Thu  — quality session (intervals/tempo) or easy run
      4 Fri  — easy or rest
      5 Sat  — long run (or quality long-run, or race day)
      6 Sun  — strength (gym_pw>=3) / easy (elite) / rest / back-to-back
    """
    sessions = []
    scale = ABILITY_SCALE[ability]

    # ── Quality session ────────────────────────────────────────────────────
    has_quality = role in ('build', 'peak', 'taper1', 'taper2')
    q_sess = None
    q_is_long_run = False

    if has_quality:
        q_type, q_desc, q_base, q_pace = quality_pool[quality_idx % len(quality_pool)]
        q_km = round(q_base * scale, 1)
        # Cap quality at 22% of weekly volume so it doesn't swamp easy runs
        q_km = max(3.5, min(q_km, round(week_km * 0.22, 1)))
        if role == 'taper1':
            q_km = round(q_km * 0.80, 1)
        elif role == 'taper2':
            q_km = round(q_km * 0.65, 1)
        q_is_long_run = (q_type == 'long_run')
        q_sess = (q_type, q_desc, q_km, q_pace)
        quality_idx += 1

    # ── Long run ──────────────────────────────────────────────────────────
    if role == 'race':
        # Sat is race day — deduct actual race distance from volume budget
        long_km = RACE_DISTANCES_KM[distance]
    elif q_is_long_run:
        # The quality session IS the long run — don't add a second one
        long_km = q_sess[2]
    else:
        long_km = min(round(week_km * 0.32, 1), long_run_max)
        long_km = max(3.0, long_km)

    # ── Remaining km for easy runs ─────────────────────────────────────────
    q_extra_km = 0.0 if q_is_long_run else (q_sess[2] if q_sess else 0.0)
    remaining_km = max(0.0, week_km - long_km - q_extra_km)

    # ── Easy run slots: which days get easy runs? ──────────────────────────
    # Possible easy slots: Tue(1), Wed(2 if no gym), Thu(3 if no quality), Fri(4), Sun(6)
    easy_days = []
    easy_days.append(1)                                         # Tue: always

    if gym_pw < 2 and role != 'race':
        easy_days.append(2)                                     # Wed: not in race week (keep fresh)

    if not (has_quality and not q_is_long_run):
        easy_days.append(3)                                     # Thu: only if no quality on Thu

    if ability != 'beginner' and role not in ('taper3', 'race'):
        easy_days.append(4)                                     # Fri: not for beginners

    if ability == 'elite' and role not in ('taper3', 'race') and gym_pw < 3:
        easy_days.append(6)                                     # Sun: extra easy for elite

    # ── Distribute remaining km across easy days ───────────────────────────
    # Use diminishing ratios: first run longest, subsequent ones shorter
    n = len(easy_days)
    ratios = [1.35, 1.05, 0.85, 0.70, 0.55]
    min_easy = 2.0 if role == 'race' else 3.0
    if n > 0 and remaining_km > n * min_easy:
        base = remaining_km / sum(ratios[:n])
        raw_kms = [round(base * ratios[i], 1) for i in range(n)]
        easy_km_map = {day: max(min_easy, km) for day, km in zip(easy_days, raw_kms)}
    elif n > 0 and remaining_km > 0:
        km_each = max(min_easy, round(remaining_km / n, 1))
        easy_km_map = {day: km_each for day in easy_days}
    else:
        easy_km_map = {}

    # ── Build session list ─────────────────────────────────────────────────

    # Mon — always rest
    sessions.append(_rest(0))

    # Tue — easy run
    if 1 in easy_km_map:
        km = easy_km_map[1]
        sessions.append(_run(1, 'easy_run', km, PACE_EASY,
            f'Easy run. Conversational pace throughout — you should be able to hold a full sentence. {km:.1f} km.'))
    else:
        sessions.append(_rest(1))

    # Wed — strength or easy or rest
    if gym_pw >= 2 and role not in ('race',):
        mins = 40 if ability in ('elite', 'advanced') else 30
        if role in ('taper2', 'taper3'):
            mins = 20
        sessions.append(_gym(2, mins,
            'Strength session. Glutes, single-leg stability, hip mechanics, core finisher.'))
    elif 2 in easy_km_map:
        km = easy_km_map[2]
        sessions.append(_run(2, 'easy_run', km, PACE_EASY,
            f'Easy run. Keep it relaxed — aerobic maintenance. {km:.1f} km.'))
    else:
        sessions.append(_rest(2))

    # Thu — quality or easy or rest
    if has_quality and not q_is_long_run and q_sess:
        q_type, q_desc, q_km, q_pace = q_sess
        sessions.append({'day': 3, 'type': q_type, 'distance_km': q_km,
                         'pace_mult': q_pace, 'duration_mins': None, 'description': q_desc})
    elif 3 in easy_km_map:
        km = easy_km_map[3]
        sessions.append(_run(3, 'easy_run', km, PACE_EASY,
            f'Easy run. Aerobic base work. {km:.1f} km.'))
    else:
        sessions.append(_rest(3))

    # Fri — easy or rest
    if 4 in easy_km_map:
        km = easy_km_map[4]
        sessions.append(_run(4, 'easy_run', km, PACE_EASY,
            f'Short easy run — shake out the legs before tomorrow\'s long run. {km:.1f} km.'))
    else:
        sessions.append(_rest(4))

    # Sat — long run or race
    if role == 'race':
        dist_km = RACE_DISTANCES_KM[distance]
        sessions.append(_run(5, 'easy_run', dist_km, 1.0,
            f'🏁 RACE DAY! {RACE_DISTANCE_LABELS[distance]}. '
            'Start controlled — the second half is where races are won. '
            'Trust your training and execute your plan.'))
    elif role == 'taper3':
        short_km = max(4.0, round(long_km * 0.55, 1))
        sessions.append(_run(5, 'easy_run', short_km, PACE_EASY,
            f'Short easy run. The hay is in the barn — trust your fitness. {short_km:.1f} km.'))
    elif q_is_long_run and q_sess:
        _, q_desc, q_km, q_pace = q_sess
        sessions.append({'day': 5, 'type': 'long_run', 'distance_km': q_km,
                         'pace_mult': q_pace, 'duration_mins': None, 'description': q_desc})
    elif is_back_to_back:
        sessions.append(_run(5, 'long_run', long_km, PACE_LONG,
            f'Long run — back-to-back day 1. Time on feet. Walk steep climbs. {long_km:.1f} km.'))
    else:
        sessions.append(_run(5, 'long_run', long_km, PACE_LONG,
            f'Long run at easy pace. The cornerstone of your week. '
            f'Fuel every 45 min on runs over 75 minutes. {long_km:.1f} km.'))

    # Sun — back-to-back / gym / easy / rest
    if role == 'race':
        sessions.append(_rest(6))
    elif is_back_to_back and role in ('build', 'peak'):
        bb_km = max(6.0, round(long_km * 0.50, 1))
        sessions.append(_run(6, 'easy_run', bb_km, PACE_LONG,
            f'Back-to-back day 2. Running on tired legs is ultra-specific training. Very easy. {bb_km:.1f} km.'))
    elif gym_pw >= 3 and role not in ('race',):
        mins = 35 if ability in ('elite', 'advanced') else 25
        if role in ('taper2', 'taper3'):
            mins = 20
        sessions.append(_gym(6, mins,
            'Strength session. Hamstrings, calves, single-leg work. Quality over quantity.'))
    elif gym_pw == 1 and role not in ('taper3', 'race'):
        sessions.append(_gym(6, 30,
            'Strength session. Single-leg stability, glutes and core. Essential for injury prevention.'))
    elif 6 in easy_km_map:
        km = easy_km_map[6]
        sessions.append(_run(6, 'easy_run', round(km * 0.85, 1), PACE_EASY,
            f'Easy recovery run. Active recovery — very gentle. {round(km * 0.85, 1):.1f} km.'))
    else:
        sessions.append(_rest(6))

    return sessions, quality_idx


def generate_plan(plan):
    """
    Generate PlanWeek and PlanSession records for the given TrainingPlan.
    Called immediately after the plan is first saved to the database.
    """
    from models import db, PlanWeek, PlanSession

    race_distance = plan.race_distance
    ability = classify_ability(plan.race_pace_secs)
    peak_km = PEAK_VOLUME[ability]
    scale = ABILITY_SCALE[ability]
    gym_pw = gym_sessions_per_week(plan.gym_level)
    race_pace = plan.race_pace_secs

    long_run_max = MAX_LONG_RUN[race_distance][ability]
    quality_pool = QUALITY_POOL[race_distance]

    # ── Week count ────────────────────────────────────────────────────────
    today = date.today()
    available_weeks = max(1, (plan.race_date - today).days // 7)

    taper_total = TAPER_TOTAL[race_distance]   # includes race week
    min_build = MIN_BUILD_WEEKS[race_distance]

    # Ensure enough weeks for a coherent plan
    total_weeks = max(taper_total + min_build, available_weeks)
    build_weeks_count = total_weeks - taper_total

    # Extra weeks beyond min_build are added as base-building at the front
    base_weeks_count = max(0, build_weeks_count - min_build)
    core_build_count = build_weeks_count - base_weeks_count

    # ── Assign roles ──────────────────────────────────────────────────────
    roles = []
    roles += ['base'] * base_weeks_count
    roles += ['build'] * (core_build_count - 1)
    roles += ['peak']
    roles += [f'taper{i + 1}' for i in range(taper_total - 1)]
    roles += ['race']

    assert len(roles) == total_weeks, f"Role count mismatch: {len(roles)} vs {total_weeks}"

    # ── Volume curve (% of peak) ──────────────────────────────────────────
    # base: 40% → 55%
    # build: 60% → 100%
    # taper: 80% → 65% → 50%
    # race: 15%

    volumes = []
    for i, role in enumerate(roles):
        if role == 'base':
            bi = [j for j, r in enumerate(roles) if r == 'base'].index(i)
            n = base_weeks_count
            frac = 0.40 + (0.55 - 0.40) * (bi / max(1, n - 1)) if n > 1 else 0.45
            volumes.append(round(peak_km * frac, 1))
        elif role == 'build':
            bi = [j for j, r in enumerate(roles) if r == 'build'].index(i)
            n = core_build_count - 1  # excludes peak
            frac = 0.60 + (0.88 - 0.60) * (bi / max(1, n - 1)) if n > 1 else 0.74
            volumes.append(round(peak_km * frac, 1))
        elif role == 'peak':
            volumes.append(peak_km)
        elif role == 'taper1':
            volumes.append(round(peak_km * 0.78, 1))
        elif role == 'taper2':
            volumes.append(round(peak_km * 0.62, 1))
        elif role == 'taper3':
            volumes.append(round(peak_km * 0.45, 1))
        elif role == 'race':
            volumes.append(round(peak_km * 0.18, 1))

    # ── Week notes ────────────────────────────────────────────────────────
    ROLE_NOTES = {
        'base':   'Base phase. Build your aerobic engine with consistent, easy running. Every run should feel conversational.',
        'build':  'Build phase. Volume and quality increasing. Keep all easy runs truly easy to support your quality sessions.',
        'peak':   'Peak week — your highest volume. You\'ve earned it. Stay consistent and fuel well.',
        'taper1': 'Taper begins. Volume drops but your fitness stays. Trust the process — legs will feel fresh on race day.',
        'taper2': 'Taper continues. Keep up the intensity in quality sessions but cut the volume.',
        'taper3': 'Race week! All the hard work is done. Stay relaxed, sleep well, and trust your training.',
        'race':   'Race week! All the hard work is done. Stay relaxed, sleep well, and trust your training.',
    }

    # ── Back-to-back for ultra ────────────────────────────────────────────
    back_to_back_start = max(0, base_weeks_count + core_build_count // 2)

    # ── Generate records ──────────────────────────────────────────────────
    quality_idx = 0

    for week_num, (role, week_km) in enumerate(zip(roles, volumes), start=1):
        is_bb = (race_distance == 'ultra' and role in ('build', 'peak')
                 and week_num >= back_to_back_start)

        sessions_data, quality_idx = _build_week_sessions(
            role=role,
            week_km=week_km,
            ability=ability,
            distance=race_distance,
            gym_pw=gym_pw,
            quality_idx=quality_idx,
            quality_pool=quality_pool,
            race_pace_secs=race_pace,
            long_run_max=long_run_max,
            is_back_to_back=is_bb,
        )

        notes = ROLE_NOTES.get(role, '')
        week = PlanWeek(
            plan_id=plan.id,
            week_number=week_num,
            notes=notes,
        )
        db.session.add(week)
        db.session.flush()

        week_total = 0.0
        strength_count = 0

        for sess_data in sessions_data:
            stype = sess_data['type']

            # Enforce gym_pw limit on strength sessions
            if stype == 'strength':
                strength_count += 1
                if strength_count > gym_pw:
                    stype = 'rest'

            pace_mult = sess_data.get('pace_mult')
            target_pace = int(race_pace * pace_mult) if pace_mult and race_pace else None

            dist = sess_data.get('distance_km')

            sess = PlanSession(
                week_id=week.id,
                day_of_week=sess_data['day'],
                session_type=stype,
                distance_km=dist,
                duration_mins=sess_data.get('duration_mins'),
                target_pace_per_km=target_pace,
                description=sess_data.get('description', ''),
            )
            db.session.add(sess)
            if dist and stype not in ('rest', 'strength'):
                week_total += dist

        week.total_distance_km = round(week_total, 1)

    db.session.commit()


def adapt_next_session(plan, reason='auto', triggered_by='auto'):
    """
    Soften the next incomplete non-rest session in the plan.
    Returns the adapted PlanSession or None if nothing to adapt.
    """
    from models import db, PlanWeek, PlanSession, PlanAdaptation

    current_week_num = plan.current_week_number

    for wk_offset in range(3):
        target_week_num = current_week_num + wk_offset
        week = PlanWeek.query.filter_by(
            plan_id=plan.id, week_number=target_week_num
        ).first()
        if not week:
            continue
        for session in sorted(week.sessions, key=lambda s: s.day_of_week):
            if session.is_completed:
                continue
            if session.session_type in ('rest', 'strength'):
                continue
            original_type = session.session_type
            new_type = soften_session_type(original_type)
            if new_type == original_type:
                continue
            session.original_session_type = original_type
            session.session_type = new_type
            session.adapted = True
            if new_type == 'easy_run':
                session.description = (
                    'Session adapted to easy run. Your coach recommends backing off '
                    'to ensure you recover well. Keep it very easy and comfortable.'
                )
                if session.distance_km:
                    session.distance_km = round(session.distance_km * 0.7, 1)
            elif new_type == 'rest':
                session.description = (
                    'Session adapted to rest. Recovery is part of training. '
                    'Light walking or stretching only.'
                )
                session.distance_km = None
                session.duration_mins = None

            adaptation = PlanAdaptation(
                plan_id=plan.id,
                session_id=session.id,
                reason=reason,
                triggered_by=triggered_by,
                original_type=original_type,
                new_type=new_type,
            )
            db.session.add(adaptation)
            db.session.commit()
            return session

    return None


# Kept for backward compat with plan_create route validation
MAX_TEMPLATE_WEEKS = {
    '5k': 52,
    '10k': 52,
    'half': 52,
    'marathon': 52,
    'ultra': 52,
}
