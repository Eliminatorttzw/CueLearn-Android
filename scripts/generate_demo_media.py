"""生成 CueLearn 原创英语演示短视频（H.264/AAC MP4）与精准对齐的双语 SRT 字幕。

实现方式：
1. 调用 Windows 内置 SAPI 英语语音合成逐句生成真实清晰的人声 WAV 片段，精准测量每句时长。
2. 拼接静音间隔与总音轨，输出毫秒级精准对齐的双语 SRT 字幕文件。
3. 使用 Pillow 绘制符合 CueLearn 视觉规范（深松绿 #17493E、暖白字与动态波形条）的 1280x720 画面，
   通过 imageio-ffmpeg 内置 ffmpeg 封装为 Android 原生完全兼容的 H.264 + AAC MP4。
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from course_catalog import DEMO_SUBTITLE_LINES  # noqa: E402


def _fmt_srt_time(seconds: float) -> str:
    """将秒数格式化为标准 SRT 时间码 HH:MM:SS,mmm。"""
    ms_total = int(round(seconds * 1000))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _synthesize_wav_windows(text: str, out_wav: Path) -> float:
    """使用 Windows System.Speech 合成单句英语 WAV，返回实际音频时长（秒）。"""
    safe_text = text.replace("'", "''")
    ps_script = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$enVoice = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like 'en-*' }} | Select-Object -First 1
if ($enVoice) {{ $synth.SelectVoice($enVoice.VoiceInfo.Name) }}
$synth.Rate = -1
$synth.SetOutputToWaveFile('{out_wav}')
$synth.Speak('{safe_text}')
$synth.Dispose()
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        check=True,
    )
    with wave.open(str(out_wav), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _concat_wavs_with_gaps(
    segment_wavs: list[Path],
    out_wav: Path,
    lead_sec: float = 0.8,
    gap_sec: float = 0.7,
    tail_sec: float = 1.0,
) -> tuple[list[tuple[float, float]], float]:
    """将多段语音按统一参数拼接，并返回每句在总音轨中的精确 (start, end) 秒数。"""
    with wave.open(str(segment_wavs[0]), "rb") as first:
        nchannels = first.getnchannels()
        sampwidth = first.getsampwidth()
        framerate = first.getframerate()

    def silence(sec: float) -> bytes:
        frames = int(round(sec * framerate))
        return b"\x00" * (frames * nchannels * sampwidth)

    timings: list[tuple[float, float]] = []
    chunks: list[bytes] = [silence(lead_sec)]
    cursor = lead_sec

    for idx, wav_path in enumerate(segment_wavs):
        with wave.open(str(wav_path), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            dur = wf.getnframes() / float(wf.getframerate())
        start = cursor
        end = cursor + dur
        timings.append((start, end))
        chunks.append(frames)
        cursor = end
        if idx < len(segment_wavs) - 1:
            chunks.append(silence(gap_sec))
            cursor += gap_sec

    chunks.append(silence(tail_sec))
    total_sec = cursor + tail_sec

    with wave.open(str(out_wav), "wb") as out_wf:
        out_wf.setnchannels(nchannels)
        out_wf.setsampwidth(sampwidth)
        out_wf.setframerate(framerate)
        out_wf.writeframes(b"".join(chunks))

    return timings, total_sec


def _load_font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """加载 Windows 系统中文字体或英文衬线字体，找不到时回退默认字体。"""
    candidates = (
        [r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\times.ttf"]
        if serif
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _render_frame(
    width: int,
    height: int,
    t: float,
    total_sec: float,
    active_word: str,
    english_line: str,
    chinese_line: str,
    line_idx: int,
) -> Image.Image:
    """绘制单帧符合 CueLearn 视觉规范的深松绿教学短片画面。"""
    img = Image.new("RGB", (width, height), (23, 73, 62))  # #17493E 深松绿
    draw = ImageDraw.Draw(img)

    # 顶栏标签
    font_tag = _load_font(22)
    font_word = _load_font(74, serif=True)
    font_en = _load_font(34)
    font_zh = _load_font(26)
    font_time = _load_font(22)

    draw.text((72, 54), f"CUELEARN / LISTENING  ·  UNIT 01  ·  LINE {line_idx:02d}", fill=(183, 219, 204), font=font_tag)

    # 中央核心词展示（贴合设计稿 In context. 卡片风格）
    headline = active_word if active_word else "In context."
    draw.text((72, 140), headline, fill=(250, 252, 248), font=font_word)

    # 动态波形装饰条
    bar_count = 46
    base_y = 320
    for i in range(bar_count):
        x = 72 + i * 24
        amp = 16 + int(34 * abs(math.sin(t * 3.8 + i * 0.42)))
        color = (220, 239, 229) if i / bar_count <= (t / max(total_sec, 0.1)) else (78, 128, 114)
        draw.rounded_rectangle([x, base_y - amp, x + 10, base_y + amp], radius=5, fill=color)

    # 底部双语字幕提示卡
    draw.rounded_rectangle([64, 420, width - 64, 600], radius=24, fill=(17, 56, 47))
    draw.text((96, 456), english_line, fill=(250, 252, 248), font=font_en)
    draw.text((96, 522), chinese_line, fill=(186, 222, 207), font=font_zh)

    # 底部进度条与时间
    prog = min(max(t / max(total_sec, 0.1), 0.0), 1.0)
    draw.rounded_rectangle([72, 646, width - 72, 656], radius=5, fill=(45, 98, 84))
    draw.rounded_rectangle([72, 646, 72 + int((width - 144) * prog), 656], radius=5, fill=(224, 198, 130))
    cur_m, cur_s = divmod(int(t), 60)
    tot_m, tot_s = divmod(int(total_sec), 60)
    draw.text((72, 666), f"{cur_m:02d}:{cur_s:02d} / {tot_m:02d}:{tot_s:02d}", fill=(198, 226, 214), font=font_time)
    return img


def generate_demo_media(output_dir: Path) -> tuple[Path, Path]:
    """生成演示视频与双语 SRT 字幕并保存到指定目录。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / "cuelearn_demo_context.mp4"
    srt_path = output_dir / "cuelearn_demo_context.srt"

    with tempfile.TemporaryDirectory(prefix="cuelearn_media_") as tmp:
        tmp_dir = Path(tmp)
        seg_paths: list[Path] = []
        for line in DEMO_SUBTITLE_LINES:
            seg = tmp_dir / f"line_{line['index']:02d}.wav"
            _synthesize_wav_windows(line["english"], seg)
            seg_paths.append(seg)

        full_wav = tmp_dir / "full_audio.wav"
        timings, total_sec = _concat_wavs_with_gaps(seg_paths, full_wav)

        # 写入双语 SRT 字幕
        srt_blocks: list[str] = []
        for line, (start, end) in zip(DEMO_SUBTITLE_LINES, timings):
            srt_blocks.append(
                f"{line['index']}\n"
                f"{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}\n"
                f"{line['english']}\n"
                f"{line['chinese']}\n"
            )
        srt_path.write_text("\n".join(srt_blocks), encoding="utf-8")

        # 以 12 fps 将视觉帧直接通过管道喂给 ffmpeg 封装 H.264 + AAC
        fps = 12
        width, height = 1280, 720
        total_frames = int(math.ceil(total_sec * fps))
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{width}x{height}",
            "-pix_fmt", "rgb24",
            "-r", str(fps),
            "-i", "-",
            "-i", str(full_wav),
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            "-shortest",
            str(mp4_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for f_idx in range(total_frames):
                t = f_idx / float(fps)
                active_line = DEMO_SUBTITLE_LINES[0]
                for line, (start, end) in zip(DEMO_SUBTITLE_LINES, timings):
                    if start - 0.15 <= t <= end + 0.55:
                        active_line = line
                        break
                frame = _render_frame(
                    width=width,
                    height=height,
                    t=t,
                    total_sec=total_sec,
                    active_word=active_line["target_word"],
                    english_line=active_line["english"],
                    chinese_line=active_line["chinese"],
                    line_idx=active_line["index"],
                )
                proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg 编码失败，退出码 {ret}")

    return mp4_path, srt_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "delivery" / "demo_media"
    mp4, srt = generate_demo_media(out)
    print(f"演示素材生成成功:\n  MP4: {mp4} ({mp4.stat().st_size} bytes)\n  SRT: {srt} ({srt.stat().st_size} bytes)")
