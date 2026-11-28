PLUGIN_NAME = "welcome_plugin"
PLUGIN_VERSION = "1.0.0"
PLUGIN_DESCRIPTION = "Logs a welcome event and greets the user on load."
PLUGIN_MIN_VERSION = "0.0.1"


def on_load(api):
    api.log_activity("system", "welcome_plugin loaded")
    api.notify("info", "wech DM ready", "Welcome plugin active")


def on_unload():
    pass
