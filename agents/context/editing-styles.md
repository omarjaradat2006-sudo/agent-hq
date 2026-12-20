# TikTok GO editing styles - v1, 2026-12-20

Built from the Krevo "talking-head pack" ad (the only reference Omar has), rebuilt our own way.
Every style uses the same engine: Whisper word timings -> face box -> edit plan (keywords, zooms, cuts, graphics) -> HTML/Chrome overlay render -> preview sheet check -> 1080x1920 MP4.
Base rules for all styles (from the Dec 20 research report): cut every pause over 0.35 s, no dead air, a visual change every 2-2.5 s, captions of at most 3 words on screen, the hook is the first sound.

Auto-pick (Omar can override in TikTok GO): match the script's pillar.

| Style | Pillar default | Feel |
|---|---|---|
| Copper Luxe | Deen, sit-down talks | classy, calm, respected |
| Money Motion (from Hot Mic) | Money | loud, energetic, numbers |
| Night Cut (from Acid Night) | Urgency | dark, intense, late-night grind |
| Signal (from Tech Flash) | Body, challenge updates | warm, clean, voice-note feel |
| Builder (from the ad itself) | Money: building-in-public / own products | explainer, UI cards |

## 1. Copper Luxe (the brand's default "respected" look)
- Grade: lower saturation (~0.75), slight warm shadows, gentle contrast, soft vignette. Optional black-and-white for the hook line only.
- Frame: thin copper border (#B87333, 3 px) inset 24 px with 28 px rounded corners.
- Captions: small, clean, white sentence-case (Inter or SF Pro Semibold, ~54 px at 1080 w), lower third, 1-3 words, no box. Keywords in copper.
- Motion: slow push-in (100% -> 106% over each sentence), soft cut-zoom to 115% on key lines only. No shakes.
- Graphics: rare; a single copper underline or number card. No emojis, no stickers.

## 2. Money Motion (from Hot Mic)
- Grade: warm, punchy, slightly higher contrast.
- Captions: BIG uppercase italic heavy (Montserrat ExtraBold Italic / Anton), 2 stacked lines centered at the chest, white with key word in yellow (#FFE14D); negative words in red (#FF3B3B) with strike-through allowed. Each word pops in (scale 85% -> 100%, 120 ms).
- Motion: punch-in zoom (100% -> 118%) on every number or money word, whip/zoom-blur between sections.
- Graphics: number counters ("$0 -> $1,200"), prop pop-ins (cash, phone, receipt), 1 per 4-6 s.

## 3. Night Cut (from Acid Night)
- Grade: dark, crushed blacks, cool shadows with red highlights.
- Frame: camera viewfinder overlay - corner brackets, red "REC" dot + timer top-left.
- Captions: lowercase small question pills (dark red #8B0F1A fill, white text) for setup lines; key line in huge neon lime (#C6FF3D) bold, mixed case, slight glow.
- Motion: hard cuts, quick 110% zoom-ins, short flash frames on the payoff.

## 4. Signal (from Tech Flash)
- Background treatment: warm peach/tan grade (#E8B68C tones); subject centered.
- Graphics: voice-note pill (waveform + timer) that plays during the hook; pulsing concentric rings behind the head on key lines.
- Captions: medium white bold, sentence-case, centered under the chin, 1-3 words.
- Motion: smooth 105% breathing zoom, ring pulse on emphasis.

## 5. Builder (from the ad's own format)
- Background: soft grass/sky or green grid (#1F6F2A) with depth blur; Omar's clip sits in a rounded phone card, or a 2D avatar of Omar when there's no footage.
- Text: short headline at top, plain bold white + second line in serif italic coral (#F4A58A).
- Graphics: glassy UI cards (Claude/terminal window, checklist that ticks items off, code card), small green step pill ("day 3 / 7").
- Use for: building LinkedAI / Growth Architect / AI systems in public (max 1 in 7 videos).

## Never (all styles)
Emojis, clown stickers, meme sounds, captions over the face, more than 3 words on screen, fake wealth props.
