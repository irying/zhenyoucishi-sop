#!/usr/bin/env python3
"""
G41 Li Shizhen — True Cinema Natural Audio & Visual Mix (render_g41_cinema.py)

Fixes the "artificial/forced SFX & pasted-on VO" feel:
1. ZERO synthetic whooshes, risers, heartbeats, or harsh sub-drop/metallic overlays.
2. Uses 100% REAL orchestral score (Wuxia -> smooth 3.0s crossfade -> Chinatown_Healing)
   with spectral vocal-pocket EQ (-3dB @ 2.2kHz) and invisible, slow 1.2s gentle riding (-2.5dB max, zero pumping).
3. Uses Google Flow's REAL, organic, frame-accurate physical foley with 250ms smooth crossfades across cuts.
4. Natural-breathing narrator VO (no aggressive silence chopping) with warm cinema chest EQ + 22ms room glue
   so the voice sits *inside* the movie soundstage instead of shouting on top of it.
5. Refined cinema visuals: no jarring strobe flashes on routine cuts; earned, restrained climax emphasis +
   gentle poetic cross-dissolves in the emotional finale (Shots 08->09->10).
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, filtfilt

ROOT = Path("/Users/mario/comic/projects/g41_anime_v1")
AUDIO_DIR = ROOT / "audio"
VO_DIR = AUDIO_DIR / "vo_cinema"
CLIPS_DIR = ROOT / "flow_clips"
OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

FONT_CALLI = "/Users/mario/.gemini/config/skills/zelva-twist-shorts/assets/fonts/MaShanZheng-Regular.ttf"
FONT_SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"

W, H = 1080, 1920
FPS = 30
SR = 48000

VO_META = {m["id"]: m["dur"] for m in json.loads((VO_DIR / "vo_meta.json").read_text())}

# Natural cinema pacing: let every shot breathe ~0.40s before voice enters, and let climax/finale breathe!
TIMELINE = [
    {
        "id": 1, "vo_delay": 0.42, "tail": 0.45, "split": 0.52,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("把剧毒曼陀罗泡进热酒，", "songti", 56, "#FFFDF5")], "pos": "lower"},
            {"lines": [("四百年，无人敢碰。", "calli", 78, "#E7C6FF")], "pos": "lower"},
        ],
    },
    {
        "id": 2, "vo_delay": 0.42, "tail": 0.45, "split": 0.50,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("明朝民间疯传：", "songti", 48, "#D7B8FF"), ("笑采酿酒令人狂笑，", "calli", 70, "#FFFDF5")], "pos": "lower"},
            {"lines": [("跳着采，就会手舞足蹈。", "calli", 72, "#E7C6FF")], "pos": "lower"},
        ],
    },
    {
        "id": 3, "vo_delay": 0.42, "tail": 0.45, "split": 0.50,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("可这花有大毒，", "songti", 52, "#FFDF9B"), ("徒弟拼死拦住——", "songti", 52, "#FFFDF5")], "pos": "lower"},
            {"lines": [("六十岁的李时珍，", "songti", 50, "#FFFDF5"), ("偏不信邪。", "calli", 82, "#FFD56B")], "pos": "lower"},
        ],
    },
    {
        "id": 4, "vo_delay": 0.38, "tail": 0.95, "split": 0.46,  # natural visual hold on purple lightning eyes into orchestra swell!
        "shake_at": [(3.8, 9.0, 0.45)], "flash_at": [], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("为了修《本草纲目》，", "songti", 52, "#FFFDF5")], "pos": "lower"},
            {"lines": [("他端起毒酒，", "songti", 50, "#FFFDF5"), ("亲口喝到半酣！", "calli", 84, "#FFD56B")], "pos": "lower"},
        ],
    },
    {
        "id": 5, "vo_delay": 0.72, "tail": 0.45, "split": 0.40,  # let the orchestral erhu theme bloom naturally first
        "shake_at": [(0.0, 10.0, 0.35)], "flash_at": [(0.0, 0.25, "gold")], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("药劲瞬间攻心——", "calli", 74, "#E9C7FF")], "pos": "lower"},
            {"lines": [("可他独坐不动，", "songti", 50, "#FFFDF5"), ("既不笑，也不跳。", "calli", 74, "#FFD56B")], "pos": "lower"},
        ],
    },
    {
        "id": 6, "vo_delay": 0.40, "tail": 0.42, "split": 0.48,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("直到他让徒弟站到跟前", "songti", 48, "#FFFDF5"), ("大笑蹦跳——", "calli", 72, "#FFDF9B")], "pos": "lower"},
            {"lines": [("半醉的他，竟不由自主", "songti", 48, "#FFDF9B"), ("跟着狂舞起来！", "calli", 80, "#E9C7FF")], "pos": "lower"},
        ],
    },
    {
        "id": 7, "vo_delay": 0.70, "tail": 0.45, "split": 0.45,  # ONE earned dramatic climax moment!
        "shake_at": [(0.45, 16.0, 0.50)], "flash_at": [(0.45, 0.45, "gold")], "impact_at": [(0.42, 2)], "dissolve_in": 0.0,
        "captions": [
            {"lines": [("真相瞬间大白！", "songti", 50, "#FFFDF5"), ("根本不是采花玄学！", "calli", 82, "#FFD56B")], "pos": "lower"},
            {"lines": [("而是曼陀罗药酒迷神，", "songti", 50, "#FFFDF5"), ("受人诱导！", "calli", 84, "#FFD56B")], "pos": "lower"},
        ],
    },
    {
        "id": 8, "vo_delay": 0.42, "tail": 0.45, "split": 0.54,
        "shake_at": [], "flash_at": [(0.0, 0.22, "gold")], "impact_at": [], "dissolve_in": 0.16,
        "captions": [
            {"lines": [("摸透药性后，", "songti", 46, "#FFDF9B"), ("配火麻子花等分研末，", "songti", 52, "#FFFDF5")], "pos": "lower"},
            {"lines": [("热酒调服三钱——", "calli", 78, "#FFD56B")], "pos": "lower"},
        ],
    },
    {
        "id": 9, "vo_delay": 0.42, "tail": 0.50, "split": 0.48,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.24,
        "captions": [
            {"lines": [("剧毒，就这样成了", "songti", 48, "#FFFDF5"), ("古代外科止痛麻药！", "calli", 80, "#FFD56B")], "pos": "lower"},
            {"lines": [("病人割疮灸火，", "songti", 50, "#FFFDF5"), ("浑然不痛！", "calli", 82, "#FFE08C")], "pos": "lower"},
        ],
    },
    {
        "id": 10, "vo_delay": 0.75, "tail": 1.45, "split": 0.55,
        "shake_at": [], "flash_at": [], "impact_at": [], "dissolve_in": 0.30,
        "captions": [
            {
                "lines": [
                    ("1578年 · 明《本草纲目》卷十七", "songti", 44, "#F5D992"),
                    ("「予尝试之，乃验也」", "calli", 80, "#FFFDF5"),
                    ("—  真 有 此 事  —", "songti", 48, "#FFD56B"),
                ],
                "pos": "finale",
            }
        ],
    },
]

for seg in TIMELINE:
    vd = VO_META[seg["id"]]
    seg["vo_dur"] = vd
    seg["dur"] = round(min(7.8, seg["vo_delay"] + vd + seg["tail"]), 2)

TOTAL_DUR = sum(s["dur"] for s in TIMELINE)
SHOT_STARTS = {}
_t = 0.0
for seg in TIMELINE:
    SHOT_STARTS[seg["id"]] = _t
    _t += seg["dur"]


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
    # Warm theatrical film narrator chain:
    # - 75Hz HPF (clean low end)
    # - +1.5dB @ 165Hz (warm movie-trailer chest body)
    # - -1.5dB @ 4500Hz (soften digital sibilance)
    # - highshelf -1.5dB @ 7500Hz (silky film mic rolloff)
    # - gentle 2:1 compression (keeps natural dynamics, not brickwalled!)
    # - subtle 22ms studio room reflection glue (aecho) so voice sits INSIDE the orchestral space!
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


def build_cinema_audio() -> Path:
    t_drop = SHOT_STARTS[5]
    t_outro = SHOT_STARTS[10] - 1.8
    # Align Wuxia.mp3 natural erhu theme entrance (42.5s) gently to Shot 05 start
    bgm_start = max(0.0, 42.5 - t_drop)
    print(f"[CINEMA AUDIO] Total={TOTAL_DUR:.2f}s | Natural erhu bloom@{t_drop:.2f}s (Wuxia start={bgm_start:.2f}s) | Outro@{t_outro:.2f}s", flush=True)

    n_tot = int(round(TOTAL_DUR * SR))
    vo_track = np.zeros(n_tot, dtype=np.float32)
    vo_pres = np.zeros(n_tot, dtype=np.float32)

    for seg in TIMELINE:
        v = load_cinema_vo(VO_DIR / f"vo_{seg['id']:02d}.wav")
        i0 = int(round((SHOT_STARTS[seg["id"]] + seg["vo_delay"]) * SR))
        n = min(len(v), n_tot - i0)
        if n > 0:
            vo_track[i0:i0 + n] += v[:n]
            p0 = max(0, i0 - int(0.35 * SR))
            p1 = min(n_tot, i0 + n + int(0.45 * SR))
            vo_pres[p0:p1] = 1.0

    # INVISIBLE film-score riding: 1.2s ultra-smooth window, max -2.5dB (0.75) dip — zero DJ pumping!
    smooth_sp = uniform_filter1d(vo_pres, size=int(1.20 * SR))
    gentle_ride = 1.0 - 0.25 * np.clip(smooth_sp, 0.0, 1.0)

    # Track 1: REAL Orchestral Score with gentle spectral vocal pocket (-3dB @ 2.2kHz)
    # NO artificial low-pass chop! Pure continuous cinema music!
    bgm_eq = "equalizer=f=2200:t=q:w=1.4:g=-3.0,highshelf=f=9000:g=-1.2"
    bgm = np.zeros((n_tot, 2), dtype=np.float32)

    wuxia_dur = min(TOTAL_DUR, t_outro + 3.2)
    wuxia = load_slice_stereo(AUDIO_DIR / "PerituneMaterial_Wuxia.mp3", bgm_start, wuxia_dur, af=bgm_eq)
    env_w = np.ones(len(wuxia), dtype=np.float32) * 0.56
    # Smooth cinematic fade-in over 1.0s
    fi = int(1.0 * SR)
    env_w[:fi] = np.linspace(0.18, 0.56, fi)
    # Natural gradual orchestral arc: 0.56 -> 0.68 at Shot 05 -> 0.74 at Climax -> smooth 3.2s crossfade into healing outro
    env_w[int(t_drop * SR):int(SHOT_STARTS[7] * SR)] = np.linspace(0.56, 0.68, int((SHOT_STARTS[7] - t_drop) * SR))
    env_w[int(SHOT_STARTS[7] * SR):int(SHOT_STARTS[9] * SR)] = 0.72
    s_soft, e_soft = int(SHOT_STARTS[9] * SR), int(t_outro * SR)
    if e_soft > s_soft:
        env_w[s_soft:e_soft] = np.linspace(0.72, 0.48, e_soft - s_soft)
    s_fo, e_fo = int(t_outro * SR), len(wuxia)
    if e_fo > s_fo:
        env_w[s_fo:e_fo] = np.linspace(0.48, 0.0, e_fo - s_fo) ** 1.4
    overlay_audio(bgm, wuxia * env_w[:, None], 0.0, 1.0)

    # Smooth 3.0s musical crossfade into warm Chinese guzheng/flute finale
    outro_dur = TOTAL_DUR - t_outro
    outro = load_slice_stereo(AUDIO_DIR / "PerituneMaterial_Chinatown_Healing.mp3", 0.0, outro_dur, af=bgm_eq)
    env_o = np.ones(len(outro), dtype=np.float32) * 0.62
    fi_o, fo_o = int(2.6 * SR), int(1.8 * SR)
    env_o[:fi_o] = np.linspace(0.0, 0.62, fi_o) ** 1.1
    env_o[-fo_o:] = np.linspace(0.62, 0.0, fo_o) ** 1.5
    overlay_audio(bgm, outro * env_o[:, None], t_outro, 1.0)

    mix = bgm * gentle_ride[:, None]

    # Track 2: REAL Google Flow Organic Physical Foley (250ms smooth crossfades, warm cinema EQ, zero harsh pops!)
    foley_af = "highpass=f=90,lowpass=f=7500"
    for seg in TIMELINE:
        cp = CLIPS_DIR / f"clip_{seg['id']:02d}.mp4"
        if cp.is_file():
            try:
                f_sig = load_slice_stereo(cp, 0.15, seg["dur"], af=foley_af)
                fn = int(0.25 * SR)
                f_sig[:fn] *= np.linspace(0.0, 1.0, fn)[:, None]
                f_sig[-fn:] *= np.linspace(1.0, 0.0, fn)[:, None]
                # Slightly richer on physical hero moments (pouring wine, thunder, shatter, grinding mortar, sunset breeze)
                gain = 0.44 if seg["id"] in (1, 4, 7, 8, 10) else 0.30
                overlay_audio(mix, f_sig, SHOT_STARTS[seg["id"]], gain)
            except Exception:
                pass

    # Track 3: Warm Cinema Narrator Voice sitting naturally INSIDE the orchestral soundstage
    mix += np.stack([vo_track, vo_track], axis=1) * 1.12

    # Gentle cinema master bus polish (zero harsh clipping)
    mix = np.tanh(mix * 0.96) * 0.94
    raw_wav = OUT_DIR / "g41_cinema_raw.wav"
    pcm = (np.clip(mix, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    master_m4a = OUT_DIR / "g41_cinema_audio.m4a"
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(raw_wav),
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), str(master_m4a),
    ], check=True)
    return master_m4a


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


def render():
    master_audio = build_cinema_audio()

    for seg in TIMELINE:
        dur, vd, d0 = seg["dur"], seg["vo_dur"], seg["vo_delay"]
        caps = seg["captions"]
        out_caps = []
        if len(caps) == 1:
            c = dict(caps[0])
            c["t0"], c["t1"] = max(0.25, d0 - 0.08), dur - 0.30
            c["_rgba"] = prerender_caption_rgba(c)
            out_caps.append(c)
        else:
            st = d0 + vd * seg["split"]
            c1, c2 = dict(caps[0]), dict(caps[1])
            c1["t0"], c1["t1"] = max(0.20, d0 - 0.08), st
            c2["t0"], c2["t1"] = st, dur - 0.24
            c1["_rgba"], c2["_rgba"] = prerender_caption_rgba(c1), prerender_caption_rgba(c2)
            out_caps.extend([c1, c2])
        seg["_caps"] = out_caps

    master_mp4 = OUT_DIR / "g41_cinema_master.mp4"
    feishu_mp4 = OUT_DIR / "g41_cinema_feishu.mp4"

    proc = subprocess.Popen([
        FFMPEG, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_audio), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(master_mp4),
    ], stdin=subprocess.PIPE)

    prev_tail_frame = None
    for seg in TIMELINE:
        sid, dur = seg["id"], seg["dur"]
        n_frames = int(round(dur * FPS))
        cap = cv2.VideoCapture(str(CLIPS_DIR / f"clip_{sid:02d}.mp4"))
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

        dissolve_n = int(round(seg["dissolve_in"] * FPS))
        last_fr = None

        for fi in range(n_frames):
            local_t = fi / FPS
            u = local_t / max(dur, 1e-6)
            src_t = 0.15 + u * (src_max - 0.15)
            fr = frames[max(0, min(len(frames) - 1, int(round(src_t * src_fps))))].copy()

            is_imp = False
            for imp_t, imp_cnt in seg["impact_at"]:
                imp_fi = int(round(imp_t * FPS))
                if imp_fi <= fi < imp_fi + imp_cnt:
                    fr = apply_impact_frame(fr, fi - imp_fi)
                    is_imp = True
                    break

            if not is_imp:
                scale = 1.0 + 0.020 * u
                dx, dy = 0.0, 0.0
                for st, amp, sdur in seg["shake_at"]:
                    if st <= local_t < st + sdur:
                        dt = local_t - st
                        dec = math.exp(-dt * 8.0)
                        dx += amp * dec * math.sin(dt * 85.0 + sid)
                        dy += amp * dec * math.cos(dt * 72.0 + sid)
                        scale = max(scale, 1.035)
                fr = apply_transform(fr, scale, dx, dy)
                fr_f = np.clip((fr.astype(np.float32) - 128.0) * 1.05 + 129.0, 0, 255) * (1.0 - VIGNETTE)

                for ft, famp, _ in seg["flash_at"]:
                    if ft <= local_t < ft + 0.30:
                        w_f = famp * math.exp(-(local_t - ft) * 11.0)
                        tint = np.array([165, 225, 255], dtype=np.float32)
                        fr_f = fr_f * (1.0 - w_f) + tint * w_f

                if sid == 10 and local_t > dur - 0.85:
                    fr_f *= max(0.0, (dur - local_t) / 0.85)
                fr = np.clip(fr_f, 0, 255).astype(np.uint8)

            # Smooth poetic cross-dissolve for emotional finale shots
            if prev_tail_frame is not None and dissolve_n > 0 and fi < dissolve_n:
                alpha_d = (fi + 1) / float(dissolve_n + 1)
                fr = cv2.addWeighted(prev_tail_frame, 1.0 - alpha_d, fr, alpha_d, 0.0)

            last_fr = fr.copy()

            # Smooth cinema fade-in/out subtitles (no jarring pop bounce!)
            for c in seg["_caps"]:
                if c["t0"] <= local_t <= c["t1"]:
                    age, rem = local_t - c["t0"], c["t1"] - local_t
                    alpha = min(min(1.0, age / 0.24), min(1.0, rem / 0.26))
                    fr = composite_rgba(fr, c["_rgba"], alpha)

            proc.stdin.write(fr.tobytes())
        prev_tail_frame = last_fr

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg cinema render failed")

    kbps = max(2400, min(3300, int((20.5 * 8192) / TOTAL_DUR) - 160))
    subprocess.run([
        FFMPEG, "-v", "error", "-y", "-i", str(master_mp4),
        "-c:v", "libx264", "-preset", "medium",
        "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.18)}k", "-bufsize", f"{kbps * 2}k",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(feishu_mp4),
    ], check=True)
    print(f"[CINEMA DONE] Master: {master_mp4.stat().st_size/1e6:.2f}MB | Feishu: {feishu_mp4.stat().st_size/1e6:.2f}MB | dur={TOTAL_DUR:.2f}s", flush=True)


if __name__ == "__main__":
    render()
