# Contributing

Found a name that breaks something? [Open an issue](https://github.com/erw-1/fme-packages/issues/new/choose) with your FME build and a made-up before / after. Keep the extra spaces in there if they're part of the problem!

## Working on AttributeNameNormalizer

From `AttributeNameNormalizer/source` run `python test_normalizer.py`. This checks the rules, CSV examples and the code inside the .fmx. For the FME feature tests run `fme.exe python test_normalizer.py` from the same directory.

- Edit `normalizer.py` for the rules and `caller.py` for the FME bits.
- Run `python sync_source.py` to update the PythonCaller in version 2. Run the tests again.
- For changes to the dialog, use Workbench. Keep the parameter names in sync with `DEFAULTS`.
- Install the .fmx and run [the test workspace](AttributeNameNormalizer/tests/AttributeNameNormalizer_Test.fmw). It makes its own data.

## Before opening a PR

- Start the title with the transformer name in brackets.
- Add a small test for the case you changed.
- Check your diff for local paths. Workbench sometimes adds the full command line when saving a workspace.
- If you're adding another transformer, give it its own folder and add it to the [README](README.md), issue forms and [label list](.github/workflows/labels.yml).
