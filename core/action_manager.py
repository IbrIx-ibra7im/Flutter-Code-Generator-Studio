"""Action & Events Manager: 20 action types, sequential chains, and Dart handler generation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ActionDef:
    id: str
    num: int
    ar: str
    en: str
    needs_target: bool = True
    default_target: str = ""


ACTION_TYPES: list[ActionDef] = [
    ActionDef("navigate", 1, "الانتقال إلى شاشة", "Navigate to Screen", True, "HomeScreen"),
    ActionDef("go_back", 2, "الرجوع للشاشة السابقة", "Go Back", False, ""),
    ActionDef("open_dialog", 3, "فتح Dialog", "Open Dialog", True, "Alert Message"),
    ActionDef("open_sheet", 4, "فتح Bottom Sheet", "Open Bottom Sheet", True, "Options Sheet"),
    ActionDef("open_url", 5, "فتح رابط خارجي", "Open External URL", True, "https://flutter.dev"),
    ActionDef("save", 6, "حفظ", "Save Data", True, "local_storage"),
    ActionDef("delete", 7, "حذف", "Delete Record", True, "students"),
    ActionDef("db_insert", 8, "إرسال إلى قاعدة البيانات", "Send to Database", True, "students"),
    ActionDef("db_fetch", 9, "جلب من قاعدة البيانات", "Fetch from Database", True, "students"),
    ActionDef("sign_in", 10, "تسجيل الدخول", "Sign In", True, "Supabase Auth"),
    ActionDef("sign_out", 11, "تسجيل الخروج", "Sign Out", True, "Supabase Auth"),
    ActionDef("search", 12, "بحث", "Search", True, "students"),
    ActionDef("notify", 13, "إرسال إشعار", "Send Notification", True, "تمت العملية بنجاح"),
    ActionDef("custom_fn", 14, "Custom Function", "Custom Function", True, "handleCustomAction()"),
    ActionDef("rest_api", 15, "طلب REST API", "REST API Request", True, "/students"),
    ActionDef("upload_file", 16, "رفع ملف", "Upload File", True, "avatars"),
    ActionDef("download_file", 17, "تنزيل ملف", "Download File", True, "report.pdf"),
    ActionDef("share", 18, "مشاركة محتوى", "Share Content", True, "Share text"),
    ActionDef("copy_text", 19, "نسخ نص", "Copy Text", True, "Copied value"),
    ActionDef("chain", 20, "عدة إجراءات بالتتابع", "Sequential Actions", False, ""),
    ActionDef("validate", 21, "التحقق من الحقول", "Validate Fields", True, "email, password"),
]

EVENT_TABS = ["OnPressed", "OnTap", "OnChanged", "OnSubmitted", "OnLongPress", "OnDoubleTap"]

NAV_STYLES = ["push", "pushReplacement", "go", "pop"]


def action_label(action_id: str, lang: str = "ar") -> str:
    for a in ACTION_TYPES:
        if a.id == action_id:
            return a.ar if lang == "ar" else a.en
    return action_id


def _route_for_screen(target: str) -> str:
    s = (target or "home").strip()
    if s.startswith("/"):
        return s
    s = s.replace("Screen", "").replace("Page", "")
    return "/" + s.lower()


def step_to_dart(step: dict[str, Any]) -> str:
    """Renders a single action step into valid Dart statement(s)."""
    atype = step.get("action_type", "navigate")
    target = (step.get("target") or "").strip()
    style = step.get("nav_style", "push")
    pass_data = (step.get("pass_data") or "").strip()

    if atype == "navigate":
        route = _route_for_screen(target)
        extra = f", extra: {pass_data.split('<-')[0].strip()}" if pass_data else ""
        if style == "go":
            return f"context.go('{route}'{extra});"
        if style == "pushReplacement":
            return f"Navigator.of(context).pushReplacementNamed('{route}');"
        if style == "pop":
            return "Navigator.of(context).pop();"
        return f"Navigator.of(context).pushNamed('{route}');"

    if atype == "go_back":
        return "if (Navigator.of(context).canPop()) Navigator.of(context).pop();"

    if atype == "open_dialog":
        msg = (step.get("params", {}).get("message") or target or "Notice").replace("'", "\\'")
        return (
            "await showDialog(context: context, builder: (ctx) => AlertDialog("
            f"title: const Text('تنبيه'), content: Text('{msg}'), "
            "actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('OK'))]));"
        )

    if atype == "open_sheet":
        title = (target or "Bottom Sheet").replace("'", "\\'")
        return (
            "showModalBottomSheet(context: context, builder: (ctx) => Padding("
            f"padding: const EdgeInsets.all(20), child: Text('{title}')));"
        )

    if atype == "open_url":
        url = (target or "https://flutter.dev").replace("'", "\\'")
        return f"// launchUrl(Uri.parse('{url}'));"

    if atype == "save":
        return f"// Save state to {target or 'storage'}"

    if atype == "delete":
        return f"// Delete record from {target or 'database'}"

    if atype == "db_insert":
        tbl = target or "items"
        return f"await Supabase.instance.client.from('{tbl}').insert({{}});"

    if atype == "db_fetch":
        tbl = target or "items"
        return f"final rows = await Supabase.instance.client.from('{tbl}').select();"

    if atype == "sign_in":
        return "await auth.signInWithPassword(_emailCtrl.text.trim(), _passwordCtrl.text);"

    if atype == "sign_out":
        return "await auth.signOut();"

    if atype == "search":
        return f"// Filter {target or 'items'} by query"

    if atype == "notify":
        msg = (target or "Done").replace("'", "\\'")
        return f"ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('{msg}')));"

    if atype == "custom_fn":
        fn = target or "onCustomAction()"
        return fn if fn.endswith(";") else f"{fn};"

    if atype == "rest_api":
        ep = target or "/items"
        return f"await apiService.request('{ep}');"

    if atype == "upload_file":
        bucket = target or "uploads"
        return f"// Upload file to bucket '{bucket}'"

    if atype == "download_file":
        return f"// Download '{target or 'file'}'"

    if atype == "share":
        msg = (target or "Shared from Flutter Studio").replace("'", "\\'")
        return f"// Share.share('{msg}');"

    if atype == "copy_text":
        val = (target or "text").replace("'", "\\'")
        return f"await Clipboard.setData(const ClipboardData(text: '{val}'));"

    if atype == "validate":
        return "if (_emailCtrl.text.trim().isEmpty || _passwordCtrl.text.isEmpty) { return; }"

    return f"// {atype}: {target}"


def chain_to_dart(steps: list[dict[str, Any]]) -> str:
    """Renders a sequence of ActionSteps (with optional confirm/try-catch branches) to Dart."""
    if not steps:
        return "() {}"
    if len(steps) == 1 and not steps[0].get("confirm_before") and steps[0].get("branch", "always") == "always":
        stmt = step_to_dart(steps[0])
        is_async = "await " in stmt
        return f"() {'async ' if is_async else ''}{{ {stmt} }}"

    lines = ["() async {"]
    needs_confirm = any(s.get("confirm_before") for s in steps)
    if needs_confirm:
        lines.append("  final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog("
                     "title: const Text('تأكيد'), content: const Text('هل تريد المتابعة؟'), "
                     "actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('لا')), "
                     "ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('نعم'))]));")
        lines.append("  if (ok != true) return;")

    on_err = [s for s in steps if s.get("branch") == "on_error"]
    main_steps = [s for s in steps if s.get("branch") != "on_error"]

    if on_err:
        lines.append("  try {")
        for s in main_steps:
            lines.append("    " + step_to_dart(s))
        lines.append("  } catch (e) {")
        for s in on_err:
            lines.append("    " + step_to_dart(s))
        lines.append("  }")
    else:
        for s in main_steps:
            lines.append("  " + step_to_dart(s))
    lines.append("}")
    return "\n".join(lines)
