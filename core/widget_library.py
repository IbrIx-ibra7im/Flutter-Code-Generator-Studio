"""Widget Library (64 built-in Flutter widgets across 5 categories + custom JSON widgets)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from . import paths
from .studio_state import new_id

CATEGORIES = [
    ("buttons", "الأزرار", "Buttons", "#2563EB"),
    ("navigation", "التنقل", "Navigation", "#6366F1"),
    ("input", "إدخال البيانات", "Data Input", "#10B981"),
    ("display", "العرض", "Display", "#F59E0B"),
    ("layout", "التخطيط", "Layout", "#EC4899"),
]


@dataclass
class WidgetDef:
    name: str
    category: str
    icon: str
    events: list[str] = field(default_factory=list)
    default_props: dict[str, Any] = field(default_factory=dict)
    dart_template: str = ""
    custom: bool = False


def _w(name: str, cat: str, icon: str, events: list[str], props: dict[str, Any], tpl: str) -> WidgetDef:
    return WidgetDef(name=name, category=cat, icon=icon, events=events, default_props=props, dart_template=tpl)


_BTN_EVENTS = ["OnPressed", "OnLongPress", "OnDoubleTap"]
_TAP_EVENTS = ["OnTap", "OnLongPress", "OnDoubleTap"]
_INPUT_EVENTS = ["OnChanged", "OnSubmitted", "OnTap"]

BUILTIN_WIDGETS: list[WidgetDef] = [
    # ---- 1. Buttons (10) ----
    _w("ElevatedButton", "buttons", "▣", _BTN_EVENTS,
       {"text": "Button", "button_type": "Elevated", "bg_color": "#2563EB", "text_color": "#FFFFFF",
        "font_size": 14, "radius": 10, "shadow": 3, "padding": "12 / 24", "alignment": "Center",
        "animation": "Fade", "visible": True, "enabled": True},
       "ElevatedButton(onPressed: {{on_pressed}}, style: ElevatedButton.styleFrom(backgroundColor: Color({{bg_hex}}), foregroundColor: Color({{fg_hex}}), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular({{radius}}))), child: Text('{{text}}', style: TextStyle(fontSize: {{font_size}})))"),
    _w("TextButton", "buttons", "T", _BTN_EVENTS,
       {"text": "Text Button", "text_color": "#2563EB", "font_size": 14, "alignment": "Center", "visible": True, "enabled": True},
       "TextButton(onPressed: {{on_pressed}}, child: Text('{{text}}', style: TextStyle(color: Color({{fg_hex}}), fontSize: {{font_size}})))"),
    _w("OutlinedButton", "buttons", "▢", _BTN_EVENTS,
       {"text": "Outlined", "text_color": "#2563EB", "radius": 10, "font_size": 14, "visible": True, "enabled": True},
       "OutlinedButton(onPressed: {{on_pressed}}, style: OutlinedButton.styleFrom(shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular({{radius}}))), child: Text('{{text}}'))"),
    _w("IconButton", "buttons", "★", _BTN_EVENTS,
       {"text": "star", "text_color": "#2563EB", "font_size": 24, "visible": True, "enabled": True},
       "IconButton(onPressed: {{on_pressed}}, icon: const Icon(Icons.star), color: Color({{fg_hex}}))"),
    _w("FloatingActionButton", "buttons", "⊕", _BTN_EVENTS,
       {"text": "add", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True, "enabled": True},
       "FloatingActionButton(onPressed: {{on_pressed}}, backgroundColor: Color({{bg_hex}}), child: const Icon(Icons.add))"),
    _w("FilledButton", "buttons", "■", _BTN_EVENTS,
       {"text": "Filled", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True},
       "FilledButton(onPressed: {{on_pressed}}, child: Text('{{text}}'))"),
    _w("Gradient Button", "buttons", "▤", _BTN_EVENTS,
       {"text": "Gradient", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 12, "visible": True, "enabled": True},
       "Container(decoration: BoxDecoration(gradient: const LinearGradient(colors: [Color(0xFF2563EB), Color(0xFF10B981)]), borderRadius: BorderRadius.circular({{radius}})), child: ElevatedButton(onPressed: {{on_pressed}}, style: ElevatedButton.styleFrom(backgroundColor: Colors.transparent, shadowColor: Colors.transparent), child: Text('{{text}}')))"),
    _w("Animated Button", "buttons", "✦", _BTN_EVENTS,
       {"text": "Animated", "bg_color": "#6366F1", "text_color": "#FFFFFF", "radius": 12, "animation": "Scale", "visible": True, "enabled": True},
       "AnimatedScale(scale: 1.0, duration: const Duration(milliseconds: 200), child: ElevatedButton(onPressed: {{on_pressed}}, child: Text('{{text}}')))"),
    _w("Loading Button", "buttons", "⟳", _BTN_EVENTS,
       {"text": "Submit", "bg_color": "#2563EB", "text_color": "#FFFFFF", "radius": 10, "visible": True, "enabled": True},
       "ElevatedButton.icon(onPressed: {{on_pressed}}, icon: const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)), label: Text('{{text}}'))"),
    _w("Custom Button", "buttons", "❖", _BTN_EVENTS,
       {"text": "Custom", "bg_color": "#0F172A", "text_color": "#FFFFFF", "radius": 14, "padding": "14 / 28", "visible": True, "enabled": True},
       "InkWell(onTap: {{on_pressed}}, borderRadius: BorderRadius.circular({{radius}}), child: Container(padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 28), decoration: BoxDecoration(color: Color({{bg_hex}}), borderRadius: BorderRadius.circular({{radius}})), child: Text('{{text}}', style: TextStyle(color: Color({{fg_hex}})))))"),

    # ---- 2. Navigation (10) ----
    _w("AppBar", "navigation", "▬", ["OnTap"],
       {"text": "Screen Title", "bg_color": "#2563EB", "text_color": "#FFFFFF", "visible": True},
       "AppBar(title: Text('{{text}}'), backgroundColor: Color({{bg_hex}}), foregroundColor: Color({{fg_hex}}))"),
    _w("BottomNavigationBar", "navigation", "▭", ["OnTap"],
       {"text": "Home,Search,Profile", "bg_color": "#FFFFFF", "text_color": "#2563EB", "visible": True},
       "BottomNavigationBar(items: const [BottomNavigationBarItem(icon: Icon(Icons.home), label: 'Home'), BottomNavigationBarItem(icon: Icon(Icons.person), label: 'Profile')])"),
    _w("NavigationBar", "navigation", "▤", ["OnTap"],
       {"text": "Home,Explore,Settings", "bg_color": "#F8FAFC", "text_color": "#2563EB", "visible": True},
       "NavigationBar(destinations: const [NavigationDestination(icon: Icon(Icons.home), label: 'Home'), NavigationDestination(icon: Icon(Icons.settings), label: 'Settings')])"),
    _w("NavigationRail", "navigation", "▮", ["OnTap"],
       {"text": "Home,Dashboard,Settings", "bg_color": "#FFFFFF", "visible": True},
       "NavigationRail(selectedIndex: 0, destinations: const [NavigationRailDestination(icon: Icon(Icons.home), label: Text('Home')), NavigationRailDestination(icon: Icon(Icons.dashboard), label: Text('Dashboard'))])"),
    _w("Drawer", "navigation", "☰", ["OnTap"],
       {"text": "Menu", "bg_color": "#FFFFFF", "visible": True},
       "Drawer(child: ListView(children: const [DrawerHeader(child: Text('Menu')), ListTile(leading: Icon(Icons.home), title: Text('Home'))]))"),
    _w("Navigation Drawer", "navigation", "☷", ["OnTap"],
       {"text": "Navigation", "bg_color": "#FFFFFF", "visible": True},
       "NavigationDrawer(children: const [NavigationDrawerDestination(icon: Icon(Icons.home), label: Text('Home')), NavigationDrawerDestination(icon: Icon(Icons.settings), label: Text('Settings'))])"),
    _w("TabBar", "navigation", "⊟", ["OnTap"],
       {"text": "Tab 1,Tab 2,Tab 3", "text_color": "#2563EB", "visible": True},
       "const TabBar(tabs: [Tab(text: 'Tab 1'), Tab(text: 'Tab 2'), Tab(text: 'Tab 3')])"),
    _w("TabBarView", "navigation", "⊞", [],
       {"text": "Tabs Content", "visible": True},
       "const TabBarView(children: [Center(child: Text('Tab 1')), Center(child: Text('Tab 2')), Center(child: Text('Tab 3'))])"),
    _w("Side Navigation Menu", "navigation", "▐", ["OnTap"],
       {"text": "Dashboard,Users,Reports", "bg_color": "#0F172A", "text_color": "#FFFFFF", "visible": True},
       "Container(width: 240, color: Color({{bg_hex}}), child: ListView(children: const [ListTile(leading: Icon(Icons.dashboard, color: Colors.white), title: Text('Dashboard', style: TextStyle(color: Colors.white)))]))"),
    _w("Navigation Menu", "navigation", "≡", ["OnTap"],
       {"text": "Menu Items", "visible": True},
       "PopupMenuButton<String>(itemBuilder: (context) => const [PopupMenuItem(value: 'home', child: Text('Home')), PopupMenuItem(value: 'settings', child: Text('Settings'))])"),

    # ---- 3. Data Input (15) ----
    _w("TextField", "input", "▭", _INPUT_EVENTS,
       {"text": "Label", "hint": "Enter text...", "radius": 10, "visible": True, "enabled": True},
       "TextField(decoration: InputDecoration(labelText: '{{text}}', border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))))"),
    _w("TextFormField", "input", "✎", _INPUT_EVENTS,
       {"text": "Field", "hint": "Required...", "radius": 10, "visible": True, "enabled": True},
       "TextFormField(decoration: InputDecoration(labelText: '{{text}}', border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))), validator: (v) => (v == null || v.isEmpty) ? 'Required' : null)"),
    _w("Password Field", "input", "🔒", _INPUT_EVENTS,
       {"text": "Password", "hint": "••••••••", "radius": 10, "visible": True, "enabled": True},
       "TextFormField(obscureText: true, decoration: InputDecoration(labelText: '{{text}}', prefixIcon: const Icon(Icons.lock_outline), border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))))"),
    _w("Email Field", "input", "✉", _INPUT_EVENTS,
       {"text": "Email", "hint": "user@example.com", "radius": 10, "visible": True, "enabled": True},
       "TextFormField(keyboardType: TextInputType.emailAddress, decoration: InputDecoration(labelText: '{{text}}', prefixIcon: const Icon(Icons.email_outlined), border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))))"),
    _w("Search Field", "input", "🔍", _INPUT_EVENTS,
       {"text": "Search...", "radius": 24, "visible": True, "enabled": True},
       "TextField(decoration: InputDecoration(hintText: '{{text}}', prefixIcon: const Icon(Icons.search), border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))))"),
    _w("DropdownButton", "input", "▾", ["OnChanged"],
       {"text": "Option 1,Option 2,Option 3", "visible": True, "enabled": True},
       "DropdownButtonFormField<String>(value: 'Option 1', items: const [DropdownMenuItem(value: 'Option 1', child: Text('Option 1')), DropdownMenuItem(value: 'Option 2', child: Text('Option 2'))], onChanged: (v) {})"),
    _w("Checkbox", "input", "☑", ["OnChanged"],
       {"text": "Accept Terms", "visible": True, "enabled": True},
       "CheckboxListTile(value: true, onChanged: (v) {}, title: Text('{{text}}'))"),
    _w("Radio Button", "input", "◉", ["OnChanged"],
       {"text": "Choice A", "visible": True, "enabled": True},
       "RadioListTile<int>(value: 1, groupValue: 1, onChanged: (v) {}, title: Text('{{text}}'))"),
    _w("Switch", "input", "⏻", ["OnChanged"],
       {"text": "Enable Feature", "visible": True, "enabled": True},
       "SwitchListTile(value: true, onChanged: (v) {}, title: Text('{{text}}'))"),
    _w("Slider", "input", "━●━", ["OnChanged"],
       {"text": "Value", "visible": True, "enabled": True},
       "Slider(value: 0.5, onChanged: (v) {})"),
    _w("Date Picker", "input", "📅", ["OnTap"],
       {"text": "Select Date", "visible": True, "enabled": True},
       "OutlinedButton.icon(onPressed: () => showDatePicker(context: context, initialDate: DateTime.now(), firstDate: DateTime(2000), lastDate: DateTime(2100)), icon: const Icon(Icons.calendar_today), label: Text('{{text}}'))"),
    _w("Time Picker", "input", "⏰", ["OnTap"],
       {"text": "Select Time", "visible": True, "enabled": True},
       "OutlinedButton.icon(onPressed: () => showTimePicker(context: context, initialTime: TimeOfDay.now()), icon: const Icon(Icons.access_time), label: Text('{{text}}'))"),
    _w("File Picker", "input", "📎", ["OnTap"],
       {"text": "Choose File", "visible": True, "enabled": True},
       "OutlinedButton.icon(onPressed: {{on_pressed}}, icon: const Icon(Icons.attach_file), label: Text('{{text}}'))"),
    _w("Image Picker", "input", "🖼", ["OnTap"],
       {"text": "Pick Image", "visible": True, "enabled": True},
       "OutlinedButton.icon(onPressed: {{on_pressed}}, icon: const Icon(Icons.image), label: Text('{{text}}'))"),
    _w("Number Field", "input", "#", _INPUT_EVENTS,
       {"text": "Number", "radius": 10, "visible": True, "enabled": True},
       "TextFormField(keyboardType: TextInputType.number, decoration: InputDecoration(labelText: '{{text}}', border: OutlineInputBorder(borderRadius: BorderRadius.circular({{radius}}))))"),

    # ---- 4. Display (17) ----
    _w("Text", "display", "Aa", _TAP_EVENTS,
       {"text": "Sample Text", "text_color": "#0F172A", "font_size": 16, "alignment": "Center", "visible": True},
       "Text('{{text}}', style: TextStyle(fontSize: {{font_size}}, color: Color({{fg_hex}})))"),
    _w("RichText", "display", "𝐓", _TAP_EVENTS,
       {"text": "Rich Text Content", "text_color": "#0F172A", "font_size": 15, "visible": True},
       "RichText(text: TextSpan(text: '{{text}}', style: TextStyle(color: Color({{fg_hex}}), fontSize: {{font_size}})))"),
    _w("Image", "display", "🏞", _TAP_EVENTS,
       {"text": "https://picsum.photos/300/160", "radius": 12, "visible": True},
       "ClipRRect(borderRadius: BorderRadius.circular({{radius}}), child: Image.network('{{text}}', height: 150, fit: BoxFit.cover, errorBuilder: (_, __, ___) => const Icon(Icons.broken_image, size: 48)))"),
    _w("Icon", "display", "☺", _TAP_EVENTS,
       {"text": "star", "text_color": "#2563EB", "font_size": 32, "visible": True},
       "Icon(Icons.star, size: {{font_size}}, color: Color({{fg_hex}}))"),
    _w("Card", "display", "🃏", _TAP_EVENTS,
       {"text": "Card Title", "bg_color": "#FFFFFF", "radius": 12, "shadow": 2, "visible": True},
       "Card(elevation: {{shadow}}, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular({{radius}})), child: Padding(padding: const EdgeInsets.all(16), child: Text('{{text}}')))"),
    _w("Container", "display", "▭", _TAP_EVENTS,
       {"text": "Container", "bg_color": "#EFF6FF", "radius": 12, "padding": "16 / 16", "visible": True},
       "Container(padding: const EdgeInsets.all(16), decoration: BoxDecoration(color: Color({{bg_hex}}), borderRadius: BorderRadius.circular({{radius}})), child: Text('{{text}}'))"),
    _w("ListView", "display", "☰", _TAP_EVENTS,
       {"text": "List Items", "visible": True},
       "ListView.builder(shrinkWrap: true, physics: const NeverScrollableScrollPhysics(), itemCount: 3, itemBuilder: (context, i) => ListTile(leading: const Icon(Icons.circle, size: 10), title: Text('{{text}} #${i + 1}')))"),
    _w("GridView", "display", "⊞", _TAP_EVENTS,
       {"text": "Grid Item", "visible": True},
       "GridView.count(shrinkWrap: true, physics: const NeverScrollableScrollPhysics(), crossAxisCount: 2, crossAxisSpacing: 12, mainAxisSpacing: 12, children: List.generate(4, (i) => Card(child: Center(child: Text('{{text}} ${i + 1}')))))"),
    _w("DataTable", "display", "▦", [],
       {"text": "ID,Name,Status", "visible": True},
       "DataTable(columns: const [DataColumn(label: Text('ID')), DataColumn(label: Text('Name'))], rows: const [DataRow(cells: [DataCell(Text('1')), DataCell(Text('Ahmed'))])])"),
    _w("ExpansionTile", "display", "⌄", ["OnTap"],
       {"text": "More Details", "visible": True},
       "ExpansionTile(title: Text('{{text}}'), children: const [ListTile(title: Text('Detail item'))])"),
    _w("Divider", "display", "―", [],
       {"text": "", "visible": True},
       "const Divider(thickness: 1)"),
    _w("Progress Indicator", "display", "▬▬", [],
       {"text": "0.65", "bg_color": "#E2E8F0", "text_color": "#2563EB", "visible": True},
       "const LinearProgressIndicator(value: 0.65)"),
    _w("Circular Progress", "display", "◌", [],
       {"text": "", "text_color": "#2563EB", "visible": True},
       "const Center(child: CircularProgressIndicator())"),
    _w("Charts", "display", "📊", _TAP_EVENTS,
       {"text": "Analytics Chart", "bg_color": "#EFF6FF", "radius": 12, "visible": True},
       "Container(height: 160, padding: const EdgeInsets.all(16), decoration: BoxDecoration(color: Color({{bg_hex}}), borderRadius: BorderRadius.circular({{radius}})), child: Center(child: Text('📊 {{text}}')))"),
    _w("Avatar", "display", "👤", _TAP_EVENTS,
       {"text": "F", "bg_color": "#DBEAFE", "text_color": "#2563EB", "radius": 28, "visible": True},
       "CircleAvatar(radius: {{radius}}, backgroundColor: Color({{bg_hex}}), child: Text('{{text}}', style: TextStyle(color: Color({{fg_hex}}), fontWeight: FontWeight.bold)))"),
    _w("Badge", "display", "●", _TAP_EVENTS,
       {"text": "3", "bg_color": "#EF4444", "text_color": "#FFFFFF", "visible": True},
       "Badge(label: Text('{{text}}'), child: const Icon(Icons.notifications_outlined))"),
    _w("Chip", "display", "⬭", _TAP_EVENTS,
       {"text": "Active", "bg_color": "#DBEAFE", "text_color": "#1D4ED8", "visible": True},
       "Chip(label: Text('{{text}}'), backgroundColor: Color({{bg_hex}}))"),

    # ---- 5. Layout (12) ----
    _w("Column", "layout", "⋮", [],
       {"text": "Column", "visible": True},
       "Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: const [])"),
    _w("Row", "layout", "⋯", [],
       {"text": "Row", "visible": True},
       "Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: const [])"),
    _w("Stack", "layout", "❐", [],
       {"text": "Stack", "visible": True},
       "Stack(children: const [])"),
    _w("Wrap", "layout", "⤺", [],
       {"text": "Wrap", "visible": True},
       "Wrap(spacing: 8, runSpacing: 8, children: const [])"),
    _w("Expanded", "layout", "↔", [],
       {"text": "Expanded", "visible": True},
       "const Expanded(child: SizedBox())"),
    _w("Flexible", "layout", "⇄", [],
       {"text": "Flexible", "visible": True},
       "const Flexible(child: SizedBox())"),
    _w("Padding", "layout", "⊡", [],
       {"text": "16", "padding": "16 / 16", "visible": True},
       "const Padding(padding: EdgeInsets.all(16), child: SizedBox())"),
    _w("Center", "layout", "⊕", [],
       {"text": "Center", "visible": True},
       "const Center(child: SizedBox())"),
    _w("Align", "layout", "◫", [],
       {"text": "Center", "alignment": "Center", "visible": True},
       "const Align(alignment: Alignment.center, child: SizedBox())"),
    _w("SizedBox", "layout", "▯", [],
       {"text": "16", "visible": True},
       "const SizedBox(height: 16)"),
    _w("SingleChildScrollView", "layout", "↕", [],
       {"text": "Scrollable", "visible": True},
       "const SingleChildScrollView(child: Column(children: []))"),
    _w("Responsive Layout", "layout", "📱", [],
       {"text": "Responsive", "visible": True},
       "LayoutBuilder(builder: (context, constraints) => constraints.maxWidth > 1024 ? const SizedBox() : const SizedBox())"),
]


def custom_widgets_dir() -> str:
    return paths.resource("templates", "widgets")


def load_custom_widgets() -> list[WidgetDef]:
    """Loads optional custom widgets from templates/widgets/*.json without modifying code."""
    d = custom_widgets_dir()
    if not os.path.isdir(d):
        return []
    out: list[WidgetDef] = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(d, fn), encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict) and raw.get("name"):
                out.append(WidgetDef(
                    name=str(raw["name"]),
                    category=str(raw.get("category", "display")),
                    icon=str(raw.get("icon", "❖")),
                    events=list(raw.get("events", ["OnPressed"])),
                    default_props=dict(raw.get("default_props", {"text": raw["name"], "visible": True})),
                    dart_template=str(raw.get("dart_template", "Text('{{text}}')")),
                    custom=True,
                ))
        except (OSError, ValueError, TypeError):
            continue
    return out


def all_widgets() -> list[WidgetDef]:
    return BUILTIN_WIDGETS + load_custom_widgets()


def by_category() -> dict[str, list[WidgetDef]]:
    grouped: dict[str, list[WidgetDef]] = {c[0]: [] for c in CATEGORIES}
    for w in all_widgets():
        grouped.setdefault(w.category, []).append(w)
    return grouped


def find_widget_def(name: str) -> WidgetDef | None:
    for w in all_widgets():
        if w.name == name:
            return w
    return None


def make_node(widget_type: str, custom_name: str = "") -> dict[str, Any]:
    wdef = find_widget_def(widget_type)
    props = dict(wdef.default_props) if wdef else {"text": widget_type, "visible": True}
    cat = wdef.category if wdef else "display"
    slug = widget_type.lower().replace(" ", "_")
    return {
        "id": new_id("w"),
        "widget_type": widget_type,
        "name": custom_name or f"{slug}_{new_id('')[-4:]}",
        "category": cat,
        "props": props,
        "events": {},
        "children": [],
    }


def _hex_to_dart(hex_color: str, fallback: str = "0xFF2563EB") -> str:
    h = (hex_color or "").strip().lstrip("#")
    if len(h) == 6:
        return f"0xFF{h.upper()}"
    if len(h) == 8:
        return f"0x{h.upper()}"
    return fallback


def render_widget_dart(node: dict[str, Any], on_pressed_expr: str = "() {}") -> str:
    props = node.get("props", {})
    if props.get("visible") is False:
        return "const SizedBox.shrink()"
    wdef = find_widget_def(node.get("widget_type", ""))
    tpl = wdef.dart_template if wdef and wdef.dart_template else "Text('{{text}}')"
    text = str(props.get("text", node.get("widget_type", "Widget"))).replace("'", "\\'")
    repls = {
        "{{text}}": text,
        "{{bg_hex}}": _hex_to_dart(props.get("bg_color", "#2563EB"), "0xFF2563EB"),
        "{{fg_hex}}": _hex_to_dart(props.get("text_color", "#FFFFFF"), "0xFFFFFFFF"),
        "{{radius}}": str(props.get("radius", 10)),
        "{{shadow}}": str(props.get("shadow", 2)),
        "{{font_size}}": str(props.get("font_size", 14)),
        "{{on_pressed}}": on_pressed_expr,
    }
    out = tpl
    for k, v in repls.items():
        out = out.replace(k, v)
    return out
