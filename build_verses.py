"""Βρίσκει σε ποια εδάφια της Βίβλου αναφέρεται κάθε τόπος.

Διαβάζει: places.json (οι τόποι μας) και το bible.txt (Βάμβας)
Γράφει:   verses.json (τα εδάφια κάθε τόπου ανά βιβλίο, και το "επίπεδο" του τόπου)
          journey_verses.json (το κείμενο των εδαφίων κάθε στάσης στις πορείες)
          temple_verses.json (το κείμενο των εδαφίων για κάθε μέρος του Ναού, από το temple.json)

Επίπεδο (πόσο σημαντικός είναι ο τόπος), από τον αριθμό των εδαφίων:
  1 = 100+ εδάφια   (το όνομα φαίνεται πάντα)
  2 = 20–99 εδάφια  (φαίνεται με λίγο ζουμ)
  3 = κάτω από 20   (φαίνεται με περισσότερο ζουμ)
Αν ένας τόπος στο places.json έχει "level", αυτό κερδίζει.

Τρέξιμο:  python3 build_verses.py ~/Downloads/bible/bible.txt
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent


def plain(text):
    """Βγάζει τόνους και πνεύματα και κάνει τα γράμματα μικρά: Αἰγύπτου -> αιγυπτου"""
    decomposed = unicodedata.normalize("NFD", text)
    no_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    return no_marks.lower().replace("ς", "σ")


def read_bible(path):
    """Επιστρέφει λίστα με (βιβλίο, κεφάλαιο, εδάφιο, κείμενο)."""
    verses = []
    book = chapter = None
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        line = line.strip()
        if line.startswith("====="):
            continue
        if " — " in line and i > 0 and lines[i - 1].startswith("====="):
            book = line.split(" — ")[0].strip()  # π.χ. "ΓΕΝΕΣΙΣ"
            continue
        m = re.match(r"--- Κεφάλαιο (\d+) ---", line)
        if m:
            chapter = int(m.group(1))
            continue
        m = re.match(r"(\d+) (.+)", line)
        if m and book and chapter:
            verses.append((book, chapter, int(m.group(1)), m.group(2)))
    return verses


# Τα ονόματα βιβλίων που γράφουμε στο journeys.json -> ο τίτλος τους στο bible.txt
BOOKS = {
    "Γένεσις": "ΓΕΝΕΣΙΣ", "Έξοδος": "ΕΞΟΔΟΣ", "Λευιτικό": "ΛΕΥΙΤΙΚΟΝ", "Αριθμοί": "ΑΡΙΘΜΟΙ",
    "Δευτερονόμιο": "ΔΕΥΤΕΡΟΝΟΜΙΟΝ", "Ιησούς του Ναυή": "ΙΗΣΟΥΣ ΤΟΥ ΝΑΥΗ", "Κριταί": "ΚΡΙΤΑΙ",
    "Ρουθ": "ΡΟΥΘ", "Α΄ Σαμουήλ": "Α΄ ΣΑΜΟΥΗΛ", "Β΄ Σαμουήλ": "Β΄ ΣΑΜΟΥΗΛ",
    "Α΄ Βασιλέων": "Α΄ ΒΑΣΙΛΕΩΝ", "Β΄ Βασιλέων": "Β΄ ΒΑΣΙΛΕΩΝ",
    "Α΄ Χρονικών": "Α΄ ΧΡΟΝΙΚΩΝ", "Β΄ Χρονικών": "Β΄ ΧΡΟΝΙΚΩΝ",
    "Έσδρας": "ΕΣΔΡΑΣ", "Νεεμίας": "ΝΕΕΜΙΑΣ", "Ιωνάς": "ΙΩΝΑΣ", "Ιερεμίας": "ΙΕΡΕΜΙΑΣ",
    "Ματθαίος": "ΚΑΤΑ ΜΑΤΘΑΙΟΝ", "Μάρκος": "ΚΑΤΑ ΜΑΡΚΟΝ", "Λουκάς": "ΚΑΤΑ ΛΟΥΚΑΝ",
    "Ιωάννης": "ΚΑΤΑ ΙΩΑΝΝΗΝ", "Πράξεις": "ΠΡΑΞΕΙΣ ΑΠΟΣΤΟΛΩΝ",
    "Ρωμαίους": "ΠΡΟΣ ΡΩΜΑΙΟΥΣ", "Α΄ Κορινθίους": "ΠΡΟΣ ΚΟΡΙΝΘΙΟΥΣ Α΄",
    "Β΄ Κορινθίους": "ΠΡΟΣ ΚΟΡΙΝΘΙΟΥΣ Β΄", "Γαλάτας": "ΠΡΟΣ ΓΑΛΑΤΑΣ",
}


# Και ανάποδα: ο τίτλος στο bible.txt -> το όνομα που δείχνουμε
BOOK_NAMES = {title: name for name, title in BOOKS.items()}


def parse_ref(ref):
    """Μετατρέπει π.χ. "Γένεσις 31:17–21, 32:1–2" ή "Ιωνάς 1:3–2:10" σε λίστα
    από (βιβλίο, κεφάλαιο, από_εδάφιο, έως_κεφάλαιο, έως_εδάφιο)."""
    parts = []
    book = chapter = None
    for piece in re.split(r"\s*,\s*", ref.strip()):
        m = re.match(r"^(\D*?)\s*(\d.*)$", piece)
        name, nums = m.group(1).strip(), m.group(2)
        if name:
            if name not in BOOKS:
                raise SystemExit(f"Άγνωστο βιβλίο '{name}' στο εδάφιο '{ref}': πρόσθεσέ το στο BOOKS")
            book = BOOKS[name]
        start, _, end = nums.partition("–")
        if ":" in start:
            chapter, v1 = map(int, start.split(":"))
        else:
            v1 = int(start)
        c2, v2 = chapter, v1
        if end:
            if ":" in end:
                c2, v2 = map(int, end.split(":"))
            else:
                v2 = int(end)
        parts.append((book, chapter, v1, c2, v2))
        chapter = c2
    return parts


def ref_text(ref, verses):
    """Βρίσκει το κείμενο ενός εδαφίου, π.χ. "Γένεσις 12:4–6" (ή πολλών, με κόμμα)."""
    found = []
    for book, c1, v1, c2, v2 in parse_ref(ref):
        many_books = len({p[0] for p in parse_ref(ref)}) > 1
        for b, c, v, text in verses:
            if b == book and (c1, v1) <= (c, v) <= (c2, v2):
                # Αν το εδάφιο έχει πολλά βιβλία, γράφουμε και το βιβλίο
                label = f"{BOOK_NAMES[b]} {c}:{v}" if many_books else f"{c}:{v}"
                found.append({"ref": label, "text": text})
    if not found:
        print(f"ΠΡΟΣΟΧΗ: δεν βρέθηκε κείμενο για '{ref}'")
    return found


def journey_verses(verses):
    """Για κάθε εδάφιο ("ref") στο journeys.json, βρίσκει το κείμενό του."""
    journeys = json.loads((HERE / "journeys.json").read_text(encoding="utf-8"))
    return {leg["ref"]: ref_text(leg["ref"], verses) for j in journeys for leg in j["legs"]}


def temple_verses(verses):
    """Για κάθε μέρος του Ναού (temple.json), βρίσκει το κείμενο των εδαφίων του."""
    parts = json.loads((HERE / "temple.json").read_text(encoding="utf-8"))
    return {part["id"]: ref_text(part["ref"], verses) for part in parts}


def main():
    bible_path = sys.argv[1] if len(sys.argv) > 1 else "bible.txt"
    places = json.loads((HERE / "places.json").read_text(encoding="utf-8"))
    verses = read_bible(bible_path)

    result = {}
    for place in places:
        # Ψάχνουμε ολόκληρες λέξεις, ώστε το "Ουρ" να μη βρίσκεται μέσα σε άλλη λέξη
        words = "|".join(re.escape(plain(f)) for f in place["forms"])
        pattern = re.compile(r"(?<!\w)(" + words + r")(?!\w)")

        by_book = {}
        for book, chapter, verse, text in verses:
            if pattern.search(plain(text)):
                by_book.setdefault(book, []).append(
                    {"ref": f"{chapter}:{verse}", "text": text}
                )
        total = sum(len(v) for v in by_book.values())
        level = place.get("level") or (1 if total >= 100 else 2 if total >= 20 else 3)

        # Τα βιβλία μένουν με τη σειρά της Βίβλου
        result[place["id"]] = {
            "level": level,
            "groups": [{"book": b, "verses": v} for b, v in by_book.items()],
        }
        print(f"{place['name']:<20} {total:>4} εδάφια σε {len(by_book):>2} βιβλία  -> επίπεδο {level}")

    out = HERE / "verses.json"
    out.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"\nΓράφτηκε το {out.name} ({out.stat().st_size // 1024} KB)")

    for name, data in [("journey_verses.json", journey_verses(verses)),
                       ("temple_verses.json", temple_verses(verses))]:
        out = HERE / name
        out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"Γράφτηκε το {out.name} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
