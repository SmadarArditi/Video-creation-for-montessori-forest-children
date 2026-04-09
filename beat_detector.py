import librosa
import numpy as np
from pathlib import Path

_VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}


def get_beat_times(audio_path: str, offset: float = 0.0) -> list[float]:
    """
    מזהה את זמני הביטים בשיר.
    offset: נקודת התחלה בשניות (לדילוג על אינטרו)
    מחזיר רשימה של timestamps (בשניות) יחסיים לנקודת ה-offset.
    """
    y, sr = librosa.load(audio_path, sr=None, mono=True, offset=offset)
    _, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)
    return beat_times.tolist()


def get_clip_durations(beat_times: list[float], num_clips: int, beats_per_clip: int) -> list[float]:
    """
    מחשב את האורך בשניות לכל קטע מדיה, בהתאם לביטים.

    beat_times: רשימת זמני ביטים
    num_clips: כמה קטעי מדיה יש
    beats_per_clip: כמה ביטים כל קטע מקבל

    מחזיר רשימה של durations — אחד לכל קטע (עם wrap-around אם צריך).
    """
    durations = []

    # מחשב את משך כל interval בין ביטים
    intervals = []
    for i in range(len(beat_times) - 1):
        interval = beat_times[i + 1] - beat_times[i]
        intervals.append(interval)

    # מחבר intervals לפי beats_per_clip
    chunk_durations = []
    i = 0
    while i + beats_per_clip <= len(intervals):
        chunk = sum(intervals[i:i + beats_per_clip])
        chunk_durations.append(chunk)
        i += beats_per_clip

    if not chunk_durations:
        # fallback אם אין מספיק ביטים
        total = beat_times[-1] if beat_times else 10.0
        avg = total / max(num_clips, 1)
        return [avg] * num_clips

    # מחלק durations לפי מספר הקטעים (עם wrap-around)
    for idx in range(num_clips):
        durations.append(chunk_durations[idx % len(chunk_durations)])

    return durations


def get_clip_durations_variable(beat_times: list[float], beats_per_clip_list: list[int]) -> list[float]:
    """
    כמו get_clip_durations אבל כל קטע יכול לקבל מספר ביטים שונה.

    beats_per_clip_list: רשימה באורך num_clips — ביטים לכל קטע בנפרד.
    """
    if not beat_times:
        avg = 1.0
        return [avg * bpc for bpc in beats_per_clip_list]

    intervals = [beat_times[i + 1] - beat_times[i] for i in range(len(beat_times) - 1)]
    avg_interval = sum(intervals) / len(intervals) if intervals else 1.0

    durations = []
    beat_idx = 0
    for bpc in beats_per_clip_list:
        end = beat_idx + bpc
        if end <= len(intervals):
            dur = sum(intervals[beat_idx:end])
            beat_idx = end
        elif beat_idx < len(intervals):
            # ביטים שנותרו
            dur = sum(intervals[beat_idx:])
            beat_idx = len(intervals)
        else:
            # אין יותר ביטים — fallback לממוצע
            dur = avg_interval * bpc
        durations.append(dur)

    return durations


def get_total_duration(beat_times: list[float], num_clips: int, beats_per_clip: int) -> float:
    """מחשב את האורך הכולל של הסרטון."""
    durations = get_clip_durations(beat_times, num_clips, beats_per_clip)
    return sum(durations)


def get_durations_mixed(
    beat_times: list[float],
    files,
    beats_per_image: int,
    video_dur_sec: float,
) -> list[float]:
    """
    תמונות: משך לפי ביטים.
    סרטונים: משך קבוע בשניות (video_dur_sec).
    files: אובייקטים עם .name, או מחרוזות.
    """
    def _ext(f) -> str:
        name = f if isinstance(f, str) else f.name
        return Path(name).suffix.lower()

    if not beat_times:
        return [float(video_dur_sec) if _ext(f) in _VIDEO_EXT else 2.0 for f in files]

    intervals = [beat_times[i + 1] - beat_times[i] for i in range(len(beat_times) - 1)]
    avg_interval = sum(intervals) / len(intervals) if intervals else 1.0

    durations = []
    bt_idx = 0

    for f in files:
        if _ext(f) in _VIDEO_EXT:
            durations.append(float(video_dur_sec))
        else:
            end = bt_idx + beats_per_image
            if end <= len(intervals):
                dur = sum(intervals[bt_idx:end])
                bt_idx = end
            elif bt_idx < len(intervals):
                dur = sum(intervals[bt_idx:])
                bt_idx = len(intervals)
            else:
                dur = avg_interval * beats_per_image
            durations.append(dur)

    return durations
