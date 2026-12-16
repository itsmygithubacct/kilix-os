"""kilix-os size: what this machine can run, by the Plebian model sizer."""
import json
import os
import re
import subprocess

from . import addons, system
from .ui import Row

TOOL = "plebian-model-sizer"
# Language models from the Kilix catalog, small to large: label, bytes, parameters.
# kilix-os does not install them; they show how far this machine could go.
LANGUAGE = (("qwen-0.8b-no-loop-02", "Qwen3.5 0.8B", 833_000_000, 800_000_000),
            ("bonsai-8b", "Bonsai 8B, 1-bit", 1_158_000_000, 8_000_000_000),
            ("bitnet-b1.58-2b4t", "BitNet 2B", 1_196_000_000, 2_400_000_000),
            ("lfm2-kilix-commands", "LFM2 Kilix Commands", 1_432_000_000, 1_200_000_000),
            ("granite4.1-3b", "Granite 4.1 3B", 2_099_000_000, 3_000_000_000),
            ("qwen3.5-4b-q4km", "Qwen3.5 4B", 2_740_000_000, 4_000_000_000),
            ("bonsai-27b", "Bonsai 27B, 1-bit", 3_803_000_000, 27_000_000_000))
SPEECH = (("espeak", "tts", "eSpeak: read aloud"), ("piper-en-us-kristin-medium", "tts", "Piper Kristin: read aloud"),
          ("small-en-us", "stt", "Vosk small: dictation"), ("lgraph-en-us", "stt", "Vosk large: dictation"))
WORDS = {"estimated-fit": "fits", "does-not-fit": "too big"}


def snapshot():
    try:
        return json.loads(system.out(TOOL, "snapshot", "--json", timeout=30) or "null")
    except ValueError:
        return None


def recommend(domain, schema, models, *options):
    """The sizer's own candidate rows for these models, by id."""
    try:
        done = subprocess.run([TOOL, "recommend", domain, "--catalog", "-", "--json", *options],
                              input=json.dumps({"schema": schema, "models": models}),
                              capture_output=True, text=True, timeout=30)
        return {c["id"]: c for c in json.loads(done.stdout)["candidates"]}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return {}


def estimates(models):
    """{id: (verdict, memory)} for (id, bytes, parameters), by the sizer's chat recipe."""
    found = recommend("avatar-chat", "kilix.avatar-chat.sizing-request/v1", [
        {"id": name, "model_bytes": size, "parameters": count, "installed": True, "runtime_supported": True}
        for name, size, count in models])
    return {name: (WORDS.get(c["verdict"], "unknown"), c["required_ram_bytes"]) for name, c in found.items()}


def processor():
    text = system.read("/proc/cpuinfo")
    name = re.search(r"^model name\s*:\s*(.+)$", text, re.M)
    flags = re.search(r"^flags\s*:\s*(.+)$", text, re.M)
    words = set(flags[1].split()) if flags else set()
    vector = next((label for flag, label in (("avx512f", "AVX-512"), ("avx2", "AVX2"), ("avx", "AVX"),
                                             ("sse4_2", "SSE4.2 only, so models run slowly"))
                   if flag in words), "no SSE4.2")
    return (re.sub(r"\s+", " ", name[1]) if name else "unknown"), vector, words


def rows():
    seen = snapshot()
    if not seen:
        return [Row("The model sizer is not installed", "package plebian-model-sizer")]
    name, vector, _ = processor()
    page = [Row("Processor", f"{name}, {os.cpu_count()} threads"), Row("Vector instructions", vector),
            Row("Memory", f"{system.size(seen['ram_total_bytes'])}, "
                f"{system.size(seen['ram_available_bytes'])} available now"),
            Row("Free storage", system.size(seen["disk_available_bytes"]))]
    page += [Row(f"GPU {g['index']}", f"{system.size(g['total_bytes'])}, "
                 f"{system.size(g['available_bytes'])} free") for g in seen["gpus"]] \
        or [Row("NVIDIA GPU", "none")]
    page += [Row(""), Row("Language models", f"{'Download':<11}{'Memory':<10}Verdict")]
    verdicts = estimates([(name, size, count) for name, _, size, count in LANGUAGE])
    for name, label, size, _count in LANGUAGE:
        word, need = verdicts.get(name, ("unknown", 0))
        page.append(Row(label, f"{system.size(size):<11}{system.size(need):<10}{word}"))
    page += [Row(""), Row("Speech models", f"{'':<11}{'Memory':<10}Verdict")]
    speech = recommend("voice", "kilix.voice.sizing-request/v1", [
        {"id": name, "task": task, "backend": "cpu", "runtime_supported": True, "installed": True}
        for name, task, _label in SPEECH], "--task", "both")
    for name, _task, label in SPEECH:
        found = speech.get(name, {})
        need = found.get("inference", {}).get("resources", {}).get("ram", {}).get("required_bytes", 0)
        page.append(Row(label, f"{'':<11}{system.size(need):<10}{WORDS.get(found.get('verdict'), 'unknown')}"))
    return page + [Row(""), Row("Estimates of memory, not of speed or quality. Nothing is downloaded.")]
