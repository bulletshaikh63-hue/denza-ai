import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from denza.llm import extract_json
from denza.qc import evaluate_script, sanitize_script
from denza.scriptwriter import normalize_script
from denza.tts import cues_from_words
from github_uploader import collect_files, deploy_folder


class FakeAPI:
    def __init__(self):
        self.posted_blobs = []
        self.tree_payload = None
        self.pages_called = False

    def request(self, method, url, payload=None, ok_codes=(200, 201, 204)):
        if url == "https://api.github.com/user":
            return 200, {"login": "testuser"}
        if url == "https://api.github.com/user/repos" and method == "POST":
            self._repo_exists = 200
            return 201, {}
        if url == "https://api.github.com/repos/testuser/denza-ai":
            if method == "POST":
                self._repo_exists = 200
                return 201, {}
            return getattr(self, "_repo_exists", 200), ({"default_branch": "main"} if getattr(self, "_repo_exists", 200) == 200 else {})
        if url.endswith("/git/ref/heads/main"):
            return 200, {"object": {"sha": "c1"}}
        if url.endswith("/git/commits/c1"):
            return 200, {"tree": {"sha": "t1"}}
        if url.endswith("/git/blobs"):
            self.posted_blobs.append(payload)
            return 201, {"sha": f"b{len(self.posted_blobs)}"}
        if url.endswith("/git/trees"):
            self.tree_payload = payload
            return 201, {"sha": "newtree"}
        if url.endswith("/git/commits"):
            return 201, {"sha": "newcommit"}
        if "/git/refs/heads/main" in url and method == "PATCH":
            return 200, {}
        if url.endswith("/pages"):
            self.pages_called = True
            return 201, {}
        return 200, {}


