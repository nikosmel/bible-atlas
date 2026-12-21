"""Βρίσκει σε ποια εδάφια της Βίβλου αναφέρεται κάθε τόπος.

Διαβάζει: places.json (οι τόποι μας) και το bible.txt (Βάμβας)
Γράφει:   verses.json (τα εδάφια κάθε τόπου ανά βιβλίο, και το "επίπεδο" του τόπου)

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


if __name__ == "__main__":
    main()
