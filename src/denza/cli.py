import argparse
import json
import os
import sys
from pathlib import Path

from .pipeline import handle_control, listen_telegram, load_queue, run_pipeline, sync_dashboard


def _live_segment_index(path, fallback):
    import re
    match = re.search(r"(\d+)", Path(path).stem)
    return int(match.group(1)) if match else fallback



def main(argv=None):
    parser = argparse.ArgumentParser(prog="denza", description="Denza AI — Zero-subscription reel studio")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Research, write, QC and render reels")
    p_run.add_argument("--count", type=int, default=1)
    p_run.add_argument("--topic", type=str, default="")
    p_run.add_argument("--mode", type=str, default="", choices=["", "approve", "auto"])
    p_run.add_argument("--force", action="store_true")

    p_ctl = sub.add_parser("control", help="Approve / reject / regenerate a job")
    p_ctl.add_argument("--action", type=str, default="")
    p_ctl.add_argument("--job-id", type=str, default="")
    p_ctl.add_argument("--payload", type=str, default="")

    sub.add_parser("listen", help="Process pending Telegram commands/callbacks")
    p_video = sub.add_parser("process-video", help="Process a local long video into review clips")
    p_video.add_argument("--input", required=True)
    p_video.add_argument("--output", default="output/clips")
    p_video.add_argument("--max-clips", type=int, default=5)
    p_video.add_argument("--min-seconds", type=float, default=20)
    p_video.add_argument("--max-seconds", type=float, default=60)
    p_video.add_argument("--language", default="")

    p_carousel = sub.add_parser("create-carousel", help="Create a source-grounded six-slide carousel")
    p_carousel.add_argument("--topic", required=True)
    p_carousel.add_argument("--source-url", default="")
    p_carousel.add_argument("--source-summary", default="")
    p_carousel.add_argument("--output", default="output/carousels")

    p_live = sub.add_parser("capture-live", help="Capture an authorized HLS live stream for a bounded duration")
    p_live.add_argument("--url", required=True)
    p_live.add_argument("--output", default="worker-input/live-capture.mp4")
    p_live.add_argument("--seconds", type=int, default=300)

    p_live_segments = sub.add_parser("capture-live-segments", help="Capture an authorized HLS stream into rolling MP4 segments")
    p_live_segments.add_argument("--url", required=True)
    p_live_segments.add_argument("--output", default="worker-input/live-segments")
    p_live_segments.add_argument("--seconds", type=int, default=300)
    p_live_segments.add_argument("--segment-seconds", type=int, default=60)

    p_live_process = sub.add_parser("run-live-processing", help="Capture HLS and process completed segments while capture continues")
    p_live_process.add_argument("--url", required=True)
    p_live_process.add_argument("--job-id", default="")
    p_live_process.add_argument("--input-dir", default="worker-input/live-segments")
    p_live_process.add_argument("--output", default="output/clips")
    p_live_process.add_argument("--seconds", type=int, default=300)
    p_live_process.add_argument("--segment-seconds", type=int, default=60)
    p_live_process.add_argument("--max-clips", type=int, default=5)
    p_live_process.add_argument("--language", default="")

    p_resume = sub.add_parser("resume-live-processing", help="Resume processing from a restored live-worker artifact")
    p_resume.add_argument("--job-id", default="")
    p_resume.add_argument("--input-dir", default="worker-input/live-segments")
    p_resume.add_argument("--output", default="output/clips")
    p_resume.add_argument("--max-clips", type=int, default=5)
    p_resume.add_argument("--language", default="")

    p_process_segments = sub.add_parser("process-live-segments", help="Rank clips across rolling live segments")
    p_process_segments.add_argument("--input-dir", default="worker-input/live-segments")
    p_process_segments.add_argument("--output", default="output/clips")
    p_process_segments.add_argument("--max-clips", type=int, default=5)
    p_process_segments.add_argument("--language", default="")

    p_status = sub.add_parser("job-status", help="Update a persistent cloud video job record")
    p_status.add_argument("--job-id", required=True)
    p_status.add_argument("--status", required=True, choices=["running", "capturing", "processing", "completed", "failed"])
    p_status.add_argument("--details", default="{}")

    p_validate_source = sub.add_parser("validate-job-source", help="Verify worker source matches the persistent queue record")
    p_validate_source.add_argument("--job-id", required=True)
    p_validate_source.add_argument("--source-url", required=True)
    p_validate_source.add_argument("--source-field", choices=["source_url", "stream_url"], default="source_url")
    p_validate_source.add_argument("--resume-run-id", default="")
    p_validate_source.add_argument("--topic", default="")

    sub.add_parser("sync", help="Rebuild dashboard JSON data")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        jobs = run_pipeline(count=args.count, topic_override=args.topic, mode_override=args.mode, force=args.force)
        print(json.dumps([{"id": j["id"], "status": j["status"], "qc": j.get("qc", {}).get("score")} for j in jobs], ensure_ascii=False, indent=2))
    elif args.cmd == "control":
        action, job_id = args.action, args.job_id
        if args.payload:
            try:
                payload = json.loads(args.payload)
                if payload and isinstance(payload, dict):
                    action = payload.get("action", action)
                    job_id = payload.get("job_id", payload.get("jobId", job_id))
            except Exception as e:
                print("Invalid payload JSON:", e)
                sys.exit(2)
        if not action or not job_id:
            print("control needs --action and --job-id (or --payload JSON)")
            sys.exit(2)
        print(handle_control(action, job_id))
    elif args.cmd == "listen":
        listen_telegram()
        sync_dashboard()
        print("Telegram listener sync complete.")
    elif args.cmd == "process-video":
        from .long_video import create_long_video_clips
        result = create_long_video_clips(args.input, args.output, max_clips=args.max_clips,
            min_clip_seconds=args.min_seconds, max_clip_seconds=args.max_seconds,
            language=args.language or None)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "create-carousel":
        from .carousel import create_carousel
        from .pipeline import load_brain
        try:
            result = create_carousel(args.topic, load_brain(), args.output,
                source_url=args.source_url, source_summary=args.source_summary)
        except Exception as exc:
            print(f"Carousel generation failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "capture-live":
        from .live_capture import capture_hls_stream
        try:
            result = capture_hls_stream(args.url, args.output, args.seconds)
        except Exception as exc:
            print(f"Live capture failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(str(result))
    elif args.cmd == "run-live-processing":
        from .live_capture import capture_hls_segments_incremental
        from .long_video import LongVideoError, finalize_incremental_live_manifest, process_live_segment_incremental
        from .live_checkpoint import completed_result, load_checkpoint, save_completed_segment, save_failed_segment
        checkpoint_path = Path(args.output) / "live-processing-checkpoint.json"
        checkpoint = load_checkpoint(checkpoint_path)
        processed = []
        failures = []
        processing_status_updated = False
        def process_one(path):
            nonlocal processing_status_updated, checkpoint
            if args.job_id and not processing_status_updated:
                from .job_queue import update_job_record
                update_job_record(args.job_id, "processing", os.environ.get("GITHUB_REPOSITORY", ""),
                    os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REF_NAME", "main"))
                processing_status_updated = True
            cached = completed_result(checkpoint, path, args.output)
            if cached is not None:
                processed.append(cached)
                print(f"Skipped already-completed live segment {path.name}", flush=True)
                return
            index = _live_segment_index(path, len(processed) + len(failures))
            last_error = None
            for attempt in range(3):
                try:
                    item = process_live_segment_incremental(path, args.output, index,
                        language=args.language or None)
                    checkpoint = save_completed_segment(checkpoint_path, path, item)
                    processed.append(item)
                    print(f"Processed live segment {path.name} (attempt {attempt + 1})", flush=True)
                    return
                except LongVideoError as exc:
                    last_error = exc
                    checkpoint = save_failed_segment(checkpoint_path, path, str(exc))
                    if attempt < 2:
                        import time
                        time.sleep(2 ** attempt)
            failures.append({"segment": path.name, "error": str(last_error)})
            print(f"Skipped live segment {path.name}: {last_error}", file=sys.stderr, flush=True)
        try:
            files = capture_hls_segments_incremental(args.url, args.input_dir,
                args.seconds, args.segment_seconds, on_segment=process_one)
            result = finalize_incremental_live_manifest(processed, args.output, args.max_clips)
            result["capture_segments"] = len(files)
            result["segment_processing_failures"] = failures
        except Exception as exc:
            print(f"Incremental live processing failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "resume-live-processing":
        from .long_video import LongVideoError, finalize_incremental_live_manifest, process_live_segment_incremental
        from .live_checkpoint import completed_result, load_checkpoint, save_completed_segment, save_failed_segment
        checkpoint_path = Path(args.output) / "live-processing-checkpoint.json"
        checkpoint = load_checkpoint(checkpoint_path)
        processed = []
        failures = []
        try:
            files = sorted(Path(args.input_dir).glob("live_segment_*.mp4"))
            if not files:
                raise RuntimeError("Restored artifact contains no live segments.")
            if args.job_id:
                from .job_queue import update_job_record
                update_job_record(args.job_id, "processing", os.environ.get("GITHUB_REPOSITORY", ""),
                    os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REF_NAME", "main"))
            for path in files:
                cached = completed_result(checkpoint, path, args.output)
                if cached is not None:
                    processed.append(cached)
                    continue
                index = _live_segment_index(path, len(processed) + len(failures))
                last_error = None
                for attempt in range(3):
                    try:
                        item = process_live_segment_incremental(path, args.output, index,
                            language=args.language or None)
                        checkpoint = save_completed_segment(checkpoint_path, path, item)
                        processed.append(item)
                        last_error = None
                        break
                    except LongVideoError as exc:
                        last_error = exc
                        checkpoint = save_failed_segment(checkpoint_path, path, str(exc))
                        if attempt < 2:
                            import time
                            time.sleep(2 ** attempt)
                if last_error is not None:
                    failures.append({"segment": path.name, "error": str(last_error)})
            result = finalize_incremental_live_manifest(processed, args.output, args.max_clips)
            result["capture_segments"] = len(files)
            result["segment_processing_failures"] = failures
        except Exception as exc:
            print(f"Live artifact resume failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "capture-live-segments":
        from .live_capture import capture_hls_segments
        try:
            files = capture_hls_segments(args.url, args.output, args.seconds, args.segment_seconds)
        except Exception as exc:
            print(f"Live segmented capture failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps([str(path) for path in files], ensure_ascii=False, indent=2))
    elif args.cmd == "process-live-segments":
        from .long_video import create_live_segment_clips
        try:
            files = sorted(Path(args.input_dir).glob("live_segment_*.mp4"))
            result = create_live_segment_clips(files, args.output, max_clips=args.max_clips,
                language=args.language or None)
        except Exception as exc:
            print(f"Live segment processing failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "job-status":
        from .job_queue import update_job_record
        try:
            details = json.loads(args.details or "{}")
            record = update_job_record(args.job_id, args.status,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), details if isinstance(details, dict) else {})
        except Exception as exc:
            print(f"Could not update video job status: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(record, ensure_ascii=False, indent=2))
    elif args.cmd == "validate-job-source":
        from .job_queue import validate_job_source
        try:
            record = validate_job_source(args.job_id, args.source_url,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), args.source_field, args.resume_run_id, args.topic)
        except Exception as exc:
            print(f"Could not validate video job source: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"job_id": record["job_id"], "source_valid": True}, ensure_ascii=False))
    elif args.cmd == "sync":
        sync_dashboard()
        print(f"Synced {len(load_queue())} jobs to dashboard data.")


if __name__ == "__main__":
    main()
