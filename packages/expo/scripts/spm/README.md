# Expo SwiftPM autolinking plugin

This preview plugin is discovered through `expo/react-native.config.js` by
React Native's `react-native spm` tooling. It contributes Expo source packages,
the generated `ExpoModulesProvider.swift`, and precompiled Expo frameworks.

## Precompiled framework contract

Every precompiled Expo framework is returned as one immutable pair:

```js
{
  id: 'expo-modules-core',
  frameworkName: 'ExpoModulesCore',
  linkage: 'dynamic',
  flavors: {
    debug: '/absolute/path/ExpoModulesCore.xcframework',
    release: '/absolute/path/ExpoModulesCore.xcframework',
  },
}
```

Both flavors are mandatory. A partial build, relative path, wrong XCFramework
name, missing `Info.plist`, or non-dynamic declaration aborts autolinking. The
plugin does not create or mutate a “current flavor” symlink.

Artifact lookup is deterministic:

1. `EXPO_PRECOMPILED_MODULES_PATH/<package>/output/<flavor>/xcframeworks`
2. `packages/precompile/.build/<package>/output/<flavor>/xcframeworks`
3. `<installed-package>/prebuilds/output/<flavor>/xcframeworks`

An artifact may be an expanded `.xcframework` or a bundled `.tar.gz`. Bundled
tarballs are expanded into `ios/build/expo-xcframeworks` before the plugin
returns, so `spm add` and `spm update` always receive both real paths. Expo's
prebuild command builds Debug and Release by default; do not use a single-flavor
prebuild for an app that consumes the SwiftPM plugin.

Lookup runs for **every** resolved pod except ExpoModulesJSI (see below), not
just the core frameworks. Any module with a `spm.config.json` product is
consumed as a precompiled framework the moment its artifact exists — no
`Package.swift` is generated for it, and none is needed. The exception is a
module the app lists in its `buildFromSource` autolinking option (see below).
Path 3 is the
published-package case: a module shipping
`prebuilds/output/<flavor>/xcframeworks` is picked up with no local build.

React Native normalizes the declared pairs into immutable app-local Debug and
Release slots. Xcode then selects, exact-links, embeds, and signs the right slot
for each configuration. Configurations containing `debug` or `development` use
Debug; all others use Release. Adding, removing, or changing a flavored Expo
framework requires `node <path to react-native>/scripts/setup-apple-spm.js update`,
run from the app root; build-time `spm sync` only refreshes invariant source/codegen
output. The command runs React Native's script directly, because Expo apps do not use
`@react-native-community/cli`, the wrapper that provides `react-native spm`.

## SwiftPM graph

Flavored runtime frameworks are not SwiftPM products or binary targets. The
plugin creates a binary-free compile interface tree containing their public
headers, module maps, and Swift module interfaces. Expo source packages compile
against that stable tree, while React Native owns the only runtime link/embed
path.

Every Expo source target uses exactly the products supplied in
`context.react.products`: `ReactHeaders`, `ReactNativeHeaders`,
`ReactNativeDependenciesHeaders`, and `ReactAppHeaders` when available. The
ExpoModulesCore module map itself declares `use React`, so these invariant
carriers are needed even when a module does not import React directly. The
plugin does not infer runtime React or Hermes products.

## ExpoModulesJSI

ExpoModulesJSI is never linked as a precompiled framework, even when a Debug and
Release pair exists, because it must be compiled against the app's React Native.
npm ships only its headers, `ExpoModulesJSIHeaders`, found with the lookup above
in `headers/xcframeworks`. The plugin wraps them in a generated
`ExpoModulesJSIHeaders` package that every Expo source package depends on, and
adds the app target build phase "Build ExpoModulesJSI". Before the app's sources
compile, the phase finds the installed `expo-modules-jsi` and runs its
`apple/scripts/build-swiftpm-app-phase.sh`, which builds the framework into the
build folder, then copies it to where the app links and embeds it. When the
headers carry an `expo-package.json` version stamp, sync fails if that version differs
from the installed `expo-modules-jsi` or from the copy the phase builds.

## Modules built from their checked-in Package.swift

The plugin decides each module in this order:

1. When a precompiled artifact exists, the module is linked precompiled, unless
   the app lists it in `buildFromSource`.
