"""
Training plan template definitions and plan generation logic.

All templates follow:
- 80/20 principle (80% easy, 20% quality)
- ~10% progressive weekly volume increase
- 2-3 week taper
- Monday = rest day always
- Gym sessions scaled by gym_level (1-3=1/wk, 4-6=2/wk, 7-10=3/wk)
"""
from datetime import date, timedelta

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

# Pace multipliers relative to target race pace (race pace = 1.0)
PACE_EASY = 1.25
PACE_TEMPO = 1.08
PACE_INTERVALS = 0.97
PACE_LONG = 1.30


def _sessions(day_configs):
    """Build a week's session list from compact config tuples."""
    return day_configs


# Each week is a dict with 'notes' and 'sessions'.
# Each session: day (0=Mon..6=Sun), type, distance_km or None, pace_mult or None,
#               duration_mins (for strength), description

def _w(notes, sessions):
    return {'notes': notes, 'sessions': sessions}


def _run(day, stype, dist, pace_mult, desc):
    return {
        'day': day, 'type': stype, 'distance_km': dist,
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
# 5K – 6 weeks
# ---------------------------------------------------------------------------
TEMPLATE_5K = [
    _w('Building your aerobic base. Every run should feel conversational.', [
        _rest(0),
        _run(1, 'easy_run', 3.0, PACE_EASY, 'Easy run. If you can\'t hold a conversation, slow down.'),
        _gym(2, 30, 'Strength session focusing on single-leg stability and glute activation.'),
        _run(3, 'easy_run', 4.0, PACE_EASY, 'Easy run. Focus on a relaxed arm swing and light footstrike.'),
        _rest(4),
        _run(5, 'easy_run', 5.0, PACE_EASY, 'Longer easy run. The most important run of your week.'),
        _gym(6, 25, 'Active recovery strength. Mobility and light bodyweight work.'),
    ]),
    _w('First quality session this week. Keep all other runs truly easy.', [
        _rest(0),
        _run(1, 'easy_run', 3.5, PACE_EASY, 'Easy run to start the week fresh.'),
        _gym(2, 35, 'Strength session. Focus on hip and glute strength.'),
        _run(3, 'tempo', 3.0, PACE_TEMPO, 'Tempo run: 10 min easy warm-up → 15 min at comfortably hard pace → 5 min cool-down. Should feel like a "7/10 effort".'),
        _rest(4),
        _run(5, 'easy_run', 5.5, PACE_EASY, 'Long easy run. Keep heart rate low throughout.'),
        _gym(6, 30, 'Strength session. Hamstrings and calf focus.'),
    ]),
    _w('Introducing interval work. Quality over quantity in every rep.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Easy run. Feeling good? Keep it easy anyway.'),
        _gym(2, 35, 'Strength session. Plyometrics and single-leg work.'),
        _run(3, 'intervals', 4.5, PACE_INTERVALS, '6 × 400 m at 5K race pace with 90-sec easy jog recovery. Warm-up 1 km, cool-down 1 km.'),
        _rest(4),
        _run(5, 'long_run', 6.0, PACE_LONG, 'Long slow run. Build endurance, not speed. Walk breaks are fine.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Your hardest week — well done for making it here.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Easy run. Shake off any lingering fatigue.'),
        _gym(2, 40, 'Strength session. Full lower-body circuit.'),
        _run(3, 'tempo', 4.5, PACE_TEMPO, 'Tempo: 1 km warm-up → 2 × 15 min at tempo pace with 3-min jog recovery → 1 km cool-down.'),
        _run(4, 'easy_run', 3.0, PACE_EASY, 'Easy recovery run. Very easy, very relaxed.'),
        _run(5, 'long_run', 7.0, PACE_LONG, 'Longest run of the plan. Finish feeling like you could do another km, not that you need to stop.'),
        _gym(6, 30, 'Light strength. Skip if very sore — rest is better than injury.'),
    ]),
    _w('Taper begins. Volume drops, sharpness stays.', [
        _rest(0),
        _run(1, 'easy_run', 3.0, PACE_EASY, 'Easy run. Legs should start to feel fresher.'),
        _gym(2, 25, 'Light strength. No new exercises — just maintenance.'),
        _run(3, 'intervals', 3.0, PACE_INTERVALS, '4 × 400 m at 5K pace with 90-sec recovery. Short but sharp.'),
        _rest(4),
        _run(5, 'easy_run', 4.0, PACE_EASY, 'Easy run. Enjoy the lighter load.'),
        _rest(6),
    ]),
    _w('Race week! Trust your training and stay fresh.', [
        _rest(0),
        _run(1, 'easy_run', 2.0, PACE_EASY, 'Short shake-out run. 15-20 min, very easy.'),
        _gym(2, 20, 'Very light mobility and activation only — no heavy lifting.'),
        _run(3, 'easy_run', 3.0, 1.15, 'Easy run with 4 × 20-sec strides at race pace. Finish feeling sharp.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 5.0, 1.0, '🏁 RACE DAY! Warm up well, go out controlled, finish strong. You\'ve got this.'),
    ]),
]

