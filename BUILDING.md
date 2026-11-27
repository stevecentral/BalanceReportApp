# Building BalanceReportApp for Windows

From the repository root, create a virtual environment and install the pinned
build requirements:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.bat
```

The one-folder, windowed build is written to
`dist\BalanceReportApp\BalanceReportApp.exe`. Share the complete
`dist\BalanceReportApp` folder (for example, as a ZIP); the executable depends
on the supporting files alongside it.

The build output and SQLite database files are ignored by Git. Saved reports
are stored separately in `%LOCALAPPDATA%\BalanceReportApp\balance_report.db`.

For an isolated run, pass a different app data root:

```powershell
.\dist\BalanceReportApp\BalanceReportApp.exe --data-dir "C:\temporary\appdata"
```

That run stores its database at
`C:\temporary\appdata\BalanceReportApp\balance_report.db`.
