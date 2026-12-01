---
'expo-modules-core': minor
---

[iOS] Add view functions to the UIKit views of the Expo Modules API 2.0. JavaScript calls a `@JS` function of an `@ExpoView` class on the ref of the view, for example `ref.current.play()`, and gets a promise. The function runs on the main actor, and the ref keeps the methods of the host instance, such as `measure` and `focus`. A `@JS` function can also take a view as a `NativeViewReference` argument, which JavaScript passes as the value of the view's ref. A `@JS` property of the view runs synchronously on the JavaScript thread, for example `ref.current.position`. The view and JavaScript share a `nonisolated` stored property, such as `@JS nonisolated var position = 0.0`, through a mutex, and the macro isolates a computed property to `@JavaScriptActor`.
