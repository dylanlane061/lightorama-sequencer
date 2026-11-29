#!/usr/bin/env python3
"""Write a SYNTHETIC S6-style .loredit for testing lor_helper.py without a real show.

It follows the structure in references/schema_examples.md: CRLF line endings,
2-space indent and ' />' self-closing tags, like the .NET writer S6 uses. It is
not a real LOR file. Test against a copy of a real sequence before trusting
the output on the show.

    python make_test_fixture.py out.loredit
    python make_test_fixture.py out.loredit --faces          # plus a 4-mouth singing face (7 props)
    python make_test_fixture.py --vocal-song sung.wav        # a synthetic sung song (+ .lyrics.txt, .truth.json)
"""
import json
import math
import sys
import wave
from pathlib import Path

NONE = ("lightorama_none:FFFF0000,0;FF00FF00,0;FF0000FF,0;FFFFFF00,0;FFFFFFFF,0;FF000000,0:")
WASH = ("Mix_Average|0|0|full|20|lightorama_colorwash:FFFF0000,1;FF00FF00,0;FF0000FF,0;FFFFFF00,0;"
        "FFFFFFFF,0;FF000000,0:full,full,single_color|" + NONE)

XML = f"""<?xml version="1.0" encoding="utf-8" standalone="no"?>
<sequence saveFileVersion="15" AppVersion="6.6.0.12" id="00000000-0000-4000-8000-0000000000aa" totalCentiseconds="6000" WaveHeight="1" TimingGridIdx="0" DragEventsWithTimings="True" ChaseClearFirst="True" ChaseSameRowType="True" ChaseType="0" AudioAnalysisLevel="0" NameAreaWidth="344" ZoomWidth="15" ZoomHeight="16" musicFilename="Test\\test.mp3" GridView="Show All Items" GridViewSource="Sequence" StartColor="FFFF0000" EndColor="FF00FF00">
  <PreviewClass id="00000000-0000-4000-8000-000000000001" Name="Synthetic Display" Revision="1" EmbedBackgrounds="False">
    <PropClass id="00000000-0000-4000-8000-000000000101" Name="Matrix" DeviceType="DMX" StringType="RGB" ChannelGrid="Regular,1,1,300,0,;Regular,1,301,600,0,;Regular,1,1,300,0,;Regular,1,301,600,0,;Regular,2,1,300,0,;Regular,2,301,600,0,;Regular,2,1,300,0,;Regular,2,301,600,0,;Regular,3,1,300,0,;Regular,3,301,600,0,;Regular,3,1,300,0,;Regular,3,301,600,0,;Regular,4,1,300,0,;Regular,4,301,600,0,;Regular,4,1,300,0,;Regular,4,301,600,0," BulbShape="Circle" Parm1="16" Parm2="100" Parm3="1" MaxChannels="4800" MasterPropId="">
      <shape ShapeName="Matrix-Vertical-Rectangle" OffsetX="0" OffsetY="0.2" ScaleX="0.25" ScaleY="0.4" Radians="0" />
      <MotionRowDefaults>
        <MotionRowDefault id="00000000-0000-4000-8000-000000000201" name="Effects 01" />
        <MotionRowDefault id="00000000-0000-4000-8000-000000000202" name="Effects 02" />
      </MotionRowDefaults>
    </PropClass>
    <PropClass id="00000000-0000-4000-8000-000000000102" Name="Mini Tree 1" DeviceType="LOR" TraditionalType="Single Color" ChannelGrid="Regular,1,1,1,0,Green" BulbShape="Circle" MaxChannels="1" MasterPropId="" Parm1="1" Parm2="20">
      <shape ShapeName="Lines-Connected"><point x="-0.8" y="-0.6" /><point x="-0.6" y="-0.2" /><point x="-0.4" y="-0.6" /></shape>
    </PropClass>
    <PropClass id="00000000-0000-4000-8000-000000000103" Name="Garage Flood" DeviceType="LOR" StringType="DumbRGB" TraditionalType="Channel_per_color" ChannelGrid="Regular,1,2,2,0,Red;Regular,1,3,3,0,Green;Regular,1,4,4,0,Blue" BulbShape="Circle" MaxChannels="3" MasterPropId="">
      <shape ShapeName="Bulbs"><point x="0.6" y="-0.5" /></shape>
    </PropClass>
  </PreviewClass>
  <BeatChannels MaxDisplayedRows="10" />
  <Subsequences />
  <SequenceProps>
    <SeqProp id="00000000-0000-4000-8000-000000000101" name="Matrix" EnablePixelChannels="0" OverlayMotionRows="1">
      <track id="00000000-0000-4000-8000-000000000201" name="Effects 01">
        <effect startCentisecond="0" endCentisecond="500" intensity="100" settings="{WASH}" />
      </track>
      <track id="00000000-0000-4000-8000-000000000202" name="Effects 02" />
    </SeqProp>
    <SeqProp id="00000000-0000-4000-8000-000000000102" name="Mini Tree 1" EnablePixelChannels="0" OverlayMotionRows="0">
      <channel row="0" col="0" color="0">
        <effect startCentisecond="0" endCentisecond="100" intensity="100" settings="INTENSITY" />
      </channel>
    </SeqProp>
    <SeqProp id="00000000-0000-4000-8000-000000000103" name="Garage Flood" EnablePixelChannels="0" OverlayMotionRows="0">
      <channel row="0" col="0" color="0" />
    </SeqProp>
  </SequenceProps>
  <ArchivedProps />
  <RgbAggregates />
  <TimingGrids>
    <TimingGridFixed name="Fixed Grid: 0.05" spacing="5" />
    <TimingGridFree name="Beats">
      <timing centisecond="0" />
      <timing centisecond="52" />
      <timing centisecond="104" />
      <timing centisecond="156" />
      <timing centisecond="208" />
      <timing centisecond="1000" />
      <timing centisecond="1500" />
    </TimingGridFree>
  </TimingGrids>
  <BeatView />
  <PropViews />
  <MotionPaks />
  <pictures />
</sequence>
"""

