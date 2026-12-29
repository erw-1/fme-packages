# <img src="../.github/assets/AttributeNameNormalizer_icon.png" width="64" alt="" align="middle"> AttributeNameNormalizer 2.0

**AttributeNameNormalizer** lets you rename a whole bunch of attributes at once.<br>
Handy if you've ever had to rename 50 columns in a CSV just to get rid of spaces and accents.

[Download the .fmx here!](https://github.com/erw-1/fme-packages/raw/refs/heads/main/AttributeNameNormalizer/AttributeNameNormalizer.fmx)

### What it does by default

| Original | Normalized |
| --- | --- |
| `Album title` | `album_title` |
| `Année de sortie` | `annee_de_sortie` |
| `N° de piste` | `n_de_piste` |
| `Durée (s)` | `duree_s` |
| `Artist / Band` | `artist_band` |

> Only the names change. Zoë in the artist column stays Zoë.

## New in 2.0

- **`Preview Only`** - see the names side by side before renaming anything
- **`Apply To`** - all attributes, just the ones you select or everything except those
- **`Naming Style`** - split words in names like `albumTitle` and `XMLFileID` automatically
- **`Custom Replacements`** - add your own find / replace pairs
- **`Limits and Conflicts`** - shorten names, deal with duplicates and add an underscore before a leading digit

### Same input, different settings

| Naming Style | `AlbumTitle / Année` |
| --- | --- |
| Custom (defaults) | `albumtitle_annee` |
| snake_case | `album_title_annee` |
| camelCase | `albumTitleAnnee` |
| PascalCase | `AlbumTitleAnnee` |

> [!TIP]
> Want `TRACK-ID` from `Track ID`? Leave **Naming Style** on **Custom**, pick **Uppercase** and set **Replace Spaces With** to `-`.<br>
> You can leave punctuation removal on. The dash gets added afterwards!

## Try it

Drop the .fmx in your FME Transformers folder (`Documents\FME\Transformers` on Windows). Type `AttributeNameNormalizer` in Workbench and connect [this CSV](examples/input.csv) to **Input**.

1. Pick **Preview Only** and run it with feature caching on.
2. Open **Output** and expand `_ann_mapping{}` in Feature Information.
3. Happy with the names? Switch back to **Rename Attributes** and run it again.

[Here's what you should get with the defaults](examples/expected.csv).

<p align="center">
  <img src="../.github/assets/AttributeNameNormalizer.png" width="416" alt="AttributeNameNormalizer in FME Workbench with Rename Attributes, All Attributes and the default naming settings selected">
</p>

> Already using v1? It's still in the .fmx. Pick version 2 for the new options. If you have an embedded copy, add a new instance to try it out.

## A few things you can do

<details>
  <summary><b>Keep a couple of names exactly as they are</b></summary>

Choose **All Except Selected** and tick the names you want to keep. If you only want to change a couple of names, choose **Selected Attributes** instead.

Use the original names, including spaces and accents. Indexed lists and names starting with `fme_` or `multi_reader_` are left alone.

</details>

<details>
  <summary><b>Replace slashes, ampersands and other weird characters</b></summary>

With **Custom** selected, open **Punctuation and Separators**. Pick **Replace** to turn `Artist/Band` into `artist_band`. **Collapse Repeated Separators** turns `artist___band` into `artist_band` too.

For something more specific, open **Custom Replacements**.

| Find | Replace With |
| --- | --- |
| `&` | `and` |
| `%` | `percent` |

`Rock & Roll` becomes `rock_and_roll`. These are plain text replacements. They're case sensitive and run from top to bottom before everything else. Leave the second cell empty to remove a match.

The presets take care of word breaks and case for you. You can still turn **Remove Accents** off.

</details>

<details>
  <summary><b>Keep both Track ID and Track_ID</b></summary>

By default they both become `track_id`. If they're on the same feature, it goes to `<Rejected>` with both original values. Check `fme_rejection_message` to see why.

Pick **Add Numeric Suffix** under **Limits and Conflicts** to get `track_id` and `track_id_2`. Already have a `track_id_2`? It'll skip to `track_id_3`.

Names are checked per feature. Names that don't need changing get first pick, then the remaining names are processed in Unicode sort order. If different features have different columns, check the preview on each before mapping them to a single table.

**Maximum Length** counts characters, including the suffix. 0 means unlimited. Empty or reserved names and suffixes that won't fit go to `<Rejected>` too.

</details>

<details>
  <summary><b>Get the before / after list while renaming</b></summary>

Turn on **Create Name List**. Use a ListExploder on `_ann_mapping{}` to get one row per selected attribute, including the names that stayed the same. The fields are `original` and `normalized`.

If the list already exists, remove it before asking for another one.

</details>

## Support and dev stuff

<details>
  <summary><b>Why do I still see the old names in Workbench?</b></summary>

The names change when you run the workspace. Check the cached features on **Output**. If your writer has a fixed schema, use an AttributeExposer to expose the new names. Set column types on the writer if you need a specific numeric width.

</details>

<details>
  <summary><b>Compatibility, tests and source</b></summary>

Tested with FME Form 2026.3.1 on Windows x64. No extra Python packages needed. Version 2 is linked by default, so keep the .fmx installed wherever you run the workspace.

The [test workspace](tests/AttributeNameNormalizer_Test.fmw) makes its own sample data.<br>
[Name rules](source/normalizer.py) • [PythonCaller](source/caller.py) • [Tests](source/test_normalizer.py)

</details>

[Report a bug](https://github.com/erw-1/fme-packages/issues/new?template=01-bug.yml) • [Request a feature](https://github.com/erw-1/fme-packages/issues/new?template=02-feature.yml)
