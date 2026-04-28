import cv2
import numpy as np
import os
import json


class VideoEvaluator:
    """Evaluate video summarization quality."""
    
    def __init__(self, min_motion_percent=0.1):
        self.min_motion_percent = min_motion_percent
        self.bg = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=16, detectShadows=True)
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    
    def get_video_info(self, video_path):
        """Get video metadata."""
        if not os.path.exists(video_path):
            return None
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return None
        
        info = {
            "path": video_path,
            "fps": cap.get(cv2.CAP_PROP_FPS),
            "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "duration": cap.get(cv2.CAP_PROP_FRAME_COUNT) / max(cap.get(cv2.CAP_PROP_FPS), 1)
        }
        cap.release()
        return info
    
    def detect_motion_segments(self, video_path, min_duration_sec=2.0, merge_gap_sec=1.5):
        """Detect motion segments in video."""
        if not os.path.exists(video_path):
            return []
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return []
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        min_frames = int(min_duration_sec * fps)
        merge_gap = int(merge_gap_sec * fps)
        
        motion_frames = []
        
        for frame_idx in range(total_frames):
            ret, frame = cap.read()
            if not ret:
                break
            
            fg = self.bg.apply(frame)
            _, mask = cv2.threshold(fg, 250, 255, cv2.THRESH_BINARY)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
            
            changed = np.count_nonzero(mask)
            percent = (changed / mask.size) * 100
            
            if percent >= self.min_motion_percent * 0.5:
                motion_frames.append({
                    "frame": frame_idx,
                    "time": frame_idx / fps if fps > 0 else 0,
                    "percent": percent
                })
        
        cap.release()
        
        if not motion_frames:
            return []
        
        segments = []
        seg_start = motion_frames[0]["frame"]
        seg_end = motion_frames[0]["frame"]
        
        for i in range(1, len(motion_frames)):
            gap = motion_frames[i]["frame"] - motion_frames[i-1]["frame"]
            
            if gap <= merge_gap:
                seg_end = motion_frames[i]["frame"]
            else:
                if seg_end - seg_start + 1 >= min_frames:
                    segments.append({
                        "start_frame": seg_start,
                        "end_frame": seg_end,
                        "start_time": round(seg_start / fps, 3),
                        "end_time": round(seg_end / fps, 3),
                        "duration": round((seg_end - seg_start + 1) / fps, 3)
                    })
                seg_start = motion_frames[i]["frame"]
                seg_end = motion_frames[i]["frame"]
        
        if seg_end - seg_start + 1 >= min_frames:
            segments.append({
                "start_frame": seg_start,
                "end_frame": seg_end,
                "start_time": round(seg_start / fps, 3),
                "end_time": round(seg_end / fps, 3),
                "duration": round((seg_end - seg_start + 1) / fps, 3)
            })
        
        return segments
    
    def match_events(self, original_events, summary_events, tolerance_sec=1.0):
        """Match events between original and summary."""
        matched = []
        missed = []
        
        for orig in original_events:
            best_match = None
            best_overlap = 0
            
            for summ in summary_events:
                overlap_start = max(orig["start_time"], summ["start_time"])
                overlap_end = min(orig["end_time"], summ["end_time"])
                
                if overlap_end > overlap_start:
                    overlap = overlap_end - overlap_start
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_match = summ
            
            if best_match and best_overlap >= tolerance_sec:
                matched.append({
                    "original": orig,
                    "summary": best_match,
                    "overlap": round(best_overlap, 3)
                })
            else:
                missed.append(orig)
        
        return matched, missed
    
    def evaluate(self, original_path, summary_path):
        """Run complete evaluation."""
        print(f"\n{'='*60}")
        print("VIDEO SUMMARIZATION EVALUATION")
        print(f"{'='*60}")
        
        original_info = self.get_video_info(original_path)
        summary_info = self.get_video_info(summary_path)
        
        if not original_info:
            return {"error": "Original video not found"}
        
        if not summary_info:
            return {"error": "Summary video not found"}
        
        print(f"\nOriginal: {original_info['duration']:.1f}s ({original_info['frame_count']} frames)")
        print(f"Summary: {summary_info['duration']:.1f}s ({summary_info['frame_count']} frames)")
        
        print(f"\nDetecting events in original...")
        original_events = self.detect_motion_segments(original_path)
        print(f"Found {len(original_events)} events")
        
        print(f"Detecting events in summary...")
        summary_events = self.detect_motion_segments(summary_path)
        print(f"Found {len(summary_events)} events")
        
        matched, missed = self.match_events(original_events, summary_events)
        
        compression_ratio = summary_info['duration'] / original_info['duration'] if original_info['duration'] > 0 else 0
        reduction_pct = (1 - compression_ratio) * 100
        
        report = {
            "original_duration": round(original_info['duration'], 2),
            "summary_duration": round(summary_info['duration'], 2),
            "compression_ratio": round(compression_ratio, 3),
            "reduction_percentage": round(reduction_pct, 2),
            "total_events_original": len(original_events),
            "events_in_summary": len(summary_events),
            "events_matched": len(matched),
            "missed_events": len(missed),
            "is_loss_detected": len(missed) > 0,
            "missed_event_times": [m["start_time"] for m in missed]
        }
        
        print(f"\n{'='*60}")
        print("EVALUATION RESULTS")
        print(f"{'='*60}")
        print(f"Original duration:    {report['original_duration']:.1f}s")
        print(f"Summary duration:    {report['summary_duration']:.1f}s")
        print(f"Compression ratio:   {report['compression_ratio']:.1%}")
        print(f"Reduction:          {report['reduction_percentage']:.1f}%")
        print(f"Events (original):  {report['total_events_original']}")
        print(f"Events (summary):   {report['events_in_summary']}")
        print(f"Matched events:      {report['events_matched']}")
        print(f"Missed events:       {report['missed_events']}")
        print(f"Loss detected:      {'YES' if report['is_loss_detected'] else 'NO'}")
        print(f"{'='*60}")
        
        return report


def evaluate_summarization(original_path, summary_path, output_path=None):
    """Convenience function for evaluation."""
    evaluator = VideoEvaluator()
    report = evaluator.evaluate(original_path, summary_path)
    
    if output_path and "error" not in report:
        with open(output_path, "w") as f:
            json.dump(report, f, indent=2)
        print(f"\nReport saved to: {output_path}")
    
    return report


if __name__ == "__main__":
    import sys
    import glob
    
    videos = glob.glob("Videos/*.mp4")
    if not videos:
        print("No videos found in Videos/")
        sys.exit(1)
    
    video_name = os.path.splitext(os.path.basename(videos[0]))[0]
    original = f"Videos/{video_name}.mp4"
    summary = f"results/{video_name}/summary.mp4"
    
    if not os.path.exists(summary):
        print(f"Summary not found: {summary}")
        print("Run main.py first to generate summary")
        sys.exit(1)
    
    output = f"results/{video_name}/evaluation.json"
    evaluate_summarization(original, summary, output)