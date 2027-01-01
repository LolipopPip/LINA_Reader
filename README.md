<p align="center">
  <img src="docs/images/icon.png" alt="LINA Reader" width="112">
</p>

<h1 align="center">LINA Reader</h1>
<p align="center"><strong>Read. Highlight. Remember.</strong></p>
<p align="center">A lightweight local reader for learning languages through real books.</p>
<p align="center"><a href="release/LINA-Reader-v0.9.4.exe">Download Windows v0.9.4</a> · <a href="README.zh-CN.md">中文说明</a> · <a href="CHANGELOG.md">Changelog</a></p>

![Reader interface demonstration: a reflowable page with colored highlights and a vocabulary sidebar.](docs/images/reader-overview.png)

*Illustrated demonstration using the original sample book, not personal reader data or a live screenshot.*

## Quick start

**Windows 10/11, x64 · Python 3.9+ with the Windows Python launcher (`pyw.exe`) · 943,216-byte EXE (~0.94 MB)**

1. Install Python with the Python Launcher if it is not already installed.
2. Download [LINA-Reader-v0.9.4.exe](release/LINA-Reader-v0.9.4.exe) and double-click it. LINA installs itself in a stable per-user directory, creates a desktop shortcut on first installation, and opens the reader in your browser. No PowerShell window or administrative rights are required.
3. Select **+ Import** and choose [the sample PDF](examples/The%20Glasshouse%20at%20Dawn.pdf) or [EPUB](examples/The%20Glasshouse%20at%20Dawn.epub).
4. Select an unfamiliar word or drag across several words. The text is highlighted and the vocabulary entries are saved automatically.
5. Select **Open vocabulary** to browse, edit and review your saved words.

After setup, press **Win + R**, enter **`LINA`**, and press Enter to start the installed program. The downloaded EXE is no longer needed. Deleting the desktop shortcut does not affect the program or your data.

> The EXE uses your installed Python and browser rather than bundling an interpreter or an Electron runtime. It is not a standalone Python-free installer. As with any downloaded executable, verify its origin and [SHA-256 checksum](release/SHA256SUMS.txt) before running it.

## Reading

| Feature | How to use it |
| --- | --- |
| Bookshelf | Import PDF, EPUB, TXT or Markdown; organize by collection; edit a title and add a custom cover. |
| Selection | Click a word or select multiple words. Partial selections snap to whole words by default; use **Settings → Selection → Phrase** for phrases. |
| Highlight colors | Choose a color in the top toolbar. Vocabulary records retain their source color and book location. |
| Hover translation | Hover over a marked word to see its saved translation; click it to locate the vocabulary entry. |
| Adjustable pages | Choose Single page, Double page, or Continuous. Use the edge arrows, page number, page width/height, font, margins and transparency settings. |
| Focus and layout | Drag the top and right splitters to resize or hide panels; double-click a splitter to restore it. **F** toggles Focus and **Esc** exits. |
| Notes | Select text and choose **+ Note**; Single page mode has a collapsible log of words and notes for the current page. |
| Remove books | Choose whether to keep the vocabulary entries or remove words exclusive to that book. |

The reader extracts text and reflows it into adjustable pages. It does not reproduce the original PDF layout. Scanned/image-only PDFs without a text layer, protected EPUBs, and DRM are not supported. The import limit is 60 MB per file.

## Offline dictionaries and translation

![Dictionary import and quiz answer feedback demonstration.](docs/images/dictionary-review.png)

*Illustrated demonstration of the offline dictionary dialog and review interface.*

- **Built in:** the [YAYA English–Chinese dictionary](app/dictionary.json) contains 3,630 normalized word entries, including meanings and IPA where available.
- **Custom dictionaries:** click **+ Dictionary**, select the source and target languages, then choose a file. Imported entries take precedence for new or unresolved lookups and persist in your profile. Existing translated or edited vocabulary is not overwritten.
- **Offline:** local matches work without Internet access. Unmatched selected words are saved with an empty translation.
- **Online:** when a reader session reconnects, its background queue retries missing translations. Auto uses Google translation endpoints and MyMemory fallback. No API key is required by those built-in providers; availability, quality, rate limits and network requirements may vary. Use **Settings → Test connection** if needed.
- **Language pairs:** English, Chinese, Japanese, French, German, Spanish, Korean, Russian, Italian and Portuguese.

### Import a custom dictionary

Accepted UTF-8 formats: JSON, CSV, TSV, TXT (tab/comma-separated), YAYA HTML, and LINA vocabulary HTML with embedded JSON. HTML is parsed as data, not executed. Generic web pages and binary dictionary formats are not supported.

Download [dictionary-sample.csv](examples/dictionary-sample.csv), or create your own:

```csv
word,meaning,ipa
tranquil,宁静的,/ˈtræŋkwɪl/
luminous,明亮的；发光的,/ˈluːmɪnəs/
resilient,有韧性的,/rɪˈzɪliənt/
```

The IPA column is optional. Choose the corresponding source and target languages in the dialog. Duplicate normalized entries for the same language pair update the imported dictionary. Each import supports up to 200,000 unique entries and 60 MB.

A JSON word map also works:

```json
{
  "tranquil": {"meaning": "宁静的", "ipa": "/ˈtræŋkwɪl/"},
  "luminous": "明亮的；发光的"
}
```

