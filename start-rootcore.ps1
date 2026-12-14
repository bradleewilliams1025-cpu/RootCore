# Start RootCore v0.3.0-alpha (Four Roots AI gateway) in this window. Ctrl+C stops it.
$Host.UI.RawUI.WindowTitle = "RootCore · Four Roots AI"
Set-Location -LiteralPath $PSScriptRoot
python gateway.py
