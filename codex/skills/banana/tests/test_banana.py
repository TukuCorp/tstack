"""Local half on real files, and the credit guard on Flow's real wording. Run: python -X utf8 -m pytest -p no:cacheprovider tests"""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import assets  # noqa: E402
import flow  # noqa: E402

SHEET = ROOT / "tests/fixtures/fox_4x2.png"  # made by banana with Nano Banana 3, reduced
ASK = ("I'll generate 1 8-second 16:9 video using your default model Veo 3.1 - Lite, interpolating between your start "
       "and end frames. Shall I go ahead, costing {} credits?\nApprove")


def cli(*args, home=None):
    import os
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **({"BANANA_HOME": str(home)} if home else {})}
    r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/banana.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=env)
    return r.returncode, json.loads(r.stdout)


def test_sheet_becomes_frames_on_one_foot_line(tmp_path):
    rc, out = cli("sprites", SHEET, "--grid", "4x2", "--count", "7", "--out-dir", tmp_path, "--name", "walk")
    assert rc == 0 and out["frames"] == 7 and out["cut_edges"] == []
    atlas = json.loads((tmp_path / "walk.json").read_text())
    sheet = Image.open(tmp_path / "walk.png")
    for f in atlas["frames"].values():
        b = f["frame"]
        box = sheet.crop((b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"])).getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
        assert box[3] == b["h"] - 2
    assert list(atlas["frames"]) == atlas["animations"]["walk"]


def test_wrong_grid_is_refused(tmp_path):
    rc, out = cli("sprites", SHEET, "--grid", "12x9", "--out-dir", tmp_path)
    assert rc == 2 and "empty cells" in out["stopped"]


def test_cutout_matches_the_real_alpha(tmp_path):
    real = Image.open(SHEET).convert("RGBA")
    flat = Image.new("RGBA", real.size, (0, 255, 0, 255))
    flat.alpha_composite(real)
    flat.convert("RGB").save(tmp_path / "flat.png")
    rc, out = cli("cutout", tmp_path / "flat.png", tmp_path / "cut.png")
    assert rc == 0 and out["corners_clear"]
    assert abs(out["transparent"] - assets.check(SHEET)["transparent"]) < 0.02


def test_resize_crops_instead_of_stretching(tmp_path):
    im = Image.new("RGB", (400, 400), "white")
    im.paste("black", (150, 150, 250, 250))
    im.save(tmp_path / "a.png")
    out = assets.save_image(tmp_path / "a.png", tmp_path / "b.png", (800, 400))
    l, t, r, b = out.convert("L").point(lambda v: 255 if v < 128 else 0).getbbox()
    assert (r - l) == (b - t) == 200


def test_trim_hits_length_and_loudness(tmp_path):
    src = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=20:c=pink:a=0.1:r=48000", str(src)], check=True)
    rc, out = cli("trim", src, tmp_path / "b.wav", "--start", 2, "--length", 12)
    assert rc == 0 and out["seconds"] == 12.0 and abs(out["lufs"] + 14) < 0.6 and out["peak_dbtp"] <= -1.5


def test_price_is_read_from_flows_question():
    assert flow.quote(ASK.format(10), "Veo 3.1 - Lite") == 10
    assert flow.quote(ASK.format("1,200"), "Veo 3.1 - Lite") == 1200


@pytest.mark.parametrize("q", [ASK.format(10).replace("Veo 3.1 - Lite", "Omni 1.2 Flash"), "Use Veo 3.1 - Lite?\nApprove"])
def test_wrong_model_or_missing_price_stops(q):
    with pytest.raises(flow.Stop):
        flow.quote(q, "Veo 3.1 - Lite")


def test_spend_is_counted_per_project(tmp_path):
    rows = [{"kind": "video", "project": "a", "credits": 10}, {"kind": "video", "project": "a", "credits": 10}, {"kind": "video", "project": "b", "credits": 10}]
    (tmp_path / "ledger.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    rc, out = cli("ledger", home=tmp_path)
    assert rc == 0 and out["projects"]["a"]["credits"] == 20 and out["projects"]["b"]["credits"] == 10


def test_review_numbers_files_and_turns_audio_into_video(tmp_path):
    import review
    wav = tmp_path / "theme.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=3", str(wav)], check=True)
    work = tmp_path / "w"
    work.mkdir()
    items, ups = review.prepare([SHEET, wav], 4, work)
    assert [i["n"] for i in items] == [4, 5]
    assert [u.name for u in ups] == ["004_sheet.jpg", "004_fox_4x2.png", "005_theme.mp4"]
    assert ups[1].read_bytes() == SHEET.read_bytes()
    assert abs(assets.check(ups[2])["seconds"] - 3) < 0.3
    dates = [u.stat().st_mtime for u in ups]
    assert dates == sorted(dates) and dates[0] < dates[1] < dates[2]


def test_review_never_guesses_the_account(tmp_path):
    rc, out = cli("review", SHEET, home=tmp_path)
    assert rc == 2 and "review_email" in out["stopped"]


def test_review_sends_the_same_file_once(tmp_path):
    import hashlib
    sha = hashlib.sha256(SHEET.read_bytes()).hexdigest()
    (tmp_path / "config.json").write_text(json.dumps({"review_email": "a@example.com"}))
    (tmp_path / "reviews.jsonl").write_text(json.dumps({"album": "x", "url": "u", "items": [{"n": 3, "file": "f", "sha": sha}]}))
    rc, out = cli("review", SHEET, "--album", "x", home=tmp_path)
    assert rc == 0 and out["added"] == 0 and out["already_there"][0]["n"] == 3


def test_video_needs_a_budget():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/banana.py"), "video", "--prompt", "x", "--start", "a.png", "--out", "b.mp4"], capture_output=True, text=True)
    assert r.returncode == 2 and "--budget" in r.stderr
