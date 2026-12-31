import argparse
import json
import os
import sys

from .pipeline import handle_control, listen_telegram, load_queue, run_pipeline, sync_dashboard
from .carousel import CarouselDraftError, generate_carousel_draft
from .carousel_qc import evaluate_carousel_draft
from .carousel_renderer import render_carousel


def main(argv=None):
    parser = argparse.ArgumentParser(prog="denza", description="Denza AI — Zero-subscription reel studio")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Research, write, QC and render reels")
    p_run.add_argument("--count", type=int, default=1)
    p_run.add_argument("--topic", type=str, default="")
    p_run.add_argument("--mode", type=str, default="", choices=["", "approve", "auto"])
    p_run.add_argument("--force", action="store_true")
    p_run.add_argument("--page-id", type=str, default="", help="Use an isolated saved page style profile")

    p_video = sub.add_parser("process-video", help="Process a local long video into review clips")
    p_video.add_argument("--input", required=True)
    p_video.add_argument("--output", default="output/clips")
    p_video.add_argument("--max-clips", type=int, default=5)
    p_video.add_argument("--min-seconds", type=float, default=20)
    p_video.add_argument("--max-seconds", type=float, default=60)
    p_video.add_argument("--language", default="")

    p_create_job = sub.add_parser("create-video-job", help="Create a persistent long-video worker queue record")
    p_create_job.add_argument("--job-id", required=True)
    p_create_job.add_argument("--source-url", required=True)
    p_create_job.add_argument("--max-clips", type=int, default=5)

    p_status = sub.add_parser("job-status", help="Update a persistent cloud video job record")
    p_status.add_argument("--job-id", required=True)
    p_status.add_argument("--status", required=True, choices=["running", "processing", "completed", "failed"])
    p_status.add_argument("--details", default="{}")

    p_validate = sub.add_parser("validate-job-source", help="Verify worker source matches the persistent queue record")
    p_validate.add_argument("--job-id", required=True)
    p_validate.add_argument("--source-url", required=True)
    p_validate.add_argument("--source-field", choices=["source_url"], default="source_url")

    p_ctl = sub.add_parser("control", help="Approve / reject / regenerate a job")
    p_ctl.add_argument("--action", type=str, default="")
    p_ctl.add_argument("--job-id", type=str, default="")
    p_ctl.add_argument("--payload", type=str, default="")

    p_carousel = sub.add_parser("carousel", help="Generate an approval-required carousel draft")
    p_carousel.add_argument("--topic", type=str, required=True)
    p_carousel.add_argument("--slides", type=int, default=6)
    p_carousel.add_argument("--language", choices=["hinglish", "hindi", "english"], default="hinglish")
    p_carousel.add_argument("--theme", choices=["midnight", "paper", "mint"], default="midnight")
    p_carousel.add_argument("--output", type=str, default="output/carousels")

    sub.add_parser("listen", help="Process pending Telegram commands/callbacks")
    sub.add_parser("sync", help="Rebuild dashboard JSON data")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        jobs = run_pipeline(count=args.count, topic_override=args.topic, mode_override=args.mode, force=args.force, page_id=args.page_id)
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
    elif args.cmd == "process-video":
        from .long_video import create_long_video_clips
        try:
            result = create_long_video_clips(args.input, args.output, max_clips=args.max_clips,
                min_clip_seconds=args.min_seconds, max_clip_seconds=args.max_seconds,
                language=args.language or None)
        except Exception as exc:
            print(f"Video processing failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "create-video-job":
        from .job_queue import create_job_record
        try:
            record = create_job_record(args.job_id, args.source_url,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), {"max_clips": args.max_clips})
        except Exception as exc:
            print(f"Could not create video job: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(record, ensure_ascii=False, indent=2))
    elif args.cmd == "job-status":
        from .job_queue import update_job_record
        try:
            details = json.loads(args.details or "{}")
            if not isinstance(details, dict):
                raise ValueError("--details must be a JSON object")
            record = update_job_record(args.job_id, args.status,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), details)
        except Exception as exc:
            print(f"Could not update video job status: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(record, ensure_ascii=False, indent=2))
    elif args.cmd == "validate-job-source":
        from .job_queue import validate_job_source
        try:
            record = validate_job_source(args.job_id, args.source_url,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), args.source_field)
        except Exception as exc:
            print(f"Could not validate video job source: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"job_id": record["job_id"], "source_valid": True}, ensure_ascii=False))
    elif args.cmd == "carousel":
        try:
            draft, provider = generate_carousel_draft(args.topic, slide_count=args.slides, language=args.language)
            qc = evaluate_carousel_draft(draft)
            if not qc["passed"]:
                print(json.dumps({"status": "approval_required", "qc": qc, "rendered": False}, ensure_ascii=False, indent=2))
                sys.exit(3)
            result = render_carousel(draft, args.output, theme=args.theme)
            print(json.dumps({"status": draft.status, "qc": qc, "provider": provider, "topic": draft.topic,
                              "slides": [str(path) for path in result.slide_paths],
                              "archive": str(result.archive_path), "manifest": str(result.manifest_path),
                              "resolution": f"{result.width}x{result.height}"}, ensure_ascii=False, indent=2))
        except (CarouselDraftError, ValueError, OSError) as exc:
            print(f"Carousel draft failed: {exc}", file=sys.stderr)
            sys.exit(2)
    elif args.cmd == "listen":
        listen_telegram()
        sync_dashboard()
        print("Telegram listener sync complete.")
    elif args.cmd == "sync":
        sync_dashboard()
        print(f"Synced {len(load_queue())} jobs to dashboard data.")


if __name__ == "__main__":
    main()
