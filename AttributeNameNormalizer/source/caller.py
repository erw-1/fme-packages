"""FME PythonCaller entry point. The FMX embeds both Python files."""
import fme
import fmeobjects

from normalizer import DEFAULTS, Rules


def settings(factory_name, macros):
    # FME encodes each selected attribute and table cell separately.
    # Split the serialized values before decoding spaces inside names.
    prefix = factory_name.rsplit("_", 1)[0] + "_"
    if prefix + "MODE" not in macros:
        raise ValueError("Missing transformer parameters. Insert the linked transformer again.")
    session = fmeobjects.FMESession()
    decode = session.decodeFromFMEParsableText
    config = {}
    for key in DEFAULTS:
        raw = macros.get(prefix + key, "")
        if raw == "<Unused>":
            continue
        if key == "FIELDS":
            config[key] = tuple(decode(v) for v in raw.replace(',', ' ').split())
        elif key == "PAIRS":
            cells = ["" if v in ('""', '{}', '<empty>') else decode(v)
                     for v in raw.split()]
            if len(cells) % 2:
                cells.append("")
            config[key] = tuple(zip(cells[::2], cells[1::2]))
        elif prefix + key in macros:
            config[key] = decode(raw)
    return Rules(**config)


def process(feature, rules):
    mapping = rules.plan(feature.getAllAttributeNames())
    if not rules.preview:
        changes = [(old, new, feature.isAttributeNull(old), feature.getAttributeType(old),
                    feature.getAttribute(old)) for old, new in mapping if old != new]
        # Read all source values first so A -> B and B -> A work.
        for change in changes:
            feature.removeAttribute(change[0])
        for _, new, is_null, kind, value in changes:
            if is_null:
                feature.setAttributeNullWithType(new, kind)
            else:
                feature.setAttribute(new, value)
    if rules.report:
        for i, (old, new) in enumerate(mapping):
            feature.setAttribute(f"_ann_mapping{{{i}}}.original", old)
            feature.setAttribute(f"_ann_mapping{{{i}}}.normalized", new)


class FeatureProcessor(fme.BaseTransformer):
    def __init__(self):
        super().__init__()
        self.rules = None

    def input(self, feature):
        try:
            if self.rules is None:
                self.rules = settings(self.factory_name, fme.macroValues)
            process(feature, self.rules)
        except ValueError as exc:
            feature.setAttribute("fme_rejection_code", "INVALID_ATTRIBUTE_NAME")
            feature.setAttribute("fme_rejection_message", str(exc))
            self.pyoutput(feature, output_tag="<Rejected>")
            return
        self.pyoutput(feature)
