"""
Google Flow (/animate, Omni 1.2 Flash, 8s 9:16 竖屏真动态) 适配驱动器 (comic_flow_client.py)
兼容最新中文化 Google Flow 菜单 ("/animate 根据起始帧和结束帧生成动画")，
复用本机专用登录态 ~/Library/Application Support/DigitalHumanFlow 与缓存锁机制，不改动原数字人工作台代码。
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from playwright.sync_api import sync_playwright, Error as BrowserError

PROFILE = Path.home() / "Library/Application Support/DigitalHumanFlow"
PROJECT = "https://flow.google.com/project/<YOUR_FLOW_PROJECT_ID>"
MODEL = "Omni 1.2 Flash"
COST = 24
STAGING_FLOW = Path("/Users/mario/comic/.flow_cache")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


class ComicFlowError(RuntimeError):
    pass


def button(p, name: str):
    return p.get_by_role("button", name=name, exact=True)


def probe_meta(mp4: Path) -> dict:
    out = subprocess.check_output(
        [
            FFPROBE, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height:format=duration",
            "-of", "json",
            str(mp4),
        ],
        text=True,
    )
    d = json.loads(out)
    st = d["streams"][0]
    return {
        "width": int(st["width"]),
        "height": int(st["height"]),
        "duration": float(d["format"]["duration"]),
    }


@contextmanager
def open_flow_session():
    """跨 Session 进程级互斥锁：多 Session 并行出片时自动排队复用 DigitalHumanFlow 浏览器，杜绝 Chrome SingletonLock 冲突与并发风控。"""
    STAGING_FLOW.mkdir(parents=True, exist_ok=True)
    lock_path = STAGING_FLOW / "flow_browser.lock"
    with open(lock_path, "w") as lock_f:
        print(f"[FLOW LOCK] Requesting exclusive Chrome lock ({lock_path})...", flush=True)
        fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
        print("[FLOW LOCK] Lock acquired! Launching DigitalHumanFlow session...", flush=True)
        try:
            with sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(
                    str(PROFILE),
                    channel="chrome",
                    ignore_default_args=["--use-mock-keychain", "--password-store=basic"],
                    headless=False,
                    accept_downloads=True,
                    locale="zh-CN",
                    viewport={"width": 1400, "height": 950},
                )
                try:
                    p = ctx.pages[0] if ctx.pages else ctx.new_page()
                    p.set_default_timeout(12000)
                    p.goto(PROJECT, wait_until="domcontentloaded", timeout=60000)
                    ready = p.get_by_role("link", name="所有媒体", exact=True).or_(
                        p.get_by_role("button", name="所有媒体", exact=True)
                    )
                    gate = p.get_by_text("使用 Google Flow 创建", exact=True).first
                    ready.or_(gate).or_(button(p, "开始使用")).first.wait_for(timeout=30000)
                    if gate.is_visible():
                        raise ComicFlowError("专用浏览器未登录 Google Flow")
                    if button(p, "开始使用").is_visible():
                        button(p, "开始使用").click()
                    p.wait_for_timeout(1200)
                    yield p
                finally:
                    ctx.close()
                    time.sleep(2.5)
        finally:
            fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)
            print("[FLOW LOCK] Released Chrome lock.", flush=True)


def check_balance(p) -> int:
    button(p, "设置").click()
    dlg = p.get_by_role("dialog", name="设置")
    dlg.get_by_text(re.compile(r"Google Flow 点数")).first.wait_for()
    text = dlg.inner_text()
    button(dlg, "关闭").click()
    m = re.search(r"([0-9,]+)\s*个?\s*Google Flow 点数", text)
    if not m:
        raise ComicFlowError("无法读取 Google Flow 点数余额")
    return int(m[1].replace(",", ""))


def ensure_animate_8s_916(p) -> None:
    # 若尚未处于 /animate 模式（即没有『开始』首帧按钮），则呼出 /animate 菜单
    if not button(p, "开始").is_visible():
        box = p.get_by_role("textbox", name=re.compile("直接撰写提示词"))
        box.click()
        p.wait_for_timeout(300)
        if box.inner_text().strip():
            box.press("Meta+A")
            box.press("Backspace")
        box.press("/")
        p.get_by_role("option", name=re.compile(r"animate|根据起始帧", re.I)).first.click()
        p.wait_for_timeout(600)

    trigger = button(p, "设置触发器")
    trig_txt = (trigger.inner_text() or "") + " " + (trigger.text_content() or "")
    if not all(k in trig_txt for k in (MODEL, "8 秒", "x1", "crop_9_16")):
        trigger.click()
        p.wait_for_timeout(400)
        model_btn = button(p, "选择模型系列")
        if MODEL not in model_btn.inner_text():
            model_btn.click()
            p.get_by_role("menuitem", name=MODEL, exact=True).click()
            p.wait_for_timeout(300)
        for opt in ("9:16", "720p", "x1"):
            radio = p.get_by_role("radio", name=opt, exact=True)
            if radio.count() and not radio.is_checked():
                radio.click()
                p.wait_for_timeout(300)
        slider = p.get_by_role("slider", name="时长")
        if not p.get_by_text("8 秒", exact=True).last.is_visible():
            slider.press("Home")
            for _ in range(5):
                slider.press("ArrowRight")
                p.wait_for_timeout(120)
        p.get_by_role("link", name=f"{COST} 个点数", exact=True).wait_for(timeout=5000)
        model_btn.press("Escape")
        p.wait_for_timeout(350)


def upload_start_frame(p, image_path: Path) -> None:
    # 若上一轮已绑定图片素材，先移除旧首帧或重新进入 /animate
    data = image_path.read_bytes()
    name = "CM-" + hashlib.sha256(data).hexdigest()[:20] + image_path.suffix.lower()

    # 如果当前没有『开始』按钮（比如上一条刚提交完回到普通框），重新激活 /animate
    ensure_animate_8s_916(p)

    button(p, "开始").click()
    button(p, "上传媒体").wait_for(timeout=10000)
    item = p.get_by_role("option", name=name, exact=True)
    p.wait_for_timeout(900)
    if item.count() == 0:
        with p.expect_file_chooser() as chooser:
            button(p, "上传媒体").click()
        chooser.value.set_files(
            {
                "name": name,
                "mimeType": mimetypes.guess_type(name)[0] or "image/jpeg",
                "buffer": data,
            }
        )

    deadline = time.monotonic() + 95
    while time.monotonic() < deadline:
        for label in ("裁剪并保存", "保存裁剪结果", "裁剪并继续"):
            if button(p, label).is_visible():
                button(p, label).click()
        if item.count() and item.first.is_visible() and "正在上传" not in item.first.inner_text():
            item.first.click()
            p.wait_for_timeout(800)
            if button(p, "添加到提示").is_visible() and item.first.get_attribute("aria-selected") == "true":
                button(p, "添加到提示").click()
        if button(p, "图片素材").is_visible() and not button(p, "上传媒体").is_visible() and button(p, "结束").is_visible():
            return
        p.wait_for_timeout(650)
    raise ComicFlowError(f"首帧上传绑定超时: {image_path.name}")


def cards(p):
    return p.locator("flow-grid-tile-container:has(flow-video-tile)")


def snapshot(p):
    return cards(p).evaluate_all(
        """els => els.map(e => {
          const img=e.querySelector('img'), video=e.querySelector('video');
          const src=img?.src || video?.poster || video?.currentSrc || '';
          return [e.getAttribute('aria-label'), src.split('?')[0]];
        })"""
    )


def wait_and_download(p, before: list, target_raw: Path) -> None:
    # 确保在『所有媒体』视图监控最新生成卡片
    all_media = p.get_by_role("link", name="所有媒体", exact=True).or_(
        p.get_by_role("button", name="所有媒体", exact=True)
    )
    if all_media.first.is_visible():
        try:
            all_media.first.click()
        except Exception:
            pass

    deadline = time.monotonic() + 420
    while time.monotonic() < deadline:
        p.wait_for_timeout(3500)
        after = snapshot(p)
        if not after or not after[0][1] or after[0] in before:
            continue
        if "正在处理" in cards(p).first.inner_text():
            continue
        cards(p).first.click(button="right")
        menu = p.get_by_role("menuitem", name="下载", exact=True)
        try:
            menu.wait_for(timeout=5000)
        except BrowserError:
            p.keyboard.press("Escape")
            continue
        with p.expect_download(timeout=120000) as ev:
            menu.click()
            orig = p.get_by_role(
                "menuitem",
                name=re.compile(r"(原始尺寸|原始大小|原始分辨率|720p|Original)", re.I),
            ).first
            orig.wait_for(timeout=8000)
            if re.search(r"点数|积分|credits|upscale|提升", orig.inner_text(), re.I):
                raise ComicFlowError("下载项含额外点数计费，已安全中止")
            orig.click()
        ev.value.save_as(str(target_raw))
        return
    raise ComicFlowError("等待 Google Flow 视频生成超时")


def normalize_to_1080p25(src: Path, dst: Path) -> None:
    meta = probe_meta(src)
    if not (6.5 <= meta["duration"] <= 9.0):
        raise ComicFlowError(f"视频时长异常: {meta}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part.mp4")
    subprocess.run(
        [
            FFMPEG, "-v", "error", "-y",
            "-i", str(src),
            "-map", "0:v:0", "-map", "0:a?",
            "-vf", "scale=1080:1920,setsar=1,fps=25",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            str(tmp),
        ],
        check=True,
    )
    os.replace(tmp, dst)


def generate_one_clip_in_page(p, image_path: Path, prompt: str, target_mp4: Path, variant: str = "") -> Path:
    STAGING_FLOW.mkdir(parents=True, exist_ok=True)
    clean_prompt = " ".join(prompt.split())
    key = hashlib.sha256(image_path.read_bytes() + json.dumps([clean_prompt, variant, MODEL]).encode()).hexdigest()
    cache_raw = STAGING_FLOW / f"{key}_raw.mp4"

    if not cache_raw.exists():
        # 每次回到主项目页清净状态提交，避免上一轮对话视图干扰卡片快照
        p.goto(PROJECT, wait_until="domcontentloaded", timeout=60000)
        p.get_by_role("link", name="所有媒体", exact=True).or_(
            p.get_by_role("button", name="所有媒体", exact=True)
        ).first.wait_for(timeout=25000)
        p.wait_for_timeout(1200)

        before = snapshot(p)
        ensure_animate_8s_916(p)
        upload_start_frame(p, image_path)

        box = p.get_by_role("textbox", name=re.compile("请描述视频内容|直接撰写提示词")).first
        box.fill(clean_prompt)
        p.wait_for_timeout(500)

        trig = button(p, "设置触发器").text_content() or ""
        if not all(k in trig for k in (MODEL, "8 秒", "x1", "crop_9_16")):
            raise ComicFlowError(f"提交前参数校验未通过: {trig}")
        if not button(p, "开始生成").is_enabled():
            raise ComicFlowError("开始生成按钮未就绪")

        button(p, "开始生成").click()
        tmp_dl = STAGING_FLOW / f"{key}_dl.mp4"
        wait_and_download(p, before, tmp_dl)
        os.replace(tmp_dl, cache_raw)

    normalize_to_1080p25(cache_raw, target_mp4)
    return target_mp4
