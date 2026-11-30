---
'expo-modules-jsi': patch
---

[iOS] Create promise rejection `Error` objects directly via `IRuntime::createError` on React Native 0.86+ and preserve original JavaScript errors when rejecting with `expo.CppError`.
