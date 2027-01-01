"""Controls scoped to the current tracked operation. No global model or account changes."""

from contextvars import ContextVar

reasoning = ContextVar("studio_reasoning", default="low")
checkpoint = ContextVar("studio_checkpoint", default=lambda phase: None)
adjustable = {"splitScript", "author", "director", "produceCut", "planCut", "analyzeSources"}


def effort(value):
    if value not in ("low", "medium", "high", "xhigh", "max"):
        raise ValueError("指定的推理强度不可用")
    return value


def usage(root, key, metered):
    """Read the same day and revision as budget.read, including unmeasured first use."""
    import json
    import re
    import time

    scope = key or "home"
    if not isinstance(scope, str) or not re.fullmatch("[a-f0-9]{32}|home", scope):
        raise ValueError("无效的用量范围")
    file = root / "wip" / "agent" / "usage" / (scope + ".json")
    day = time.strftime("%Y-%m-%d")
    old = json.loads(file.read_text("utf-8-sig")) if file.exists() else {}
    if old.get("day") != day:
        old = dict(day=day, revision=old.get("revision", -1) + 1, paused=False)
    result = {
        k: old[k]
        for k in ("day", "paused", "revision", "reason", "notice", "minutes", "account")
        if k in old
    }
    if not metered:
        result.pop("account", None)
    total = (
        old.get("total")
        if metered and (old.get("sample") or old.get("account") is not None or old.get("total"))
        else None
    )
    return dict(
        result,
        scope=scope,
        metered=metered,
        total=total,
        spent=None if total is None else round(max(0, total - old.get("base", 0)), 4),
    )


def model_inventory():
    """Count deployed model families, without inspecting user files or loading weights."""
    from pathlib import Path

    import voice_suite

    import os
    tools = Path(os.environ.get("AIDIR_TOOLS", Path(__file__).resolve().parent.parent / ".director-tools"))
    targets = [
        ("clip", "Chinese CLIP", "用中文描述匹配原片关键帧，为镜头推荐素材。",
         "cnclip", ("cn_clip_text.onnx", "cn_clip_vision.onnx", "vocab.txt")),
        ("pose", "MediaPipe Pose Lite", "识别人物姿态变化，辅助动作分析和剪点选择。",
         "", ("pose_landmarker_lite.task",)),
        ("vosk", "Vosk 中文 0.22", "识别中文对白，辅助字幕转写和台词对齐。",
         "speech/vosk-model-cn-0.22", ("am/final.mdl", "graph/HCLG.fst", "conf/model.conf")),
        ("qwen", voice_suite.ENGINE_NAME, "从授权样声建立音色，按台词制作旁白与分角色配音。",
         "voice/models/qwen", ("model.safetensors", "speech_tokenizer/model.safetensors")),
    ]
    models = []
    for code, name, purpose, base, parts in targets:
        root = tools / base
        try:
            # Only inspect known model directories. Pose shares the tools root.
            files = [root / p for p in parts] if code in {"clip", "pose"} else root.rglob("*")
            size = sum(p.stat().st_size for p in files if p.is_file() and not p.is_symlink())
            ready = all((root / p).is_file() and (root / p).stat().st_size > 0 for p in parts)
            if code == "qwen":
                ready = ready and not voice_suite.status()[0]["error"]
        except OSError:
            size, ready = 0, False
        models.append(dict(id=code, name=name, purpose=purpose, size=size, ready=ready))
    return dict(models=models)


def health(verify=False):
    """Report process state without touching a project, loading a model or invoking an Agent."""
    import local_voice
    import plan_jobs

    active = 0
    for queue in (plan_jobs.plans, plan_jobs.tasks):
        with queue.lock:
            active += sum("end" not in row for row in queue.jobs.values())
    data = dict(release="studio-a", active=active, voiceBusy=local_voice.gpu.locked())
    if verify:
        import auto6
        import studio_creative
        import voice_suite

        src = auto6.root / "web" / "src"
        cat = studio_creative.call(
            "0" * 32, auto6.root / "wip" / "version-check", dict(action="catalog")
        )
        registered = {
            "动效": cat["motions"],
            "电影镜头": cat["cinema"],
            "花字": cat["titles"],
            "商业片": list(cat["formats"]),
        }
        data.update(
            controls=len(auto6.read(src / "desk-index.json")),
            matches=auto6.read(src / "desk-presets.json") == registered,
            presets={k: len(v) for k, v in registered.items()},
            refinements=len(cat["modes"]),
            engines=voice_suite.status(),
        )
    return data


def guard_legacy_speech(method, target):
    """Older browser tabs may still request direct provider rendering via 18842."""
    import re
    from urllib.parse import unquote, urlsplit

    if method != "POST":
        return
    path = unquote(urlsplit(target).path).rstrip("/")
    if re.fullmatch(
        r"/api/projects/[^/]+/structured-director/(?:"
        r"scenes/[^/]+/narration-cues/[^/]+/generate|dialogue-lines/[^/]+/generate|"
        r"(?:narration|dialogue)/generate-batch|(?:characters/[^/]+|narrator)/voice-generations)",
        path,
    ):
        from voice_suite import QWEN_ONLY

        raise ValueError(QWEN_ONLY)
