#!/usr/bin/env python3
"""
ChordLift Desktop — upload any song, get lyrics + chords with each chord
placed right where it's sung. Free forever.
Made by: Lukas Brkovic Leighton
"""
import os, sys, threading
import numpy as np

NOTES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]

def build_templates():
    tpls = []
    for r in range(12):
        maj = np.zeros(12); maj[[r,(r+4)%12,(r+7)%12]] = 1
        mnr = np.zeros(12); mnr[[r,(r+3)%12,(r+7)%12]] = 1
        tpls.append((NOTES[r], maj))
        tpls.append((NOTES[r]+"m", mnr))
    return tpls
TEMPLATES = build_templates()

# ---------------- Chord detection ----------------
def extract_audio_if_video(path, log=print):
    """MP4/MOV/MKV/WEBM: pull the audio track out with ffmpeg first."""
    if os.path.splitext(path)[1].lower() not in (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"):
        return path
    import subprocess, tempfile
    out = os.path.join(tempfile.gettempdir(), "chordlift_audio.wav")
    log("Video file detected — extracting audio with ffmpeg...")
    subprocess.run(["ffmpeg", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "22050", out],
                   check=True, capture_output=True)
    return out

def detect_chords(path, log=print):
    import librosa
    log("Loading audio...")
    y, sr = librosa.load(path, sr=22050, mono=True)
    log("Computing chromagram...")
    hop = 4096
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop)
    log("Matching chord templates...")
    labels = []
    for i in range(chroma.shape[1]):
        v = chroma[:, i]
        if v.sum() < 1e-6:
            labels.append(None); continue
        best, bs = None, -1
        for name, t in TEMPLATES:
            s = float(np.dot(v, t) / (np.linalg.norm(v) * np.linalg.norm(t) + 1e-9))
            if s > bs: bs, best = s, name
        labels.append(best if bs > 0.5 else None)
    # mode smoothing, window 5
    sm = []
    for i in range(len(labels)):
        w = {}
        for j in range(max(0, i-2), min(len(labels), i+3)):
            if labels[j]: w[labels[j]] = w.get(labels[j], 0) + 1
        sm.append(max(w, key=w.get) if w else None)
    # merge into segments, drop < 0.55 s
    segs = []
    for i, name in enumerate(sm):
        if not name: continue
        if segs and segs[-1]["name"] == name:
            segs[-1]["end"] = times[i]
        else:
            segs.append({"name": name, "start": float(times[i]), "end": float(times[i])})
    segs = [s for s in segs if s["end"] - s["start"] >= 0.55]
    merged = []
    for s in segs:
        if merged and merged[-1]["name"] == s["name"]:
            merged[-1]["end"] = s["end"]
        else:
            merged.append(dict(s))
    # key estimate
    total = chroma.sum(axis=1)
    key, ks = "?", -1
    for name, t in TEMPLATES:
        s = float(np.dot(total, t) / (np.linalg.norm(total) * np.linalg.norm(t) + 1e-9))
        if s > ks: ks, key = s, name
    log(f"Found {len(merged)} chord changes. Key: {key}")
    return merged, key

# ---------------- Lyrics transcription ----------------
def transcribe(path, model_size="small", language=None, log=print):
    from faster_whisper import WhisperModel
    log(f"Loading Whisper '{model_size}' model (first run downloads it)...")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    log("Transcribing lyrics (word timestamps on)...")
    segments, info = model.transcribe(path, word_timestamps=True, language=language, vad_filter=True)
    words = []
    for seg in segments:
        for w in (seg.words or []):
            words.append({"text": w.word.strip(), "start": float(w.start), "end": float(w.end)})
    log(f"Transcribed {len(words)} words (language: {info.language}).")
    return words

# ---------------- Alignment ----------------
def build_chart(words, chords, line_gap=1.0, max_line_words=9):
    """Place each chord above the word being sung when the chord starts."""
    # assign chords to words
    placements = {}  # word index -> chord name
    for c in chords:
        idx = None
        for i, w in enumerate(words):
            if w["end"] >= c["start"]:
                idx = i; break
        if idx is None and words:
            idx = len(words) - 1
        if idx is not None and idx not in placements:
            placements[idx] = c["name"]
    # break words into lines on pauses
    lines, cur = [], []
    for i, w in enumerate(words):
        if cur and (w["start"] - words[i-1]["end"] > line_gap or len(cur) >= max_line_words):
            lines.append(cur); cur = []
        cur.append(i)
    if cur: lines.append(cur)
    # render
    out = []
    for line in lines:
        cl, ll = "", ""
        for i in line:
            col = len(ll)
            if i in placements:
                cl += " " * max(0, col - len(cl)) + placements[i]
            ll += words[i]["text"] + " "
        if cl.strip(): out.append(cl)
        out.append(ll.rstrip())
    # chords sounding before the first word (intro)
    if words:
        intro = [c["name"] for c in chords if c["start"] < words[0]["start"] - 0.5]
        if intro:
            out.insert(0, "[Intro] " + " ".join(intro))
            out.insert(1, "")
    return "\n".join(out)

