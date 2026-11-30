---
'expo-modules-jsi': patch
---

[iOS] Mark the runtime scheduler gone before running the teardown sweep, release queued `JavaScriptError` and `expo.CppError` promise rejections on teardown, and guard double-fulfilled custom thenables against orphaning settled handles.
