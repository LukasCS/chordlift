# ChordLift 🎸

Open any song → ChordLift **transcribes the lyrics** (Whisper AI, word-level timestamps) and **detects the chords**, then places each chord right above the word being sung when it hits — Ultimate-Guitar style. Free forever. Runs entirely on your own computer.

**Made by: Lukas Brkovic Leighton**

```
C                                     G
Wise men say only fools rush in, but I
                            Am   F
cannot help falling in love with you
```

## Files
- `chordlift.py` — the desktop app (GUI + command line)
- `requirements.txt` — dependencies
- `index.html` — promo website (GitHub Pages)
- `app.html` — instant browser demo (chord detection only)

## Run it (any OS)
```bash
pip install -r requirements.txt
python chordlift.py            # opens the GUI
python chordlift.py song.mp3   # command line, prints the chart
python chordlift.py song.mp3 -m medium -l es -o chart.txt
```
First run downloads the Whisper model (~460 MB for "small"). Models: `tiny` (fast/rough) → `medium` (slow/best). `-l es` forces Spanish, etc.

You also need FFmpeg for MP3s: `winget install ffmpeg` (Windows) / `brew install ffmpeg` (Mac) / `sudo apt install ffmpeg` (Linux).

## Test it
1. Run `python chordlift.py`
2. Click **Open a song…** and pick a clear acoustic MP3 (guitar + voice works best)
3. Wait — small songs take ~1–3 min on CPU
4. The chart appears with chords aligned over the lyrics; edit anything, then **Save chart (.txt)**

## Build the Windows .exe
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name ChordLift chordlift.py
```
Your standalone app appears at `dist/ChordLift.exe`. Upload it to a GitHub **Release** so the website's download button works.

## Publish (GitHub + free website)
```bash
git init && git add . && git commit -m "ChordLift v1"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/chordlift.git
git push -u origin main
```
1. GitHub → **Settings → Pages → Deploy from branch → main / (root)** → site live at `https://YOUR_USERNAME.github.io/chordlift/`
2. GitHub → **Releases → Draft new release** → attach `dist/ChordLift.exe` → Publish
3. Replace `YOUR_USERNAME` in `index.html` with your username, push again

## Honest notes
- Detects major/minor triads (like most paid tools' base tier)
- Transcription quality depends on the vocal mix; the `medium` model is noticeably better than `small`
- Heavy distortion/rap with no harmony → noisy chord results

## License
MIT — free for everyone, forever.

## Screenshots

![The live page, screenshot 1](shots/page-1.png)
