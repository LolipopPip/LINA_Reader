# Development and publishing

## Build

1. Python 3.9+ is required.
2. Run `python build.py --verify-official` from the repository root. Optional `--output path/to/LINA.exe` changes the destination.
3. `dist/LINA-Reader-v0.9.4.exe` is the output. The launcher is the vendored x64 GUI launcher extracted from the official release, with the LINA icon. No installed previous release is needed.
4. To modify the reader, edit `app/index.html`, `app/pagination.js`, `app/server.py`, or `app/vocabulary-template.html`. Run `python build.py` after editing. New bundled files must be explicitly added to the build manifest and, if runtime assets, to the launcher extraction list. The whitelist intentionally prevents accidental inclusion of user data.
5. Version upgrades must update the version string in `README.txt`, `app/server.py`, `__main__.py`, and the build output filename.

The launcher does not bundle Python. On Windows, the Python Launcher (`pyw.exe`) must be installed. The shipped release is unsigned. There is no automatic network updater.

## Tests

The included integration tests run against an isolated temporary profile on a Unix-like environment (Linux or WSL), not the installed Windows profile or registry. Close any service using port 8765 before testing.

```shell
python build.py --verify-official
python tests/test_dictionary.py
python tests/test_example_import.py
python tests/test_translation.py
```

Optional Node.js tests exercise the modeled front-end and vocabulary behavior without a browser:

```shell
node tests/test_ui.js app
node tests/test_vocab.js
```

The source package was verified with these tests and with text extraction from the sample PDF. Physical Windows installation, desktop shortcut behavior and interactive responsiveness need confirmation on a Windows machine. The documentation illustrations use the original demo story, not captured private user data.

## GitHub publication

1. Extract the source ZIP, open the directory containing `README.md`, and create a **private** GitHub repository first if asset rights have not been confirmed.
2. Upload the extracted files and folders to the root of the repository (rather than committing the outer ZIP). No user data should be present.
3. Review [LICENSE.md](../LICENSE.md), confirm YAYA/background distribution permissions, and choose the desired license before a public open-source release.
4. Optional: create a GitHub Release tagged `v0.9.4` and attach `release/LINA-Reader-v0.9.4.exe` and `release/SHA256SUMS.txt`. The executable is already in the source package.
5. Review GitHub's rendered README and download links. Do not publish a personal profile backup, purchased books, screenshots of private reading, or your local user-data folder.

Optional Git commands from the extracted repository root:

```sh
git init
git add .
git commit -m "Release LINA Reader v0.9.4"
git branch -M main
```

Connect the new GitHub repository as a remote and push, using the URL shown by GitHub. No remote or credentials are preconfigured.

## Optional example regeneration

The sample PDF, EPUB, TXT, cover and README images are prebuilt. To regenerate the first three, install ReportLab and run `python tools/make_examples.py`. The optional illustration generator (`python tools/make_readme_images.py`) uses Pillow and DejaVu/Noto CJK fonts at typical Linux paths. It is not needed for app compilation.

## Release archive content

The official payload manifest covers the exact decompressed contents of the v0.9.4 EXE. It is distinct from the distributed release executable checksum. The Windows executable's zip prefix contains the vendored distlib GUI launcher; the embedded compressed application contains the source, dependencies, notices, dictionary, and default background, but no profile database.
