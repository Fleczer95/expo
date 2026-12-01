# ExpoModulesJSI APFS packaging reproduction

On macOS/APFS with Python 3, run from this checkout:

```sh
python3 apfs-repro/verify_expo_packaging.py packages/expo-modules-jsi/apple/scripts/build-xcframework.sh --require-clones
```

The script executes the actual packaging tail with temporary synthetic iOS and versioned macOS frameworks. No app, dependency install or Xcode build is needed. It checks content, modes, timestamps, symlinks, independent writes, replacement and failure/retry behavior, then asserts that unchanged outputs share APFS data blocks. That last assertion fails on this branch.

To test the patch, run the same harness against the build script from the `fix/apfs-jsi-framework-clones` branch. The assertion then passes.

An optional second positional argument supplies a real simulator build-products directory. The harness clones those inputs into its own temporary directory before using them. It never writes to that input directory.
