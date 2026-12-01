"""
Native Wayland/Linux System Tray icon via StatusNotifierItem (org.kde.StatusNotifierItem)
and DBusMenu (com.canonical.dbusmenu) using GLib/Gio D-Bus (zero external dependencies).
"""

import os
from gi.repository import Gio, GLib
from i18n import tr

SNI_INTROSPECTION = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
    <signal name="NewToolTip"/>
  </interface>
</node>
"""

DBUSMENU_INTROSPECTION = """
<node>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
  </interface>
</node>
"""


class TrayController:
    """Exposes FastClicker in the system tray with interactive quick-settings menu."""

    def __init__(self, callbacks: dict):
        """
        callbacks:
          - toggle_window()
          - is_window_visible() -> bool
          - toggle_arm()
          - get_status_info() -> dict(armed, clicking, summary)
          - get_profiles() -> list[tuple[str, bool]]  # (name, is_active)
          - select_profile(name: str)
          - set_quick_interval(value: float, unit: str)
          - set_quick_action(action_type: str, button_or_mode: str)
          - quit_app()
        """
        self.cb = callbacks
        self.conn: Gio.DBusConnection | None = None
        self.sni_reg_id = 0
        self.menu_reg_id = 0
        self.revision = 1
        self._id_handlers: dict[int, callable] = {}
        self._registered = False

        try:
            self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._register()
        except Exception:
            self.conn = None

    def _register(self):
        if not self.conn:
            return
        sni_info = Gio.DBusNodeInfo.new_for_xml(SNI_INTROSPECTION)
        menu_info = Gio.DBusNodeInfo.new_for_xml(DBUSMENU_INTROSPECTION)

        self.sni_reg_id = self.conn.register_object(
            "/StatusNotifierItem",
            sni_info.interfaces[0],
            self._on_sni_method,
            self._on_sni_get_prop,
            None,
        )
        self.menu_reg_id = self.conn.register_object(
            "/MenuBar",
            menu_info.interfaces[0],
            self._on_menu_method,
            self._on_menu_get_prop,
            None,
        )

        # Register with StatusNotifierWatcher
        unique_name = self.conn.get_unique_name()
        try:
            self.conn.call_sync(
                "org.kde.StatusNotifierWatcher",
                "/StatusNotifierWatcher",
                "org.kde.StatusNotifierWatcher",
                "RegisterStatusNotifierItem",
                GLib.Variant("(s)", (unique_name,)),
                None,
                Gio.DBusCallFlags.NONE,
                1000,
                None,
            )
            self._registered = True
        except Exception:
            self._registered = False

    def refresh(self):
        if not self.conn or not self._registered:
            return
        self.revision += 1
        try:
            self.conn.emit_signal(
                None, "/MenuBar", "com.canonical.dbusmenu", "LayoutUpdated",
                GLib.Variant("(ui)", (self.revision, 0)),
            )
            self.conn.emit_signal(
                None, "/StatusNotifierItem", "org.kde.StatusNotifierItem", "NewToolTip", None
            )
            info = self.cb["get_status_info"]()
            status = "Active" if info.get("clicking") else "Active"
            self.conn.emit_signal(
                None, "/StatusNotifierItem", "org.kde.StatusNotifierItem", "NewStatus",
                GLib.Variant("(s)", (status,)),
            )
        except Exception:
            pass

    def close(self):
        if not self.conn:
            return
        if self.sni_reg_id:
            self.conn.unregister_object(self.sni_reg_id)
            self.sni_reg_id = 0
        if self.menu_reg_id:
            self.conn.unregister_object(self.menu_reg_id)
            self.menu_reg_id = 0

    # --- StatusNotifierItem handlers ---

    def _on_sni_get_prop(self, _conn, _sender, _path, _iface, prop_name):
        info = self.cb["get_status_info"]()
        if prop_name == "Category":
            return GLib.Variant("s", "ApplicationStatus")
        if prop_name == "Id":
            return GLib.Variant("s", "veloclick")
        if prop_name == "Title":
            return GLib.Variant("s", "VeloClick")
        if prop_name == "Status":
            return GLib.Variant("s", "Active")
        if prop_name == "IconName":
            return GLib.Variant("s", "veloclick")
        if prop_name == "IconThemePath":
            return GLib.Variant("s", os.path.expanduser("~/.local/share/icons/hicolor/scalable/apps"))
        if prop_name == "ItemIsMenu":
            return GLib.Variant("b", False)
        if prop_name == "Menu":
            return GLib.Variant("o", "/MenuBar")
        if prop_name == "ToolTip":
            return GLib.Variant(
                "(sa(iiay)ss)",
                ("veloclick", [], "VeloClick", info.get("summary", "Готов")),
            )
        return None

    def _on_sni_method(self, _conn, _sender, _path, _iface, method_name, _params, invocation):
        if method_name == "Activate":
            GLib.idle_add(self.cb["toggle_window"])
        elif method_name == "SecondaryActivate":
            GLib.idle_add(self.cb["toggle_arm"])
        invocation.return_value(None)

    # --- DBusMenu handlers ---

    def _on_menu_get_prop(self, _conn, _sender, _path, _iface, prop_name):
        if prop_name == "Version":
            return GLib.Variant("u", 3)
        if prop_name == "TextDirection":
            return GLib.Variant("s", "ltr")
        if prop_name == "Status":
            return GLib.Variant("s", "normal")
        return None

    def _build_menu_tree(self):
        self._id_handlers.clear()
        next_id = [10]

        def alloc_id():
            val = next_id[0]
            next_id[0] += 1
            return val

        def item(label: str, handler=None, enabled=True, toggle_state=None, children=None):
            mid = alloc_id()
            props = {
                "label": GLib.Variant("s", label),
                "enabled": GLib.Variant("b", enabled),
                "visible": GLib.Variant("b", True),
            }
            if toggle_state is not None:
                props["toggle-type"] = GLib.Variant("s", "radio")
                props["toggle-state"] = GLib.Variant("i", 1 if toggle_state else 0)
            if children is not None:
                props["children-display"] = GLib.Variant("s", "submenu")
            if handler is not None:
                self._id_handlers[mid] = handler
            child_variants = [GLib.Variant("(ia{sv}av)", ch) for ch in (children or [])]
            return (mid, props, child_variants)

        def sep():
            mid = alloc_id()
            return (mid, {"type": GLib.Variant("s", "separator"), "visible": GLib.Variant("b", True)}, [])

        info = self.cb["get_status_info"]()
        visible = self.cb["is_window_visible"]()
        armed = info.get("armed", False)
        clicking = info.get("clicking", False)

        status_text = tr("tray_status_active") if clicking else (tr("tray_status_armed") if armed else tr("tray_status_stopped"))

        # Profiles submenu
        profile_items = []
        for pname, is_cur in self.cb["get_profiles"]():
            profile_items.append(
                item(pname, handler=lambda n=pname: self.cb["select_profile"](n), toggle_state=is_cur)
            )

        # Quick intervals submenu
        interval_items = [
            item("MAX (2000 CPS)", lambda: self.cb["set_quick_interval"](0.0, "ms")),
            item(f"10 {tr('unit_ms')} (100 CPS)", lambda: self.cb["set_quick_interval"](10.0, "ms")),
            item(f"50 {tr('unit_ms')} (20 CPS)", lambda: self.cb["set_quick_interval"](50.0, "ms")),
            item(f"250 {tr('unit_ms')} (4 CPS)", lambda: self.cb["set_quick_interval"](250.0, "ms")),
            item(f"1 {tr('unit_s')}", lambda: self.cb["set_quick_interval"](1.0, "s")),
            item(f"5 {tr('unit_s')}", lambda: self.cb["set_quick_interval"](5.0, "s")),
            item(f"30 {tr('unit_s')} (AFK)", lambda: self.cb["set_quick_interval"](30.0, "s")),
        ]

        # Quick action submenu
        action_items = [
            item(tr("tray_m_left"), lambda: self.cb["set_quick_action"]("mouse", "left")),
            item(tr("tray_m_right"), lambda: self.cb["set_quick_action"]("mouse", "right")),
            item(tr("tray_m_mid"), lambda: self.cb["set_quick_action"]("mouse", "middle")),
            item(tr("tray_m_su"), lambda: self.cb["set_quick_action"]("mouse", "scroll-up")),
            item(tr("tray_m_sd"), lambda: self.cb["set_quick_action"]("mouse", "scroll-down")),
            sep(),
            item(tr("tray_k_tap"), lambda: self.cb["set_quick_action"]("keyboard", "tap")),
            item(tr("tray_k_hold"), lambda: self.cb["set_quick_action"]("keyboard", "hold")),
            item(tr("tray_k_text"), lambda: self.cb["set_quick_action"]("keyboard", "text")),
            sep(),
            item(tr("tray_macro"), lambda: self.cb["set_quick_action"]("macro", "macro")),
        ]

        root_children = [
            item(status_text, enabled=False),
            sep(),
            item(tr("tray_hide") if visible else tr("tray_show"), self.cb["toggle_window"]),
            item(tr("tray_disable") if armed else tr("tray_enable"), self.cb["toggle_arm"]),
            sep(),
            item(tr("tray_profiles"), children=profile_items),
            item(tr("tray_interval"), children=interval_items),
            item(tr("tray_action"), children=action_items),
            sep(),
            item(tr("tray_restart"), self.cb["restart_app"]),
            item(tr("tray_quit"), self.cb["quit_app"]),
        ]

        return (0, {"children-display": GLib.Variant("s", "submenu")}, [GLib.Variant("(ia{sv}av)", ch) for ch in root_children])

    def _on_menu_method(self, _conn, _sender, _path, _iface, method_name, params, invocation):
        if method_name == "GetLayout":
            tree = self._build_menu_tree()
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (self.revision, tree)))
        elif method_name == "GetGroupProperties":
            invocation.return_value(GLib.Variant("(a(ia{sv}))", ([],)))
        elif method_name == "GetProperty":
            invocation.return_value(GLib.Variant("(v)", (GLib.Variant("s", ""),)))
        elif method_name == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (True,)))
        elif method_name == "Event":
            mid, ev_id, _data, _ts = params.unpack()
            if ev_id == "clicked" and mid in self._id_handlers:
                fn = self._id_handlers[mid]
                GLib.idle_add(fn)
            invocation.return_value(None)
        else:
            invocation.return_value(None)