## Vocabulary and review

- Vocabulary accumulates automatically by date, book and highlight color. Source links jump back to the relevant passage while the book is present.
- The independent **Open vocabulary** page is live while the local service is running: edit a meaning, mark a word mastered, or delete the word and its highlights.
- **Download HTML** creates a portable vocabulary snapshot with review functionality. Live modifications require the running reader; static snapshots do not directly write to your profile.
- Review up to 20 words in a round, using pale green for the correct answer and pale red for an incorrect selection. Manual advance or auto advance at **5, 20, 50 or 100 ms**; both correct and incorrect answers use the same selected delay. A detailed answer-by-answer summary follows each round.

## Your books and data stay separate

![Diagram separating the installed application from the personal library folder.](docs/images/storage.png)

```text
%LOCALAPPDATA%\Programs\LINA Reader\
    LINA.exe                         ← replaceable program

%LOCALAPPDATA%\LINA Reader\
    Library\                         ← independent imported originals
    data\
        reader.sqlite3              ← books, vocabulary, notes, covers,
                                       progress, settings, custom dictionaries
        Vocabulary.html             ← generated vocabulary snapshot
```

Importing a book copies the original into `Library/`. Deleting the original download will not remove the imported copy. Use **Settings → Open library** to find the originals; use **Settings → Backup profile** for a self-contained `.lina` archive containing your database and imported originals, or copy the entire user-data directory while Reader is closed. Restore with **Settings → Restore profile**.

**Update:** back up your profile, close the existing Reader using **Settings → Quit Reader**, then run the newer EXE. It replaces the installed program rather than the profile. The shortcut and Win+R command continue to work.

Reader saves changes incrementally. Closing the last registered reader/vocabulary browser tab normally shuts down the service after approximately five seconds; lost browser close events are handled by stale-session timeout (up to 15 minutes).

### Privacy

LINA runs a local HTTP service bound to `127.0.0.1:8765`, not a public server. Imported books, custom dictionaries, reading records, and notes stay in local user storage. When online translation is enabled, the selected terms or phrases are sent to the chosen external translation provider. Choose **Offline dictionary** in Settings to avoid online queries. There is no account or automatic cloud synchronization.

This repository contains **no personal reader profile, imported personal books, highlights, reading progress, review history or credentials**. It includes only the explicitly supplied YAYA dictionary and demonstration content. Never commit your `.lina` backups or user-data folder.

## Example files

The original four-chapter short story *The Glasshouse at Dawn* is included for testing without downloading a commercial novel.

| Sample | File |
| --- | --- |
| Text-layer PDF | [The Glasshouse at Dawn.pdf](examples/The%20Glasshouse%20at%20Dawn.pdf) |
| Reflowable EPUB | [The Glasshouse at Dawn.epub](examples/The%20Glasshouse%20at%20Dawn.epub) |
| Plain text | [The Glasshouse at Dawn.txt](examples/The%20Glasshouse%20at%20Dawn.txt) |
| Custom book cover | [cover.png](examples/The%20Glasshouse%20at%20Dawn%20-%20cover.png) |
| Custom dictionary | [dictionary-sample.csv](examples/dictionary-sample.csv) |

Import the PDF or EPUB, edit its book cover, import the sample dictionary, and highlight the story's words such as `tranquil`, `luminous`, and `resilient`.

## Build from source

The release is a compact Windows GUI launcher followed by a Python ZIP application. All application source and required pure-Python PDF dependencies are included in the repository. The build requires Python 3.9+; no pip installs, Node.js, Electron, or previous versions of LINA are required.

```shell
python build.py --verify-official
```

Output: `dist/LINA-Reader-v0.9.4.exe`. The build checks the official source payload and verifies the generated ZIP application. The supplied prebuilt release and rebuilt executable contain the same payload; archive timestamps may cause different executable checksums. Use `python build.py` after making source changes. See [development and verification](docs/DEVELOPMENT.md).

On Linux/macOS you may test the same application archive without executing its Windows launcher:

```shell
python -S release/LINA-Reader-v0.9.4.exe --no-browser
```

Open `http://127.0.0.1:8765/` in your browser. The Windows installation and shortcuts are Windows-only. Linux/macOS source execution is supported for development/testing, not offered as a native app.

### Repository layout

```text
app/                     Reader, local HTTP service, pagination, vocabulary, storage
vendor/                  Bundled pure-Python dependencies
build-assets/            GUI launcher and official payload hashes
release/                 Tested prebuilt Windows EXE and checksum
examples/                Original sample book, cover and dictionary
docs/                    Illustrated documentation and developer guide
tests/                   Synthetic-data tests
tools/                   Optional example/illustration generators
__main__.py              Application entry point
build.py                 Offline executable builder
```

## License and release

The application's open-source license has not yet been selected. See [LICENSE.md](LICENSE.md) and [third-party notices](docs/THIRD-PARTY.md). The project owner should confirm the redistribution rights for the supplied YAYA word list and background texture before a public release. The dependencies retain their own licenses in [licenses/](licenses/).

The program archive includes only application assets and dependencies, **not a user's profile**. See [publishing and development](docs/DEVELOPMENT.md) for the release checklist.
