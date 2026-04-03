#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
PPT 翻页自动截图工具

用途：
- 当你在电脑上看视频、会议直播、录播时
- 画面中正在播放 PPT
- 当 PPT 翻页后，工具自动截图保存当前页

实现思路：
1. 定时截取整个屏幕，或指定区域
2. 比较当前帧和上一帧的差异
3. 发现明显变化后，不立刻保存，等待画面稳定
4. 稳定后再保存，避免把翻页动画过程截进去
5. 对重复页做简单去重

适用场景：
- 线上会议
- 培训录播
- 网课视频
- 产品演示视频

依赖：
    pip install mss pillow numpy opencv-python

示例：
    python ppt_page_capture_tool.py
    python ppt_page_capture_tool.py --output captures
    python ppt_page_capture_tool.py --interval 0.8 --min-change 0.06
    python ppt_page_capture_tool.py --monitor 2
    python ppt_page_capture_tool.py --region 100,120,1280,720

停止：
    Ctrl + C
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import cv2
import mss
import numpy as np
from PIL import Image


RUNNING = True


def handle_stop(signum, frame):
    global RUNNING
    RUNNING = False


signal.signal(signal.SIGINT, handle_stop)
signal.signal(signal.SIGTERM, handle_stop)


@dataclass
class Config:
    output_dir: Path
    interval: float = 1.0
    min_change_ratio: float = 0.06
    stable_frames_required: int = 2
    stable_change_threshold: float = 0.015
    dedupe_hash_distance: int = 8
    min_save_gap_seconds: float = 2.0
    monitor_index: int = 1
    region: Optional[Tuple[int, int, int, int]] = None  # left, top, width, height
    debug: bool = False


class PPTPageCapture:
    def __init__(self, config: Config):
        self.config = config
        self.sct = mss.mss()
        self.prev_frame_small: Optional[np.ndarray] = None
        self.prev_saved_hash: Optional[np.ndarray] = None
        self.change_pending = False
        self.stable_count = 0
        self.last_saved_time = 0.0
        self.page_index = 0

        self.output_dir = self.config.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.meta_path = self.output_dir / "capture_log.jsonl"

    def get_capture_area(self) -> dict:
        if self.config.region is not None:
            left, top, width, height = self.config.region
            return {
                "left": left,
                "top": top,
                "width": width,
                "height": height,
            }

        monitors = self.sct.monitors
        if self.config.monitor_index < 1 or self.config.monitor_index >= len(monitors):
            raise ValueError(
                f"monitor 索引无效: {self.config.monitor_index}，当前可用范围为 1 到 {len(monitors) - 1}"
            )
        return monitors[self.config.monitor_index]

    def capture_screen(self) -> np.ndarray:
        area = self.get_capture_area()
        raw = np.array(self.sct.grab(area))
        # BGRA -> BGR
        frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
        return frame

    @staticmethod
    def preprocess_for_compare(frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, (320, 180), interpolation=cv2.INTER_AREA)
        blur = cv2.GaussianBlur(small, (5, 5), 0)
        return blur

    @staticmethod
    def calc_change_ratio(a: np.ndarray, b: np.ndarray) -> float:
        diff = cv2.absdiff(a, b)
        # 二值化后统计变化像素比例
        _, thresh = cv2.threshold(diff, 18, 255, cv2.THRESH_BINARY)
        changed_pixels = np.count_nonzero(thresh)
        total_pixels = thresh.size
        return changed_pixels / float(total_pixels)

    @staticmethod
    def average_hash(frame: np.ndarray, hash_size: int = 8) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        resized = cv2.resize(gray, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
        avg = resized.mean()
        return (resized > avg).astype(np.uint8)

    @staticmethod
    def hash_distance(h1: np.ndarray, h2: np.ndarray) -> int:
        return int(np.count_nonzero(h1 != h2))

    def is_duplicate_page(self, frame: np.ndarray) -> bool:
        current_hash = self.average_hash(frame)
        if self.prev_saved_hash is None:
            self.prev_saved_hash = current_hash
            return False

        dist = self.hash_distance(current_hash, self.prev_saved_hash)
        if dist <= self.config.dedupe_hash_distance:
            return True

        self.prev_saved_hash = current_hash
        return False

    def save_frame(self, frame: np.ndarray, change_ratio: float) -> Optional[Path]:
        now = time.time()
        if now - self.last_saved_time < self.config.min_save_gap_seconds:
            if self.config.debug:
                print("[debug] 与上次保存时间太近，跳过")
            return None

        if self.is_duplicate_page(frame):
            if self.config.debug:
                print("[debug] 检测为重复页，跳过")
            return None

        self.page_index += 1
        self.last_saved_time = now
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"page_{self.page_index:04d}_{timestamp}.png"
        output_path = self.output_dir / file_name

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        Image.fromarray(rgb).save(output_path)

        log = {
            "page_index": self.page_index,
            "file": str(output_path.name),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "change_ratio": round(change_ratio, 6),
            "region": self.config.region,
            "monitor_index": self.config.monitor_index,
        }
        with self.meta_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(log, ensure_ascii=False) + "\n")

        print(f"[saved] 第 {self.page_index} 页 -> {output_path}")
        return output_path

    def run(self) -> None:
        print("=" * 70)
        print("PPT 翻页自动截图工具启动")
        print(f"输出目录: {self.output_dir.resolve()}")
        print(f"截图间隔: {self.config.interval}s")
        print(f"翻页变化阈值: {self.config.min_change_ratio}")
        print(f"稳定阈值: {self.config.stable_change_threshold}")
        print(f"稳定帧数要求: {self.config.stable_frames_required}")
        if self.config.region:
            print(f"截图区域: {self.config.region}")
        else:
            print(f"屏幕编号: {self.config.monitor_index}")
        print("按 Ctrl + C 停止")
        print("=" * 70)

        while RUNNING:
            try:
                frame = self.capture_screen()
                current_small = self.preprocess_for_compare(frame)

                if self.prev_frame_small is None:
                    self.prev_frame_small = current_small
                    time.sleep(self.config.interval)
                    continue

                change_ratio = self.calc_change_ratio(self.prev_frame_small, current_small)

                if self.config.debug:
                    print(f"[debug] change_ratio={change_ratio:.4f}, pending={self.change_pending}, stable_count={self.stable_count}")

                # 阶段 1：检测到明显翻页/切换
                if not self.change_pending and change_ratio >= self.config.min_change_ratio:
                    self.change_pending = True
                    self.stable_count = 0
                    if self.config.debug:
                        print("[debug] 检测到页面变化，进入等待稳定阶段")

                # 阶段 2：变化后等待页面稳定
                elif self.change_pending:
                    if change_ratio <= self.config.stable_change_threshold:
                        self.stable_count += 1
                    else:
                        self.stable_count = 0

                    if self.stable_count >= self.config.stable_frames_required:
                        self.save_frame(frame, change_ratio)
                        self.change_pending = False
                        self.stable_count = 0

                self.prev_frame_small = current_small
                time.sleep(self.config.interval)

            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"[error] {e}")
                time.sleep(self.config.interval)

        print("工具已停止。")