def process(path, model_size="small", language=None, log=print):
    path = extract_audio_if_video(path, log)
    chords, key = detect_chords(path, log)
    words = transcribe(path, model_size, language, log)
    chart = build_chart(words, chords)
    header = (f"{os.path.basename(path)}\nKey: {key}\n"
              f"{'='*46}\n\n")
    footer = "\n\n— Made with ChordLift (free) · Made by: Lukas Brkovic Leighton\n"
    return header + chart + footer

# ---------------- GUI ----------------
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox
    root = tk.Tk()
    root.title("ChordLift — chords on the lyrics, free")
    root.geometry("840x640")
    root.configure(bg="#FBF7F0")

    top = tk.Frame(root, bg="#FBF7F0"); top.pack(fill="x", padx=14, pady=10)
    tk.Label(top, text="ChordLift", font=("Georgia", 20, "bold"), bg="#FBF7F0", fg="#23222B").pack(side="left")
    tk.Label(top, text="  Made by: Lukas Brkovic Leighton · Free", font=("Consolas", 9),
             bg="#FBF7F0", fg="#8B8578").pack(side="left", pady=(8,0))

    bar = tk.Frame(root, bg="#FBF7F0"); bar.pack(fill="x", padx=14)
    model_var = tk.StringVar(value="small")
    ttk.Combobox(bar, textvariable=model_var, values=["tiny","base","small","medium"],
                 width=8, state="readonly").pack(side="right")
    tk.Label(bar, text="Whisper model:", bg="#FBF7F0", font=("Consolas", 9)).pack(side="right", padx=4)

    btn = tk.Button(bar, text="  Open a song…  ", font=("Consolas", 11, "bold"),
                    bg="#E2741C", fg="white", relief="flat", cursor="hand2")
    btn.pack(side="left")
    save_btn = tk.Button(bar, text="  Save chart (.txt)  ", font=("Consolas", 11),
                         bg="white", relief="solid", bd=1, state="disabled")
    save_btn.pack(side="left", padx=8)

    status = tk.Label(root, text="Pick an MP3/WAV/M4A/MP4 — lyrics + chords come out aligned.",
                      bg="#FBF7F0", fg="#8B8578", font=("Consolas", 9), anchor="w")
    status.pack(fill="x", padx=14, pady=(6,0))

    text = tk.Text(root, font=("Consolas", 11), bg="#FFFDF9", fg="#23222B",
                   relief="solid", bd=1, wrap="none")
    text.pack(fill="both", expand=True, padx=14, pady=10)
    text.tag_configure("hint", foreground="#8B8578")
    text.insert("1.0", "Your chart will appear here.\n\nChord names land on their own line "
                       "right above the word where the chord hits — Ultimate Guitar style.", "hint")

    state = {"chart": None}

    def log(msg):
        root.after(0, lambda: status.config(text=msg))

    def worker(path):
        try:
            chart = process(path, model_size=model_var.get(), log=log)
            state["chart"] = chart
            def done():
                text.delete("1.0", "end"); text.insert("1.0", chart)
                save_btn.config(state="normal"); btn.config(state="normal")
                status.config(text="Done. Edit freely, then save.")
            root.after(0, done)
        except Exception as e:
            root.after(0, lambda: (messagebox.showerror("ChordLift", str(e)),
                                   btn.config(state="normal"),
                                   status.config(text="Error — see message.")))

    def open_song():
        path = filedialog.askopenfilename(filetypes=[("Audio", "*.mp3 *.wav *.m4a *.flac *.ogg *.mp4 *.mov *.mkv *.webm"), ("All files", "*.*")])
        if not path: return
        btn.config(state="disabled"); save_btn.config(state="disabled")
        text.delete("1.0", "end")
        threading.Thread(target=worker, args=(path,), daemon=True).start()

    def save():
        out = filedialog.asksaveasfilename(defaultextension=".txt",
                                           initialfile="chordlift-chart.txt")
        if out:
            with open(out, "w", encoding="utf-8") as f:
                f.write(text.get("1.0", "end"))
            status.config(text=f"Saved to {out}")

    btn.config(command=open_song); save_btn.config(command=save)
    root.mainloop()

# ---------------- CLI ----------------
def main():
    import argparse
    p = argparse.ArgumentParser(description="ChordLift — lyrics + chords from any song")
    p.add_argument("audio", nargs="?", help="audio file (omit to open the GUI)")
    p.add_argument("-m", "--model", default="small", choices=["tiny","base","small","medium","large-v3"])
    p.add_argument("-l", "--language", default=None, help="force language code, e.g. en, es")
    p.add_argument("-o", "--output", default=None, help="save chart to this .txt file")
    a = p.parse_args()
    if not a.audio:
        run_gui(); return
    chart = process(a.audio, a.model, a.language)
    print("\n" + chart)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(chart)
        print(f"Saved -> {a.output}")

if __name__ == "__main__":
    main()
