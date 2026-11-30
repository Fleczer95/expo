---
'expo-modules-jsi': patch
---

[iOS] Use a single-owner `PromiseSettler` for `createAsyncFunction` and `Task.encode` to avoid extra promise wrapper allocations, `asValue()` clones, and `deinit` release hops.
