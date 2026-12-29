"""Copy the two source files into the v2 PythonCaller and its runtime definition."""
import html
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
FMX = HERE.parent / "AttributeNameNormalizer.fmx"
TOKENS = {" ": "space", "\n": "lf", "(": "openparen", ")": "closeparen",
          ",": "comma", '"': "quote", "'": "apos", "<": "lt", ">": "gt", "@": "at"}


def encode(char):
    if char.isascii() and (char.isalnum() or char in "._-=:"):
        return char
    if ord(char) > 0xffff:
        raise ValueError("Use a Python escape for non-BMP characters in the source.")
    return "<" + TOKENS.get(char, f"u{ord(char):04x}") + ">"


def main():
    core = (HERE / "normalizer.py").read_text(encoding="utf-8")
    caller = (HERE / "caller.py").read_text(encoding="utf-8")
    caller = caller.replace("from normalizer import DEFAULTS, Rules\n\n", "")
    source = core.rstrip() + "\n\n\n" + caller.strip() + "\n"
    compile(source, str(FMX), "exec")
    new = "".join(map(encode, source))
    text = FMX.read_bytes().decode("utf-8")
    if text.split("# TRANSFORMER_BEGIN ", 1)[1].split(",")[:2] != ["AttributeNameNormalizer", "2"]:
        raise ValueError("Expected version 2 first. Check the FMX before updating.")
    xml = re.search('PARM_NAME="PYTHONSOURCE" PARM_VALUE="([^"]+)"', text)[1]
    old = html.unescape(xml)
    token = "SOURCE_CODE { " + old + " }"
    if text.count(token) != 1 or text.count(xml) != 1:
        raise ValueError("Check that the PythonCaller and the runtime code match.")
    updated = text.replace(xml, html.escape(new)).replace(token, "SOURCE_CODE { " + new + " }")
    if text != updated:
        FMX.write_bytes(updated.encode("utf-8"))


if __name__ == "__main__":
    main()
