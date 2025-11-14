# uRISK CLI Terminal Interface

The CLI is the main way users interact with QuantVerse uRISK. It provides a professional, Bloomberg-style terminal experience for running real-time financial analysis, risk assessment, and more.

---

## How It Works
- **Entry Point:** Run `python main.py` or `python main.py cli` to launch the CLI.
- **Banner & Help:** On startup, you see a banner and a list of available commands.
- **Command Parsing:** The CLI parses your input and determines which agents or workflows to run.
- **Progress & Output:** Uses the `rich` library for beautiful progress bars, tables, and colored output.
- **Session Management:** Each session is tracked with a unique ID and logs.

---

## Main Commands
| Command              | Description                        | Example                  |
|----------------------|------------------------------------|--------------------------|
| explain [SYMBOL]     | Explain recent price movement      | explain NVDA             |
| news [SYMBOL]        | Get news analysis                  | news TSLA                |
| risk [SYMBOL]        | Risk assessment                    | risk AAPL                |
| scan [SYMBOL]        | Full multi-agent analysis          | scan MSFT                |
| test                 | Test all APIs                      | test                     |
| status               | Show system status                 | status                   |
| help                 | Show help                          | help                     |
| quit                 | Exit CLI                           | quit                     |

---

## Example Workflow
1. **User types:** `explain NVDA`
2. **CLI calls:** Market and News agents for NVDA
3. **Progress bar:** Shows agent execution
4. **Results:** Table with confidence, findings, and data sources
5. **Details:** Key findings and metrics for each agent

---

## For Students
- All logic is in `cli/urisk_cli.py`.
- You can add new commands or change the UI easily.
- The CLI is the best place to experiment and learn how the system works end-to-end.
