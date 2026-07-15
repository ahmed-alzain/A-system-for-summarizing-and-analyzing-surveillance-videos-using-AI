#!/usr/bin/env python3
# -*- coding:utf-8 -*-
# Copyright (c) 2014-2021 Megvii Inc. All rights reserved.

import cv2


class LiveDisplay:
    def __init__(self, title="ByteTrack", width=1280, height=720):
        self.title = title
        self.width = width
        self.height = height
        self._window_created = False

    def _ensure_window(self, frame_w=None, frame_h=None):
        if not self._window_created:
            w = self.width
            h = self.height
            if frame_w is not None and frame_h is not None:
                if frame_w < w and frame_h < h:
                    w, h = frame_w, frame_h
                else:
                    scale = min(w / frame_w, h / frame_h)
                    w = int(frame_w * scale)
                    h = int(frame_h * scale)
            cv2.namedWindow(self.title, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.title, w, h)
            self._window_created = True

    def show(self, frame, delay=1):
        self._ensure_window(*frame.shape[:2][::-1] if frame is not None else None)
        cv2.imshow(self.title, frame)
        key = cv2.waitKey(delay) & 0xFF
        if key == ord('q') or key == 27:
            return False
        try:
            if cv2.getWindowProperty(self.title, cv2.WND_PROP_VISIBLE) < 1:
                return False
        except cv2.error:
            return False
        return True

    def close(self):
        if self._window_created:
            cv2.destroyWindow(self.title)
            self._window_created = False