def parse_region(region_str: str) -> Tuple[int, int, int, int]:
    try:
        parts = [int(x.strip()) for x in region_str.split(",")]
        if len(parts) != 4:
            raise ValueError
        left, top, width, height = parts
        if width <= 0 or height <= 0:
            raise ValueError
        return left, top, width, height
    except Exception as e:
        raise argparse.ArgumentTypeError(
            "--region 格式必须是 left,top,width,height，例如 100,100,1280,720"
        ) from e


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PPT 翻页自动截图工具")
    parser.add_argument("--output", default="captures", help="输出目录，默认 captures")
    parser.add_argument("--interval", type=float, default=1.0, help="截图间隔秒数，默认 1.0")
    parser.add_argument(
        "--min-change",
        type=float,
        default=0.06,
        help="识别翻页的变化阈值，默认 0.06，越小越敏感",
    )
    parser.add_argument(
        "--stable-threshold",
        type=float,
        default=0.015,
        help="判断画面已稳定的阈值，默认 0.015",
    )
    parser.add_argument(
        "--stable-frames",
        type=int,
        default=2,
        help="连续多少帧稳定后才保存，默认 2",
    )
    parser.add_argument(
        "--dedupe-hash-distance",
        type=int,
        default=8,
        help="去重哈希距离，越小越严格，默认 8",
    )
    parser.add_argument(
        "--min-save-gap",
        type=float,
        default=2.0,
        help="两次保存的最小间隔秒数，默认 2.0",
    )
    parser.add_argument("--monitor", type=int, default=1, help="显示器编号，默认 1")
    parser.add_argument(
        "--region",
        type=parse_region,
        default=None,
        help="只截取指定区域：left,top,width,height",
    )
    parser.add_argument("--debug", action="store_true", help="打印调试日志")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    config = Config(
        output_dir=Path(args.output),
        interval=args.interval,
        min_change_ratio=args.min_change,
        stable_frames_required=args.stable_frames,
        stable_change_threshold=args.stable_threshold,
        dedupe_hash_distance=args.dedupe_hash_distance,
        min_save_gap_seconds=args.min_save_gap,
        monitor_index=args.monitor,
        region=args.region,
        debug=args.debug,
    )

    app = PPTPageCapture(config)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
