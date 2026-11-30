---
'expo-modules-jsi': patch
---

[iOS] Speed up `JavaScriptPromise` creation, wrapping, and settlement using a cached native deferred-promise executor, raw JSI handles, and `hasFunctionProperty` (catching throwing `then` getters).
