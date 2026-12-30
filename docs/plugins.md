# Plugins

A campaign repo can add its own commands and D&D Beyond text blocks with a small package
of its own. Register a module in the `ddtools.plugins` entry-point group:

```toml
[project.entry-points."ddtools.plugins"]
my_plugin = "my_plugin.plugin"
```

```python
def register(api):
    def configure(parser):
        parser.add_argument("dir")

    @api.command("weather", "Today's weather for the party.", configure)
    def weather(args):
        print("Sunny")
        return 0

    # Fills {{weather}} in dndbeyond.yaml's text fields.
    api.sheet_text_block("weather", lambda ch, names: "Sunny, for " + ", ".join(names))
```

A plugin that fails to load prints one warning and is skipped; `ddtools` still runs.
A command name that is already taken (by `ddtools` or an earlier plugin) prints a
warning and is skipped. The first one wins; the rest of the plugin still loads.
`configure` adds the command's arguments; its return value is ignored.
Unknown top-level keys in `character.yaml` are kept in `Character.extra` for plugins.
