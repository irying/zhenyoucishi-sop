"""Fixed V2 renderer. See references/light_v2.md for Mandarin performance cues.
--audio-only stops before Flow. --offline refuses to generate missing video clips.
"""
from __future__ import annotations

from contextlib import contextmanager
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKILL_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILL_SCRIPTS))
sys.path.insert(0, "/Users/mario/Documents/数字人/03_scripts")

import comic_flow_client  # noqa: E402
import light_audio
import carbon_profile as carbon
from light_profile import digest, beats
import dh_feishu  # noqa: E402


def load_zh_font(sz: int = 72, bold: bool = True) -> ImageFont.FreeTypeFont:
    for fp in ["/System/Library/Fonts/Hiragino Sans GB.ttc", "/System/Library/Fonts/STHeiti Medium.ttc"]:
        if Path(fp).exists():
            try:
                if "Hiragino" in fp:
                    idx = 2 if bold else 0
                else:
                    idx = 1 if bold else 0
                return ImageFont.truetype(fp, sz, index=idx)
            except Exception:
                return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def draw_sub_bgr(
    bgr: np.ndarray,
    text: str,
    font: ImageFont.FreeTypeFont,
    sub_cache: dict[tuple[str,bool], tuple[int, int, np.ndarray, np.ndarray]] | None = None,
    role: bool = False,
) -> np.ndarray:
    if not text.strip():
        return bgr
    if sub_cache is not None:
        if (text,role) not in sub_cache:
            dummy = Image.new("RGBA", (1080, 220), (0, 0, 0, 0))
            d = ImageDraw.Draw(dummy)
            bb = d.textbbox((0, 0), text, font=font, stroke_width=7)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            pad = 16
            cw, ch = min(1080, tw + pad * 2), th + pad * 2
            patch = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            pd.text((pad - bb[0], pad - bb[1]), text, font=font, fill=(255,255,255,255) if role else (255, 224, 51, 255), stroke_width=7, stroke_fill=(20, 18, 28, 255))
            arr = np.array(patch)
            bgr_patch = arr[:, :, 2::-1].astype(np.float32)
            alpha = (arr[:, :, 3:4].astype(np.float32)) / 255.0
            x0 = max(0, (1080 - cw) // 2)
            y0 = max(0, min(1920 - ch, int(1920 * 0.827) - ch // 2))
            sub_cache[text,role] = (x0, y0, bgr_patch, alpha)
        x0, y0, bgr_patch, alpha = sub_cache[text,role]
        ch, cw = bgr_patch.shape[:2]
        roi = bgr[y0 : y0 + ch, x0 : x0 + cw].astype(np.float32)
        bgr[y0 : y0 + ch, x0 : x0 + cw] = (roi * (1.0 - alpha) + bgr_patch * alpha).astype(np.uint8)
        return bgr

    pil_im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_im)
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=7)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (1080 - tw) // 2
    y = int(1920 * 0.827) - th // 2
    draw.text((x, y), text, font=font, fill=(255,255,255) if role else (255, 224, 51), stroke_width=7, stroke_fill=(20, 18, 28))
    return cv2.cvtColor(np.array(pil_im), cv2.COLOR_RGB2BGR)


def load_cinema_serif_font(sz: int = 36, bold: bool = False) -> ImageFont.FreeTypeFont:
    songti = Path("/System/Library/Fonts/Supplemental/Songti.ttc")
    if songti.exists():
        for idx in ([1, 0, 3] if bold else [3, 2, 1]):
            try:
                return ImageFont.truetype(str(songti), sz, index=idx)
            except Exception:
                continue
    return load_zh_font(sz, bold=bold)


def fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    start_sz: int,
    bold: bool,
    max_w: int,
    font_cache: dict[tuple[int, bool], ImageFont.FreeTypeFont],
) -> ImageFont.FreeTypeFont:
    sz = start_sz
    while sz >= 18:
        k = (sz, bold)
        if k not in font_cache:
            font_cache[k] = load_cinema_serif_font(sz, bold=bold)
        f = font_cache[k]
        bb = draw.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 2
    return font_cache[(18, bold)]


_CINEMA_VIG_CACHE: np.ndarray | None = None


