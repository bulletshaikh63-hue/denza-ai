import argparse
import json
import os
import re
import sys
from pathlib import Path

from .pipeline import handle_control, listen_telegram, load_queue, run_pipeline, sync_dashboard
from .carousel import CarouselDraftError, create_carousel_draft, generate_carousel_draft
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

    p_research = sub.add_parser("research", help="Fetch and rank niche research candidates")
    p_research.add_argument("--topic", default="")
    p_research.add_argument("--limit", type=int, default=10)
    p_research.add_argument("--output", default="output/research/latest.json")
    p_research.add_argument("--competitor-channels", default="", help="Comma-separated public YouTube channel IDs")

    p_reference = sub.add_parser("analyze-reference", help="Analyze an authorized reference video into an original edit brief")
    p_reference.add_argument("--input", required=True)
    p_reference.add_argument("--language", default="")
    p_reference.add_argument("--output", default="output/reference/brief.json")

    p_mux = sub.add_parser("mux-voiceover", help="Synchronize a voiceover audio track with video")
    p_mux.add_argument("--video", required=True)
    p_mux.add_argument("--audio", required=True)
    p_mux.add_argument("--output", required=True)

    p_video = sub.add_parser("process-video", help="Process a local long video into review clips")
    p_video.add_argument("--input", required=True)
    p_video.add_argument("--output", default="output/clips")
    p_video.add_argument("--max-clips", type=int, default=5)
    p_video.add_argument("--min-seconds", type=float, default=20)
    p_video.add_argument("--max-seconds", type=float, default=60)
    p_video.add_argument("--language", default="")

    p_live_job = sub.add_parser("create-live-job", help="Create a persistent authorized HLS live-capture record")
    p_live_job.add_argument("--job-id", required=True)
    p_live_job.add_argument("--stream-url", required=True)
    p_live_job.add_argument("--capture-seconds", type=int, default=300)
    p_live_job.add_argument("--max-clips", type=int, default=5)
    p_live_job.add_argument("--language", default="")
    p_live_job.add_argument("--resume-run-id", default="")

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

    p_create_job = sub.add_parser("create-video-job", help="Create a persistent long-video worker queue record")
    p_create_job.add_argument("--job-id", required=True)
    p_create_job.add_argument("--source-url", required=True)
    p_create_job.add_argument("--max-clips", type=int, default=5)

    p_status = sub.add_parser("job-status", help="Update a persistent cloud video job record")
    p_status.add_argument("--job-id", required=True)
    p_status.add_argument("--status", required=True, choices=["running", "capturing", "processing", "completed", "failed"])
    p_status.add_argument("--details", default="{}")

    p_validate = sub.add_parser("validate-job-source", help="Verify worker source matches the persistent queue record")
    p_validate.add_argument("--job-id", required=True)
    p_validate.add_argument("--source-url", required=True)
    p_validate.add_argument("--source-field", choices=["source_url", "stream_url"], default="source_url")
    p_validate.add_argument("--resume-run-id", default="")
    p_validate.add_argument("--topic", default="")

    p_ctl = sub.add_parser("control", help="Approve / reject / regenerate a job")
    p_ctl.add_argument("--action", type=str, default="")
    p_ctl.add_argument("--job-id", type=str, default="")
    p_ctl.add_argument("--payload", type=str, default="")

    p_carousel = sub.add_parser("carousel", help="Generate a draft or render an explicitly approved carousel")
    p_carousel.add_argument("--stage", choices=["draft", "render"], default="draft")
    p_carousel.add_argument("--topic", type=str, default="")
    p_carousel.add_argument("--batch-topics", type=str, default="", help="Newline-separated batch of up to five topics")
    p_carousel.add_argument("--slides", type=int, default=6)
    p_carousel.add_argument("--language", choices=["hinglish", "hindi", "english"], default="hinglish")
    p_carousel.add_argument("--theme", choices=["midnight", "paper", "mint"], default="midnight")
    p_carousel.add_argument("--style-preset", choices=["editorial", "bold", "minimal"], default="editorial")
    p_carousel.add_argument("--caption-style", choices=["balanced", "concise", "storytelling", "educational"], default="balanced")
    p_carousel.add_argument("--analysis-brief", type=str, default="")
    p_carousel.add_argument("--draft-file", type=str, default="")
    p_carousel.add_argument("--approved", action="store_true", help="Explicit human approval for the render stage")
    p_carousel.add_argument("--output", type=str, default="output/carousels")
    p_carousel.add_argument("--asset-map", type=str, default="{}", help="JSON object mapping 1-based slide numbers to registered asset IDs")

    p_asset = sub.add_parser("register-carousel-asset", help="Register an owned or commercially licensed carousel image")
    p_asset.add_argument("--id", required=True)
    p_asset.add_argument("--path", required=True, help="Image path relative to the Denza project root")
    p_asset.add_argument("--license", required=True, choices=["owned", "licensed", "public_domain", "cc0", "cc_by", "cc_by_sa"])
    p_asset.add_argument("--creator", required=True)
    p_asset.add_argument("--source-url", default="")
    p_asset.add_argument("--attribution", default="")
    p_asset.add_argument("--rights-confirmed", action="store_true", help="Confirm commercial-use rights")

    sub.add_parser("calendar-review-due", help="Move due approved calendar items into the manual review queue")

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
    elif args.cmd == "research":
        from .research import attach_competitor_signals, rank_research_candidates
        from .competitor_research import fetch_youtube_competitor_baselines
        from .sources import fetch_candidates
        from .util import load_json, root_dir, save_json
        root = root_dir()
        brain = load_json(root / "brain.json", {})
        state = load_json(root / "data" / "state.json", {})
        if args.topic:
            brain["search_query"] = args.topic
        try:
            candidates = fetch_candidates(brain, state, limit=30)
            ranked = rank_research_candidates(candidates, args.topic or brain.get("niche", ""), args.limit)
        except Exception as exc:
            print(f"Research failed: {exc}", file=sys.stderr)
            sys.exit(1)
        competitor_baselines = fetch_youtube_competitor_baselines(
            args.competitor_channels, os.environ.get("YOUTUBE_API_KEY", "")
        ) if args.competitor_channels else []
        ranked = attach_competitor_signals(ranked, competitor_baselines)
        result = {"query": args.topic or brain.get("search_query", ""), "niche": brain.get("niche", ""),
                  "items": ranked, "source_count": len(candidates),
                  "competitor_baselines": competitor_baselines,
                  "competitor_source": "YouTube Data API v3" if competitor_baselines else "not_configured",
                  "trend_signal_note": "Competitor matches are directional public-video evidence, not a prediction of reach."}
        target = root / args.output
        target.parent.mkdir(parents=True, exist_ok=True)
        save_json(target, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "analyze-reference":
        from .reference_analysis import analyze_reference_video
        from .util import root_dir, save_json
        try:
            result = analyze_reference_video(args.input, language=args.language or None)
        except Exception as exc:
            print(f"Reference analysis failed: {exc}", file=sys.stderr)
            sys.exit(1)
        target = root_dir() / args.output
        target.parent.mkdir(parents=True, exist_ok=True)
        save_json(target, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "mux-voiceover":
        from .voice_sync import mux_voiceover
        try:
            result = mux_voiceover(args.video, args.audio, args.output)
        except Exception as exc:
            print(f"Voiceover sync failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"output": str(result), "status": "ready_for_review"}, ensure_ascii=False))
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
    elif args.cmd == "create-live-job":
        from .job_queue import create_live_job_record
        try:
            record = create_live_job_record(args.job_id, args.stream_url,
                os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                os.environ.get("GITHUB_REF_NAME", "main"), args.resume_run_id,
                {"capture_seconds": args.capture_seconds, "max_clips": args.max_clips, "language": args.language})
        except Exception as exc:
            print(f"Could not create live job: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(record, ensure_ascii=False, indent=2))
    elif args.cmd == "run-live-processing":
        from .live_capture import capture_hls_segments_incremental
        from .long_video import LongVideoError, finalize_incremental_live_manifest, process_live_segment_incremental
        from .live_checkpoint import completed_result, load_checkpoint, save_completed_segment, save_failed_segment
        checkpoint_path = Path(args.output) / "live-processing-checkpoint.json"
        checkpoint = load_checkpoint(checkpoint_path)
        processed, failures = [], []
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
                return
            match = re.search(r"(\\d+)", Path(path).stem)
            index = int(match.group(1)) if match else len(processed) + len(failures)
            last_error = None
            for attempt in range(3):
                try:
                    item = process_live_segment_incremental(path, args.output, index, language=args.language or None)
                    checkpoint = save_completed_segment(checkpoint_path, path, item)
                    processed.append(item)
                    return
                except LongVideoError as exc:
                    last_error = exc
                    checkpoint = save_failed_segment(checkpoint_path, path, str(exc))
                    if attempt < 2:
                        import time
                        time.sleep(2 ** attempt)
            failures.append({"segment": Path(path).name, "error": str(last_error)})
        try:
            files = capture_hls_segments_incremental(args.url, args.input_dir, args.seconds,
                args.segment_seconds, on_segment=process_one)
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
        processed, failures = [], []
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
                match = re.search(r"(\\d+)", path.stem)
                index = int(match.group(1)) if match else len(processed) + len(failures)
                last_error = None
                for attempt in range(3):
                    try:
                        item = process_live_segment_incremental(path, args.output, index, language=args.language or None)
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
                os.environ.get("GITHUB_REF_NAME", "main"), args.source_field, args.resume_run_id, args.topic)
        except Exception as exc:
            print(f"Could not validate video job source: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"job_id": record["job_id"], "source_valid": True}, ensure_ascii=False))
    elif args.cmd == "calendar-review-due":
        from .schedule import move_due_entries_to_review
        from .util import root_dir
        try:
            ready = move_due_entries_to_review(root_dir())
        except Exception as exc:
            print(f"Calendar review scan failed: {exc}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"status": "ok", "ready_for_review": ready, "count": len(ready),
                          "publishing_performed": False}, ensure_ascii=False, indent=2))
    elif args.cmd == "register-carousel-asset":
        from .carousel_assets import register_carousel_asset
        from .util import root_dir
        try:
            asset = register_carousel_asset(root_dir(), {
                "id": args.id, "path": args.path, "license": args.license,
                "creator": args.creator, "source_url": args.source_url,
                "attribution": args.attribution, "rights_confirmed": args.rights_confirmed,
            })
            print(json.dumps({"registered": True, "asset": asset}, ensure_ascii=False, indent=2))
        except (ValueError, OSError) as exc:
            print(f"Carousel asset registration failed: {exc}", file=sys.stderr)
            sys.exit(2)
    elif args.cmd == "carousel":
        try:
            from .util import root_dir
            from .carousel_assets import get_carousel_asset
            root = root_dir()
            if args.stage == "draft":
                topics = ([args.topic.strip()] if args.topic.strip() else []) + [
                    item.strip() for item in args.batch_topics.splitlines() if item.strip()
                ]
                if not topics or len(topics) > 5 or any(len(item) < 3 or len(item) > 500 for item in topics):
                    raise ValueError("Provide 1 to 5 topics, each 3 to 500 characters.")
                if len({item.casefold() for item in topics}) != len(topics):
                    raise ValueError("Batch topics must be unique.")
                if len(args.analysis_brief.strip()) > 1200:
                    raise ValueError("Analysis brief must be at most 1200 characters.")
                drafts = []
                for index, topic in enumerate(topics, start=1):
                    draft, provider = generate_carousel_draft(
                        topic, slide_count=args.slides, language=args.language,
                        analysis_brief=args.analysis_brief, style_preset=args.style_preset,
                        caption_style=args.caption_style,
                    )
                    qc = evaluate_carousel_draft(draft)
                    if not qc["passed"]:
                        raise ValueError(f"Carousel draft {index} did not pass quality checks; review or regenerate.")
                    drafts.append({
                        "id": f"carousel-{index:02d}", "topic": draft.topic,
                        "provider": provider, "status": "approval_required", "qc": qc,
                        "style_preset": args.style_preset, "caption_style": args.caption_style,
                        "analysis_brief": args.analysis_brief.strip(), "theme": args.theme,
                        "slides": [{"title": slide.title, "body": slide.body, "visual_hint": slide.visual_hint}
                                   for slide in draft.slides],
                    })
                output = Path("output/carousel-drafts")
                output.mkdir(parents=True, exist_ok=True)
                draft_path = output / "drafts.json"
                draft_path.write_text(json.dumps({
                    "schema_version": 1, "status": "approval_required", "drafts": drafts,
                }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(json.dumps({
                    "status": "approval_required", "draft_count": len(drafts),
                    "draft_file": str(draft_path), "rendered": False,
                    "publishing_performed": False,
                }, ensure_ascii=False, indent=2))
            else:
                if args.approved is not True:
                    raise ValueError("Render stage requires explicit --approved human confirmation.")
                if not args.draft_file:
                    raise ValueError("--draft-file is required for the approved render stage.")
                payload = json.loads(Path(args.draft_file).read_text(encoding="utf-8"))
                if (not isinstance(payload, dict) or payload.get("schema_version") != 1
                        or payload.get("status") != "approval_required"
                        or not isinstance(payload.get("drafts"), list)
                        or not 1 <= len(payload["drafts"]) <= 5):
                    raise ValueError("Draft artifact schema or approval state is invalid.")
                try:
                    asset_map = json.loads(args.asset_map)
                except json.JSONDecodeError as exc:
                    raise ValueError("--asset-map must be a JSON object") from exc
                if not isinstance(asset_map, dict):
                    raise ValueError("--asset-map must be a JSON object")
                rendered = []
                for record in payload["drafts"]:
                    if (not isinstance(record, dict) or record.get("status") != "approval_required"
                            or not isinstance(record.get("id"), str)
                            or not re.fullmatch(r"carousel-\d{2}", record["id"])):
                        raise ValueError("Every batch draft must have a safe ID and approval_required state.")
                    slides_data = record.get("slides")
                    if not isinstance(slides_data, list) or not 3 <= len(slides_data) <= 10:
                        raise ValueError("Draft slide data is invalid.")
                    draft = create_carousel_draft(
                        record.get("topic"), generator=lambda _topic, _count: slides_data,
                        slide_count=len(slides_data),
                    )
                    qc = evaluate_carousel_draft(draft)
                    if not qc["passed"]:
                        raise ValueError("A draft failed the quality gate during approval.")
                    slide_assets = {}
                    for slide_number, asset_id in asset_map.items():
                        index = int(slide_number)
                        asset = get_carousel_asset(root, asset_id)
                        asset["path"] = str(root / asset["path"])
                        slide_assets[index] = asset
                    target = Path(args.output) / record["id"]
                    result = render_carousel(
                        draft, target, theme=record.get("theme", args.theme), slide_assets=slide_assets
                    )
                    rendered.append({
                        "id": record["id"], "topic": draft.topic, "provider": record.get("provider"),
                        "qc": qc, "slides": [str(path) for path in result.slide_paths],
                        "archive": str(result.archive_path), "manifest": str(result.manifest_path),
                        "resolution": f"{result.width}x{result.height}",
                    })
                print(json.dumps({
                    "status": "rendered_for_review", "approved": True, "items": rendered,
                    "publishing_performed": False,
                }, ensure_ascii=False, indent=2))
        except (CarouselDraftError, ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
            print(f"Carousel workflow failed: {exc}", file=sys.stderr)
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
