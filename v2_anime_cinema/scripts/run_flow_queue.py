#!/usr/bin/env python3
"""
Persistent single-session Google Flow queue runner (run_flow_queue.py).
Processes frames across one or more episode projects in a single Chrome session.
If artwork is still being drawn by parallel subagents, polls gently until all
10 shots per listed project have clips (or idle timeout expires).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "${COMIC_ROOT:-./comic}/scripts")
from comic_flow_client import check_balance, generate_one_clip_in_page, open_flow_session


def next_ready_job(projects: list[Path], failed: set[tuple[str, int]]):
    for proj in projects:
        cfg = json.loads((proj / "episode_config.json").read_text(encoding="utf-8"))
        slug = cfg["slug"]
        for s in cfg["shots"]:
            sid = s["id"]
            if (slug, sid) in failed:
                continue
            frame = proj / "frames" / f"shot_{sid:02d}.png"
            clip = proj / "flow_clips" / f"clip_{sid:02d}.mp4"
            if frame.is_file() and not clip.is_file():
                return proj, slug, s, frame, clip
    return None


def all_done(projects: list[Path], failed: set[tuple[str, int]]) -> bool:
    for proj in projects:
        cfg = json.loads((proj / "episode_config.json").read_text(encoding="utf-8"))
        slug = cfg["slug"]
        for s in cfg["shots"]:
            sid = s["id"]
            if (slug, sid) in failed:
                continue
            if not (proj / "flow_clips" / f"clip_{sid:02d}.mp4").is_file():
                return False
    return True


def main():
    projects = [Path(p) for p in sys.argv[1:]]
    if not projects:
        raise SystemExit("Usage: run_flow_queue.py <proj1> [proj2 ...]")
    for p in projects:
        (p / "flow_clips").mkdir(parents=True, exist_ok=True)

    failed: set[tuple[str, int]] = set()
    idle_waited = 0
    max_idle = 900  # wait up to 15 min for incoming frames

    with open_flow_session() as page:
        print(f"[FLOW-QUEUE] Initial balance: {check_balance(page)}", flush=True)
        while not all_done(projects, failed):
            job = next_ready_job(projects, failed)
            if job is None:
                if idle_waited >= max_idle:
                    print("[FLOW-QUEUE] Idle timeout reached; stopping.", flush=True)
                    break
                time.sleep(5.0)
                idle_waited += 5
                continue

            idle_waited = 0
            proj, slug, shot, frame, clip = job
            sid = shot["id"]
            t0 = time.monotonic()
            print(f"[{slug} S{sid:02d}] Generating {clip.name}...", flush=True)
            try:
                generate_one_clip_in_page(page, frame, shot["flow_prompt"], clip, variant=slug)
                print(f"[{slug} S{sid:02d}] DONE in {time.monotonic() - t0:.1f}s", flush=True)
            except Exception as exc:
                print(f"[{slug} S{sid:02d}] ERROR: {exc}", flush=True)
                failed.add((slug, sid))
            time.sleep(2.0)

        print(f"[FLOW-QUEUE] Final balance: {check_balance(page)} | failed={sorted(failed)}", flush=True)


if __name__ == "__main__":
    main()
