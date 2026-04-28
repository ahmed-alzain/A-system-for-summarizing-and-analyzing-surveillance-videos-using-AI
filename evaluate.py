import os
import sys
import json
import glob
from core.evaluator import evaluate_summarization


def main():
    """Run evaluation on video(s) in the results folder."""
    
    videos = glob.glob("Videos/*.mp4") + glob.glob("Videos/*.avi")
    
    if not videos:
        print("No videos found in Videos/")
        return
    
    print(f"\n{'='*60}")
    print("EVALUATION MODULE")
    print(f"{'='*60}")
    print(f"Found {len(videos)} video(s)")
    
    for video_path in videos:
        video_name = os.path.splitext(os.path.basename(video_path))[0]
        summary_path = f"results/{video_name}/summary.mp4"
        output_path = f"results/{video_name}/evaluation.json"
        
        os.makedirs(f"results/{video_name}", exist_ok=True)
        
        if not os.path.exists(summary_path):
            print(f"\nSkipping {video_name}: no summary found")
            continue
        
        print(f"\nEvaluating: {video_name}")
        
        evaluate_summarization(video_path, summary_path, output_path)
    
    print(f"\n{'='*60}")
    print("EVALUATION COMPLETE")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()