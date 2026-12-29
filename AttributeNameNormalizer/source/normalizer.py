"""Name rules for AttributeNameNormalizer. No FME dependencies."""
import re
import unicodedata as ud


DEFAULTS = dict(
    MODE="Rename", SCOPE="All", FIELDS=(), REPORT="No",
    STYLE="Custom", CASE="Lowercase", TRIM="Yes", SPACES="Replace",
    SEPARATOR="_", ACCENTS="Yes", SPECIAL="Remove", SYMBOL="_",
    COLLAPSE="Yes", PAIRS=(), DIGIT="No", LIMIT="0", DUPES="Reject",
)
METADATA = ("fme_", "multi_reader_")
LIST = re.compile(r"\{\d*\}")
EXTRA = str.maketrans({
    "œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE", "ß": "ss", "ẞ": "SS",
    "ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D",
    "ð": "d", "Ð": "D", "þ": "th", "Þ": "TH", "ı": "i"
})


def unaccent(text):
    if text.isascii():
        return text
    result = []
    latin = False
    for char in ud.normalize("NFD", text.translate(EXTRA)):
        if not ud.category(char).startswith("M"):
            latin = ud.name(char, "").startswith("LATIN ")
        elif latin:
            continue
        result.append(char)
    return ud.normalize("NFC", "".join(result))


def letter(c):
    return c.isalnum() or ud.category(c).startswith("M")


def words(text):
    # Split albumID, XMLParser and punctuation without splitting a combining mark.
    tokens, current = [], []
    for i, c in enumerate(text):
        if not letter(c):
            if current:
                tokens.append("".join(current))
                current = []
            continue
        if current and c.isupper():
            prev = current[-1]
            if prev.islower() or prev.isdigit() or (
                prev.isupper() and text[i + 1:i + 2].islower()
            ):
                tokens.append("".join(current))
                current = []
        current.append(c)
    if current:
        tokens.append("".join(current))
    return tokens


def styled(text, style):
    tokens = words(text)
    if style == "snake_case":
        return "_".join(part.lower() for part in tokens)
    if style == "camelCase" and tokens:
        return tokens[0].lower() + "".join(part.capitalize() for part in tokens[1:])
    return "".join(part.capitalize() for part in tokens)


class Rules:
    def __init__(self, **options):
        c = self.c = {**DEFAULTS, **options}
        self.fields = set(c["FIELDS"])
        if c["MODE"] not in ("Preview", "Rename") or c["SCOPE"] not in ("All", "Only", "Except"):
            raise ValueError("Check Mode and Apply To before continuing.")
        self.preview = c["MODE"] == "Preview"
        self.report = self.preview or c["REPORT"] == "Yes"
        if c["SCOPE"] != "All" and not self.fields:
            raise ValueError("Select at least one attribute or choose All Attributes.")
        if not re.fullmatch(r"[0-9]+", str(c["LIMIT"])):
            raise ValueError("Maximum length must be a whole number. Use 0 for no limit.")
        self.limit = int(c["LIMIT"])
        for find, replacement in c["PAIRS"]:
            if not find:
                raise ValueError("Enter text in the Find column or delete the empty row.")
        separators = {"_"}
        if c["STYLE"] == "Custom":
            for action, key in (("SPACES", "SEPARATOR"), ("SPECIAL", "SYMBOL")):
                if c[action] == "Replace":
                    if not c[key] or c[key] == "<Unused>":
                        raise ValueError("Enter replacement text or choose Remove.")
                    separators.add(c[key])
        # Treat a multi-character separator as one unit. Do not collapse
        # repeated letters inside words when the user chooses a letter.
        self.repeat = []
        for sep in sorted(separators, key=lambda x: (-len(x), x)):
            if not sep.isalnum() and not any(sep != s and sep in s for s in separators):
                self.repeat.append((sep, re.compile("(?:" + re.escape(sep) + "){2,}")))
        self.last = None

    def custom(self, text):
        c = self.c
        if c["CASE"] == "Lowercase":
            text = text.lower()
        elif c["CASE"] == "Uppercase":
            text = text.upper()
        if c["SPECIAL"] == "Remove":
            text = "".join(ch for ch in text if ch == "_" or ch.isspace() or letter(ch))
        if c["TRIM"] == "Yes":
            text = text.strip()
        if c["SPACES"] != "Keep" or c["SPECIAL"] == "Replace":
            # Make one pass so the second rule never rewrites the first
            # rule's replacement text.
            out = []
            space = False
            for ch in text:
                if ch.isspace() and c["SPACES"] != "Keep":
                    if not space and c["SPACES"] == "Replace":
                        out.append(c["SEPARATOR"])
                    space = True
                    continue
                space = False
                if c["SPECIAL"] == "Replace" and not (
                    ch == "_" or ch.isspace() or letter(ch)
                ):
                    out.append(c["SYMBOL"])
                else:
                    out.append(ch)
            text = "".join(out)
        if c["COLLAPSE"] == "Yes":
            for sep, pattern in self.repeat:
                text = pattern.sub(lambda _: sep, text)
        return text

    def normalize(self, text):
        c = self.c
        for find, replacement in c["PAIRS"]:
            text = text.replace(find, replacement)
        if c["ACCENTS"] == "Yes":
            text = unaccent(text)
        if c["STYLE"] == "Custom":
            text = self.custom(text)
        else:
            text = styled(text, c["STYLE"])
        if c["DIGIT"] == "Yes" and text and text[0].isdigit():
            text = "_" + text
        return text[:self.limit] if self.limit else text

    def selected(self, name):
        if name.lower().startswith(METADATA) or LIST.search(name):
            return False
        if self.c["SCOPE"] == "Only":
            return name in self.fields
        return self.c["SCOPE"] != "Except" or name not in self.fields

    def check(self, old, target):
        if "\0" in target or not any(
            not ch.isspace() and ud.category(ch) not in ("Mn", "Me", "Cf", "Cc")
            for ch in target
        ):
            raise ValueError(f"{old!r} produces an empty or invalid name.")
        if target.lower().startswith(METADATA) or LIST.search(target):
            raise ValueError(f"{old!r} produces a reserved name {target!r}.")

    def plan(self, names):
        names = tuple(sorted(names))
        if self.last and self.last[0] == names:
            return self.last[1]
        if self.report and any(n == "_ann_mapping" or n.startswith("_ann_mapping{")
                               for n in names):
            raise ValueError("An _ann_mapping field or list already exists.")
        wanted = {old: self.normalize(old) for old in names if self.selected(old)}
        # Keep excluded and already correct names. Never take a later field's base name.
        owners = {old: old for old in names if wanted.get(old, old) == old}
        reserved = set(wanted.values())
        if self.report:
            owners["_ann_mapping"] = "the name list"
        next_number = {}
        result = []
        for old, base in wanted.items():
            self.check(old, base)
            new = base
            if base in owners and (owners[base] != old or base == "_ann_mapping"):
                if self.c["DUPES"] != "Suffix":
                    raise ValueError(f"{old!r} and {owners[base]!r} both use {base!r}.")
                number = next_number.get(base, 2)
                while True:
                    suffix = "_" + str(number)
                    if self.limit and len(suffix) >= self.limit:
                        raise ValueError(f"Increase maximum length to fit a suffix on {base!r}.")
                    stem = base[:self.limit - len(suffix)] if self.limit else base
                    new = stem + suffix
                    number += 1
                    if new not in owners and new not in reserved:
                        break
                self.check(old, new)
                next_number[base] = number
            owners[new] = old
            result.append((old, new))
        self.last = names, tuple(result)
        return self.last[1]