FACE_PARTS = [  # name, points (preview space, y up)
    ("Singer Outline", [(0.62 + 0.2 * math.cos(a * math.pi / 8), 0.45 + 0.3 * math.sin(a * math.pi / 8)) for a in range(16)]),
    ("Singer Eyes Open", [(0.55, 0.55), (0.57, 0.57), (0.59, 0.55), (0.65, 0.55), (0.67, 0.57), (0.69, 0.55)]),
    ("Singer Eyes Closed", [(0.55, 0.55), (0.57, 0.55), (0.59, 0.55), (0.65, 0.55), (0.67, 0.55), (0.69, 0.55)]),
    ("Singer Mouth Closed", [(0.56 + 0.02 * k, 0.33) for k in range(7)]),
    ("Singer Mouth Half Open", [(0.62 + 0.06 * math.cos(a * math.pi / 4), 0.33 + 0.03 * math.sin(a * math.pi / 4)) for a in range(8)]),
    ("Singer Mouth Full Open", [(0.62 + 0.07 * math.cos(a * math.pi / 5), 0.31 + 0.08 * math.sin(a * math.pi / 5)) for a in range(10)]),
    ("Singer Mouth O", [(0.62 + 0.035 * math.cos(a * math.pi / 4), 0.32 + 0.06 * math.sin(a * math.pi / 4)) for a in range(8)]),
]


def with_faces(xml: str) -> str:
    props, seq = [], []
    for k, (name, pts) in enumerate(FACE_PARTS):
        pid = f"00000000-0000-4000-8000-0000000003{k:02d}"
        pts_xml = "".join(f'<point x="{x:.3f}" y="{y:.3f}" />' for x, y in pts)
        props.append(f'    <PropClass id="{pid}" Name="{name}" DeviceType="LOR" TraditionalType="Single Color" '
                     f'ChannelGrid="Regular,2,{k + 1},{k + 1},0,White" BulbShape="Circle" MaxChannels="1" MasterPropId="">\n'
                     f'      <shape ShapeName="Bulbs">{pts_xml}</shape>\n    </PropClass>\n')
        seq.append(f'    <SeqProp id="{pid}" name="{name}" EnablePixelChannels="0" OverlayMotionRows="0" />\n')
    xml = xml.replace("  </PreviewClass>", "".join(props) + "  </PreviewClass>")
    return xml.replace("  </SequenceProps>", "".join(seq) + "  </SequenceProps>")


# a sung song: (syllable, vowel mouth, seconds held); None = a breath between lines
SONG = [[("Jin", "AI", .28), ("gle", "AI", .26), ("bells", "E", .55), ("jin", "AI", .28), ("gle", "AI", .26), ("bells", "E", .62)],
        [("jin", "AI", .26), ("gle", "AI", .24), ("all", "O", .3), ("the", "AI", .2), ("way", "E", .9)],
        [("Oh", "O", .55), ("what", "AI", .3), ("fun", "AI", .4), ("it", "AI", .22), ("is", "AI", .25), ("to", "U", .3), ("ride", "AI", .8)]]
LYRICS = ["Jingle bells, jingle bells", "Jingle all the way", "Oh what fun it is to ride"]
FORMANTS = {"AI": (750, 1200, 2500), "E": (450, 2050, 2750), "O": (500, 850, 2400), "U": (330, 820, 2300)}


