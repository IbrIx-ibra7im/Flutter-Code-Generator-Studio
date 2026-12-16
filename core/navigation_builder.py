"""Bottom Navigation Builder: 6 styles, tab bindings, MainShell & app_bottom_nav.dart generation."""
from __future__ import annotations

from typing import Any

NAV_STYLES = [
    "BottomNavigationBar",
    "NavigationBar M3",
    "Animated",
    "Custom",
    "Floating",
    "Notched",
]

NAV_ANIMATIONS = ["Slide", "Fade", "Scale", "None"]

FLUTTER_ICONS = {
    "home": "Icons.home_outlined",
    "search": "Icons.search",
    "notifications": "Icons.notifications_outlined",
    "person": "Icons.person_outline",
    "dashboard": "Icons.dashboard_outlined",
    "settings": "Icons.settings_outlined",
    "favorite": "Icons.favorite_border",
    "shopping_cart": "Icons.shopping_cart_outlined",
    "chat": "Icons.chat_bubble_outline",
    "school": "Icons.school_outlined",
}


def generate_bottom_nav_dart(cfg: dict[str, Any]) -> str:
    style = cfg.get("style", "NavigationBar M3")
    items = cfg.get("items", [])
    height = int(cfg.get("height", 68))
    radius = int(cfg.get("radius", 16))
    show_labels = cfg.get("show_labels", True)

    if style == "BottomNavigationBar":
        nav_items = ",\n          ".join(
            f"BottomNavigationBarItem(icon: Icon({FLUTTER_ICONS.get(it.get('icon', 'home'), 'Icons.circle')}), label: '{it.get('label', 'Tab')}')"
            for it in items
        )
        body = (
            f"BottomNavigationBar(\n"
            f"        currentIndex: currentIndex,\n"
            f"        onTap: onTap,\n"
            f"        showSelectedLabels: {'true' if show_labels else 'false'},\n"
            f"        showUnselectedLabels: {'true' if show_labels else 'false'},\n"
            f"        type: BottomNavigationBarType.fixed,\n"
            f"        items: const [\n          {nav_items}\n        ],\n"
            f"      )"
        )
    elif style in ("Floating", "Custom", "Notched"):
        dests = ",\n            ".join(
            f"NavigationDestination(icon: Icon({FLUTTER_ICONS.get(it.get('icon', 'home'), 'Icons.circle')}), label: '{it.get('label', 'Tab')}')"
            for it in items
        )
        margin = "const EdgeInsets.fromLTRB(16, 0, 16, 14)" if style == "Floating" else "EdgeInsets.zero"
        body = (
            f"Container(\n"
            f"        margin: {margin},\n"
            f"        decoration: BoxDecoration(\n"
            f"          borderRadius: BorderRadius.circular({radius}),\n"
            f"          boxShadow: const [BoxShadow(color: Colors.black12, blurRadius: 12)],\n"
            f"        ),\n"
            f"        child: ClipRRect(\n"
            f"          borderRadius: BorderRadius.circular({radius}),\n"
            f"          child: NavigationBar(\n"
            f"            height: {height}.0,\n"
            f"            selectedIndex: currentIndex,\n"
            f"            labelBehavior: {'NavigationDestinationLabelBehavior.alwaysShow' if show_labels else 'NavigationDestinationLabelBehavior.alwaysHide'},\n"
            f"            onDestinationSelected: onTap,\n"
            f"            destinations: const [\n            {dests}\n            ],\n"
            f"          ),\n"
            f"        ),\n"
            f"      )"
        )
    else:
        # NavigationBar M3 or Animated
        dests = ",\n        ".join(
            f"NavigationDestination(icon: Icon({FLUTTER_ICONS.get(it.get('icon', 'home'), 'Icons.circle')}), label: '{it.get('label', 'Tab')}')"
            for it in items
        )
        body = (
            f"NavigationBar(\n"
            f"      height: {height}.0,\n"
            f"      selectedIndex: currentIndex,\n"
            f"      labelBehavior: {'NavigationDestinationLabelBehavior.alwaysShow' if show_labels else 'NavigationDestinationLabelBehavior.alwaysHide'},\n"
            f"      onDestinationSelected: onTap,\n"
            f"      destinations: const [\n        {dests}\n      ],\n"
            f"    )"
        )

    return f"""// generated: lib/widgets/app_bottom_nav.dart ({style})
import 'package:flutter/material.dart';

class AppBottomNav extends StatelessWidget {{
  const AppBottomNav({{
    super.key,
    required this.currentIndex,
    required this.onTap,
  }});

  final int currentIndex;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {{
    return {body};
  }}
}}
"""


def generate_main_shell_dart(cfg: dict[str, Any]) -> str:
    items = cfg.get("items", [])
    anim = cfg.get("animation", "Slide")
    imports = []
    pages = []
    for it in items:
        scr = it.get("screen", "HomeScreen")
        snake = "".join(
            ("_" + c.lower() if c.isupper() and i > 0 else c.lower())
            for i, c in enumerate(scr)
        )
        imports.append(f"import '../screens/{snake}.dart';")
        pages.append(f"const {scr}()")

    imports_block = "\n".join(dict.fromkeys(imports))
    pages_block = ",\n    ".join(pages) if pages else "const SizedBox()"

    body_expr = "_pages[_index]"
    if anim == "Fade":
        body_expr = "AnimatedSwitcher(duration: const Duration(milliseconds: 250), child: KeyedSubtree(key: ValueKey(_index), child: _pages[_index]))"
    elif anim == "Scale":
        body_expr = "AnimatedSwitcher(duration: const Duration(milliseconds: 250), transitionBuilder: (c, a) => ScaleTransition(scale: a, child: c), child: KeyedSubtree(key: ValueKey(_index), child: _pages[_index]))"

    return f"""// generated: lib/screens/main_shell.dart
import 'package:flutter/material.dart';
import '../widgets/app_bottom_nav.dart';
{imports_block}

class MainShell extends StatefulWidget {{
  const MainShell({{super.key}});

  @override
  State<MainShell> createState() => _MainShellState();
}}

class _MainShellState extends State<MainShell> {{
  int _index = {int(cfg.get('selected_index', 0))};

  static const List<Widget> _pages = [
    {pages_block}
  ];

  @override
  Widget build(BuildContext context) {{
    return Scaffold(
      body: {body_expr},
      bottomNavigationBar: AppBottomNav(
        currentIndex: _index,
        onTap: (i) => setState(() => _index = i),
      ),
    );
  }}
}}
"""