class DenzaTests(unittest.TestCase):
    def test_json_extraction(self):
        raw = 'Here is result:\n```json\n{"hook": "Naya update", "scenes": [],}\n```'
        data = extract_json(raw)
        self.assertEqual(data["hook"], "Naya update")

    def test_grok_provider_uses_xai_endpoint_and_parses_json(self):
        from unittest import mock
        from denza import llm

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {"choices": [{"message": {"content": '{"ok": true}'}}]}

        session = mock.Mock()
        session.post.return_value = Response()
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "test-key", "XAI_MODEL": "grok-test"}), \
             mock.patch.object(llm, "http_session", return_value=session):
            result = llm.grok_json("system", "user")

        self.assertEqual(result, {"ok": True})
        args, kwargs = session.post.call_args
        self.assertEqual(args[0], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["json"]["model"], "grok-test")

    def test_grok_provider_skips_when_key_missing(self):
        from unittest import mock
        from denza import llm
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(llm.grok_json("system", "user"))

    def test_qc_rejects_guaranteed_income(self):
        brain = {"target_duration_sec": 30, "qc_min_score": 70, "banned_words": ["free money"]}
        bad = {
            "hook": "Aaj hi paao 100% guarantee free money with zero effort!",
            "scenes": [
                {"narration": "100% guarantee free money milna pakka hai.", "visual_query": "cash", "on_screen": "CASH"},
                {"narration": "Bas link click karo aur amir bano turant.", "visual_query": "phone", "on_screen": "CLICK"},
                {"narration": "Sure shot profit har account mein.", "visual_query": "bank", "on_screen": "PROFIT"},
                {"narration": "Abhi share karo aur join karo jaldi.", "visual_query": "share", "on_screen": "JOIN"},
            ],
            "caption": "100% guarantee free money",
            "sources": [],
        }
        res = evaluate_script(bad, brain, [], use_llm=False)
        self.assertFalse(res["passed"])
        self.assertTrue(res["critical"])
        fixed = sanitize_script(bad, brain)
        self.assertNotIn("100%", fixed["hook"])

    def test_qc_accepts_clean_hinglish(self):
        brain = {"target_duration_sec": 30, "qc_min_score": 70, "banned_words": ["free money"]}
        clean = {
            "hook": "AI tools mein ek aisi update aayi hai jo creators ke liye kaafi useful hai.",
            "sources": ["https://example.com/news"],
            "caption": "AI update breakdown",
            "scenes": [
                {"narration": "AI tools mein ek aisi update aayi hai jo creators ke liye kaafi useful hai.", "visual_query": "ai", "on_screen": "UPDATE"},
                {"narration": "Report ke mutabik naya feature editing ka time kam kar sakta hai aur beginners bhi use kar sakte hain.", "visual_query": "edit", "on_screen": "FEATURE"},
                {"narration": "Lekin official documentation se pehle iske pricing details confirm kar lena kyunki free tier badal sakta hai.", "visual_query": "laptop", "on_screen": "CHECK"},
                {"narration": "Agar tum content banate ho toh isko ek chhote project par test karna worth ho sakta hai.", "visual_query": "test", "on_screen": "TRY IT"},
                {"narration": "Aisi practical tech updates ke liye follow karo aur video save kar lo.", "visual_query": "save", "on_screen": "FOLLOW"},
            ],
        }
        res = evaluate_script(clean, brain, [], use_llm=False)
        self.assertTrue(res["passed"], msg=str(res))

    def test_normalize_inserts_missing_hook_scene(self):
        topic = {"title": "Test Topic", "url": "https://example.com"}
        raw = {"hook": "Yeh pehli line hook hai", "scenes": [{"narration": "Dusra point detail mein."}], "hashtags": "#ai, #tech"}
        s = normalize_script(raw, topic, {"language": "hinglish"})
        self.assertEqual(s["scenes"][0]["narration"], "Yeh pehli line hook hai")
        self.assertEqual(s["hashtags"], ["ai", "tech"])

    def test_subtitle_cues_monotonic(self):
        dur = 6.0
        cues = cues_from_words([], "Ek do teen chaar paanch chhe saat aath nau das gyarah barah", dur)
        self.assertGreater(len(cues), 1)
        for i, (s, e, label) in enumerate(cues):
            self.assertLess(s, e)
            self.assertLessEqual(e, dur + 0.05)
            if i:
                self.assertGreaterEqual(s, cues[i - 1][0])

    def test_uploader_bootstraps_empty_existing_repo(self):
        class EmptyRepoAPI(FakeAPI):
            def __init__(self):
                super().__init__()
                self.ref_calls = 0
                self.contents_created = False

            def request(self, method, url, payload=None, ok_codes=(200, 201, 204)):
                if url.endswith("/git/ref/heads/main"):
                    self.ref_calls += 1
                    if self.ref_calls == 1:
                        return 404, {}
                    return 200, {"object": {"sha": "c1"}}
                if url.endswith("/contents/README.md") and method == "PUT":
                    self.contents_created = True
                    return 201, {}
                return super().request(method, url, payload, ok_codes)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("print('Denza')")
            fake = EmptyRepoAPI()
            res = deploy_folder(fake, root)
            self.assertTrue(fake.contents_created)
            self.assertEqual(res["files_uploaded"], 1)

    def test_uploader_collects_hidden_github_workflows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "autopilot.yml").write_text("name: test")
            (root / ".env").write_text("SECRET=never_upload_this")
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("print(1)")
            files = collect_files(root)
            self.assertIn(".github/workflows/autopilot.yml", files)
            self.assertNotIn(".env", files)

            fake = FakeAPI()
            fake._repo_exists = 404
            res = deploy_folder(fake, root)
            self.assertEqual(res["files_uploaded"], 2)
            paths = [t["path"] for t in fake.tree_payload["tree"]]
            self.assertIn(".github/workflows/autopilot.yml", paths)
            self.assertNotIn(".env", paths)
            self.assertTrue(res["pages_enabled"])


class AgentTests(unittest.TestCase):
    def test_agent_retries_and_keeps_best(self):
        from unittest import mock
        from denza import agent
        results = [{"passed": False, "score": s, "checks": []} for s in (40, 70, 50)]
        with mock.patch.object(agent, "write_script", return_value=({}, "x")), \
             mock.patch.object(agent, "sanitize_script", side_effect=lambda s, b: s), \
             mock.patch.object(agent, "evaluate_script", side_effect=results):
            _, _, qc, rounds = agent.produce_script({}, {}, [])
        self.assertEqual((qc["score"], rounds), (70, 3))


class VoiceTests(unittest.TestCase):
    def test_no_silent_reel(self):
        import tempfile
        from unittest import mock
        from denza import tts
        with mock.patch.object(tts, "_tts_stream", side_effect=OSError("offline")), \
             tempfile.TemporaryDirectory() as d, self.assertRaises(RuntimeError):
            tts.synthesize_scene("hello", "v", "+0%", Path(d) / "a.mp3")


class LimitTests(unittest.TestCase):
    def test_daily_post_limit(self):
        from denza.pipeline import daily_limit_reached, now_iso
        q = [{"posted_at": now_iso()}]
        self.assertTrue(daily_limit_reached(q, {"daily_post_limit": 1}))
        self.assertFalse(daily_limit_reached(q, {"daily_post_limit": 2}))


if __name__ == "__main__":
    unittest.main()