def vocal_song(path: Path, sr=22050, repeats=1, centre_lead=False, vocal_gain=1.0) -> None:
    """repeats: sing the verse that many times; centre_lead: add a held pad and a lead
    instrument in the centre (the hard case for finding the voice in a mix)."""
    rng = __import__("numpy").random.default_rng(3)
    np = __import__("numpy")
    song = SONG * repeats
    dur = 2.0 + sum(h + 0.07 for line in song for _, _, h in line) + 0.9 * len(song) + 2.0
    n = int(sr * dur)
    t = np.arange(n) / sr
    voc = np.zeros(n)
    truth, t0 = [], 2.0
    notes = [220, 247, 262, 247, 220, 196, 220, 247]
    q = 0
    for line in song:
        for text, vow, held in line:
            a = int(t0 * sr)
            m = int(held * sr)
            tt = np.arange(m) / sr
            f0 = notes[q % len(notes)] * (1 + 0.015 * np.sin(2 * np.pi * 5.5 * tt))
            q += 1
            ph = 2 * np.pi * np.cumsum(f0) / sr
            sig = np.zeros(m)
            for h in range(1, int(4000 / f0.max())):
                fh = h * f0.mean()
                g = sum(1 / (1 + ((fh - F) / 90) ** 2) * w for F, w in zip(FORMANTS[vow], (1, 0.6, 0.25)))
                sig += g * np.sin(h * ph)
            env = np.minimum(1, np.minimum(tt / 0.03, (held - tt) / 0.05))
            voc[a:a + m] += sig / 3 * np.clip(env, 0, 1)
            truth.append([round(t0, 3), round(t0 + held, 3), vow, text])
            t0 += held + 0.07                       # consonant dip between syllables
        t0 += 0.9                                   # a breath between lines
    left = np.zeros(n)
    right = np.zeros(n)
    for k, f in enumerate((130.8, 164.8, 196.0)):   # pads panned hard left and right (not centre)
        left += 0.12 * np.sign(np.sin(2 * np.pi * f * t + k))
        right += 0.12 * np.sin(2 * np.pi * f * 1.5 * t + 2 * k)
    centre = 0.35 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * t))   # bass
    for b in np.arange(0.0, dur, 0.5):              # kick on the beats, hats on the offbeats (centre)
        i = int(b * sr)
        m = min(n - i, int(0.15 * sr))
        tt = np.arange(m) / sr
        centre[i:i + m] += 0.8 * np.sin(2 * np.pi * (50 + 90 * np.exp(-tt * 35)) * tt) * np.exp(-tt * 18)
        j = int((b + 0.25) * sr)
        mm = min(n - j, int(0.04 * sr))
        if mm > 0:
            centre[j:j + mm] += 0.15 * rng.standard_normal(mm) * np.exp(-np.arange(mm) / sr * 80)
    if centre_lead:
        centre += 0.10 * np.sin(2 * np.pi * 330 * t) + 0.05 * np.sin(2 * np.pi * 660 * t)   # a held centre pad
        k = 0
        for a, b in zip([x[1] for x in truth], [x[0] for x in truth][1:]):   # a lead line in the breaths
            if b - a > 0.5:
                for j in range(3):
                    i0, m = int((a + 0.1 + j * 0.25) * sr), int(0.2 * sr)
                    tt = np.arange(m) / sr
                    f = (392, 440, 494)[(j + k) % 3]
                    centre[i0:i0 + m] += 0.3 * (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 6)
                k += 1
    voc *= vocal_gain
    L = left + centre + voc
    R = right + centre + voc
    peak = max(np.abs(L).max(), np.abs(R).max())
    data = (np.vstack([L, R]).T / peak * 0.9 * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(data.tobytes())
    stem = path.with_suffix("")
    vv = (voc / np.abs(voc).max() * 0.9 * 32767).astype(np.int16)
    with wave.open(str(stem) + ".vocals.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(vv.tobytes())
    Path(str(stem) + ".lyrics.txt").write_text("\n".join(LYRICS * repeats) + "\n", encoding="utf-8")
    Path(str(stem) + ".truth.json").write_text(json.dumps({"syllables": truth}), encoding="utf-8")


if __name__ == "__main__":
    if "--vocal-song" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--vocal-song") + 1])
        vocal_song(out)
        print(f"wrote {out} (+ .vocals.wav, .lyrics.txt, .truth.json)")
        sys.exit(0)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0] if args else "synthetic_test.loredit")
    xml = with_faces(XML) if "--faces" in sys.argv else XML
    out.write_bytes(xml.replace("\n", "\r\n").encode("utf-8"))
    print(f"wrote {out}")