# ---------------------------------------------------------------------------
# 10K – 8 weeks
# ---------------------------------------------------------------------------
TEMPLATE_10K = [
    _w('Building your aerobic foundation. Patience now = speed later.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Easy run. Conversational pace throughout.'),
        _gym(2, 30, 'Strength session. Lower body focus for running economy.'),
        _run(3, 'easy_run', 5.0, PACE_EASY, 'Easy run. Relax and build the habit.'),
        _rest(4),
        _run(5, 'easy_run', 7.0, PACE_EASY, 'Long easy run. The cornerstone of your week.'),
        _gym(6, 25, 'Mobility and recovery strength.'),
    ]),
    _w('Adding structure. First tempo session this week.', [
        _rest(0),
        _run(1, 'easy_run', 4.5, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session. Hip and glute work.'),
        _run(3, 'tempo', 5.0, PACE_TEMPO, 'Tempo: 1.5 km warm-up → 20 min tempo → 1.5 km cool-down. Comfortably hard effort.'),
        _rest(4),
        _run(5, 'easy_run', 8.0, PACE_EASY, 'Long easy run.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Building quality. Intervals sharpen your top-end speed.', [
        _rest(0),
        _run(1, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session. Plyometrics included.'),
        _run(3, 'intervals', 6.0, PACE_INTERVALS, '8 × 400 m at 10K race pace with 90-sec jog recovery. 1.5 km warm-up and cool-down.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 9.0, PACE_LONG, 'Long run. Building your endurance base.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Building volume. Keep easy runs truly easy.', [
        _rest(0),
        _run(1, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Full strength session.'),
        _run(3, 'tempo', 6.0, PACE_TEMPO, 'Tempo: 2 × 15 min at tempo pace with 3-min jog recovery. 1 km warm-up/cool-down.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 10.0, PACE_LONG, 'Long run. Race distance — practise your race day nutrition if using gels.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Peak week. You are at your strongest point in this plan.', [
        _rest(0),
        _run(1, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 6.5, PACE_INTERVALS, '10 × 400 m at 10K pace with 75-sec jog recovery. Warm-up and cool-down.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 11.0, PACE_LONG, 'Longest run in the plan. Very easy pace.'),
        _gym(6, 35, 'Strength. Light if legs are heavy.'),
    ]),
    _w('Volume begins to drop. Keep quality sessions sharp.', [
        _rest(0),
        _run(1, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _gym(2, 30, 'Strength session. Maintenance only.'),
        _run(3, 'tempo', 5.0, PACE_TEMPO, 'Tempo: 20 min continuous at tempo pace. Warm-up and cool-down.'),
        _rest(4),
        _run(5, 'easy_run', 8.0, PACE_EASY, 'Easy long run. Shorter than previous weeks — enjoy it.'),
        _gym(6, 25, 'Light strength.'),
    ]),
    _w('Taper week. You\'re sharper than you think.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Easy run.'),
        _gym(2, 25, 'Light strength. Activation only.'),
        _run(3, 'intervals', 4.0, PACE_INTERVALS, '5 × 400 m at 10K pace. Short and punchy.'),
        _rest(4),
        _run(5, 'easy_run', 5.0, PACE_EASY, 'Easy run. Legs feeling spring-loaded yet?'),
        _rest(6),
    ]),
    _w('Race week. Stay calm, stay fresh, run fast.', [
        _rest(0),
        _run(1, 'easy_run', 3.0, PACE_EASY, 'Short shake-out. Very easy, 20-25 min.'),
        _gym(2, 20, 'Light activation only.'),
        _run(3, 'easy_run', 4.0, 1.15, 'Easy run with 4 × 20-sec strides. Feel the speed.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 10.0, 1.0, '🏁 RACE DAY! 10K — go get it!'),
    ]),
]

# ---------------------------------------------------------------------------
# Half Marathon – 12 weeks
# ---------------------------------------------------------------------------
TEMPLATE_HALF = [
    _w('Base phase begins. Establish your aerobic engine.', [
        _rest(0),
        _run(1, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength. Single-leg stability and glutes.'),
        _run(3, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _rest(4),
        _run(5, 'easy_run', 10.0, PACE_EASY, 'Long easy run.'),
        _gym(6, 30, 'Mobility and recovery strength.'),
    ]),
    _w('Consistent aerobic work. No heroics yet.', [
        _rest(0),
        _run(1, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'easy_run', 8.0, PACE_EASY, 'Easy run with 6 × 20-sec strides at end.'),
        _rest(4),
        _run(5, 'long_run', 12.0, PACE_LONG, 'Long run. Practise easy pace discipline.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('First tempo work. Quality begins.', [
        _rest(0),
        _run(1, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 8.0, PACE_TEMPO, 'Tempo: 2 km warm-up → 4 km at tempo pace → 2 km cool-down.'),
        _run(4, 'easy_run', 5.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 13.0, PACE_LONG, 'Long run. Halfway to HM distance.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Build week. Volume and quality both increasing.', [
        _rest(0),
        _run(1, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 8.0, PACE_INTERVALS, '6 × 800 m at HM race pace minus 15 sec/km. 2 min jog recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 14.0, PACE_LONG, 'Long run.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Key week. Tempo session is your race rehearsal.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 10.0, PACE_TEMPO, 'Tempo: 2 × 20 min at HM race pace with 3-min jog recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 15.0, PACE_LONG, 'Long run. Start fuelling every 45 min.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Consolidation. Absorb the training from recent weeks.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'easy_run', 9.0, PACE_EASY, 'Easy run with 8 × 20-sec strides.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 16.0, PACE_LONG, 'Long run.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Peak quality. Your hardest quality session.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Full strength session.'),
        _run(3, 'intervals', 10.0, PACE_INTERVALS, '4 × 1.5 km at HM race pace with 2-min jog recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 18.0, PACE_LONG, 'Long run. Near-race distance. Practise your race plan.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Peak week. High volume, high confidence.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 11.0, PACE_TEMPO, 'Tempo: 30 min continuous at HM pace. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 19.0, PACE_LONG, 'Longest training run. 19 km easy.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Taper begins. Volume drops, fitness stays.', [
        _rest(0),
        _run(1, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _gym(2, 30, 'Strength. Maintenance only.'),
        _run(3, 'tempo', 8.0, PACE_TEMPO, 'Tempo: 20 min. Shorter but sharp.'),
        _run(4, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 14.0, PACE_LONG, 'Medium-long run. Down from last week.'),
        _gym(6, 25, 'Light strength.'),
    ]),
    _w('Taper continues. Legs are fresh, fitness is banked.', [
        _rest(0),
        _run(1, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _gym(2, 25, 'Light activation work only.'),
        _run(3, 'intervals', 6.0, PACE_INTERVALS, '5 × 800 m at HM pace. Short, sharp, confident.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Easy run.'),
        _run(5, 'easy_run', 10.0, PACE_EASY, 'Easy run. No heroics.'),
        _rest(6),
    ]),
    _w('Race week! All the hard work is done.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Short easy run. 25-30 min.'),
        _gym(2, 20, 'Light mobility and activation only.'),
        _run(3, 'easy_run', 5.0, 1.15, 'Easy run with 4 × 20-sec strides at race pace. Feeling sharp.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 21.1, 1.0, '🏁 RACE DAY! Half Marathon. Start controlled — the second half is where races are won.'),
    ]),
]

# ---------------------------------------------------------------------------
# Marathon – 16 weeks
# ---------------------------------------------------------------------------
TEMPLATE_MARATHON = [
    _w('Base phase 1. Building mileage gradually.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength. Single-leg and hip stability.'),
        _run(3, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _rest(4),
        _run(5, 'long_run', 16.0, PACE_LONG, 'Long easy run. Fuel every 45-60 min.'),
        _gym(6, 30, 'Mobility and recovery strength.'),
    ]),
    _w('Base phase 2. Consistency is the goal.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'easy_run', 11.0, PACE_EASY, 'Easy run with strides.'),
        _rest(4),
        _run(5, 'long_run', 18.0, PACE_LONG, 'Long run.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Base phase 3. First quality session.', [
        _rest(0),
        _run(1, 'easy_run', 9.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 10.0, PACE_TEMPO, 'Tempo: 2 km warm-up → 6 km at marathon pace → 2 km cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 19.0, PACE_LONG, 'Long run.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Build phase 1. Volume increasing steadily.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 10.0, PACE_INTERVALS, '6 × 1 km at 10K pace with 90-sec jog recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 7.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 22.0, PACE_LONG, 'Long run. Fuel every 45 min.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Build phase 2. Marathon pace work begins.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 12.0, PACE_TEMPO, 'Tempo: 2 × 20 min at marathon pace with 2-min jog. Warm-up/cool-down.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 24.0, PACE_LONG, 'Long run.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Build phase 3. Increasing long run distance.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 11.0, PACE_INTERVALS, '8 × 1 km at HM pace with 90-sec recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 26.0, PACE_LONG, 'Long run. Start practising race-day fuelling strategy.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Build phase 4. Confidence is building.', [
        _rest(0),
        _run(1, 'easy_run', 11.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 13.0, PACE_TEMPO, 'Tempo: 30 min continuous at marathon pace. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 28.0, PACE_LONG, 'Long run. Big week ahead — conserve energy.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Peak build. Your biggest training week.', [
        _rest(0),
        _run(1, 'easy_run', 11.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 12.0, PACE_INTERVALS, '5 × 1.5 km at HM pace with 2-min recovery. Warm-up/cool-down.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 32.0, PACE_LONG, 'Longest training run. 32 km. Easy and fuelled throughout.'),
        _gym(6, 35, 'Light strength. You deserve it.'),
    ]),
    _w('Recovery week before final push.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'easy_run', 11.0, PACE_EASY, 'Easy run with strides.'),
        _run(4, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 24.0, PACE_LONG, 'Medium-long run. Less than last week — enjoy the relative ease.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Final build. Sharpening for race day.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 13.0, PACE_TEMPO, 'Tempo: 2 × 20 min at marathon pace. The sharpener.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 29.0, PACE_LONG, 'Long run. Controlled and fuelled.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Final peak. You\'ve done the work.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 11.0, PACE_INTERVALS, '6 × 1 km at 10K pace. Sharpness, not fitness, is the goal here.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 30.0, PACE_LONG, 'Final 30 km. Your last major effort.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Taper week 1. Volume drops sharply.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 30, 'Light strength. Maintenance only.'),
        _run(3, 'tempo', 10.0, PACE_TEMPO, 'Short tempo. 20 min at marathon pace. Keep it honest.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 21.0, PACE_LONG, 'Long run — much shorter. Trust the taper.'),
        _gym(6, 25, 'Light strength.'),
    ]),
    _w('Taper week 2. Legs are loading spring energy.', [
        _rest(0),
        _run(1, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _gym(2, 25, 'Light activation only.'),
        _run(3, 'intervals', 7.0, PACE_INTERVALS, '5 × 800 m at 10K pace. Short and sharp.'),
        _run(4, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _run(5, 'easy_run', 14.0, PACE_EASY, 'Easy long run. Much shorter.'),
        _rest(6),
    ]),
    _w('Taper week 3. Almost there.', [
        _rest(0),
        _run(1, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _gym(2, 20, 'Activation only.'),
        _run(3, 'easy_run', 6.0, 1.15, 'Easy with 4 × 20-sec strides at race pace.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Short easy run.'),
        _run(5, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _rest(6),
    ]),
    _w('Final week before race. Stay calm and loose.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Short easy run. 25 min.'),
        _gym(2, 15, 'Very light mobility only.'),
        _run(3, 'easy_run', 5.0, 1.15, 'Easy with 4 × 20-sec strides.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 42.2, 1.0, '🏁 MARATHON DAY! 42.2 km. Go out easy, bank miles, negative split if possible.'),
    ]),
]

# ---------------------------------------------------------------------------
# Ultra 50K – 20 weeks
# ---------------------------------------------------------------------------
TEMPLATE_ULTRA = [
    _w('Ultra base phase 1. Trail time on feet.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run. Trail or road.'),
        _gym(2, 35, 'Strength. Lower body and core stability.'),
        _run(3, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _rest(4),
        _run(5, 'long_run', 18.0, PACE_LONG, 'Long slow run. Hilly terrain is bonus training.'),
        _gym(6, 30, 'Mobility session.'),
    ]),
    _w('Ultra base 2. Hiking counts.', [
        _rest(0),
        _run(1, 'easy_run', 9.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'easy_run', 11.0, PACE_EASY, 'Easy run. Include some hills if available.'),
        _rest(4),
        _run(5, 'long_run', 20.0, PACE_LONG, 'Long run. Walking uphills is fine for ultra training.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Build phase 1. Quality running starts.', [
        _rest(0),
        _run(1, 'easy_run', 9.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 10.0, PACE_TEMPO, 'Tempo: 2 km warm-up → 6 km at marathon pace → 2 km cool-down.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 22.0, PACE_LONG, 'Long run. Fuel practice.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Ultra build 2. Time on feet matters more than pace.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 10.0, PACE_INTERVALS, '6 × 1 km at hard effort with 90-sec recovery. 2 km warm-up/cool-down.'),
        _run(4, 'easy_run', 7.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 24.0, PACE_LONG, 'Long run. Aim for mixed terrain.'),
        _gym(6, 35, 'Strength session.'),
    ]),
    _w('Ultra build 3. Back-to-back long runs start.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 11.0, PACE_TEMPO, 'Tempo run. 25 min at marathon pace.'),
        _run(4, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 26.0, PACE_LONG, 'Long run day 1. Saturday.'),
        _run(6, 'easy_run', 12.0, PACE_LONG, 'Back-to-back: easy run on tired legs. This is ultra training.'),
    ]),
    _w('Ultra build 4. Volume climbing.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 11.0, PACE_INTERVALS, '5 × 1.5 km at HM pace with 2-min recovery.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 28.0, PACE_LONG, 'Long run.'),
        _run(6, 'easy_run', 14.0, PACE_LONG, 'Back-to-back long run.'),
    ]),
    _w('Ultra build 5. High volume week.', [
        _rest(0),
        _run(1, 'easy_run', 11.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Full strength session.'),
        _run(3, 'tempo', 12.0, PACE_TEMPO, 'Tempo: 2 × 20 min at marathon pace.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy recovery run.'),
        _run(5, 'long_run', 30.0, PACE_LONG, 'Long run. 30 km.'),
        _run(6, 'easy_run', 15.0, PACE_LONG, 'Back-to-back. 15 km easy.'),
    ]),
    _w('Recovery week. Absorb the training.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'easy_run', 11.0, PACE_EASY, 'Easy run. Strides at the end.'),
        _run(4, 'easy_run', 7.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 22.0, PACE_LONG, 'Reduced long run. Body needs this.'),
        _gym(6, 30, 'Strength session.'),
    ]),
    _w('Ultra peak 1. 35 km territory.', [
        _rest(0),
        _run(1, 'easy_run', 11.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'intervals', 12.0, PACE_INTERVALS, '6 × 1.5 km at HM pace. High quality session.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 35.0, PACE_LONG, 'Long run. 35 km. Biggest run yet.'),
        _run(6, 'easy_run', 16.0, PACE_LONG, 'Back-to-back. 16 km.'),
    ]),
    _w('Ultra peak 2. This is where character is built.', [
        _rest(0),
        _run(1, 'easy_run', 11.0, PACE_EASY, 'Easy run.'),
        _gym(2, 40, 'Strength session.'),
        _run(3, 'tempo', 13.0, PACE_TEMPO, 'Tempo: 30 min at marathon pace. The hardest tempo in the plan.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 38.0, PACE_LONG, 'Long run. 38 km. Fuel and hydrate throughout.'),
        _run(6, 'easy_run', 18.0, PACE_LONG, 'Back-to-back. 18 km on very tired legs.'),
    ]),
    _w('Final peak and recovery starts.', [
        _rest(0),
        _run(1, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _gym(2, 35, 'Strength session.'),
        _run(3, 'intervals', 11.0, PACE_INTERVALS, '5 × 1 km at 10K pace. Sharpening.'),
        _run(4, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 32.0, PACE_LONG, 'Long run. Down from last week — notice the difference.'),
        _gym(6, 30, 'Light strength.'),
    ]),
    _w('Taper 1. Volume drops significantly.', [
        _rest(0),
        _run(1, 'easy_run', 9.0, PACE_EASY, 'Easy run.'),
        _gym(2, 30, 'Light maintenance strength.'),
        _run(3, 'tempo', 10.0, PACE_TEMPO, 'Shorter tempo. 20 min at marathon pace.'),
        _run(4, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 24.0, PACE_LONG, 'Long run. Much shorter.'),
        _run(6, 'easy_run', 10.0, PACE_LONG, 'Short back-to-back.'),
    ]),
    _w('Taper 2. Legs are loading energy.', [
        _rest(0),
        _run(1, 'easy_run', 8.0, PACE_EASY, 'Easy run.'),
        _gym(2, 25, 'Light activation only.'),
        _run(3, 'intervals', 8.0, PACE_INTERVALS, '5 × 800 m at HM pace. Short and sharp.'),
        _run(4, 'easy_run', 5.0, PACE_EASY, 'Easy run.'),
        _run(5, 'long_run', 18.0, PACE_LONG, 'Easy long run.'),
        _rest(6),
    ]),
    _w('Taper 3. Almost race ready.', [
        _rest(0),
        _run(1, 'easy_run', 6.0, PACE_EASY, 'Easy run.'),
        _gym(2, 20, 'Activation only.'),
        _run(3, 'easy_run', 6.0, 1.15, 'Easy with strides.'),
        _run(4, 'easy_run', 4.0, PACE_EASY, 'Short easy run.'),
        _run(5, 'easy_run', 10.0, PACE_EASY, 'Easy run.'),
        _rest(6),
    ]),
    _w('Pre-race week. Race day is close.', [
        _rest(0),
        _run(1, 'easy_run', 5.0, PACE_EASY, 'Short easy run.'),
        _gym(2, 15, 'Very light mobility.'),
        _run(3, 'easy_run', 5.0, 1.15, 'Easy with 4 × strides.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 10.0, PACE_EASY, 'Easy run. Visualise race day.'),
    ]),
    _w('Race week! You have done the work.', [
        _rest(0),
        _run(1, 'easy_run', 4.0, PACE_EASY, 'Short shake-out.'),
        _gym(2, 15, 'Light activation only.'),
        _run(3, 'easy_run', 4.0, 1.15, 'Easy with strides. Final tune-up.'),
        _rest(4),
        _rest(5),
        _run(6, 'easy_run', 50.0, 1.0, '🏁 ULTRA RACE DAY! 50K. Start slow, fuel relentlessly, hike the steep uphills, run the rest. Finish strong.'),
    ]),
]

PLAN_TEMPLATES = {
    '5k': TEMPLATE_5K,
    '10k': TEMPLATE_10K,
    'half': TEMPLATE_HALF,
    'marathon': TEMPLATE_MARATHON,
    'ultra': TEMPLATE_ULTRA,
}

MAX_TEMPLATE_WEEKS = {
    '5k': 6,
    '10k': 8,
    'half': 11,
    'marathon': 15,
    'ultra': 16,
}


def gym_sessions_per_week(gym_level):
    if gym_level <= 3:
        return 1
    elif gym_level <= 6:
        return 2
    return 3


def soften_session_type(session_type):
    """Adapt an overcooked session to an easier type."""
    mapping = {
        'tempo': 'easy_run',
        'intervals': 'easy_run',
        'long_run': 'easy_run',
        'easy_run': 'rest',
    }
    return mapping.get(session_type, session_type)


def generate_plan(plan):
    """
    Generate PlanWeek and PlanSession records for the given TrainingPlan.
    Called immediately after the plan is first saved to the database.
    """
    from models import db, PlanWeek, PlanSession

    race_distance = plan.race_distance
    template_weeks = PLAN_TEMPLATES.get(race_distance, TEMPLATE_5K)
    max_weeks = MAX_TEMPLATE_WEEKS.get(race_distance, 6)

    # Calculate how many weeks are available until race day
    today = date.today()
    available_weeks = max(1, (plan.race_date - today).days // 7)
    num_weeks = min(available_weeks, max_weeks)

    # If fewer weeks available than the full template, use the tail of the
    # template (keeps the taper and race week intact)
    if num_weeks < len(template_weeks):
        week_templates = template_weeks[-num_weeks:]
    else:
        week_templates = template_weeks[:num_weeks]

    race_pace = plan.race_pace_secs  # seconds/km
    gym_pw = gym_sessions_per_week(plan.gym_level)

    for week_idx, week_tmpl in enumerate(week_templates):
        week_total = 0.0
        week = PlanWeek(
            plan_id=plan.id,
            week_number=week_idx + 1,
            notes=week_tmpl.get('notes', ''),
        )
        db.session.add(week)
        db.session.flush()  # get week.id

        strength_count = 0
        for sess_tmpl in week_tmpl['sessions']:
            stype = sess_tmpl['type']

            # Trim strength sessions based on gym_level
            if stype == 'strength':
                strength_count += 1
                if strength_count > gym_pw:
                    stype = 'rest'

            # Calculate target pace
            pace_mult = sess_tmpl.get('pace_mult')
            target_pace = int(race_pace * pace_mult) if pace_mult and race_pace else None

            dist = sess_tmpl.get('distance_km')

            session = PlanSession(
                week_id=week.id,
                day_of_week=sess_tmpl['day'],
                session_type=stype,
                distance_km=dist,
                duration_mins=sess_tmpl.get('duration_mins'),
                target_pace_per_km=target_pace,
                description=sess_tmpl.get('description', ''),
            )
            db.session.add(session)
            if dist and stype != 'rest':
                week_total += dist

        week.total_distance_km = week_total

    db.session.commit()


def adapt_next_session(plan, reason='auto', triggered_by='auto'):
    """
    Soften the next incomplete non-rest session in the plan.
    Returns the adapted PlanSession or None if nothing to adapt.
    """
    from models import db, PlanWeek, PlanSession, PlanAdaptation

    today = date.today()
    current_week_num = plan.current_week_number

    # Look in current week and next week for the first incomplete quality session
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
            # Found a session to adapt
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
