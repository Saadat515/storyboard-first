# Transcription stage

## When it runs
- Raw talking footage (a presenter, an interview, a voice note over B-roll) gets transcribed **before** storyboarding. Shot boundaries, hooks and on-screen text come from what is actually said and when, not from watching once and guessing.
- Skip it when a clean text script already exists and the footage follows it; transcribe anyway when the spoken take drifts from the script.

## Tested route: sherpa-onnx + Whisper turbo
- The route that worked in testing: **sherpa-onnx** running the **Whisper turbo** model, with the language set to **`fa`** for Persian/Dari speech. It runs locally and offline once the model is downloaded, which matters on slow connections: download the model once, transcribe every project after that without upload waits.
- Install: `pip install -U sherpa-onnx` (provides the `sherpa-onnx-offline` command). Record the version you actually used in the project notes — `sherpa-onnx-offline --help` or `pip show sherpa-onnx` — and pin that version (`pip install sherpa-onnx==<version>`) when a project must reproduce a transcript exactly. Segment timestamps need a current release; if `--whisper-enable-segment-timestamps` is rejected as unknown, upgrade before transcribing.
- Model: the `sherpa-onnx-whisper-turbo` archive from the k2-fsa sherpa-onnx releases (the Whisper large-v3-turbo ONNX export). Unpacked it contains `turbo-encoder.int8.onnx`, `turbo-decoder.int8.onnx` and `turbo-tokens.txt`. Keep the three files together; the command below points at them.
- Extract audio first (mono 16 kHz WAV via ffmpeg), then transcribe; sherpa-onnx expects that format:
  ```bash
  ffmpeg -i input.mp4 -vn -ac 1 -ar 16000 audio.wav
  sherpa-onnx-offline \
    --whisper-encoder=./sherpa-onnx-whisper-turbo/turbo-encoder.int8.onnx \
    --whisper-decoder=./sherpa-onnx-whisper-turbo/turbo-decoder.int8.onnx \
    --tokens=./sherpa-onnx-whisper-turbo/turbo-tokens.txt \
    --whisper-language=fa \
    --whisper-task=transcribe \
    --whisper-enable-segment-timestamps=true \
    audio.wav
  ```
- Set the language explicitly. Auto-detection on short or noisy Persian clips drifts to Arabic or Urdu and wrecks the transcript.

## Output that feeds the storyboard
- Timed segments, one per spoken phrase: `start`, `end`, `text`. Keep the raw transcript file next to the project; it is evidence, like the manifest.
- Shot breakdown reads the segments: a new idea or a pause usually means a new shot; the strongest line in the first segments is the hook candidate; segment start/end times become panel time ranges.
- On-screen text is quoted from the transcript, never paraphrased from memory. Mark any word the transcriber was unsure of and check it against the audio before it reaches a panel.

## Honest limits
- Whisper turbo on Persian is good, not perfect: names, brands, numbers and Dari-specific words are the usual errors. A human pass over the transcript is part of the stage, not an optional extra.
- Word-level timestamps from this route are approximate. Use segment timing for shot planning; do not promise frame-exact word highlighting from it.
- Music under speech, overlapping voices and room echo all degrade accuracy. If the transcript comes back garbled, say so and storyboard from a manual listen instead of building on bad text.
- Pashto is not covered by this tested route; do not promise it.
