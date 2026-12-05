# Android runtime UX templates

## The Problem (Why This Exists)

First-launch imports can overwrite saves, Bluetooth route changes can mute a
legacy audio engine, and external controllers need a stable translation layer.

## How It Works (Mechanism & Architecture)

```text
signed package -> bounded payload stamp/import -> runtime handoff
audio callbacks ----350 ms debounce----> engine reset hook
key/motion events ---------------------> action mapping
```

The templates separate preparation from gameplay, preserve existing data, and
keep route callbacks off the render thread.

## Key Design Decisions & Trade-offs

Metadata stamps avoid hashing every unchanged file while size/time changes force
full verification. Debouncing prevents route storms; it is safer than blocking
the audio or GLES thread on every device callback.

## How to Adapt to Your Project

Copy the Java templates into an API-26 module, bind the payload root and the
engine-specific audio reset callback, then map `KeyEvent`/`MotionEvent` values
to project actions without embedding a game-specific table here.

## Verification Boundaries & Known Limits

Synthetic host tests cover stamp invalidation and route debounce state. A real
device is required for codec, OpenSL ES, controller firmware, display mode, and
save-reload behavior.

