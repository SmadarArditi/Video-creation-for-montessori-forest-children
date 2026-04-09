import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image
from moviepy import (
    ImageClip,
    VideoFileClip,
    AudioFileClip,
    CompositeAudioClip,
    concatenate_videoclips,
)
from moviepy.audio.fx import AudioLoop, MultiplyVolume

TARGET_W = 1080
TARGET_H = 1920
TARGET_FPS = 30


def _resize_to_cover(clip, target_w: int = TARGET_W, target_h: int = TARGET_H):
    """
    מגדיל/מקטין את ה-clip כך שימלא את המסגרת (cover), ואז חותך למרכז.
    """
    clip_w, clip_h = clip.size
    scale = max(target_w / clip_w, target_h / clip_h)
    new_w = int(clip_w * scale)
    new_h = int(clip_h * scale)
    clip = clip.resized((new_w, new_h))

    # crop למרכז
    x1 = (new_w - target_w) // 2
    y1 = (new_h - target_h) // 2
    clip = clip.cropped(x1=x1, y1=y1, x2=x1 + target_w, y2=y1 + target_h)
    return clip


def _process_image(image_path: str, duration: float) -> ImageClip:
    """הופך תמונה ל-ImageClip בפורמט 9:16."""
    clip = ImageClip(image_path, duration=duration)
    clip = _resize_to_cover(clip)
    return clip.with_duration(duration)


def _get_ffmpeg() -> str:
    """מחזיר נתיב ל-ffmpeg — זה שמגיע עם moviepy/imageio."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _transcode_to_h264(video_path: str) -> str | None:
    """
    ממיר סרטון HEVC/Dolby-Vision/HDR ל-H.264 רגיל.
    מחזיר נתיב לקובץ הזמני, או None אם ה-transcode נכשל.
    """
    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    tmp.close()
    result = subprocess.run(
        [
            _get_ffmpeg(), "-y", "-i", video_path,
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-pix_fmt", "yuv420p",   # ממיר מ-10bit ל-8bit
            "-c:a", "aac", "-b:a", "192k",
            tmp.name,
        ],
        capture_output=True,
    )
    if result.returncode == 0:
        return tmp.name
    try:
        os.unlink(tmp.name)
    except Exception:
        pass
    return None


def _process_video(video_path: str, duration: float, with_audio: bool = False) -> tuple[VideoFileClip, str | None]:
    """
    הופך סרטון ל-VideoFileClip בפורמט 9:16.
    with_audio=True שומר את הסאונד המקורי של הסרטון.
    """
    tmp_path = None
    try:
        clip = VideoFileClip(video_path, audio=with_audio)
    except Exception:
        transcoded = _transcode_to_h264(video_path)
        if transcoded is None:
            raise RuntimeError(f"לא הצלחתי לפתוח את הסרטון: {Path(video_path).name}")
        tmp_path = transcoded
        clip = VideoFileClip(transcoded, audio=with_audio)

    clip = _resize_to_cover(clip)

    if clip.duration < duration:
        times = int(np.ceil(duration / clip.duration))
        clips = [clip] * times
        clip = concatenate_videoclips(clips)

    clip = clip.subclipped(0, duration)
    return clip, tmp_path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}


def build_video(
    media_paths: list[str],
    audio_path: str,
    durations: list[float],
    output_path: str,
    progress_callback: Callable[[float, str], None] | None = None,
    audio_start: float = 0.0,
    video_volumes: dict | None = None,
    music_volume: float = 1.0,
) -> str:
    """
    בונה את הסרטון הסופי.

    media_paths: רשימת נתיבים לתמונות/סרטונים (בסדר הרצוי)
    audio_path: נתיב לשיר
    durations: רשימת אורכים בשניות לכל קטע (אחד לכל media)
    output_path: נתיב הפלט (mp4)
    video_volumes: {filename: float 0-1} — עוצמת שמע לכל סרטון (0 = ללא שמע)
    music_volume: עוצמת מוסיקת הרקע (0-1), ברירת מחדל 1.0
    """
    clips = []
    tmp_files = []
    vid_audio_tracks = []  # (audio_clip, start_time) לכל סרטון עם שמע
    current_time = 0.0
    total = len(media_paths)

    for i, (path, dur) in enumerate(zip(media_paths, durations)):
        if progress_callback:
            progress_callback(i / total * 0.8, f"מעבד קטע {i + 1}/{total}...")

        ext = Path(path).suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            clip = _process_image(path, dur)
        elif ext in VIDEO_EXTENSIONS:
            fname = Path(path).name
            vol = (video_volumes or {}).get(fname, 0.0)
            with_audio = vol > 0
            clip, tmp = _process_video(path, dur, with_audio=with_audio)
            if tmp:
                tmp_files.append(tmp)
            if with_audio and clip.audio is not None:
                scaled = clip.audio.with_effects([MultiplyVolume(vol)])
                vid_audio_tracks.append((scaled, current_time))
            clip = clip.without_audio()
        else:
            clip = _process_image(path, dur)

        clips.append(clip)
        current_time += dur

    if progress_callback:
        progress_callback(0.82, "מחבר קטעים...")

    final_video = concatenate_videoclips(clips, method="compose")

    if progress_callback:
        progress_callback(0.85, "מוסיף שיר...")

    music = AudioFileClip(audio_path)
    if audio_start > 0:
        music = music.subclipped(audio_start)
    video_duration = final_video.duration

    if music.duration > video_duration:
        music = music.subclipped(0, video_duration)
    else:
        music = music.with_effects([AudioLoop(duration=video_duration)])

    if music_volume < 1.0:
        # Directly scale numpy samples — works reliably across moviepy versions
        import numpy as np
        _fps = getattr(music, "fps", None) or 44100
        _arr = music.to_soundarray(fps=_fps)
        _arr = (_arr * music_volume).astype("float32")
        from moviepy.audio.AudioClip import AudioArrayClip as _AAC
        music = _AAC(_arr, fps=_fps)

    if vid_audio_tracks:
        positioned = [aud.with_start(t) for aud, t in vid_audio_tracks]
        final_audio = CompositeAudioClip([music] + positioned).with_duration(video_duration)
    else:
        final_audio = music

    final_video = final_video.with_audio(final_audio)

    if progress_callback:
        progress_callback(0.88, "מייצא סרטון... (זה לוקח כמה דקות)")

    final_video.write_videofile(
        output_path,
        fps=TARGET_FPS,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=output_path + ".temp_audio.m4a",
        remove_temp=True,
        logger=None,
    )

    # סגירת clips לפינוי זיכרון
    for clip in clips:
        try:
            clip.close()
        except Exception:
            pass
    try:
        final_video.close()
        audio.close()
    except Exception:
        pass

    # ניקוי קבצי transcode זמניים
    for tmp in tmp_files:
        try:
            os.unlink(tmp)
        except Exception:
            pass

    if progress_callback:
        progress_callback(1.0, "הסרטון מוכן!")

    return output_path
