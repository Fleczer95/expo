// Copyright 2025-present 650 Industries. All rights reserved.

import SwiftUI
import ExpoModulesCore

@ViewProps(extending: ExpoUIViewProps.self)
public struct TabViewProps {
  var selection: String?
  var defaultSelection: String?
  var onSelectionChange: (TabViewSelectionChangeEvent) -> Void
}

@Record
struct TabViewSelectionChangeEvent {
  var selection: String = ""
}

@ExpoView<TabViewProps>("TabView")
public struct TabViewComponent: View {
  // Uncontrolled-mode backing store, seeded in .onAppear once children are mounted.
  @State private var internalSelection = ""
  @State private var didApplyDefaultSelection = false

  public var body: some View {
    let tabs = children.compactMap { $0.as(TabComponent.self) }

    // No default tabViewStyle: the innermost modifier wins, so a default
    // here would shadow the user's. Callers must supply one explicitly.
    Group {
      if #available(iOS 18.0, macOS 15.0, tvOS 18.0, *) {
        valueBasedTabView(tabs)
      } else {
        legacyTabView(tabs: tabs)
      }
    }
    .onAppear {
      guard !didApplyDefaultSelection else { return }
      didApplyDefaultSelection = true
      if props.selection == nil {
        internalSelection = props.defaultSelection ?? tabs.first?.props.value ?? ""
      }
    }
    .applyExpoUIViewProps(props.base, appContext: appContext)
  }

  // MARK: - iOS 18+: value-based Tab(value:) API

  @available(iOS 18.0, macOS 15.0, tvOS 18.0, *)
  @ViewBuilder
  private func valueBasedTabView(_ tabs: [ExpoSwiftUI.NativeChild<TabComponent>]) -> some View {
    SwiftUI.TabView(selection: stringBinding) {
      ForEach(tabs, id: \.props.value) { tab in
        SwiftUI.Tab(
          tab.props.label ?? "",
          systemImage: tab.props.systemImage ?? "",
          value: tab.props.value
        ) {
          tab
        }
#if !os(tvOS)
        .badge(Self.badgeText(from: tab.props.base.modifiers))
#endif
      }
    }
  }

  private static func badgeText(from modifiers: ModifierList?) -> Text? {
    guard let modifiers else {
      return nil
    }
    for modifier in modifiers.modifiers {
      if case .modifier(let badge as Badge) = modifier {
        return badge.value.map(Text.init)
      }
    }
    return nil
  }

  // MARK: - iOS < 18 fallback
  // SwiftUI's pre-18 TabView only supports index-based selection, so we
  // map string tab values to/from indices.

  @ViewBuilder
  private func legacyTabView(tabs: [ExpoSwiftUI.NativeChild<TabComponent>]) -> some View {
    SwiftUI.TabView(selection: indexBinding(tabs: tabs)) {
      ForEach(Array(children.enumerated()), id: \.element.id) { index, child in
        child
          .tag(index)
      }
    }
  }

  // Selection from JS is a Tab value (string): resolve it to an index for
  // the getter, and map back to the value for the event.
  private func indexBinding(tabs: [ExpoSwiftUI.NativeChild<TabComponent>]) -> Binding<Int> {
    if let selection = props.selection {
      return Binding(
        get: {
          tabs.firstIndex(where: { $0.props.value == selection }) ?? 0
        },
        set: { newValue in
          let current = tabs.firstIndex(where: { $0.props.value == selection })
          if current != newValue, tabs.indices.contains(newValue) {
            props.onSelectionChange(TabViewSelectionChangeEvent(selection: tabs[newValue].props.value))
          }
        }
      )
    }
    return Binding(
      get: {
        tabs.firstIndex(where: { $0.props.value == internalSelection }) ?? 0
      },
      set: { newValue in
        if tabs.indices.contains(newValue) {
          internalSelection = tabs[newValue].props.value
          props.onSelectionChange(TabViewSelectionChangeEvent(selection: internalSelection))
        }
      }
    )
  }

  // MARK: - Value-based binding (iOS 18+)

  private var stringBinding: Binding<String> {
    if let selection = props.selection {
      return Binding(
        get: { selection },
        set: { newValue in
          if selection != newValue {
            props.onSelectionChange(TabViewSelectionChangeEvent(selection: newValue))
          }
        }
      )
    }
    return Binding(
      get: { internalSelection },
      set: { newValue in
        internalSelection = newValue
        props.onSelectionChange(TabViewSelectionChangeEvent(selection: newValue))
      }
    )
  }
}