def _get_cinema_vignette() -> np.ndarray:
    global _CINEMA_VIG_CACHE
    if _CINEMA_VIG_CACHE is None:
        yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32)
        nx = (xx - 540.0) / 540.0
        ny = (yy - 860.0) / 1060.0
        dist = np.clip(np.sqrt(nx * nx * 0.72 + ny * ny), 0.0, 1.35)
        _CINEMA_VIG_CACHE = np.clip(0.76 + 0.22 * (dist ** 1.6), 0.76, 0.96)[:, :, None]
    return _CINEMA_VIG_CACHE


def render_epilogue_card_bgr(
    base_bgr: np.ndarray,
    ep_local_t: float,
    card_cfg: dict,
    font_cache: dict[tuple[int, bool], ImageFont.FreeTypeFont],
    ep_total_dur: float = 7.0,
) -> np.ndarray:
    """电影真事改编片尾纯字风：彻底去除 PPT 框/胶囊/蓝底，居中宋体逐段淡入 + 胶片暗角 + 尾段黑场淡出。"""
    short_ep = ep_total_dur <= 3.6
    fade_in = min(1.0, max(0.0, ep_local_t / (0.35 if short_ep else 0.55)))
    fade_out = 1.0
    if ep_total_dur - ep_local_t < (0.35 if short_ep else 0.45):
        fade_out = max(0.0, (ep_total_dur - ep_local_t) / (0.35 if short_ep else 0.45))

    zoom = 1.0 + min(0.055, ep_local_t * 0.007)
    zw, zh = int(1080 * zoom), int(1920 * zoom)
    zoomed = cv2.resize(base_bgr, (zw, zh), interpolation=cv2.INTER_LINEAR)
    x_off, y_off = (zw - 1080) // 2, (zh - 1920) // 2
    cropped = zoomed[y_off : y_off + 1920, x_off : x_off + 1080]
    k_blur = max(1, int(round(12 * fade_in)) * 2 + 1)
    if k_blur >= 3:
        cropped = cv2.GaussianBlur(cropped, (k_blur, k_blur), 0)

    vig = _get_cinema_vignette() * fade_in
    dark_bg = np.array([8.0, 10.0, 14.0], dtype=np.float32)
    blended = (cropped.astype(np.float32) * (1.0 - vig) + dark_bg * vig).astype(np.uint8)

    pil_bg = Image.fromarray(cv2.cvtColor(blended, cv2.COLOR_BGR2RGB)).convert("RGBA")
    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx = 540
    max_w = 920
    y_cursor = 300
    sections = card_cfg.get("sections", [])

    for idx, sec in enumerate(sections):
        delay = float(sec.get("delay", (0.04 + idx * 0.12) if short_ep else (0.12 + idx * 0.72)))
        prog = min(1.0, max(0.0, (ep_local_t - delay) / (0.28 if short_ep else 0.50)))
        sa = prog * fade_out
        slide_y = int((1.0 - prog) * 14)
        yy = y_cursor

        if idx > 0 and sa > 0.01:
            draw.line([(cx - 38, yy - 30), (cx + 38, yy - 30)], fill=(214, 184, 130, int(115 * sa)), width=1)

        raw_hdr = re.sub(r"^[▋▍▎▌■▪•\s]+", "", sec.get("header", "")).strip()
        spaced_hdr = " ".join(list(raw_hdr)) if len(raw_hdr) <= 10 else raw_hdr
        if spaced_hdr:
            f_hdr = fit_font(draw, spaced_hdr, 23, False, max_w, font_cache)
            hbb = draw.textbbox((0, 0), spaced_hdr, font=f_hdr)
            hw = hbb[2] - hbb[0]
            if sa > 0.01:
                draw.text((cx - hw // 2, yy + slide_y), spaced_hdr, font=f_hdr, fill=(210, 180, 126, int(235 * sa)))
            yy += 50

        for l_i, item in enumerate(sec.get("lines", [])):
            if isinstance(item, str):
                txt = item
                fsz = (48 if (idx == 0 and l_i == 0) else (36 if l_i == 0 else 26))
                is_bold = (l_i == 0)
                col = (252, 248, 240) if l_i == 0 else (194, 202, 214)
            else:
                txt, fsz, col = item[0], int(item[1]), tuple(item[2])
                is_bold = fsz >= 32
            f_ln = fit_font(draw, txt, fsz, is_bold, max_w, font_cache)
            bb = draw.textbbox((0, 0), txt, font=f_ln)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            if sa > 0.01:
                draw.text((cx - tw // 2 + 1, yy + slide_y + 2), txt, font=f_ln, fill=(0, 0, 0, int(145 * sa)))
                draw.text((cx - tw // 2, yy + slide_y), txt, font=f_ln, fill=(col[0], col[1], col[2], int(252 * sa)))
            yy += max(th + 20, fsz + 20)

        y_cursor = yy + 62

    abox = card_cfg.get("archive_box", [])
    if abox:
        prog_a = min(1.0, max(0.0, (ep_local_t - (0.32 if short_ep else 1.85)) / (0.28 if short_ep else 0.50)))
        ba = prog_a * fade_out
        if ba > 0.01:
            yy = min(y_cursor - 12, 1420)
            draw.line([(cx - 38, yy - 24), (cx + 38, yy - 24)], fill=(214, 184, 130, int(95 * ba)), width=1)
            f_b0 = fit_font(draw, abox[0], 24, False, max_w, font_cache)
            bb0 = draw.textbbox((0, 0), abox[0], font=f_b0)
            draw.text((cx - (bb0[2] - bb0[0]) // 2, yy), abox[0], font=f_b0, fill=(184, 196, 212, int(235 * ba)))

            if len(abox)>1:
                f_b1=fit_font(draw,abox[1],25,False,max_w,font_cache)
                draw.text((cx,yy+68),abox[1],anchor='mm',font=f_b1,fill=(218,199,163,int(235*ba)))
    comp = Image.alpha_composite(pil_bg, overlay).convert("RGB")
    out_bgr = cv2.cvtColor(np.array(comp), cv2.COLOR_RGB2BGR)
    if fade_out < 1.0:
        out_bgr = (out_bgr.astype(np.float32) * (0.15 + 0.85 * fade_out)).astype(np.uint8)
    return out_bgr


def measure_motion(mp4_path: Path) -> float:
    cap = cv2.VideoCapture(str(mp4_path))
    diffs, prev = [], None
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, (180, 320)), cv2.COLOR_BGR2GRAY)
        if prev is not None:
            diffs.append(float(np.mean(cv2.absdiff(g, prev))))
        prev = g
    cap.release()
    return round(float(np.mean(diffs)) if diffs else 0.0, 2)


@contextmanager
def legacy_encoder(cmd):
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL) as proc:
        yield lambda i, frame: proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise RuntimeError("ffmpeg encode failed")


def main() -> None:
    ap = argparse.ArgumentParser(description="ZelvaStudio 级反转短片通用模板制片器")
    ap.add_argument("--manifest", required=True, help="故事 manifest.json 路径")
    ap.add_argument("--pilot-clips", type=int, default=0, help="若 >0 则仅生成前 N 段开头小样")
    ap.add_argument("--push-feishu", action="store_true", help="完成后直推飞书")
    ap.add_argument("--flow-only", action="store_true", help="先取原片，核听原声后用 --offline 合成")
    ap.add_argument("--audio-only", action="store_true")
    ap.add_argument("--offline", action="store_true", help="仅复用现有 Flow，不发起生成")
    args = ap.parse_args()

    m_path = Path(args.manifest).resolve()
    if (m_path.parent/'blocked.json').exists():
        raise RuntimeError('受阻任务须核查原始异常，禁止自动重试或切换旧版')
    current = m_path.parent / "editions/chat_b/manifest.json"
    if not current.is_file():
        current = m_path.parent / "editions/light_v2/manifest.json"
    if m_path.name == "manifest.json" and current.is_file() and not (m_path.parent/"carbon_original.json").exists():
        m_path = current.resolve()
        print("使用当前第 2 版", m_path, flush=True)
    proj_dir = m_path.parent
    manifest = json.loads(m_path.read_text(encoding="utf-8"))
    segments = manifest["segments"]
    epilogue_cfg = manifest.get("epilogue_card") if args.pilot_clips == 0 else None
    if args.pilot_clips > 0:
        segments = segments[: args.pilot_clips]

    audio_dir = proj_dir / "audio"
    clips_dir = proj_dir / "flow_clips"
    out_dir = proj_dir / "output"
    for d in (audio_dir, clips_dir, out_dir):
        d.mkdir(parents=True, exist_ok=True)

    tag = f"pilot_{len(segments)}" if args.pilot_clips > 0 else "full"
    locked=carbon.active(manifest)
    if locked:
        carbon.freeze(manifest,proj_dir)
        light_audio.check(manifest)
        if args.push_feishu: raise ValueError('仅由 03 审核、04 包装后发送')
    if args.flow_only and (args.audio_only or args.offline):
        raise ValueError('取片模式不能与试听或离线合成同时使用')
    def acquire():
        clip_plan=[(seg["id"],0,0,(proj_dir/seg["start_frame"]).resolve(),seg["flow_prompt"]) for seg in segments]
        # 调用 Google Flow 生成真动态视频
        need = [it for it in clip_plan if not ((clips_dir / f"clip_{it[0]:02d}.mp4").exists() and (clips_dir / f"clip_{it[0]:02d}.mp4").stat().st_size > 100_000)]
        if need and args.offline:
            raise RuntimeError(f"仅复用模式缺镜头 {[x[0] for x in need]}")
        if need:
            from concurrent.futures import ThreadPoolExecutor
            futures = []
            with ThreadPoolExecutor(max_workers=2) as pool:
                with comic_flow_client.open_flow_session() as page:
                    for idx, (sid, _, _, img_p, prompt) in enumerate(need):
                        cache_raw, generated = comic_flow_client.generate_raw_clip_in_page(
                            page,
                            img_p,
                            prompt,
                            variant=f"{manifest['slug']}_c{sid:02d}",
                        )
                        futures.append(
                            pool.submit(
                                comic_flow_client.normalize_to_1080p25,
                                cache_raw,
                                clips_dir / f"clip_{sid:02d}.mp4",
                            )
                        )
                        if generated and idx < len(need) - 1:
                            time.sleep(1.5)
                for fut in futures:
                    fut.result()

    if args.flow_only:
        acquire()
        return
    if locked and not (args.offline or args.audio_only):
        raise ValueError('请先 --flow-only，核听并标注对白后 --offline 合成')
    # A pre-listen must not overwrite the metadata of an already rendered movie.
    if args.audio_only and (out_dir / f"{manifest['slug']}_{tag}.mp4").exists():
        out_dir = proj_dir / "prelisten"
        audio_dir = out_dir / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
    use_g39 = locked and tag == 'full' and not args.audio_only
    if use_g39:
        import g39_profile, g39_render
        display = g39_profile.display(manifest, proj_dir)
        card_layer = g39_render.lettering(display)
    words, bounds = light_audio.render(manifest, segments, epilogue_cfg, audio_dir, out_dir, tag, m_path)
    if args.audio_only:
        return
    mixed_aac = out_dir / f"mixed_{tag}.m4a"
    plan = [(seg["id"],bounds[i],bounds[i+1],(proj_dir/seg["start_frame"]).resolve(),seg["flow_prompt"]) for i,seg in enumerate(segments)]
    ep_visual_start = bounds[-2] if epilogue_cfg else None
    total_dur = bounds[-1]
    acquire()
    mix=json.loads((out_dir/f'mix_{tag}.json').read_text())
    if locked and epilogue_cfg:
        carbon.verify(manifest,proj_dir,mix,words,beats)
    originals={r['shot']:r for r in mix['takes'] if carbon.original(r)}
    hook_n = int(manifest.get("hook_shots", 0))
    hook_lines = manifest.get("hook_lines")
    if not hook_lines and hook_n == 2 and len(segments) >= 2:
        hook_lines = [segments[0]["narration"].strip().rstrip("，, "), segments[1]["narration"].strip()]
    hook_end_t = bounds[min(len(segments), max(1, hook_n))] - 0.04 if (hook_lines and len(bounds) > max(1, hook_n)) else 0.0
    hook_font = load_zh_font(62, bold=True)

    def draw_hook_banner(bgr: np.ndarray, lines: list[str]) -> np.ndarray:
        key_m = ("\n".join(lines), True)
        if key_m not in sub_cache:
            dummy = Image.new("RGBA", (1080, 320), (0, 0, 0, 0))
            d = ImageDraw.Draw(dummy)
            use_f = hook_font
            for sz_try in (62, 56, 50, 44):
                cand_f = load_zh_font(sz_try, bold=True)
                if max(d.textbbox((0, 0), ln, font=cand_f, stroke_width=7)[2] for ln in lines) <= 1010:
                    use_f = cand_f
                    break
            bbs = [d.textbbox((0, 0), ln, font=use_f, stroke_width=7) for ln in lines]
            widths = [bb[2] - bb[0] for bb in bbs]
            heights = [bb[3] - bb[1] for bb in bbs]
            gap_y, pad = 18, 20
            cw = min(1080, max(widths) + pad * 2)
            ch = sum(heights) + gap_y * (len(lines) - 1) + pad * 2
            patch = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            cy = pad
            for ln, bb, lw, lh in zip(lines, bbs, widths, heights):
                pd.text(((cw - lw) // 2 - bb[0], cy - bb[1]), ln, font=use_f, fill=(255, 224, 51, 255), stroke_width=7, stroke_fill=(18, 16, 26, 255))
                cy += lh + gap_y
            arr = np.array(patch)
            bgr_patch = arr[:, :, 2::-1].astype(np.float32)
            alpha = (arr[:, :, 3:4].astype(np.float32)) / 255.0
            x0 = max(0, (1080 - cw) // 2)
            y0 = max(0, min(1920 - ch, int(1920 * 0.815) - ch // 2))
            sub_cache[key_m] = (x0, y0, bgr_patch, alpha)
        x0, y0, bgr_patch, alpha = sub_cache[key_m]
        ch, cw = bgr_patch.shape[:2]
        roi = bgr[y0 : y0 + ch, x0 : x0 + cw].astype(np.float32)
        bgr[y0 : y0 + ch, x0 : x0 + cw] = (roi * (1.0 - alpha) + bgr_patch * alpha).astype(np.uint8)
        return bgr

    def subtitled(raw,t):
        if hook_lines and 0.0 <= t < hook_end_t:
            return draw_hook_banner(raw, hook_lines)
        row=next((w for w in words if w['start']<=t<w['end']),None)
        return draw_sub_bgr(raw,row['word'],font,sub_cache,row.get('role',False)) if row else raw
    frame_rates={}
    motion_scores = {}
    fps_out = 24
    total_frames = int(round(total_dur * fps_out))
    font = load_zh_font(72, bold=True)
    font_cache: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}
    sub_cache: dict[tuple[str,bool], tuple[int, int, np.ndarray, np.ndarray]] = {}
    out_mp4 = out_dir / f"{manifest['slug']}_{tag}.mp4"
    target_kbps = min(1750, max(900, int((23.5 * 8192) / max(total_dur, 10.0)) - 165))

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", "1080x1920", "-pix_fmt", "bgr24", "-r", str(fps_out), "-i", "-",
        "-i", str(mixed_aac), "-t", f"{total_dur:.2f}",
        "-c:v", "libx264", "-b:v", f"{target_kbps}k", "-maxrate", f"{int(target_kbps*1.18)}k", "-bufsize", f"{target_kbps*2}k",
        "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out_mp4),
    ]
    if use_g39:
        card_start = g39_profile.cuts(bounds)[2]
        encoder = g39_render.encode(out_mp4, mixed_aac, bounds, display)
    else:
        encoder = legacy_encoder(cmd)

    def load_clip(sid: int) -> list[np.ndarray]:
        cap = cv2.VideoCapture(str(clips_dir / f"clip_{sid:02d}.mp4"))
        frame_rates[sid]=cap.get(cv2.CAP_PROP_FPS) or 25.
        arr = []
        prev, diffs = None, []
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            arr.append(fr)
            small=cv2.cvtColor(cv2.resize(fr,(180,320)),cv2.COLOR_BGR2GRAY)
            if prev is not None:
                diffs.append(float(np.mean(cv2.absdiff(small,prev))))
            prev=small
        cap.release()
        motion_scores[sid]=round(float(np.mean(diffs)) if diffs else 0.,2)
        return arr

    cur_id, cur_frames = -1, []
    last_clip_frames = []
    qa_thumbs, sampled = [], set()
    ep_sampled = False

    with encoder as write_frame:
        for f_idx in range(total_frames):
            t = f_idx / fps_out
            if ep_visual_start is not None and epilogue_cfg and t >= ep_visual_start:
                if not last_clip_frames:
                    last_clip_frames = cur_frames
                ep_lt = t - ep_visual_start
                ping_idx = max(0, min(len(last_clip_frames) - 1, len(last_clip_frames) - 1 - abs((int(ep_lt * 16) % 120) - 60)))
                ep_dur_actual = max(1.8, total_dur - ep_visual_start)
                if use_g39:
                    frame = g39_render.card(last_clip_frames[ping_idx], card_layer,
                                            f_idx-card_start, total_frames-card_start)
                else:
                    raw_frame = render_epilogue_card_bgr(cv2.resize(last_clip_frames[ping_idx], (1080, 1920)), ep_lt, epilogue_cfg, font_cache, ep_total_dur=ep_dur_actual)
                    frame = subtitled(raw_frame,t)
                if (not ep_sampled) and ep_lt >= min(2.5, ep_dur_actual * 0.5):
                    ep_sampled = True
                    qa_thumbs.append(("EPILOGUE (真实出处)", frame.copy()))
            else:
                chosen = plan[-1]
                for item in plan:
                    if item[1] <= t < item[2]:
                        chosen = item
                        break
                sid, s0, s1, _, _ = chosen
                if sid != cur_id:
                    cur_frames.clear()
                    cur_frames = load_clip(sid)
                    if not cur_frames:
                        raise ValueError(f"镜头 {sid} 视频解码失败")
                    cur_id = sid
                seg_dur = max(0.05, s1 - s0)
                lt = max(0.0, t - s0)
                raw_dur = len(cur_frames) / 25.0
                src_i = min(len(cur_frames) - 1, int(lt * 25.0) if seg_dur <= raw_dur else int((lt / seg_dur) * (len(cur_frames) - 1)))
                if segments[sid-1].get('fit_clip'):
                    src_i=min(len(cur_frames)-1,int(lt*len(cur_frames)/seg_dur))
                if sid in originals:
                    take=originals[sid]
                    a,z=take['clip']
                    fps=frame_rates[sid]
                    # Keep the source performance at 1x. Fit only the lead-in and tail.
                    if t<take['at']:
                        local=np.interp(t,[s0,take['at']],[max(0,a-(take['at']-s0)),a])
                    elif t<take['end']:
                        local=a+t-take['at']
                    else:
                        local=np.interp(t,[take['end'],s1],[z,min(len(cur_frames)/fps,z+s1-take['end'])])
                    src_i=min(len(cur_frames)-1,int(local*fps))
                frame = subtitled(cv2.resize(cur_frames[src_i], (1080, 1920)),t)
                if sid not in sampled and (lt / seg_dur) >= 0.5:
                    sampled.add(sid)
                    qa_thumbs.append((f"S{sid:02d} (mot={motion_scores[sid]})", frame.copy()))

            write_frame(f_idx, frame)

    cols = min(4 if len(qa_thumbs) == 16 else 5, max(1, len(qa_thumbs)))
    rows = (len(qa_thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 216, rows * 384), (14, 16, 26))
    sdraw = ImageDraw.Draw(sheet)
    for i, (lbl, bgr) in enumerate(qa_thumbs):
        r, c = divmod(i, cols)
        x0, y0 = c * 216, r * 384
        sheet.paste(Image.fromarray(cv2.cvtColor(cv2.resize(bgr, (216, 384)), cv2.COLOR_BGR2RGB)), (x0, y0))
        sdraw.rectangle([x0 + 4, y0 + 4, x0 + 198, y0 + 26], fill=(0, 0, 0))
        sdraw.text((x0 + 8, y0 + 8), lbl, fill=(120, 255, 160))
    qa_path = out_dir / f"{manifest['slug']}_{tag}_qa.jpg"
    sheet.save(qa_path, quality=92)
    print(f"[DONE] {out_mp4} ({out_mp4.stat().st_size/1024/1024:.2f}MB) | motions={motion_scores}")

    log_path = out_dir / f"mix_{tag}.json"
    record = json.loads(log_path.read_text())
    if digest(m_path) != record["manifest_sha256"]:
        raise RuntimeError("合成期间台词有变动，需重新合成")
    record.update(motions=motion_scores,video_sha256=digest(out_mp4))
    if use_g39:
        record['visual_quality'] = write_frame.report
        g39_profile.verify(proj_dir, manifest, out_mp4, record)
    log_path.write_text(json.dumps(record,ensure_ascii=False,indent=2))
    if args.push_feishu:
        with dh_feishu.FeishuBot(bot_hint="home-antigravity") as bot:
            bot.send_image(qa_path, caption=f"🎬 《{manifest['title']}》({tag}) 质检总览 | 光流均值: {motion_scores}")
            bot.send_video(out_mp4, caption=f"🎥 《{manifest['title']}》({tag}) {total_dur:.1f}s 1080P 成片")


if __name__ == "__main__":
    main()
