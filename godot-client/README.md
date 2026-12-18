
## Spike verification

Run with Godot 4.x standard edition. The client is presentation-only. It reads `GET http://127.0.0.1:8000/snapshot`, filters agents whose `place` is `cafe`, and never advances or writes simulation state. If the request fails, the overlay says `fixture fallback` and five deterministic residents continue along local cafe spots.

The supplied Muse sheets are kept as source JPGs. The shader discards magenta pixels at runtime. Eight directions are present in `SpriteFrames`; northwest, west, and southwest reuse northeast, east, and southeast textures with mirrored presentation.
