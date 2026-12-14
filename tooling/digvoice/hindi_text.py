"""Make Hinglish lecture voice text speakable by the local voice (IndicF5 reads Devanagari only;
English words in English letters are silently DROPPED by it).

to_devanagari(text) -> (spoken_text, unknown_words)
  - removes ElevenLabs audio tags like [curious]
  - English words -> Devanagari from hinglish_words.json (case-insensitive; "Young's" -> key "young's")
  - single capital letters / acronyms not in the list are spelled letter by letter (GATE is in the list as गेट)
  - numbers written in digits -> Hindi number words (incl. decimals "point ...")
  - unknown English words are returned so the caller can stop and get them added to the list

CLI:
  py hindi_text.py scan <script.json> [...]   list English words that are not in the list yet
  py hindi_text.py say "<text>"               show what the voice will be given
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORDS_FILE = os.path.join(HERE, "hinglish_words.json")

LETTERS = {"a": "ए", "b": "बी", "c": "सी", "d": "डी", "e": "ई", "f": "एफ़", "g": "जी", "h": "एच", "i": "आई",
           "j": "जे", "k": "के", "l": "एल", "m": "एम", "n": "एन", "o": "ओ", "p": "पी", "q": "क्यू", "r": "आर",
           "s": "एस", "t": "टी", "u": "यू", "v": "वी", "w": "डब्ल्यू", "x": "एक्स", "y": "वाई", "z": "ज़ेड"}

ONES = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
        "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस "
        "सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
        "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ "
        "अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी "
        "बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानबे बानबे तिरानबे चौरानबे पंचानबे छियानबे "
        "सत्तानबे अट्ठानबे निन्यानबे").split()
DIGIT = ONES[:10]


def number_words(n):
    """integer -> Hindi words, Indian grouping (lakh, crore)"""
    if n < 100: return ONES[n]
    out = []
    for size, name in ((10 ** 7, "करोड़"), (10 ** 5, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            out.append(number_words(n // size) + " " + name); n %= size
    if n: out.append(ONES[n])
    return " ".join(out)


MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
ORD_EN = {1: "फ़र्स्ट", 2: "सेकंड", 3: "थर्ड", 4: "फ़ोर्थ", 5: "फ़िफ़्थ", 6: "सिक्स्थ", 7: "सेवंथ", 8: "एट्थ", 9: "नाइंथ",
          10: "टेंथ", 11: "इलेवंथ", 12: "ट्वेल्फ़्थ"}


def _year_or_number(s):
    """1100-1999 written as a bare 4-digit number is read the Hindi way: 1995 -> उन्नीस सौ पंचानबे"""
    n = int(s)
    if len(s) == 4 and 1100 <= n <= 1999:
        return ONES[n // 100] + " सौ" + (" " + ONES[n % 100] if n % 100 else "")
    return say_number(s)


def _dates_money_times(t):
    """Patterns the voice would otherwise misread (IndicF5 skips ₹ and Latin letters/digits silently):
    28/12/2026, 28-12-2026, 28.12.2026 -> अट्ठाईस दिसंबर दो हज़ार छब्बीस;  ₹472, Rs. 472, INR 472, ₹500/- -> चार सौ
    बहत्तर रुपये;  10:30 AM -> सुबह दस बजकर तीस मिनट;  1st, 12th -> फ़र्स्ट, ट्वेल्फ़्थ (13th -> तेरहवाँ)."""
    def date(m):                                        # groups: day, separator, month, year
        d, mo, y = int(m.group(1)), int(m.group(3)), m.group(4)
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        y = ("20" + y) if len(y) == 2 else y
        return f" {ONES[d]} {MONTHS[mo - 1]} {_year_or_number(y)} "
    t = re.sub(r"(?<![\d.])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\d.])", date, t)
    t = re.sub(r"(?:₹|\bRs\.?|\bINR)\s*(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?", lambda m: f" {say_number(m.group(1))} रुपये ", t)

    def clock(m):
        h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower().replace(".", "")
        if h > 23 or mi > 59:
            return m.group(0)
        part = ""
        if ap == "am": part = "सुबह " if h != 12 else "रात "
        elif ap == "pm": part = "दोपहर " if h in (12, 1, 2, 3) else "शाम " if h in (4, 5, 6) else "रात "
        return f" {part}{ONES[h]} " + (f"बजकर {ONES[mi]} मिनट " if mi else "बजे ")
    # only clear clock times (AM/PM, IST or बजे after it): "1:20" in a ratio must stay a ratio
    t = re.sub(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])\s*(AM|PM|am|pm|a\.m\.|p\.m\.|IST|(?=बजे))", clock, t)

    def ordinal(m):                                     # 21st December -> इक्कीस दिसंबर (a date), 12th -> ट्वेल्फ़्थ
        n = int(m.group(1))
        if m.group(2):
            return f" {ONES[n] if n < 100 else number_words(n)} "
        return f" {ORD_EN[n]} " if n in ORD_EN else f" {number_words(n)}वाँ "
    month = r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
    t = re.sub(rf"(?<![\w.])(\d{{1,3}})(?:st|nd|rd|th)\b(?=(\s*(?:of\s+)?(?:{month})[a-z]*\b))?", ordinal, t,
               flags=re.IGNORECASE)
    t = re.sub(r"(?<![\w.,])(1[1-9]\d\d)(?![\w.,]|\.\d)", lambda m: _year_or_number(m.group(1)), t)
    return t


def say_number(s):
    s = s.replace(",", "")
    neg = s.startswith("-"); s = s.lstrip("-")
    if "." in s:
        a, b = s.split(".", 1)
        w = (number_words(int(a)) if a else "शून्य") + " पॉइंट " + " ".join(DIGIT[int(c)] for c in b if c.isdigit())
    else:
        w = number_words(int(s)) if len(s) <= 9 else " ".join(DIGIT[int(c)] for c in s)
    return ("माइनस " if neg else "") + w


def load_words():
    try:
        return {k.lower(): v for k, v in json.load(open(WORDS_FILE, encoding="utf-8")).items()}
    except FileNotFoundError:
        return {}


_WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")


def to_devanagari(text, words=None):
    words = load_words() if words is None else words
    unknown = []
    t = re.sub(r"\[[^\]]*\]", " ", text)                # ElevenLabs audio tags
    t = t.replace("’", "'").replace("%", " परसेंट")
    t = _dates_money_times(t)                           # before "/", "-" and digits are touched
    for a, b in (("=", " बराबर "), ("+", " प्लस "), ("×", " इनटू "), ("÷", " डिवाइडेड बाय "), ("/", " बटा "),
                 ("&", " एंड "), ("°", " डिग्री")):
        t = t.replace(a, b)
    t = re.sub(r"(\d)\s*-\s*(\d)", r"\1 से \2", t)       # 10-11 -> 10 से 11
    t = _NUM.sub(lambda m: say_number(m.group(0)), t)

    def rep(m):
        w = m.group(0); k = w.lower()
        if k in words: return words[k]
        if k.endswith("'s") and k[:-2] in words: return words[k[:-2]] + "ज़"
        if len(w) <= 4 and w.isupper():                 # unknown acronym: spell it
            return " ".join(LETTERS[c] for c in k)
        if len(w) == 1: return LETTERS[k]
        unknown.append(w); return w
    t = _WORD.sub(rep, t)
    t = re.sub(r"[ \t]+", " ", t).strip()
    # (tested 14 Dec 2026: removing the space in "मिलीमीटर्स ।" made no measurable difference, and it would change
    #  6% of lecture lines, so they would be voiced again on a rebuild - left as it is)
    return t, sorted(set(unknown), key=str.lower)


def scan(paths):
    words = load_words(); miss = {}
    for p in paths:
        for s in json.load(open(p, encoding="utf-8"))["segments"]:
            for w in to_devanagari(s["voice"].replace("^", ""), words)[1]:
                miss.setdefault(w.lower(), w)
    return sorted(miss.values(), key=str.lower)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "scan":
        m = scan(sys.argv[2:]); print(len(m), "English words not in hinglish_words.json:"); print("\n".join(m))
        sys.exit(1 if m else 0)
    elif len(sys.argv) > 2 and sys.argv[1] == "say":
        out, unk = to_devanagari(" ".join(sys.argv[2:])); print(out); print("unknown:", unk) if unk else None
    else:
        print(__doc__)
