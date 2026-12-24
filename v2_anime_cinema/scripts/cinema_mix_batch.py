#!/usr/bin/env python3
"""
Batch Cinema Natural-Mix Renderer (cinema_mix_batch.py)
Upgrades any `anime_v1` episode (`g43_anime_v1`, `g44_anime_v1`, `g46_anime_v1`)
to the approved True Cinema Natural Audio & Visual Mix standard:
- Re-extracts cached MLX Qwen3-TTS VO with natural human breathing (`compact(60)`)
- Warm theatrical narrator EQ (+1.5dB @ 165Hz, -1.5dB @ 4.5kHz, -1.5dB highshelf @ 7.5kHz, 2:1 comp, 22ms room glue)
- ZERO synthetic whooshes, risers, heartbeats, sub-drops, or metallic shatters
- 100% real orchestral score + spectral vocal pocket (-3dB @ 2.2kHz) + ultra-slow 1.2s gentle ride (-2.5dB max)
- Real Google Flow organic physical foley with 250ms smooth crossfades across cuts
- Restrained cinema visuals: ONE earned 2-frame Sakuga impact moment at Shot 07 + poetic cross-dissolves across Shots 08->09->10
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, "/Users/mario/.gemini/config/skills/zelva-twist-shorts/scripts")
import light_audio as la

SHARED_AUDIO = Path("/Users/mario/comic/projects/g41_anime_v1/audio")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FONT_CALLI = "/Users/mario/.gemini/config/skills/zelva-twist-shorts/assets/fonts/MaShanZheng-Regular.ttf"
FONT_SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"

W, H = 1080, 1920
FPS = 30
SR = 48000


def make_vignette_mask() -> np.ndarray:
    grad = np.zeros((H, W), dtype=np.float32)
    y_start = int(H * 0.67)
    grad[y_start:, :] = (np.linspace(0.0, 0.54, H - y_start, dtype=np.float32)[:, None]) ** 1.4
    top_end = int(H * 0.12)
    grad[:top_end, :] = np.linspace(0.24, 0.0, top_end, dtype=np.float32)[:, None]
    return grad[:, :, None]


VIGNETTE = make_vignette_mask()
_FONT_CACHE = {}


def get_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(FONT_CALLI, size) if kind == "calli" else ImageFont.truetype(FONT_SONGTI, size, index=0)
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
        gdraw.text((x, y), text, font=font, fill=(*rgb, 155), stroke_width=7, stroke_fill=(*rgb, 85))
        draw.text((x + 3, y + 4), text, font=font, fill=(8, 6, 14, 210), stroke_width=5, stroke_fill=(8, 6, 14, 210))
        draw.text((x, y), text, font=font, fill=(*rgb, 255), stroke_width=2, stroke_fill=(15, 10, 22, 235))
        y_cur += th + gap
    return np.array(Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=12)), img))


def composite_rgba(frame_bgr: np.ndarray, overlay_rgba: np.ndarray, alpha_mul: float) -> np.ndarray:
    if alpha_mul <= 0.01:
        return frame_bgr
    a = (overlay_rgba[:, :, 3:4].astype(np.float32) / 255.0) * alpha_mul
    ov_bgr = overlay_rgba[:, :, [2, 1, 0]].astype(np.float32)
    return np.clip(frame_bgr.astype(np.float32) * (1.0 - a) + ov_bgr * a, 0, 255).astype(np.uint8)


def apply_transform(frame: np.ndarray, scale: float, dx: float, dy: float) -> np.ndarray:
    if abs(scale - 1.0) < 1e-4 and abs(dx) < 0.2 and abs(dy) < 0.2:
        return frame
    M = cv2.getRotationMatrix2D((W * 0.5, H * 0.5), 0.0, scale)
    M[0, 2] += dx
    M[1, 2] += dy
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def apply_impact_frame(frame: np.ndarray, idx: int) -> np.ndarray:
    gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    if idx % 2 == 0:
        _, bw = cv2.threshold(gray, 118, 255, cv2.THRESH_BINARY)
        res = cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)
        res[:, :, 0] = (res[:, :, 0] * 0.85).astype(np.uint8)
        return res
    inv = np.clip(((255 - gray).astype(np.float32) - 128) * 1.85 + 128, 0, 255).astype(np.uint8)
    return cv2.cvtColor(inv, cv2.COLOR_GRAY2BGR)


def load_slice_stereo(path: Path, start: float, dur: float, af: str | None = None) -> np.ndarray:
    cmd = [FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(path)]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    need = int(round(dur * SR))
    if len(arr) < need:
        arr = np.vstack([arr, np.zeros((need - len(arr), 2), dtype=np.float32)])
    return arr[:need]


def load_cinema_vo(path: Path) -> np.ndarray:
    af = (
        "highpass=f=75,"
        "equalizer=f=165:t=q:w=1.0:g=1.5,"
        "equalizer=f=4500:t=q:w=1.4:g=-1.5,"
        "highshelf=f=7500:g=-1.5,"
        "acompressor=threshold=-20dB:ratio=2.0:attack=15:release=140,"
        "aecho=0.92:0.88:22:0.05"
    )
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-af", af, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    x = np.frombuffer(raw, dtype=np.float32).copy()
    rms = float(np.sqrt(np.mean(x ** 2))) + 1e-8
    return x * min(0.145 / rms, 0.88 / (float(np.max(np.abs(x))) + 1e-8))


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


def extract_natural_vo(proj: Path) -> dict[int, float]:
    jobs = json.loads((proj / "audio" / "narration_jobs.json").read_text(encoding="utf-8"))
    vo_dir = proj / "audio" / "vo_cinema"
    vo_dir.mkdir(parents=True, exist_ok=True)
    meta = {}
    for j in jobs:
        x = la.voice(j)
        x = la.compact(x, 60)
        dur = len(x) / 24000.0
        pcm = (np.clip(x, -0.98, 0.98) * 32767.0).astype(np.int16)
        with wave.open(str(vo_dir / f"vo_{j['id']:02d}.wav"), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(pcm.tobytes())
        meta[j["id"]] = round(dur, 3)
    return meta


def render_cinema_episode(proj: Path):
    cfg = json.loads((proj / "episode_config.json").read_text(encoding="utf-8"))
    slug = cfg["slug"]
    out_dir = proj / "output"
    vo_dir = proj / "audio" / "vo_cinema"
    clips_dir = proj / "flow_clips"

    vo_durs = extract_natural_vo(proj)
    shots = []
    for s in cfg["shots"]:
        sid = s["id"]
        vd = vo_durs[sid]
        if sid == 4:
            vo_delay, tail = 0.36, 0.85
        elif sid == 5:
            vo_delay, tail = 0.68, 0.42
        elif sid == 7:
            vo_delay, tail = 0.65, 0.42
        elif sid == 10:
            vo_delay, tail = 0.72, 1.45
        else:
            vo_delay, tail = 0.38, 0.42
        s2 = dict(s)
        s2["vo_delay"] = vo_delay
        s2["vo_dur"] = vd
        s2["dur"] = round(min(9.5, vo_delay + vd + tail), 2)
        s2["dissolve_in"] = {8: 0.16, 9: 0.24, 10: 0.30}.get(sid, 0.0)
        shots.append(s2)

    total_dur = sum(s["dur"] for s in shots)
    shot_starts = {}
    t_acc = 0.0
    for s in shots:
        shot_starts[s["id"]] = t_acc
        t_acc += s["dur"]

    t_drop = shot_starts[5]
    t_climax = shot_starts[7]
    t_outro = shot_starts[10] - 1.8
    bgm_file = SHARED_AUDIO / cfg["bgm_file"]
    bgm_start = max(0.0, float(cfg["bgm_drop_sec"]) - t_drop)
    print(f"[{slug} CINEMA] Total={total_dur:.2f}s | Natural swell@{t_drop:.2f}s (BGM start={bgm_start:.2f}s)", flush=True)

    # 1. Build 3-track True Cinema Audio (Score + Real Flow Foley + Warm Room-Glued VO)
    n_tot = int(round(total_dur * SR))
    vo_track = np.zeros(n_tot, dtype=np.float32)
    vo_pres = np.zeros(n_tot, dtype=np.float32)
    for s in shots:
        v = load_cinema_vo(vo_dir / f"vo_{s['id']:02d}.wav")
        i0 = int(round((shot_starts[s["id"]] + s["vo_delay"]) * SR))
        n = min(len(v), n_tot - i0)
        if n > 0:
            vo_track[i0:i0 + n] += v[:n]
            vo_pres[max(0, i0 - int(0.35 * SR)):min(n_tot, i0 + n + int(0.45 * SR))] = 1.0

    smooth_sp = uniform_filter1d(vo_pres, size=int(1.20 * SR))
    gentle_ride = 1.0 - 0.25 * np.clip(smooth_sp, 0.0, 1.0)

    bgm_eq = "equalizer=f=2200:t=q:w=1.4:g=-3.0,highshelf=f=9000:g=-1.2"
    bgm = np.zeros((n_tot, 2), dtype=np.float32)
    main_dur = min(total_dur, t_outro + 3.2)
    main_bgm = load_slice_stereo(bgm_file, bgm_start, main_dur, af=bgm_eq)

    env_w = np.ones(len(main_bgm), dtype=np.float32) * 0.56
    fi = int(1.0 * SR)
    env_w[:fi] = np.linspace(0.18, 0.56, fi)
    env_w[int(t_drop * SR):int(t_climax * SR)] = np.linspace(0.56, 0.68, int((t_climax - t_drop) * SR))
    env_w[int(t_climax * SR):int(shot_starts[9] * SR)] = 0.72
    s_soft, e_soft = int(shot_starts[9] * SR), int(t_outro * SR)
    if e_soft > s_soft:
        env_w[s_soft:e_soft] = np.linspace(0.72, 0.48, e_soft - s_soft)
    s_fo, e_fo = int(t_outro * SR), len(main_bgm)
    if e_fo > s_fo:
        env_w[s_fo:e_fo] = np.linspace(0.48, 0.0, e_fo - s_fo) ** 1.4
    overlay_audio(bgm, main_bgm * env_w[:, None], 0.0, 1.0)

    outro_dur = total_dur - t_outro
    outro = load_slice_stereo(SHARED_AUDIO / "PerituneMaterial_Chinatown_Healing.mp3", 0.0, outro_dur, af=bgm_eq)
    env_o = np.ones(len(outro), dtype=np.float32) * 0.62
    fi_o, fo_o = int(2.6 * SR), int(1.8 * SR)
    env_o[:fi_o] = np.linspace(0.0, 0.62, fi_o) ** 1.1
    env_o[-fo_o:] = np.linspace(0.62, 0.0, fo_o) ** 1.5
    overlay_audio(bgm, outro * env_o[:, None], t_outro, 1.0)

    mix = bgm * gentle_ride[:, None]

    # Real Google Flow physical foley with 250ms smooth crossfades
    foley_af = "highpass=f=90,lowpass=f=7500"
    for s in shots:
        cp = clips_dir / f"clip_{s['id']:02d}.mp4"
        if cp.is_file():
            try:
                f_sig = load_slice_stereo(cp, 0.15, min(7.6, s["dur"]), af=foley_af)
                fn = int(0.25 * SR)
                f_sig[:fn] *= np.linspace(0.0, 1.0, fn)[:, None]
                f_sig[-fn:] *= np.linspace(1.0, 0.0, fn)[:, None]
                gain = 0.42 if s["id"] in (1, 4, 7, 8, 10) else 0.28
                overlay_audio(mix, f_sig, shot_starts[s["id"]], gain)
            except Exception:
                pass

    mix += np.stack([vo_track, vo_track], axis=1) * 1.12
    mix = np.tanh(mix * 0.96) * 0.94

    raw_wav = out_dir / f"{slug}_cinema_raw.wav"
    pcm = (np.clip(mix, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    master_m4a = out_dir / f"{slug}_cinema_audio.m4a"
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(raw_wav),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), str(master_m4a),
    ], check=True)

    # 2. Pre-render cinema captions
    for s in shots:
        dur, vd, d0 = s["dur"], s["vo_dur"], s["vo_delay"]
        caps = s["captions"]
        out_caps = []
        if len(caps) == 1:
            c = dict(caps[0])
            c["t0"], c["t1"] = max(0.25, d0 - 0.08), dur - 0.30
            c["_rgba"] = prerender_caption_rgba(c)
            out_caps.append(c)
        else:
            st = d0 + vd * float(s.get("split_ratio", 0.50))
            c1, c2 = dict(caps[0]), dict(caps[1])
            c1["t0"], c1["t1"] = max(0.20, d0 - 0.08), st
            c2["t0"], c2["t1"] = st, dur - 0.24
            c1["_rgba"], c2["_rgba"] = prerender_caption_rgba(c1), prerender_caption_rgba(c2)
            out_caps.extend([c1, c2])
        s["_caps"] = out_caps

    # 3. Render restrained cinema video
    master_mp4 = out_dir / f"{slug}_cinema_master.mp4"
    feishu_mp4 = out_dir / f"{slug}_cinema_feishu.mp4"

    proc = subprocess.Popen([
        FFMPEG, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_m4a), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(master_mp4),
    ], stdin=subprocess.PIPE)

    prev_tail = None
    for s in shots:
        sid, dur = s["id"], s["dur"]
        n_frames = int(round(dur * FPS))
        cap = cv2.VideoCapture(str(clips_dir / f"clip_{sid:02d}.mp4"))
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

        impacts = [(0.42, 2)] if sid == 7 else []
        shakes = {4: [(dur - 0.95, 9.0, 0.45)], 5: [(0.0, 10.0, 0.35)], 7: [(0.45, 16.0, 0.50)]}.get(sid, [])
        flashes = {5: [(0.0, 0.24)], 7: [(0.45, 0.44)], 8: [(0.0, 0.22)]}.get(sid, [])
        dissolve_n = int(round(s["dissolve_in"] * FPS))
        last_fr = None

        for fi in range(n_frames):
            local_t = fi / FPS
            u = local_t / max(dur, 1e-6)
            src_t = 0.15 + u * (src_max - 0.15)
            fr = frames[max(0, min(len(frames) - 1, int(round(src_t * src_fps))))].copy()

            is_imp = False
            for imp_t, imp_cnt in impacts:
                imp_fi = int(round(imp_t * FPS))
                if imp_fi <= fi < imp_fi + imp_cnt:
                    fr = apply_impact_frame(fr, fi - imp_fi)
                    is_imp = True
                    break

            if not is_imp:
                scale = 1.0 + 0.020 * u
                dx, dy = 0.0, 0.0
                for st, amp, sdur in shakes:
                    if st <= local_t < st + sdur:
                        dt = local_t - st
                        dec = math.exp(-dt * 8.0)
                        dx += amp * dec * math.sin(dt * 85.0 + sid)
                        dy += amp * dec * math.cos(dt * 72.0 + sid)
                        scale = max(scale, 1.035)
                fr = apply_transform(fr, scale, dx, dy)
                fr_f = np.clip((fr.astype(np.float32) - 128.0) * 1.05 + 129.0, 0, 255) * (1.0 - VIGNETTE)
                for ft, famp in flashes:
                    if ft <= local_t < ft + 0.30:
                        w_f = famp * math.exp(-(local_t - ft) * 11.0)
                        fr_f = fr_f * (1.0 - w_f) + np.array([165, 225, 255], dtype=np.float32) * w_f
                if sid == 10 and local_t > dur - 0.85:
                    fr_f *= max(0.0, (dur - local_t) / 0.85)
                fr = np.clip(fr_f, 0, 255).astype(np.uint8)

            if prev_tail is not None and dissolve_n > 0 and fi < dissolve_n:
                a_d = (fi + 1) / float(dissolve_n + 1)
                fr = cv2.addWeighted(prev_tail, 1.0 - a_d, fr, a_d, 0.0)
            last_fr = fr.copy()

            for c in s["_caps"]:
                if c["t0"] <= local_t <= c["t1"]:
                    age, rem = local_t - c["t0"], c["t1"] - local_t
                    alpha = min(min(1.0, age / 0.24), min(1.0, rem / 0.26))
                    fr = composite_rgba(fr, c["_rgba"], alpha)

            proc.stdin.write(fr.tobytes())
        prev_tail = last_fr

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"Cinema FFmpeg failed for {slug}")

    kbps = max(2200, min(3200, int((20.5 * 8192) / total_dur) - 160))
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(master_mp4),
        "-c:v", "libx264", "-preset", "medium",
        "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.18)}k", "-bufsize", f"{kbps * 2}k",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(feishu_mp4),
    ], check=True)
    print(f"[{slug} CINEMA DONE] Master={master_mp4.stat().st_size/1e6:.2f}MB | Feishu={feishu_mp4.stat().st_size/1e6:.2f}MB | dur={total_dur:.2f}s", flush=True)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        render_cinema_episode(Path(p))
