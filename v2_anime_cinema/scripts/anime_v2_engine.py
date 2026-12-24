#!/usr/bin/env python3
"""
Reusable High-Impact Anime Narrated Engine (anime_v2_engine.py)
Config-driven pipeline for producing 52-60s theatrical dark-fantasy anime episodes
with MLX Qwen3-TTS narration, smooth sidechain ducking, Google Flow 8s clips,
Sakuga impact frames / hit-stop / shake / RGB chroma, glowing calligraphy captions,
official 9:16 + 3:4 Douyin dual covers, and Feishu delivery.

Usage:
  anime_v2_engine.py vo      <project_dir>
  anime_v2_engine.py flow    <project_dir>
  anime_v2_engine.py render  <project_dir>
  anime_v2_engine.py covers  <project_dir>
  anime_v2_engine.py push    <project_dir>
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, filtfilt

SHARED_AUDIO = Path("/Users/mario/comic/projects/g41_anime_v1/audio")
SHARED_SFX = Path("/Users/mario/comic/projects/g41_anime_v1/sfx")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
PYVOICE = Path.home() / "TVC/jx_v5_tvc/07_tandian/02_audio/work/.voice_venv/bin/python"
VOICE_V2 = Path("/Users/mario/.gemini/config/skills/zelva-twist-shorts/scripts/voice_v2.py")

FONT_CALLI = "/Users/mario/.gemini/config/skills/zelva-twist-shorts/assets/fonts/MaShanZheng-Regular.ttf"
FONT_HEAVY = "/Users/mario/.gemini/config/skills/zelva-twist-shorts/assets/fonts/SourceHanSansSC-Heavy.otf"
FONT_SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"

W, H = 1080, 1920
FPS = 30
SR = 48000


def load_cfg(proj: Path) -> dict:
    return json.loads((proj / "episode_config.json").read_text(encoding="utf-8"))


def run_vo(proj: Path):
    cfg = load_cfg(proj)
    jobs = [
        {"id": s["id"], "actor": "narrator", "seed": s.get("vo_seed", 1215 + s["id"] * 2), "text": s["vo_spoken"]}
        for s in cfg["shots"]
    ]
    jobs_path = proj / "audio" / "narration_jobs.json"
    jobs_path.parent.mkdir(parents=True, exist_ok=True)
    jobs_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    subprocess.run([str(PYVOICE), str(VOICE_V2), str(jobs_path)], check=True)

    sys.path.insert(0, "/Users/mario/.gemini/config/skills/zelva-twist-shorts/scripts")
    import light_audio as la

    vo_dir = proj / "audio" / "vo"
    vo_dir.mkdir(parents=True, exist_ok=True)
    meta = []
    preview_parts = []
    gap = np.zeros(int(24000 * 0.25), dtype=np.int16)
    for j in jobs:
        x = la.voice(j)
        x = la.compact(x, 18)
        dur = len(x) / 24000.0
        pcm = (np.clip(x, -0.98, 0.98) * 32767.0).astype(np.int16)
        dst = vo_dir / f"vo_{j['id']:02d}.wav"
        with wave.open(str(dst), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(pcm.tobytes())
        preview_parts.extend([pcm, gap])
        meta.append({"id": j["id"], "dur": round(dur, 3), "wav": str(dst), "text": j["text"]})
        print(f"VO {j['id']:02d}: {dur:5.2f}s | {j['text']}", flush=True)

    full = np.concatenate(preview_parts)
    with wave.open(str(vo_dir / "vo_all_preview.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(full.tobytes())
    (vo_dir / "vo_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Total VO speech: {sum(m['dur'] for m in meta):.2f}s", flush=True)


def run_flow(proj: Path):
    sys.path.insert(0, "/Users/mario/comic/scripts")
    from comic_flow_client import open_flow_session, generate_one_clip_in_page, check_balance

    cfg = load_cfg(proj)
    slug = cfg["slug"]
    shots = cfg["shots"]
    (proj / "flow_clips").mkdir(parents=True, exist_ok=True)

    with open_flow_session() as p:
        bal = check_balance(p)
        print(f"[{slug}] Initial Flow balance: {bal}", flush=True)
        done_ids = set()
        while True:
            cur_pending = [
                s for s in shots
                if s["id"] not in done_ids
                and (proj / "frames" / f"shot_{s['id']:02d}.png").is_file()
                and not (proj / "flow_clips" / f"clip_{s['id']:02d}.mp4").is_file()
            ]
            if not cur_pending:
                break
            s = cur_pending[0]
            sid = s["id"]
            frame = proj / "frames" / f"shot_{sid:02d}.png"
            clip = proj / "flow_clips" / f"clip_{sid:02d}.mp4"
            t0 = time.monotonic()
            print(f"[{slug} Shot {sid:02d}] Generating {clip.name}...", flush=True)
            try:
                generate_one_clip_in_page(p, frame, s["flow_prompt"], clip, variant=slug)
                print(f"[{slug} Shot {sid:02d}] DONE in {time.monotonic() - t0:.1f}s", flush=True)
            except Exception as exc:
                print(f"[{slug} Shot {sid:02d}] ERROR: {exc}", flush=True)
            done_ids.add(sid)
            time.sleep(2.0)
        print(f"[{slug}] Final Flow balance: {check_balance(p)}", flush=True)


def load_wav_stereo(path: Path) -> np.ndarray:
    raw = subprocess.check_output([FFMPEG, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"])
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def load_vo_mono_48k(path: Path) -> np.ndarray:
    raw = subprocess.check_output([
        FFMPEG, "-v", "error", "-i", str(path),
        "-af", "highpass=f=80,equalizer=f=2800:t=q:w=1.2:g=2.5,acompressor=threshold=-18dB:ratio=2.8:attack=8:release=90",
        "-f", "f32le", "-ac", "1", "-ar", str(SR), "-",
    ])
    x = np.frombuffer(raw, dtype=np.float32).copy()
    rms = float(np.sqrt(np.mean(x ** 2))) + 1e-8
    return x * min(0.18 / rms, 0.92 / (float(np.max(np.abs(x))) + 1e-8))


def load_slice_stereo(path: Path, start: float, dur: float) -> np.ndarray:
    raw = subprocess.check_output([
        FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
        "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-",
    ])
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    need = int(round(dur * SR))
    if len(arr) < need:
        arr = np.vstack([arr, np.zeros((need - len(arr), 2), dtype=np.float32)])
    return arr[:need]


def overlay_audio(canvas: np.ndarray, sig: np.ndarray, t_sec: float, gain: float = 1.0):
    i0 = int(round(t_sec * SR))
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    if i0 >= len(canvas):
        return
    n = min(len(sig), len(canvas) - i0)
    if n > 0:
        canvas[i0:i0 + n] += sig[:n] * gain


def make_vignette_mask() -> np.ndarray:
    grad = np.zeros((H, W), dtype=np.float32)
    y_start = int(H * 0.66)
    grad[y_start:, :] = (np.linspace(0.0, 0.58, H - y_start, dtype=np.float32)[:, None]) ** 1.35
    top_end = int(H * 0.14)
    grad[:top_end, :] = np.linspace(0.28, 0.0, top_end, dtype=np.float32)[:, None]
    return grad[:, :, None]


VIGNETTE = make_vignette_mask()
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key not in _FONT_CACHE:
        if kind == "calli":
            _FONT_CACHE[key] = ImageFont.truetype(FONT_CALLI, size)
        elif kind == "heavy":
            _FONT_CACHE[key] = ImageFont.truetype(FONT_HEAVY, size)
        else:
            _FONT_CACHE[key] = ImageFont.truetype(FONT_SONGTI, size, index=0)
    return _FONT_CACHE[key]


def prerender_caption_rgba(cap_spec: dict) -> np.ndarray:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw, gdraw = ImageDraw.Draw(img), ImageDraw.Draw(glow)
    lines = cap_spec["lines"]
    pos = cap_spec.get("pos", "lower")
    gap = 26 if pos == "finale" else 18
    metrics, total_h = [], 0
    for text, kind, size, color in lines:
        font = get_font(kind, size)
        bb = draw.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        metrics.append((text, font, color, tw, th, bb[0], bb[1]))
        total_h += th
    total_h += gap * (len(lines) - 1)
    y_cur = int(H * (0.56 if pos == "finale" else 0.805) - total_h * 0.5)
    for text, font, color, tw, th, bx0, by0 in metrics:
        x, y = int((W - tw) * 0.5) - bx0, y_cur - by0
        rgb = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        gdraw.text((x, y), text, font=font, fill=(*rgb, 170), stroke_width=8, stroke_fill=(*rgb, 95))
        draw.text((x + 3, y + 5), text, font=font, fill=(8, 6, 14, 215), stroke_width=6, stroke_fill=(8, 6, 14, 215))
        draw.text((x, y), text, font=font, fill=(*rgb, 255), stroke_width=3, stroke_fill=(15, 10, 22, 238))
        y_cur += th + gap
    return np.array(Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=14)), img))


def composite_rgba(frame_bgr: np.ndarray, overlay_rgba: np.ndarray, alpha_mul: float, pop_scale: float = 1.0) -> np.ndarray:
    if alpha_mul <= 0.01:
        return frame_bgr
    ov = overlay_rgba
    if abs(pop_scale - 1.0) > 0.002:
        M = cv2.getRotationMatrix2D((W * 0.5, H * 0.80), 0.0, pop_scale)
        ov = cv2.warpAffine(ov, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = (ov[:, :, 3:4].astype(np.float32) / 255.0) * alpha_mul
    ov_bgr = ov[:, :, [2, 1, 0]].astype(np.float32)
    return np.clip(frame_bgr.astype(np.float32) * (1.0 - a) + ov_bgr * a, 0, 255).astype(np.uint8)


def map_source_time(local_t: float, dur: float, src_in: float, src_out: float, mode: str) -> float:
    u = max(0.0, min(1.0, local_t / max(dur, 1e-6)))
    span = src_out - src_in
    if mode == "ramp_in":
        u2 = 0.42 * (u / 0.25) ** 0.72 if u < 0.25 else 0.42 + 0.58 * ((u - 0.25) / 0.75) ** 1.15
    elif mode == "build_drop":
        u2 = u ** 0.90 if u < 0.80 else (0.80 ** 0.90) + (1.0 - 0.80 ** 0.90) * ((u - 0.80) / 0.20) ** 1.4
    elif mode == "pulse":
        u2 = u + 0.042 * math.sin(2.0 * math.pi * u)
    elif mode == "climax_hitstop":
        if 0.41 <= local_t <= 0.51:
            u2 = 0.41 / dur
        elif local_t > 0.51:
            u2 = min(1.0, (local_t - 0.08) / dur * 1.02)
        else:
            u2 = u
    else:
        u2 = u
    return src_in + max(0.0, min(1.0, u2)) * span


def apply_transform(frame: np.ndarray, scale: float, dx: float, dy: float, rot_deg: float = 0.0) -> np.ndarray:
    if abs(scale - 1.0) < 1e-4 and abs(dx) < 0.2 and abs(dy) < 0.2 and abs(rot_deg) < 1e-3:
        return frame
    M = cv2.getRotationMatrix2D((W * 0.5, H * 0.5), rot_deg, scale)
    M[0, 2] += dx
    M[1, 2] += dy
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def apply_chroma(frame: np.ndarray, shift_px: int) -> np.ndarray:
    if shift_px <= 0:
        return frame
    out = frame.copy()
    out[:, shift_px:, 2] = frame[:, :-shift_px, 2]
    out[:, :-shift_px, 0] = frame[:, shift_px:, 0]
    return out


def apply_impact_frame(frame: np.ndarray, idx: int) -> np.ndarray:
    gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    if idx % 2 == 0:
        _, bw = cv2.threshold(gray, 118, 255, cv2.THRESH_BINARY)
        res = cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)
        res[:, :, 0] = (res[:, :, 0] * 0.85).astype(np.uint8)
        return res
    inv = np.clip(((255 - gray).astype(np.float32) - 128) * 1.9 + 128, 0, 255).astype(np.uint8)
    return cv2.cvtColor(inv, cv2.COLOR_GRAY2BGR)


def run_render(proj: Path):
    cfg = load_cfg(proj)
    slug = cfg["slug"]
    out_dir = proj / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    vo_meta = {m["id"]: m["dur"] for m in json.loads((proj / "audio/vo/vo_meta.json").read_text())}

    # Auto-fit shot durations to exact measured VO durations + impact pockets!
    shots = []
    for s in cfg["shots"]:
        sid = s["id"]
        vd = vo_meta[sid]
        if sid == 4:
            vo_delay = 0.12
            dur = round(max(4.6, vd + 1.08), 2)   # 0.96s pure pre-drop heartbeat/riser pocket!
        elif sid == 5:
            vo_delay = 0.95
            dur = round(max(5.2, vo_delay + vd + 0.35), 2)  # 0.95s pure DROP!
        elif sid == 7:
            vo_delay = 0.78
            dur = round(max(6.2, vo_delay + vd + 0.35), 2)  # 0.78s pure CLIMAX SHATTER!
        elif sid == 10:
            vo_delay = 0.60
            dur = round(max(6.8, vo_delay + vd + 1.40), 2)  # poetic sunset lingering outro!
        else:
            vo_delay = 0.18
            dur = round(max(4.1, vo_delay + vd + 0.28), 2)
        dur = min(9.2, dur)
        s2 = dict(s)
        s2["dur"] = dur
        s2["vo_delay"] = vo_delay
        s2["vo_dur"] = vd
        shots.append(s2)

    total_dur = sum(s["dur"] for s in shots)
    shot_starts = {}
    t_acc = 0.0
    for s in shots:
        shot_starts[s["id"]] = t_acc
        t_acc += s["dur"]

    t_drop = shot_starts[5]
    t_climax = shot_starts[7]
    t_outro = shot_starts[10] - 1.1
    bgm_file = SHARED_AUDIO / cfg["bgm_file"]
    bgm_drop_in_track = float(cfg["bgm_drop_sec"])
    bgm_start = max(0.0, bgm_drop_in_track - t_drop)

    print(f"[{slug}] Total={total_dur:.2f}s | Drop@{t_drop:.2f}s (BGM start={bgm_start:.2f}s) | Climax@{t_climax:.2f}s", flush=True)

    # 1. Master 4-track audio with smooth sidechain ducking
    n_tot = int(round(total_dur * SR))
    vo_track = np.zeros(n_tot, dtype=np.float32)
    vo_pres = np.zeros(n_tot, dtype=np.float32)
    for s in shots:
        v = load_vo_mono_48k(proj / "audio/vo" / f"vo_{s['id']:02d}.wav")
        i0 = int(round((shot_starts[s["id"]] + s["vo_delay"]) * SR))
        n = min(len(v), n_tot - i0)
        if n > 0:
            vo_track[i0:i0 + n] += v[:n]
            vo_pres[max(0, i0 - int(0.08 * SR)):min(n_tot, i0 + n + int(0.18 * SR))] = 1.0

    smooth_sp = uniform_filter1d(vo_pres, size=int(0.28 * SR))
    duck = 1.0 - 0.56 * np.clip(smooth_sp, 0.0, 1.0)

    bgm = np.zeros((n_tot, 2), dtype=np.float32)
    main_bgm_dur = min(total_dur, t_outro + 2.1)
    main_bgm = load_slice_stereo(bgm_file, bgm_start, main_bgm_dur)

    # Low-pass pre-drop breath 0.85s before t_drop
    b_lp, a_lp = butter(2, 650 / (SR / 2), btype="low")
    ia, ib = int((t_drop - 0.88) * SR), int((t_drop - 0.02) * SR)
    if 0 < ia < ib < len(main_bgm):
        lp = np.stack([filtfilt(b_lp, a_lp, main_bgm[ia:ib, 0]), filtfilt(b_lp, a_lp, main_bgm[ia:ib, 1])], axis=1)
        main_bgm[ia:ib] = lp * np.linspace(1.0, 0.30, ib - ia)[:, None]

    env_w = np.ones(len(main_bgm), dtype=np.float32) * 0.78
    env_w[:int(0.35 * SR)] = np.linspace(0.35, 0.78, int(0.35 * SR))
    env_w[int(t_drop * SR):int(t_climax * SR)] = 0.88
    env_w[int(t_climax * SR):int(shot_starts[9] * SR)] = 0.96
    s_soft, e_soft = int(shot_starts[9] * SR), int(t_outro * SR)
    if e_soft > s_soft:
        env_w[s_soft:e_soft] = np.linspace(0.84, 0.50, e_soft - s_soft)
    s_fo, e_fo = int(t_outro * SR), len(main_bgm)
    if e_fo > s_fo:
        env_w[s_fo:e_fo] = np.linspace(0.50, 0.0, e_fo - s_fo) ** 1.5
    overlay_audio(bgm, main_bgm * env_w[:, None], 0.0, 1.0)

    # Serene Chinese healing outro
    outro_dur = total_dur - t_outro
    outro = load_slice_stereo(SHARED_AUDIO / "PerituneMaterial_Chinatown_Healing.mp3", 0.0, outro_dur)
    env_o = np.ones(len(outro), dtype=np.float32) * 0.82
    fi, fo = int(1.4 * SR), int(1.4 * SR)
    env_o[:fi] = np.linspace(0.0, 0.82, fi) ** 1.2
    env_o[-fo:] = np.linspace(0.82, 0.0, fo) ** 1.6
    overlay_audio(bgm, outro * env_o[:, None], t_outro, 1.0)

    mix = bgm * duck[:, None]

    # Flow native physical SFX (HPF > 115Hz)
    b_hp, a_hp = butter(2, 115 / (SR / 2), btype="high")
    for s in shots:
        cp = proj / "flow_clips" / f"clip_{s['id']:02d}.mp4"
        if cp.is_file():
            try:
                raw_a = load_slice_stereo(cp, 0.2, s["dur"])
                hp = np.stack([filtfilt(b_hp, a_hp, raw_a[:, 0]), filtfilt(b_hp, a_hp, raw_a[:, 1])], axis=1)
                fn = int(0.08 * SR)
                hp[:fn] *= np.linspace(0, 1, fn)[:, None]
                hp[-fn:] *= np.linspace(1, 0, fn)[:, None]
                overlay_audio(mix, hp, shot_starts[s["id"]], 0.34 if s["id"] in (1, 4, 7, 8, 10) else 0.22)
            except Exception:
                pass

    # Custom cinema stereo SFX
    sfx_drop = load_wav_stereo(SHARED_SFX / "sub_drop_boom.wav")
    sfx_riser = load_wav_stereo(SHARED_SFX / "riser_1800ms.wav")
    sfx_whoosh = load_wav_stereo(SHARED_SFX / "whoosh_fast.wav")
    sfx_shatter = load_wav_stereo(SHARED_SFX / "shatter_climax.wav")
    sfx_hb = load_wav_stereo(SHARED_SFX / "heartbeat.wav")

    overlay_audio(mix, sfx_drop, 0.35, 0.45)
    for sid in (2, 3, 4, 6, 8, 9):
        overlay_audio(mix, sfx_whoosh, shot_starts[sid] - 0.18, 0.38)
    overlay_audio(mix, sfx_riser, t_drop - 1.78, 0.58)
    overlay_audio(mix, sfx_hb, t_drop - 0.88, 0.72)
    overlay_audio(mix, sfx_drop, t_drop - 0.02, 0.86)
    overlay_audio(mix, sfx_drop, shot_starts[6] + shots[5]["dur"] * 0.48, 0.36)
    overlay_audio(mix, sfx_riser, t_climax - 1.35, 0.48)
    overlay_audio(mix, sfx_shatter, t_climax + 0.42, 0.90)
    overlay_audio(mix, sfx_drop, t_climax + shots[6]["dur"] * 0.52, 0.44)
    overlay_audio(mix, sfx_drop, shot_starts[8], 0.42)

    mix += np.stack([vo_track, vo_track], axis=1) * 1.48
    mix = np.tanh(mix * 1.04) * 0.94

    raw_wav = out_dir / "master_raw.wav"
    pcm = (np.clip(mix, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    master_m4a = out_dir / "master_audio.m4a"
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(raw_wav),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=8",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), str(master_m4a),
    ], check=True)

    # 2. Pre-render synced kinetic captions
    for s in shots:
        dur = s["dur"]
        vd = s["vo_dur"]
        d0 = s["vo_delay"]
        caps = s["captions"]
        rendered = []
        if len(caps) == 1:
            c = dict(caps[0])
            c["t0"] = max(0.15, d0 - 0.05)
            c["t1"] = dur - 0.22
            c["_rgba"] = prerender_caption_rgba(c)
            rendered.append(c)
        else:
            split_t = d0 + vd * float(s.get("split_ratio", 0.50))
            c1, c2 = dict(caps[0]), dict(caps[1])
            c1["t0"], c1["t1"] = max(0.12, d0 - 0.05), split_t
            c2["t0"], c2["t1"] = split_t, dur - 0.16
            c1["_rgba"] = prerender_caption_rgba(c1)
            c2["_rgba"] = prerender_caption_rgba(c2)
            rendered.extend([c1, c2])
        s["_caps"] = rendered

    # 3. Render 30fps video
    master_mp4 = out_dir / f"{slug}_master.mp4"
    feishu_mp4 = out_dir / f"{slug}_feishu.mp4"
    qa_jpg = out_dir / f"{slug}_qa.jpg"

    proc = subprocess.Popen([
        FFMPEG, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_m4a), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(master_mp4),
    ], stdin=subprocess.PIPE)

    qa_thumbs = []
    for s in shots:
        sid = s["id"]
        dur = s["dur"]
        n_frames = int(round(dur * FPS))
        cap = cv2.VideoCapture(str(proj / "flow_clips" / f"clip_{sid:02d}.mp4"))
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frames = []
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            if fr.shape[1] != W or fr.shape[0] != H:
                fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4)
            frames.append(fr)
        cap.release()
        src_max = min(7.6, (len(frames) - 1) / src_fps)

        # Shot-specific dynamic VFX profile
        mode = {1: "ramp_in", 4: "build_drop", 5: "pulse", 6: "pulse", 7: "climax_hitstop", 8: "ramp_in"}.get(sid, "linear")
        zp = {1: 0.10, 2: 0.08, 3: 0.09, 4: 0.11, 5: 0.16, 6: 0.12, 7: 0.17, 8: 0.11, 9: 0.04, 10: 0.0}[sid]
        impacts = {4: [(dur - 0.14, 2)], 5: [(0.0, 2)], 7: [(0.42, 3), (dur * 0.50, 2)]}.get(sid, [])
        shakes = {
            1: [(0.35, 16.0, 0.32)],
            2: [(0.0, 12.0, 0.28), (dur * 0.5, 8.0, 0.24)],
            3: [(0.0, 14.0, 0.28)],
            4: [(0.0, 12.0, 0.25), (dur - 0.90, 22.0, 0.55)],
            5: [(0.0, 26.0, 0.50)],
            6: [(0.0, 14.0, 0.28), (dur * 0.48, 15.0, 0.30)],
            7: [(0.0, 22.0, 0.35), (0.45, 32.0, 0.65), (dur * 0.50, 16.0, 0.35)],
            8: [(0.0, 15.0, 0.28)],
        }.get(sid, [])
        chromas = {
            1: [(0.35, 10.0, 0.28)],
            2: [(0.0, 11.0, 0.28)],
            4: [(dur - 0.90, 15.0, 0.65)],
            5: [(0.0, 18.0, 0.48)],
            6: [(dur * 0.48, 12.0, 0.30)],
            7: [(0.45, 22.0, 0.55), (dur * 0.50, 13.0, 0.30)],
            8: [(0.0, 9.0, 0.22)],
        }.get(sid, [])
        flashes = {
            1: [(0.35, 0.40, "accent")],
            2: [(0.0, 0.34, "accent")],
            3: [(0.0, 0.38, "white")],
            4: [(dur - 0.35, 0.55, "white")],
            5: [(0.0, 0.65, "white")],
            6: [(0.0, 0.32, "accent"), (dur * 0.48, 0.32, "gold")],
            7: [(0.0, 0.45, "gold"), (0.45, 0.85, "gold")],
            8: [(0.0, 0.45, "gold")],
            9: [(0.0, 0.40, "gold")],
            10: [(0.0, 0.35, "warm_fade")],
        }.get(sid, [])

        accent_bgr = np.array(cfg.get("accent_bgr", [255, 165, 225]), dtype=np.float32)

        for fi in range(n_frames):
            local_t = fi / FPS
            src_t = map_source_time(local_t, dur, 0.15, src_max, mode)
            fr = frames[max(0, min(len(frames) - 1, int(round(src_t * src_fps))))].copy()

            is_imp = False
            for imp_t, imp_cnt in impacts:
                imp_fi = int(round(imp_t * FPS))
                if imp_fi <= fi < imp_fi + imp_cnt:
                    fr = apply_impact_frame(fr, fi - imp_fi)
                    is_imp = True
                    break

            if not is_imp:
                scale = 1.0 + 0.025 * (local_t / dur)
                if zp > 0 and local_t < 0.35:
                    scale += zp * math.exp(-local_t * 11.5)
                dx, dy, rot = 0.0, 0.0, 0.0
                for st, amp, sdur in shakes:
                    if st <= local_t < st + sdur:
                        dt = local_t - st
                        dec = math.exp(-dt * 8.5)
                        dx += amp * dec * math.sin(dt * 92.0 + sid)
                        dy += amp * dec * math.cos(dt * 78.0 + sid * 2.1)
                        rot += (amp * 0.08) * dec * math.sin(dt * 65.0)
                        scale = max(scale, 1.045)
                fr = apply_transform(fr, scale, dx, dy, rot)

                cpx = 0
                for ct, camp, cdur in chromas:
                    if ct <= local_t < ct + cdur:
                        cpx = max(cpx, int(round(camp * math.exp(-(local_t - ct) * 9.0))))
                if cpx > 0:
                    fr = apply_chroma(fr, cpx)

                fr_f = np.clip((fr.astype(np.float32) - 128.0) * 1.07 + 130.0, 0, 255) * (1.0 - VIGNETTE)
                for ft, famp, fcol in flashes:
                    if ft <= local_t < ft + 0.32:
                        w_f = famp * math.exp(-(local_t - ft) * 12.0)
                        tint = np.array([150, 225, 255], dtype=np.float32) if fcol == "gold" else (
                            accent_bgr if fcol == "accent" else (
                                np.array([190, 225, 255], dtype=np.float32) if fcol == "warm_fade" else np.array([255, 255, 255], dtype=np.float32)
                            )
                        )
                        fr_f = fr_f * (1.0 - w_f) + tint * w_f
                if sid == 10 and local_t > dur - 0.75:
                    fr_f *= max(0.0, (dur - local_t) / 0.75)
                fr = np.clip(fr_f, 0, 255).astype(np.uint8)

            for c in s["_caps"]:
                if c["t0"] <= local_t <= c["t1"]:
                    age, rem = local_t - c["t0"], c["t1"] - local_t
                    alpha = min(min(1.0, age / 0.14), min(1.0, rem / 0.18))
                    pop = 1.0 + 0.09 * math.exp(-age * 16.0) if c.get("pos") != "finale" else 1.0
                    fr = composite_rgba(fr, c["_rgba"], alpha, pop)

            if fi == int(n_frames * 0.52):
                qa_thumbs.append((f"S{sid:02d}", fr.copy()))
            if sid == 7 and fi == int(round(0.42 * FPS)):
                qa_thumbs.append(("CLIMAX-IMP", fr.copy()))
            if sid == 10 and fi == int(n_frames * 0.65):
                qa_thumbs.append(("FINALE", fr.copy()))

            proc.stdin.write(fr.tobytes())

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Master FFmpeg failed")

    # Adaptive Feishu bitrate targeting ~21 MB (<25 MB hard ceiling)
    kbps = max(2400, min(3400, int((20.5 * 8192) / total_dur) - 160))
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(master_mp4),
        "-c:v", "libx264", "-preset", "medium",
        "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.18)}k", "-bufsize", f"{kbps * 2}k",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(feishu_mp4),
    ], check=True)

    tw, th = 270, 480
    sheet = np.zeros((3 * th, 4 * tw, 3), dtype=np.uint8)
    for idx, (lbl, img_bgr) in enumerate(qa_thumbs[:12]):
        r, c = divmod(idx, 4)
        small = cv2.resize(img_bgr, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.putText(small, lbl, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.80, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(small, lbl, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.80, (140, 230, 255), 2, cv2.LINE_AA)
        sheet[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = small
    cv2.imwrite(str(qa_jpg), sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])

    print(f"[{slug}] DONE Master: {master_mp4.stat().st_size/1e6:.2f}MB | Feishu: {feishu_mp4.stat().st_size/1e6:.2f}MB | dur={total_dur:.2f}s", flush=True)


def run_covers(proj: Path):
    cfg = load_cfg(proj)
    cov = cfg["cover"]
    pkg = proj / "output" / "douyin"
    pkg.mkdir(parents=True, exist_ok=True)
    bins = sorted(Path("/Users/mario/comic/orca_a/.cover-bin").glob("cover-*"))
    if not bins:
        subprocess.run(["/Users/mario/comic/orca_a/build_cover.sh"], check=True)
        bins = sorted(Path("/Users/mario/comic/orca_a/.cover-bin").glob("cover-*"))
    frame = proj / "frames" / f"shot_{cov['shot']:02d}.png"
    subprocess.run([
        str(bins[-1]), str(frame),
        cov["conflict"], cov["focus"], cov["question"], cov["footer"],
        str(pkg / "cover_9x16.png"), str(pkg / "cover_3x4.png"),
        str(cov.get("grid_top", 0)),
        cov.get("vertical_layout", "standard"),
        cov.get("grid_layout", "standard"),
        str(cov.get("footer_y", 1745)),
    ], check=True)
    copy_txt = (
        f"{cov['publish_title']}\n\n"
        f"{cov['caption']}\n\n"
        + " ".join("#" + t for t in cov["tags"]) + "\n"
    )
    (pkg / "抖音文案.txt").write_text(copy_txt, encoding="utf-8")
    (pkg / "置顶评论.txt").write_text(cov["pinned_comment"].strip() + "\n", encoding="utf-8")
    print(f"[{cfg['slug']}] Dual covers & copy generated in {pkg}", flush=True)


def run_push(proj: Path):
    sys.path.insert(0, "/Users/mario/Documents/数字人/03_scripts")
    from dh_feishu import FeishuBot

    cfg = load_cfg(proj)
    slug = cfg["slug"]
    out = proj / "output"
    pkg = out / "douyin"
    cov = cfg["cover"]
    master = out / f"{slug}_master.mp4"
    feishu = out / f"{slug}_feishu.mp4"
    qa = out / f"{slug}_qa.jpg"

    summary = (
        f"🔥🎙️【新风格 · 高燃解说版】{cfg['feishu_title']}\n"
        "━━━━━━━━━━━━━━\n"
        f"• 故事：100% 沿用咱们备选库真实史实（{cfg['history_note']}）\n"
        f"• 规格：1080×1920 30fps｜飞书预览版 {feishu.stat().st_size/1e6:.1f}MB｜抖音高码率母版 {master.stat().st_size/1e6:.1f}MB（{master}）\n"
        f"• 建议发布排期：{cfg['schedule_hint']}（必勾「AI 生成」声明）"
    )
    with FeishuBot(bot_hint="home-antigravity") as bot:
        bot.send_text(summary)
        bot.send_image(qa)
        m_vid = bot.send_video(feishu)
        bot.send_image(pkg / "cover_9x16.png")
        bot.send_image(pkg / "cover_3x4.png")
        bot.send_text("【抖音标题 + 正文 + 标签】\n" + (pkg / "抖音文案.txt").read_text(encoding="utf-8").strip())
        bot.send_text("【发后 30 秒必贴置顶首评】\n" + (pkg / "置顶评论.txt").read_text(encoding="utf-8").strip())
    print(f"[{slug}] Full bundle pushed to Feishu! video_msg={m_vid}", flush=True)


if __name__ == "__main__":
    action, proj_dir = sys.argv[1], Path(sys.argv[2])
    {"vo": run_vo, "flow": run_flow, "render": run_render, "covers": run_covers, "push": run_push}[action](proj_dir)
