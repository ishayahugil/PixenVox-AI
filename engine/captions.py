"""Captions timed from the voice audio. Word times are estimates inside each spoken phrase."""
import re

from .mouth import WEIGHT, spoken_phrases, visemes


def cues(lines, fps, max_words, max_chars, hold=0.25):
    out = []
    for l in lines:
        mine, words = [], l["text"].split()
        for phrase, frames in spoken_phrases(l["text"], l["env"]):
            # take the original words back, with their punctuation
            count = len(re.findall(r"[A-Za-z0-9'’-]+", phrase))
            part, words = words[:count], words[count:]
            weights = [sum(WEIGHT[s] for s in visemes(w)) or 1 for w in part]
            total, done, i = sum(weights), 0, 0
            groups = _groups(part, max_words, max_chars)
            for g in groups:
                start = frames[min(len(frames) - 1, int(done / total * len(frames)))]
                done += sum(weights[i:i + len(g)])
                i += len(g)
                end = frames[min(len(frames) - 1, int(done / total * len(frames)))]
                mine.append([l["at"] + start / fps, l["at"] + (end + 1) / fps, " ".join(g)])
        for a, b in zip(mine, mine[1:]):
            a[1] = min(b[0], a[1] + hold)
        if mine:
            mine[-1][1] += hold
        out += mine
    for a, b in zip(out, out[1:]):
        a[1] = min(a[1], b[0])
    return [(round(a, 3), round(b, 3), t) for a, b, t in out]


def _groups(words, max_words, max_chars):
    """Fewest groups that fit, kept as even as possible."""
    for n in range(1, len(words) + 1):
        size, extra, out, i = len(words) // n, len(words) % n, [], 0
        for k in range(n):
            step = size + (1 if k < extra else 0)
            out.append(words[i:i + step])
            i += step
        if all(len(g) <= max_words and len(" ".join(g)) <= max_chars for g in out):
            return out
    return [[w] for w in words]


def _stamp(t, sep, digits):
    unit = 10 ** digits
    n = round(t * unit)
    s = n // unit
    return f"{s // 3600:0{1 if digits == 2 else 2}d}:{s // 60 % 60:02d}:{s % 60:02d}{sep}{n % unit:0{digits}d}"


def srt(items):
    return "\n".join(f"{i}\n{_stamp(a, ',', 3)} --> {_stamp(b, ',', 3)}\n{t}\n" for i, (a, b, t) in enumerate(items, 1))


def ass(items, style):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV
Style: Main,{style['font']},{style['size']},&H00FFFFFF,&H00140C08,&H80000000,0,1,{style['outline']},4,5,0,0,0

[Events]
Format: Layer,Start,End,Style,Text
"""
    pos = f"\\pos(540,{round(1920 * style['height'])})"
    pop = "\\fscx82\\fscy82\\t(0,90,\\fscx105\\fscy105)\\t(90,170,\\fscx100\\fscy100)"
    return head + "".join(f"Dialogue: 0,{_stamp(a, '.', 2)},{_stamp(b, '.', 2)},Main,{{{pos}{pop}}}{t}\n" for a, b, t in items)
