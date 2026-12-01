// swift-tools-version: 6.2
import Foundation
import PackageDescription

// Expo's SwiftPM plugin builds this manifest through a symlink to this directory at
// `<app>/ios/build/generated/autolinking/expo/direct/expo-sqlite`. Relative package paths
// such as `../ExpoModulesCoreHeaders` resolve against that symlink, not against this directory.
// The plugin generates `../ExpoSQLiteConfig` there from the app's Podfile.properties.json: its
// expo_sqlite_config.h holds the SQLite compile flags that ExpoSQLite.podspec passes.

// `pod install` copies SQLite into ios/ and npm leaves ios/Tests out, so each exclude is listed
// only when it exists: SwiftPM warns about one that does not, and fails on a .c file in a Swift
// target.
let swiftExcludes = ["ExpoSQLite.podspec", "Tests", "Benchmarks", "sqlite3.c", "sqlite3.h", "vec.xcframework"]
  .filter { FileManager.default.fileExists(atPath: "\(Context.packageDirectory)/ios/\($0)") }

let package = Package(
  name: "expo-sqlite",
  platforms: [
    .iOS("16.4")
  ],
  products: [
    .library(name: "ExpoSQLite", targets: ["ExpoSQLite"])
  ],
  dependencies: [
    .package(path: "../ExpoModulesCoreHeaders"),
    .package(path: "../ExpoSQLiteConfig"),
  ],
  targets: [
    .target(
      name: "ExpoSQLite",
      dependencies: [
        "ExpoSQLiteC",
        .product(name: "ExpoModulesCoreHeaders", package: "ExpoModulesCoreHeaders"),
      ],
      path: "ios",
      exclude: swiftExcludes
    ),
    .target(
      name: "ExpoSQLiteC",
      dependencies: [
        .product(name: "ExpoSQLiteConfig", package: "ExpoSQLiteConfig")
      ],
      path: "ExpoSQLiteC",
      // The SQLCipher amalgamation does not compile without NDEBUG. Plain SQLite defines it
      // itself unless SQLITE_DEBUG is set, so it builds the same either way.
      cSettings: [.define("NDEBUG")],
      linkerSettings: [.linkedFramework("Security")]
    ),
  ],
  swiftLanguageModes: [.v5]
)