2. Otherwise, when its `Package.swift` depends on the `ExpoModulesCoreHeaders`,
   `ExpoModulesWorkletsHeaders`, `ExpoUIHeaders`, `EASClientHeaders`,
   `EXUpdatesInterfaceHeaders`, `EXManifestsHeaders` or
   `EXStructuredHeadersHeaders` product, the plugin builds it from that manifest
   as it stands. The manifest compiles against the headers xcframework of each
   product it depends on, and of each product those depend on.
   `ExpoModulesWorkletsHeaders`, `ExpoUIHeaders`, `EASClientHeaders`,
   `EXUpdatesInterfaceHeaders` and `EXManifestsHeaders` depend on
   `ExpoModulesCoreHeaders`, and `ExpoUIHeaders` also depends on
   `ExpoModulesWorkletsHeaders`. `EXStructuredHeadersHeaders` depends on no
   other headers product. `ExpoModulesCoreHeaders` brings the
   `ExpoModulesJSIHeaders` xcframework along. `ExpoModulesCoreHeaders`
   depends on the `expo-modules-macros` package, so SwiftPM builds the Expo macro
   plugin and loads it into the module with no compiler flags in its manifest.
   `ExpoModulesCoreHeaders` also depends on React Native's header products, so a
   module that imports React gets them through it and does not name React Native
   in its manifest.
3. Otherwise its `Package.swift` is mirrored into a generated package, or a
   pure-Swift module gets a generated package over its sources.

A manifest built as it stands is linked at `<outDir>/direct/<npm package name>`,
a symlink to the module root, next to the headers packages the plugin emits in
`direct/`. Link names are not flattened, so a scoped package
lands at `direct/@scope/pkg`. SwiftPM resolves the manifest's relative paths
from the link, not from the module's real directory, so the path to the headers
package depends on that depth: `../ExpoModulesCoreHeaders` for an unscoped
package, `../../ExpoModulesCoreHeaders` for a scoped one.

`buildFromSource` is the option CocoaPods reads, from
`"expo": { "autolinking": { "buildFromSource": [...] } }` or its `"ios"`
section in the app's package.json. Each entry is a regular expression that must
match the whole pod name or npm package name. Under SwiftPM the entries are
JavaScript regular expressions, so Ruby-only syntax differs: `(?i)` fails the
sync with an error that names the invalid entry, and `\A` matches a literal `A`.
An entry that is a
module's pod name or npm package name, character for character, names it
exactly; any other entry is a pattern. An exact entry for ExpoModulesCore fails
the sync, because every module built from source compiles against the
precompiled ExpoModulesCore. A module named exactly that has an artifact but no
way to be built from source is reported with the reason, and the report asks to
remove the entry so the artifact is used. A module that only a pattern matches,
ExpoModulesCore included, is linked precompiled in that case, and one warning
names each such module and its entry.

## Settings packages

A podspec can pass settings to its module as compiler flags, from environment
variables or `Podfile.properties.json`. A checked-in `Package.swift` cannot take
flags from the app. Instead it depends on a settings package by path, such as
`../ExpoUpdatesSettings`, and its sources read `public let` constants from that
module. The plugin generates the package in `direct/`, next to the headers
packages, and writes a file only when its contents change. A constant that the
podspec sets only for Debug builds is declared inside `#if DEBUG`. In Release, a
Bool constant is `false` and a String constant is not declared.

`ExpoUpdatesSettings` holds the flags `EXUpdates.podspec` sets:

- `nativeDebug`, Debug only: `EX_UPDATES_NATIVE_DEBUG=1`, or the
  `updatesNativeDebug` property is `"true"`.
- `customInit`: `EX_UPDATES_CUSTOM_INIT=1`, or `updatesCustomInit` is `"true"`.
- `copyEmbeddedAssets`: `EX_UPDATES_COPY_EMBEDDED_ASSETS=1`, or
  `updatesCopyEmbeddedAssets` is `"true"`.
- `assertInvalidState`: `EX_UPDATES_ASSERT_INVALID_STATE` is `1` or `true`.
- `usesDevClient`, Debug only: the dev client package is autolinked and
  `nativeDebug` is off. The dev client package is `expo-dev-client`, or the one
  the `expo.updates.devClientPackage` property names.

The sync fails when a manifest depends on `ExpoUpdatesSettings` and
`expo-updates` is not autolinked.

A settings package can also hold C macros for Objective-C sources. It then has a
second target, `<name>C`, in the same product. Its public header is
`<name>/<name>.h`. A macro value is a C string literal that holds the same string
as the Swift constant. The podspec passes raw tokens instead, so a source
stringizes a macro only when the header is missing. The sync fails on a value
with a control character, such as a line break.

`ExpoObserveSettings` holds the definitions `ExpoObserve.podspec` sets. Each one
is a Swift String constant, and a macro in `<ExpoObserveSettings/ExpoObserveSettings.h>`:

