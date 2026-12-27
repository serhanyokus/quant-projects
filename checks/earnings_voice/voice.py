"""Voice features of the lead executive on 44 earnings calls (Earnings-21, CC BY-SA 4.0).

The transcripts name speakers but carry no times, so each call is aligned first:
15-second clips every 150 seconds are recognised with Whisper tiny, matched to the
transcript, and words between two anchors are spread over the voiced time in between.

Lead executive = the speaker with the most words in the Q&A among those who also spoke
for at least 150 words in the prepared remarks. Every feature is the Q&A value minus the same person's value
in the prepared remarks, so microphone and voice differences between people cancel out.
"""
import csv, json, os, re, sys, time, urllib.error, urllib.request
import numpy as np, parselmouth, soundfile as sf
from faster_whisper import WhisperModel
from rapidfuzz import fuzz

BASE = "https://huggingface.co/datasets/Revai/earnings21/resolve/main"
WORK = sys.argv[1] if len(sys.argv) > 1 else "work"
SR, HOP = 16000, 0.02
FILL = {"um", "uh", "er", "ah", "hmm", "mm", "umm", "uhm"}
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def get(path, out):
    for wait in (90, 180, 300, 600, 0):
        if os.path.exists(out): return out
        try: urllib.request.urlretrieve(f"{BASE}/{path}", out + ".part"); os.rename(out + ".part", out)
        except urllib.error.HTTPError as e:                          # the host limits anonymous downloads: slow down
            if e.code != 429 or not wait: raise
            time.sleep(max(wait, int(e.headers.get("Retry-After") or 0)))
    return out


