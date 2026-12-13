# AI tune: phase A of the AI overhaul (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A library patch for **test builds only**. It changes a few constants in
the opponent AI, as phase A of the AI overhaul (#1548 home, #1549 spec
and decisions). Nothing reaches players until the whole overhaul is
tested (Tom, 2026-12-08).

Each change is its own part, so each can be tested alone:

| Part | What changes in game | Default |
|---|---|---|
| `a1` | **Corner speed per skill.** Easy (skill 0) takes corners at 80 % of the car's limit instead of 50 %; skill 100 stays at 100 %. The player's brake assist is unchanged. | `--easy 0.80` |
| `menu` | **Debug menu AI Skill: Hard sets skill 85**, which is 97 % with `a1`, and still reads "Hard". | on |
| `a1b` | **Full braking at every skill** (today low skills plan their braking at 80–100 % of the car's brakes). Not in the default parts: test it against the default. | off |
| `a2` | **Slide lift at 500 for every AI car.** Cars with the downforce flag (every NASCAR car) lifted off the throttle at half the slide. | on |
| `a3` | **First-lap follow window 1.5 s** instead of 5 s: the AI stops braking for cars far ahead in the first 20 s of a race. | `--follow-window 1.5` |
| `a4` | **Lift instead of full brake** when the car ahead blocks. Braking for a corner and reversing out of a stuck spot still brake fully. | on |
| `a5` | **Narrower stagger** (None and Set skill): the gap between AI cars ÷ 4, so the field spans about 23–30 skill points instead of about 84. | `--stagger-div 4` |
| `a6` | **Off-line cut from 1.0 m** instead of 0.25 m: the AI slows for being off its line only past 1 m (full 10 % cut at 2 m). | `--deadzone 1.0` |
| `a7` | **Faster sideways moves** (dodging and returning to the line): 5 % of the way per AI update instead of 2.5 %. | `--dodge 0.05` |

Pro (the level above Hard) comes with phase B.

## Use

```sh
python3 tools/rr3_ai_tune.py check libRealRacing3.so
python3 tools/rr3_ai_tune.py patch libRealRacing3.so libRealRacing3.new.so
python3 tools/rr3_ai_tune.py patch libRealRacing3.so libRealRacing3.new.so --parts a1,menu --easy 0.75
python3 tools/rr3_ai_tune.py patch libRealRacing3.so libRealRacing3.new.so --parts a1b
python3 tools/rr3_ai_tune.py patch libRealRacing3.new.so libRealRacing3.so --restore
```

`patch` writes the parts named (default: every part but `a1b`) and leaves
the others as they are. Values the instruction can't hold are refused:
`--follow-window` and `--deadzone` take values like 1.0, 1.25, 1.5, 2.0
(1/16 steps up to 2, 1/8 up to 4); `--stagger-div` 2, 4 or 8.
`rr3_build.py patches` lists it as e.g.
`ai-tune=a1:0.8+menu+a2+a3:1.5+a4+a5:4+a6:1+a7:0.05`.

Works next to the AI bench (`rr3_ai_bench.py`), whose lap-time file
measures each part.

## Side effects of Hard at 85 (accepted for phase A)

The debug menu's Hard now sets skill 85. Besides corner speed, skill also
sets:
- **the grace after a contact**: 1.4 s instead of 0.75 s;
- **the simulated finish times after a quit**, from EA's lap-time file at
  skill 85, so about 8 % slower than Hard drives;
- **NASCAR events' random skill drift**, which starts from 85;
- **Show Skill in Name**, which shows 85.

A Hard of 100 saved by an older build reads "Adaptive" until the entry is
tapped once.

## Status

`rr3_ai_tune.py` v1 (2026-12-10), with an emulator test
(`tools/tests/rr3_ai_tune_test.py`). Not in a build, not tested in game.

Details, every changed word and the site checks:
[details/ai-tune-details.md](details/ai-tune-details.md).