- `EXPO_OBSERVE_VERSION`: the version in the `package.json` of `expo-observe`, in
  the directory where autolinking found the module.
- `REACT_NATIVE_VERSION`, `EXPO_SDK_VERSION`: the version in the `package.json`
  of `react-native` and `expo` that the app resolves.
- `EAS_BUILD_ID`, as macro `EXPO_EAS_BUILD_ID`: the `EAS_BUILD_ID` environment
  variable. Neither is declared when the variable is unset or empty.

The sync fails when one of these `package.json` files is missing, is not valid
JSON, or has no version. The files are watch paths, so a version change makes
the next build sync.

The sync reads `EAS_BUILD_ID` when it generates `ExpoObserveSettings`. React
Native syncs the packages again only when a file changes, so a local rebuild
keeps the old ID until the next sync. CocoaPods does the same: it reads the
variable at `pod install`, and a rebuild without `pod install` keeps the old ID.
An EAS build runs fresh, so it always holds the ID of that build.

The sync fails when a manifest depends on `ExpoObserveSettings` and
`expo-observe` is not autolinked.

## expo-updates build phase

When `expo-updates` is autolinked, the plugin adds the app target build phase
"Generate updates resources for expo-updates", as `EXUpdates.podspec` does.
Before the app's sources compile, the phase finds the installed `expo-updates`
and runs its `scripts/create-updates-resources-ios.sh` with
`EX_UPDATES_ALLOW_NON_PODS=1`, because there is no Pods project. When
`nativeDebug` is on, it also sets `FORCE_BUNDLING=1`, so a Debug build embeds
the resources too. React Native writes the phase at `spm add` and `spm update`,
so a change to that setting needs `spm update`.

The script in `expo-updates` does not read `EX_UPDATES_ALLOW_NON_PODS` yet, so
the phase has no effect until `expo-updates` adds that check, as
`expo-constants` does in `get-app-config-ios.sh`.

## Unsupported modules

A module the plugin cannot contribute aborts autolinking. Dropping it would not
fail the build — it would fail at runtime with `Cannot find native module`, far
from the cause. Each one is reported as an `error:`-prefixed block, which Xcode
surfaces as a build error, naming the fix:

- **A prebuildable product with no built artifact** — the module declares a
  product in its `spm.config.json`, so it needs no `Package.swift`; the artifact
  is simply missing. From the Expo repository root,
  `node tools/bin/expotools.js prebuild <package>` (both flavors, so omit
  `--flavor`) fixes it. This is the preferred route for a mixed-language module: the prebuild
  pipeline compiles Swift, Objective-C, and C++ targets into one XCFramework, so
  no source split is required.
- **Mixed Swift and Objective-C/C++ sources with neither manifest** — SwiftPM
  compiles the two languages in separate targets, and only the module can
  declare where its split goes. Either an `spm.config.json`
  (`packages/expo-sensors` is a worked example) or a checked-in `Package.swift`
  (`packages/expo-constants`) makes it consumable, persisted with
  `patch-package` for a module you do not own, and upstreamed so every consumer
  gets it. This mirrors what React Native's autolinker asks of community
  libraries.
- **No `ios` or `apple` source directory** — an incomplete install, or a
  non-standard layout that needs a `Package.swift` naming the real path.
- **Manifest targets whose sources are not on disk** — a checked-in
  `Package.swift` whose targets declare no `path:` and have no sources under a
  predefined source directory, so the generated targets would point at nothing.
- **Native linkage declared only in the podspec** — `s.frameworks`,
  `s.weak_frameworks` or `s.libraries`. The plugin never reads linkage out of
  Ruby: a misread link line fails in a shipped app, not here. Declare it as
  `linkerSettings` in a `Package.swift`, which the plugin mirrors verbatim, or
  ship an `spm.config.json` and prebuild the module.
- **No precompiled ExpoModulesCore** — a single project-level fault reported
  once, not per module, since every source module compiles against its interface
  tree.

One podspec finding is a warning rather than an error: linker flags set through
`OTHER_LDFLAGS` in a `pod_target_xcconfig`. The module is still emitted, because
Swift links the system frameworks and C++ runtime its sources import; if it does
fail to link, declare the missing library as `linkerSettings` in a
`Package.swift`.

To build without a module, exclude it from autolinking in the app's
`package.json` (`expo.autolinking.exclude`); its native module is then
unavailable at runtime.

Emitted modules are also scanned for CocoaPods dependencies with no SwiftPM
counterpart (`SDWebImage`, `ZXingObjC`, …). Those are a warning, not an error:
the module enters the graph and compiles until a source file reaches the missing
dependency.
