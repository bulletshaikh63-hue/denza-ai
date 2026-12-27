import argparse
import json
import sys

from .carousel import CarouselDraftError, generate_carousel_draft
from .carousel_renderer import render_carousel
from .carousel_qc import evaluate_carousel_draft
from .pipeline import handle_control, listen_telegram, load_queue, run_pipeline, sync_dashboard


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
    elif args.cmd == "carousel":
        try:
            draft, provider = generate_carousel_draft(
                args.topic, slide_count=args.slides, language=args.language
            )
            qc = evaluate_carousel_draft(draft)
            if not qc["passed"]:
                print(json.dumps({
                    "status": "approval_required",
                    "qc": qc,
                    "rendered": False,
                }, ensure_ascii=False, indent=2))
                sys.exit(3)
            result = render_carousel(draft, args.output, theme=args.theme)
            print(json.dumps({
                "status": draft.status,
                "qc": qc,
                "provider": provider,
                "topic": draft.topic,
                "slides": [str(path) for path in result.slide_paths],
                "archive": str(result.archive_path),
                "manifest": str(result.manifest_path),
                "resolution": f"{result.width}x{result.height}",
            }, ensure_ascii=False, indent=2))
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
