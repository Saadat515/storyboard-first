# Storyboard method

## Breaking material into shots
- One idea per shot. If a shot needs two sentences to explain, it is two shots.
- Hook first: contradiction, question or sensory beauty inside two seconds.
- Closing shot last and longest: the line or image worth remembering gets the hold.
- Middle shots escalate or deepen, never repeat the same information at the same scale.

## What each panel carries
- Shot number and time range in frames and seconds.
- Framing and camera: close-up, wide, push-in, orbit, static.
- Action in one line.
- On-screen text exactly as it will appear, or none.
- Sound cue: voice line, music event, effect, ambience.
- Source: raw footage, generated still, AI loop, hand-built motion.

## Timing
- Durations follow beats and reading time, not habit. State tempo when music drives the cut.
- Total duration is the sum of panels. Show it and defend it against the format.

## Matching a reference's motion
- Frames show structure; they do not show timing. Before copying a reference, run `scripts/motion_measure.py <reference.mp4>` (raise `--fps` for short moves) and read its cut points, motion segments and easing labels.
- Use the output concretely: cut points become panel boundaries, motion start/stop times become entrance and settle durations in frames, and the easing label (ease-in, ease-out, ease-in-out, linear, abrupt) is what the build must reproduce, not a guessed curve.
- Check the numbers against the frames. Frame differencing also registers camera moves, grain and compression noise, so a segment the eye cannot see is probably noise, and a slow drift may sit under the threshold.
- When the reference's move is shorter than the sampling step, the easing label is unreliable; say so instead of inventing a curve.

## Talking footage
- Transcribe first (see transcription.md), then break shots on spoken phrases: segment boundaries and pauses are the natural panel edges, and on-screen text quotes the transcript exactly.

## Approval conversation
- Mark the decisions the user owns: palette, order, cuts, additions, text, ending.
- Recommend one option where taste is open, and say why in one sentence.
- Two paths, never merged: clean approval locks and starts production; change notes go back for a revised board and a second approval. "Approved, apply my changes in production" is not an approval of anything the user has seen.
- Revise changed panels only, keep shot ids stable, bump the board version, and lock before production. The input shape for all of this is references/input-schema.md.