def align(x, words, speech, model):
    """Time (seconds) of every word."""
    dur, cum = len(x) / SR, np.concatenate([[0], np.cumsum(speech)]) * HOP
    at = lambda t: np.interp(t, np.arange(len(cum)) * HOP, cum)      # clock time -> voiced time
    back = lambda v: np.interp(v, cum, np.arange(len(cum)) * HOP)
    n, anchors = len(words), []
    for t0 in np.arange(60, dur - 20, 150):
        seg, _ = model.transcribe(x[int(t0 * SR):int((t0 + 15) * SR)], language="en", beam_size=1, without_timestamps=True)
        hyp = [norm(w) for s in seg for w in s.text.split()]
        hyp = [w for w in hyp if w]
        if len(hyp) < 15:
            continue
        guess = int(at(t0) / cum[-1] * n); lo, hi = max(0, guess - n // 6), min(n, guess + n // 6)
        text, best = " ".join(hyp), (0, None)
        for i in range(lo, max(lo + 1, hi - len(hyp)), 3):
            r = fuzz.ratio(text, " ".join(words[i:i + len(hyp)]))
            if r > best[0]: best = (r, i)
        if best[0] >= 72:
            i0 = max(range(max(0, best[1] - 3), best[1] + 4), key=lambda i: fuzz.ratio(text, " ".join(words[i:i + len(hyp)])))
            anchors.append((i0, at(t0)))
    keep = []                                                       # longest increasing run
    for a in sorted(anchors, key=lambda a: a[1]):
        if not keep or a[0] > keep[-1][0]: keep.append(a)
    if len(keep) < 4: return None, len(keep), len(anchors)
    idx, v = zip(*([(0, 0.0)] + keep + [(n, cum[-1])]))
    return back(np.interp(np.arange(n), idx, v)), len(keep), len(anchors)


def feats(turns, f0, db, speech):
    f, d, talk, tot, w, fill = [], [], 0, 0, 0, 0
    for a, b, nw, nf in turns:
        i, j = int((a + 1.5) / HOP), int((b - 1.5) / HOP)           # trim turn edges: alignment error
        if j - i < 150: continue
        s = speech[i:j]; f.append(f0[i:j][(f0[i:j] > 0) & s]); d.append(db[i:j][s])
        talk += s.sum(); tot += len(s); w += nw * (j - i) * HOP / (b - a); fill += nf
    if tot * HOP < 45: return None
    f, d = np.concatenate(f), np.concatenate(d)
    st = 12 * np.log2(f / 100)
    return dict(seconds=tot * HOP, pitch=np.median(st), pitch_sd=(np.percentile(st, 80) - np.percentile(st, 20)),
                loud_sd=np.std(d), pause=1 - talk / tot, rate=w / (tot * HOP), filler=100 * fill / max(w, 1))


def call(fid, model):
    rows = list(csv.DictReader(open(get(f"nlp_references/{fid}.nlp", f"{WORK}/{fid}.nlp")), delimiter="|", quoting=csv.QUOTE_NONE))
    rows = [(norm(r["token"]), r["speaker"], r["token"]) for r in rows]
    rows = [r for r in rows if r[0]]
    words, spk = [r[0] for r in rows], [r[1] for r in rows]
    wav = get(f"wav/{fid}.wav", f"{WORK}/{fid}.wav")
    x, sr = sf.read(wav, dtype="float32"); assert sr == SR
    if x.ndim > 1: x = x.mean(1)
    k = int(HOP * SR); m = len(x) // k
    db = 20 * np.log10(np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1)) + 1e-6)
    floor = np.percentile(db, 5); speech = db > max(floor + 0.35 * (np.percentile(db, 95) - floor), -55)
    speech = np.convolve(speech, np.ones(7) / 7, "same") > 0.4
    t, used, found = align(x, words, speech, model)
    out = dict(file_id=fid, anchors=used, clips_matched=found)
    if t is None: os.remove(wav); return out
    # turns, then the start of the Q&A: first question mark turn after the first third by a new speaker
    turns, i = [], 0
    while i < len(spk):
        j = i
        while j < len(spk) and spk[j] == spk[i]: j += 1
        turns.append((spk[i], i, j)); i = j
    n, qa = len(words), None
    for q in range(len(turns)):
        s, a, b = turns[q]
        if a > n * .1 and re.search(r"(first question|question comes from|question is from|our first|go ahead|line of)", " ".join(r[2].lower() for r in rows[a:b])) and b - a < 120:
            qa = a; break
    if qa is None: os.remove(wav); return out | dict(note="no Q&A found")
    cnt = lambda s, lo, hi: sum(b - a for q, a, b in turns if q == s and a >= lo and b <= hi)
    cand = [s for s in set(spk) if cnt(s, 0, qa) >= 150]
    if not cand: os.remove(wav); return out | dict(note="no executive in both parts")
    lead = max(cand, key=lambda s: cnt(s, qa, n))
    pt = parselmouth.Sound(x.astype("float64"), SR).to_pitch_ac(time_step=HOP, pitch_floor=70, pitch_ceiling=350)
    f0 = np.interp(np.arange(m) * HOP, pt.xs(), pt.selected_array["frequency"], 0, 0); f0[f0 < 70] = 0
    part = lambda lo, hi: [(t[a], t[b - 1], b - a, sum(w in FILL for w in words[a:b])) for s, a, b in turns if s == lead and a >= lo and b <= hi and b - a >= 25]
    P, Q = feats(part(0, qa), f0, db, speech), feats(part(qa, n), f0, db, speech)
    os.remove(wav)
    out |= dict(lead=lead, words_prepared=cnt(lead, 0, qa), words_qa=cnt(lead, qa, n))
    if P and Q: out |= {f"p_{k}": round(float(v), 4) for k, v in P.items()} | {f"q_{k}": round(float(v), 4) for k, v in Q.items()}
    else: out["note"] = "too little speech"
    return out


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    meta = [json.loads(l) for l in open(get("metadata.jsonl", f"{WORK}/metadata.jsonl"))]
    model, res = WhisperModel("tiny.en", device="cpu", compute_type="int8", cpu_threads=2), f"{WORK}/voice.jsonl"
    done = {json.loads(l)["file_id"] for l in open(res) if '"error ' not in l} if os.path.exists(res) else set()
    for r in sorted(meta, key=lambda r: r["audio_length"]):
        fid = re.search(r"\d+", r["file_name"])[0]
        if fid in done: continue
        try: o = call(fid, model)
        except Exception as e: o = dict(file_id=fid, note=f"error {type(e).__name__}: {e}"[:200])
        open(res, "a").write(json.dumps(o | dict(company=r["company_name"])) + "\n"); print(o, flush=True)
