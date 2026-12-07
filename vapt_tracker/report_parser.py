cd "D:\OneDrive - Aditya Birla Group\Desktop\vapt_repo"
[System.IO.File]::WriteAllText("$PWD\vapt_tracker\report_parser.py", (Get-Clipboard -Raw), (New-Object System.Text.UTF8Encoding $false))